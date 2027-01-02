/* The XIAO RP2040 on the ring board. Built with the Pico SDK and ST's driver for the distance sensors.
 *
 * NEVER RUN ON THE CHIP. It has been compiled against the SDK's headers only. Pins are those of
 * hardware/electrical/boards.py, and a test holds the two together.
 */
#include <string.h>

#include "hardware/clocks.h"
#include "hardware/gpio.h"
#include "hardware/i2c.h"
#include "hardware/pio.h"
#include "hardware/pwm.h"
#include "hardware/spi.h"
#include "hardware/uart.h"
#include "hardware/watchdog.h"
#include "pico/multicore.h"
#include "pico/stdlib.h"
#include "vl53l5cx_api.h"

#include "../port.h"

/* Board name -> GPIO number of the RP2040. */
enum {
    PIN_LAMPS = 26,     /* D0 */
    PIN_BUS_RESET = 27, /* D1 */
    PIN_IMU_TX = 28,    /* D2: no UART reaches this pin, so a PIO program sends */
    PIN_IMU_CS = 29,    /* D3 */
    PIN_SDA = 6,        /* D4 */
    PIN_SCL = 7,        /* D5 */
    PIN_NODE_TX = 0,    /* D6 */
    PIN_NODE_RX = 1,    /* D7 */
    PIN_IMU_SCK = 2,    /* D8 */
    PIN_IMU_MISO = 4,   /* D9 */
    PIN_IMU_MOSI = 3    /* D10 */
};

#define BUS i2c1
#define BUS_HZ 400000u /* the most the multiplexer allows */
#define MUX 0x70u
#define MUX_FEET 0x71u /* the second switch, for the sensors below the grip (#101): its A0 is tied high */
#define IMU spi0
#define IMU_HZ 8000000u
#define LAMP_STEPS 1000u /* PWM steps; at 125 MHz / 125 the lamps flicker at 1 kHz */

/* --- the lines ------------------------------------------------------------------------------------------- */

/* The SDK's own example "uart_tx", assembled: eight data bits, no parity, one stop bit, eight clocks for each bit. */
static const uint16_t UART_TX[] = {0x9fa0, 0xf727, 0x6001, 0x0642};
static const pio_program_t UART_TX_PROGRAM = {.instructions = UART_TX, .length = 4, .origin = -1};
static uint motion_sm;

/* What is waiting to go out, for each line. Sending never waits: a frame that does not fit is dropped whole. */
typedef struct {
    uint8_t byte[1024];
    uint32_t in, out;
} queue_t;
static queue_t to_interlock, to_computer;

static void put(queue_t *q, const uint8_t *frame, uint32_t length) {
    if (q->in - q->out + length > sizeof q->byte) return;
    for (uint32_t i = 0; i < length; i++) q->byte[q->in++ % sizeof q->byte] = frame[i];
}

static void pump(void) {
    while (to_interlock.out != to_interlock.in && uart_is_writable(uart0))
        uart_putc_raw(uart0, (char)to_interlock.byte[to_interlock.out++ % sizeof to_interlock.byte]);
    while (to_computer.out != to_computer.in && !pio_sm_is_tx_fifo_full(pio0, motion_sm))
        pio_sm_put(pio0, motion_sm, to_computer.byte[to_computer.out++ % sizeof to_computer.byte]);
}

void port_send_interlock(const uint8_t *frame, uint32_t length) { put(&to_interlock, frame, length); }
void port_send_computer(const uint8_t *frame, uint32_t length) { put(&to_computer, frame, length); }

int port_command_byte(uint8_t *byte) {
    if (!uart_is_readable(uart0)) return 0;
    *byte = (uint8_t)uart_getc(uart0);
    return 1;
}

static void lines_start(void) {
    pio_sm_config c = pio_get_default_sm_config();
    uint at = pio_add_program(pio0, &UART_TX_PROGRAM);

    uart_init(uart0, LINK_BAUD);
    gpio_set_function(PIN_NODE_TX, GPIO_FUNC_UART);
    gpio_set_function(PIN_NODE_RX, GPIO_FUNC_UART);
    gpio_pull_up(PIN_NODE_RX); /* a cut lead reads as an idle line */

    motion_sm = (uint)pio_claim_unused_sm(pio0, true);
    pio_sm_set_pins_with_mask(pio0, motion_sm, 1u << PIN_IMU_TX, 1u << PIN_IMU_TX);
    pio_sm_set_pindirs_with_mask(pio0, motion_sm, 1u << PIN_IMU_TX, 1u << PIN_IMU_TX);
    pio_gpio_init(pio0, PIN_IMU_TX);
    sm_config_set_wrap(&c, at, at + 3);
    sm_config_set_sideset(&c, 2, true, false);
    sm_config_set_out_pins(&c, PIN_IMU_TX, 1);
    sm_config_set_sideset_pins(&c, PIN_IMU_TX);
    sm_config_set_out_shift(&c, true, false, 32);
    sm_config_set_fifo_join(&c, PIO_FIFO_JOIN_TX);
    sm_config_set_clkdiv(&c, (float)clock_get_hz(clk_sys) / (8.0f * (float)LINK_BAUD));
    pio_sm_init(pio0, motion_sm, at, &c);
    pio_sm_set_enabled(pio0, motion_sm, true);
}

/* --- the lamps ------------------------------------------------------------------------------------------- */

void port_lamps(uint32_t percent) {
    pwm_set_gpio_level(PIN_LAMPS, (uint16_t)(percent * LAMP_STEPS / 100u));
}

static void lamps_start(void) {
    pwm_config c = pwm_get_default_config();
    pwm_config_set_clkdiv(&c, (float)clock_get_hz(clk_sys) / (1000.0f * (float)LAMP_STEPS));
    pwm_config_set_wrap(&c, LAMP_STEPS - 1u);
    pwm_init(pwm_gpio_to_slice_num(PIN_LAMPS), &c, true);
    pwm_set_gpio_level(PIN_LAMPS, 0); /* dark before the pin is handed over */
    gpio_set_function(PIN_LAMPS, GPIO_FUNC_PWM);
}

/* --- the motion sensor, ISM330DHCX ---------------------------------------------------------------------------- */

static int imu_there;

static void imu_write(uint8_t reg, uint8_t value) {
    uint8_t out[2] = {reg, value};
    gpio_put(PIN_IMU_CS, 0);
    spi_write_blocking(IMU, out, 2);
    gpio_put(PIN_IMU_CS, 1);
}

static void imu_read(uint8_t reg, uint8_t *into, size_t n) {
    uint8_t ask = reg | 0x80u;
    gpio_put(PIN_IMU_CS, 0);
    spi_write_blocking(IMU, &ask, 1);
    spi_read_blocking(IMU, 0, into, n);
    gpio_put(PIN_IMU_CS, 1);
}

static void imu_start(void) {
    uint8_t who = 0;
    spi_init(IMU, IMU_HZ);
    spi_set_format(IMU, 8, SPI_CPOL_1, SPI_CPHA_1, SPI_MSB_FIRST);
    gpio_set_function(PIN_IMU_SCK, GPIO_FUNC_SPI);
    gpio_set_function(PIN_IMU_MISO, GPIO_FUNC_SPI);
    gpio_set_function(PIN_IMU_MOSI, GPIO_FUNC_SPI);
    gpio_init(PIN_IMU_CS);
    gpio_put(PIN_IMU_CS, 1);
    gpio_set_dir(PIN_IMU_CS, GPIO_OUT);
    sleep_ms(15);
    imu_read(0x0f, &who, 1); /* WHO_AM_I */
    imu_there = who == 0x6b;
    if (!imu_there) return;
    imu_write(0x12, 0x44); /* CTRL3_C: a sample is held until it has been read; addresses count up */
    imu_write(0x13, 0x04); /* CTRL4_C: SPI only */
    imu_write(0x10, 0x68); /* CTRL1_XL: 416 samples a second, 4 g */
    imu_write(0x11, 0x64); /* CTRL2_G: 416 samples a second, 500 degrees a second */
}

int port_motion(ring_motion_t *m) {
    uint8_t status = 0, raw[12];
    if (!imu_there) return 0; /* the computer sees that the samples stop, and holds the picture still no longer */
    imu_read(0x1e, &status, 1);
    if ((status & 3u) != 3u) return 0;
    m->at_us = time_us_32();
    imu_read(0x22, raw, 12); /* turning x, y, z, then acceleration x, y, z */
    for (int k = 0; k < 3; k++) {
        m->gyro[k] = (int16_t)(raw[2 * k] | raw[2 * k + 1] << 8);
        m->accel[k] = (int16_t)(raw[6 + 2 * k] | raw[7 + 2 * k] << 8);
    }
    return 1;
}

/* --- the distance sensors ------------------------------------------------------------------------------------- */

static VL53L5CX_Configuration sensor[RING_ALL];

uint32_t port_ms(void) { return to_ms_since_boot(get_absolute_time()); }

/* All sensors have one address, so only the chosen one may be on the bus. With two switches the other one is opened. */
static int choose(uint32_t i) {
    uint8_t bit = (uint8_t)(i < RING_SENSORS ? 1u << i : 0u);
    if (i2c_write_timeout_us(BUS, MUX, &bit, 1, false, 2000) != 1) return 0;
    if (RING_FEET) {
        bit = (uint8_t)(i < RING_SENSORS ? 0u : 1u << (i - RING_SENSORS));
        if (i2c_write_timeout_us(BUS, MUX_FEET, &bit, 1, false, 2000) != 1) return 0;
    }
    return 1;
}

void port_bus_reset(void) {
    gpio_put(PIN_BUS_RESET, 0);
    sleep_us(10);
    gpio_put(PIN_BUS_RESET, 1);
    sleep_us(10);
}

int port_sensor_start(uint32_t i) {
    VL53L5CX_Configuration *s = &sensor[i];
    uint8_t alive = 0;
    if (!choose(i)) return 0;
    s->platform.address = VL53L5CX_DEFAULT_I2C_ADDRESS;
    if (vl53l5cx_is_alive(s, &alive) || !alive) return 0;
    if (vl53l5cx_init(s)) return 0; /* two seconds */
    if (vl53l5cx_set_resolution(s, VL53L5CX_RESOLUTION_4X4)) return 0;
    if (vl53l5cx_set_ranging_frequency_hz(s, 15)) return 0;
    if (vl53l5cx_set_target_order(s, VL53L5CX_TARGET_ORDER_CLOSEST)) return 0;
    return vl53l5cx_start_ranging(s) == 0;
}

int port_sensor_ready(uint32_t i) {
    uint8_t ready = 0;
    if (!choose(i)) {
        port_bus_reset();
        return -1;
    }
    if (vl53l5cx_check_data_ready(&sensor[i], &ready)) return -1;
    return ready ? 1 : 0;
}

int port_sensor_read(uint32_t i, ring_zone_t zone[RING_ZONES]) {
    static VL53L5CX_ResultsData r;
    if (vl53l5cx_get_ranging_data(&sensor[i], &r)) return 0;
    for (uint32_t z = 0; z < RING_ZONES; z++) {
        zone[z].targets = r.nb_target_detected[z];
        zone[z].status = r.target_status[z * VL53L5CX_NB_TARGET_PER_ZONE];
        zone[z].mm = r.distance_mm[z * VL53L5CX_NB_TARGET_PER_ZONE];
    }
    return 1;
}

static void bus_start(void) {
    gpio_init(PIN_BUS_RESET);
    gpio_put(PIN_BUS_RESET, 1);
    gpio_set_dir(PIN_BUS_RESET, GPIO_OUT);
    i2c_init(BUS, BUS_HZ);
    gpio_set_function(PIN_SDA, GPIO_FUNC_I2C);
    gpio_set_function(PIN_SCL, GPIO_FUNC_I2C);
}

/* --- both cores ----------------------------------------------------------------------------------------------- */

void port_feed_watchdog(void) { watchdog_update(); }

static ring_shared_t shared;

static void sensor_core(void) {
    static ring_eyes_t eyes;
    ring_eyes_start(&eyes, &shared);
    for (;;) {
        ring_eyes_step(&eyes);
        sleep_us(50);
    }
}

int main(void) {
    static ring_main_t program;
    uint32_t next;
    lamps_start(); /* first of all: dark */
    lines_start();
    imu_start();
    bus_start();
    ring_main_start(&program, &shared, port_ms());
    watchdog_enable(200, true);
    multicore_launch_core1(sensor_core);
    for (next = port_ms();;) {
        pump();
        if (port_ms() == next) continue;
        next = port_ms();
        ring_main_step(&program, next);
    }
}
