/* The interlock board's controller: ST NUCLEO-G431KB (STM32G431KB), pins as in hardware/electrical/pcb_spec.md.
 *
 * STATUS: COMPILED FOR THE CHIP, NEVER RUN ON ONE. Register addresses and bits are from ST's reference manual RM0440 and
 * the parts' data sheets, typed by hand. Prove each function on the bench with the laser unplugged, in the order given
 * in docs/BUILD_AND_COMMISSIONING_MANUAL.md, before trusting any of it.
 *
 * Runs from the internal 16 MHz oscillator, as the chip wakes up, so there is no clock set-up to get wrong.
 */
#include "../board.h"
#include "../link.h"
#include "../sense.h"

#define REG(address) (*(volatile uint32_t *)(address))
#define REG16(address) (*(volatile uint16_t *)(address))
#define BIT(n) (1u << (n))

/* --- registers ------------------------------------------------------------------------------------------ */
#define RCC 0x40021000u
#define RCC_AHB2ENR REG(RCC + 0x4c)
#define RCC_APB1ENR1 REG(RCC + 0x58)
#define RCC_APB2ENR REG(RCC + 0x60)
#define RCC_CSR REG(RCC + 0x94) /* why the chip started. Bit 27: its power had gone. Bit 23 clears the record */
#define PWR_CR3 REG(0x40007000u + 0x08)

#define PA 0x48000000u
#define PB 0x48000400u
#define PF 0x48001400u
#define MODER(p) REG((p) + 0x00)
#define OTYPER(p) REG((p) + 0x04)
#define PUPDR(p) REG((p) + 0x0c)
#define IDR(p) REG((p) + 0x10)
#define BSRR(p) REG((p) + 0x18)
#define AFR(p, pin) REG((p) + ((pin) < 8 ? 0x20u : 0x24u))

#define TIM1 0x40012c00u
#define TIM2 0x40000000u
#define TIM3 0x40000400u
#define T_CR1(t) REG((t) + 0x00)
#define T_DIER(t) REG((t) + 0x0c)
#define T_SR(t) REG((t) + 0x10)
#define T_EGR(t) REG((t) + 0x14)
#define T_CCMR1(t) REG((t) + 0x18)
#define T_CCER(t) REG((t) + 0x20)
#define T_CNT(t) REG((t) + 0x24)
#define T_PSC(t) REG((t) + 0x28)
#define T_ARR(t) REG((t) + 0x2c)
#define T_RCR(t) REG((t) + 0x30)
#define T_CCR1(t) REG((t) + 0x34)
#define T_BDTR(t) REG((t) + 0x44)

#define USART1 0x40013800u
#define USART2 0x40004400u
#define U_CR1(u) REG((u) + 0x00)
#define U_BRR(u) REG((u) + 0x0c)
#define U_ISR(u) REG((u) + 0x1c)
#define U_ICR(u) REG((u) + 0x20)
#define U_RDR(u) REG((u) + 0x24)
#define U_TDR(u) REG((u) + 0x28)

#define I2C1 0x40005400u
#define I_CR1 REG(I2C1 + 0x00)
#define I_CR2 REG(I2C1 + 0x04)
#define I_TIMINGR REG(I2C1 + 0x10)
#define I_ISR REG(I2C1 + 0x18)
#define I_ICR REG(I2C1 + 0x1c)
#define I_RXDR REG(I2C1 + 0x24)
#define I_TXDR REG(I2C1 + 0x28)

#define ADC1 0x50000000u
#define ADC2 0x50000100u
#define ADC12_CCR REG(0x50000300u + 0x08)
#define A_ISR(a) REG((a) + 0x00)
#define A_CR(a) REG((a) + 0x08)
#define A_SMPR1(a) REG((a) + 0x14)
#define A_SMPR2(a) REG((a) + 0x18)
#define A_SQR1(a) REG((a) + 0x30)
#define A_DR(a) REG((a) + 0x40)

#define IWDG_KR REG(0x40003000u + 0x00)
#define IWDG_PR REG(0x40003000u + 0x04)
#define IWDG_RLR REG(0x40003000u + 0x08)
#define IWDG_SR REG(0x40003000u + 0x0c)

#define SYST_CSR REG(0xe000e010u)
#define SYST_RVR REG(0xe000e014u)
#define SYST_CVR REG(0xe000e018u)
#define NVIC_ISER(n) REG(0xe000e100u + 4u * (n))
#define CHIP_ID(n) REG(0x1fff7590u + 4u * (n))

enum { IRQ_TIM2 = 28, IRQ_TIM3 = 29, IRQ_USART1 = 37, IRQ_USART2 = 38 };
enum { IN, OUT, ALT, ANALOG };

#define CPU_HZ 16000000u

/* --- pins ----------------------------------------------------------------------------------------------- */
/* Arduino name, chip pin, use. D7, D8 and A2 reach the header only after solder bridges SB8, SB11 and SB14 are closed;
 * SB1, SB2, SB3 and SB12 have to be opened (ST UM2397, table 9). */
#define KEY_ARM (IDR(PA) & BIT(12))  /* D2 */
#define ESTOP2_OK (IDR(PB) & BIT(6)) /* D6 */
#define COIL_OK (IDR(PF) & BIT(0))   /* D7 */
#define KEY_RUN (IDR(PF) & BIT(1))   /* D8 */
#define PD_A (IDR(PA) & BIT(0))      /* A0 */
#define COVER_A (IDR(PA) & BIT(1))   /* A1 */
#define PD_B (IDR(PA) & BIT(6))      /* A5 */
#define FILTER_OK (IDR(PA) & BIT(7)) /* A6 */
#define RELAY_NC (IDR(PA) & BIT(2))  /* A7 */

static void set(uint32_t port, uint32_t pin, uint32_t on) { BSRR(port) = on ? BIT(pin) : BIT(pin + 16); }

static void pin(uint32_t port, uint32_t n, uint32_t mode, uint32_t function, uint32_t pull) {
    AFR(port, n) = (AFR(port, n) & ~(15u << (4 * (n & 7)))) | function << (4 * (n & 7));
    PUPDR(port) = (PUPDR(port) & ~(3u << (2 * n))) | pull << (2 * n); /* 1 up, 2 down */
    MODER(port) = (MODER(port) & ~(3u << (2 * n))) | mode << (2 * n);
}

/* --- serial --------------------------------------------------------------------------------------------- */

typedef struct {
    volatile uint8_t data[128];
    volatile uint32_t in, out;
} ring_t;

static ring_t rx_computer, rx_node, tx_computer;

static void push(ring_t *r, uint8_t v) {
    uint32_t next = (r->in + 1) % sizeof r->data;
    if (next == r->out) return; /* full: the frame's check sum will fail */
    r->data[r->in] = v;
    r->in = next;
}

static int pull(ring_t *r, uint8_t *v) {
    if (r->in == r->out) return 0;
    *v = r->data[r->out];
    r->out = (r->out + 1) % sizeof r->data;
    return 1;
}

static void serial_start(uint32_t u, uint32_t with_tx) {
    U_BRR(u) = (CPU_HZ + LINK_BAUD / 2) / LINK_BAUD;
    U_CR1(u) = BIT(0) | BIT(2) | BIT(5) | (with_tx ? BIT(3) : 0); /* on, receive, interrupt on a byte, send */
}

static void serial_interrupt(uint32_t u, ring_t *rx) {
    uint32_t seen = U_ISR(u);
    if (seen & BIT(5)) push(rx, (uint8_t)U_RDR(u));
    if (seen & 0xfu) U_ICR(u) = 0xf; /* parity, framing, noise, overrun: forget them, the check sum decides */
}

void USART1_IRQHandler(void) {
    serial_interrupt(USART1, &rx_computer);
    if ((U_CR1(USART1) & BIT(7)) && (U_ISR(USART1) & BIT(7))) {
        uint8_t v;
        if (pull(&tx_computer, &v)) U_TDR(USART1) = v;
        else U_CR1(USART1) &= ~BIT(7);
    }
}

void USART2_IRQHandler(void) { serial_interrupt(USART2, &rx_node); }

int board_link_byte(uint8_t *byte) { return pull(&rx_computer, byte); }
int board_node_byte(uint8_t *byte) { return pull(&rx_node, byte); }

void board_link_send(const uint8_t *frame, uint32_t length) {
    for (uint32_t i = 0; i < length; i++) push(&tx_computer, frame[i]);
    __asm volatile("cpsid i");
    U_CR1(USART1) |= BIT(7);
    __asm volatile("cpsie i");
}

/* --- photodiodes ---------------------------------------------------------------------------------------- */

static sense_light_t light_a, light_b;

void TIM2_IRQHandler(void) {
    (void)T_CCR1(TIM2); /* reading it clears the flag */
    sense_pulse(&light_a, T_CNT(TIM2));
}

void TIM3_IRQHandler(void) {
    (void)T_CCR1(TIM3);
    sense_pulse(&light_b, T_CNT(TIM2)); /* one clock for both */
}

static void capture_start(uint32_t t, uint32_t longest) {
    T_PSC(t) = CPU_HZ / 1000000u - 1; /* microseconds */
    T_ARR(t) = longest;
    T_CCMR1(t) = 1u | 2u << 4; /* input 1, four equal samples */
    T_CCER(t) = 1u;            /* rising edge */
    T_EGR(t) = 1u;
    T_SR(t) = 0;
    T_DIER(t) = BIT(1);
    T_CR1(t) = 1u;
}

/* --- relay pulses --------------------------------------------------------------------------------------- */

/* Nine periods of 125 us, a little more than one tick, then the timer stops by itself with the pin low. */
static void pulses_start(void) {
    T_ARR(TIM1) = CPU_HZ / 8000u - 1;
    T_CCR1(TIM1) = CPU_HZ / 16000u;
    T_RCR(TIM1) = 8;
    T_CCMR1(TIM1) = 7u << 4; /* low first, then high */
    T_CCER(TIM1) = 1u;
    T_BDTR(TIM1) = BIT(15);
    T_CR1(TIM1) = BIT(3); /* one shot */
}

static void pulses(uint32_t on) {
    T_CR1(TIM1) = BIT(3);
    T_EGR(TIM1) = 1u; /* back to the start of a period, with the pin low */
    if (on) T_CR1(TIM1) = BIT(3) | BIT(0);
}

/* --- I2C: lean sensor and power monitor ----------------------------------------------------------------- */

#define LIS2DW12 0x18u
#define INA3221 0x40u

/* Waits at most 300 us, so that a dead bus shows up as a silent sensor and not as a late loop. */
static int i2c_wait(uint32_t flag, uint32_t start) {
    while (!(I_ISR & flag)) {
        if ((I_ISR & BIT(4)) || T_CNT(TIM2) - start > 300u) {
            I_ICR = 0x3f38;
            I_CR1 = 0; /* resets the state machine and lets go of the lines */
            (void)I_CR1;
            I_CR1 = 1;
            return 0;
        }
    }
    return 1;
}

static int i2c_write(uint32_t device, const uint8_t *data, uint32_t n) {
    uint32_t start = T_CNT(TIM2);
    I_CR2 = device << 1 | n << 16 | BIT(25) | BIT(13); /* stop by itself, start */
    for (uint32_t i = 0; i < n; i++) {
        if (!i2c_wait(BIT(1), start)) return 0;
        I_TXDR = data[i];
    }
    if (!i2c_wait(BIT(5), start)) return 0;
    I_ICR = BIT(5);
    return 1;
}

static int i2c_read(uint32_t device, uint8_t reg, uint8_t *data, uint32_t n) {
    uint32_t start = T_CNT(TIM2);
    I_CR2 = device << 1 | 1u << 16 | BIT(13);
    if (!i2c_wait(BIT(1), start)) return 0;
    I_TXDR = reg;
    if (!i2c_wait(BIT(6), start)) return 0;
    I_CR2 = device << 1 | n << 16 | BIT(25) | BIT(10) | BIT(13);
    for (uint32_t i = 0; i < n; i++) {
        if (!i2c_wait(BIT(2), start)) return 0;
        data[i] = (uint8_t)I_RXDR;
    }
    if (!i2c_wait(BIT(5), start)) return 0;
    I_ICR = BIT(5);
    return 1;
}

static int ina(uint8_t reg, int32_t *value) {
    uint8_t b[2];
    if (!i2c_read(INA3221, reg, b, 2)) return 0;
    *value = (int16_t)(uint16_t)(b[0] << 8 | b[1]);
    return 1;
}

static void sensors_start(void) {
    static const uint8_t accel[3][2] = {{0x20, 0x64}, {0x21, 0x0c}, {0x25, 0x04}}; /* 200 Hz, 2 g, low noise */
    static const uint8_t power[3] = {0x00, 0x70, 0x97};                          /* all channels, 332 us each */
    for (int i = 0; i < 3; i++) (void)i2c_write(LIS2DW12, accel[i], 2);
    (void)i2c_write(INA3221, power, 3);
}

/* --- ADC ------------------------------------------------------------------------------------------------ */

static void adc_start(uint32_t a) {
    uint32_t start;
    A_CR(a) = 0;       /* leave deep sleep */
    A_CR(a) = BIT(28); /* regulator on */
    start = T_CNT(TIM2);
    while (T_CNT(TIM2) - start < 30u) {}
    A_CR(a) |= BIT(31); /* calibrate */
    while ((A_CR(a) & BIT(31)) && T_CNT(TIM2) - start < 2000u) {}
    A_SMPR1(a) = 0x36db6db6; /* 247.5 clocks on every channel */
    A_SMPR2(a) = 0x06db6db6;
    A_ISR(a) = 1u;
    A_CR(a) |= 1u;
    while (!(A_ISR(a) & 1u) && T_CNT(TIM2) - start < 3000u) {}
}

static uint32_t adc_read(uint32_t a, uint32_t channel) {
    uint32_t start = T_CNT(TIM2);
    A_SQR1(a) = channel << 6;
    A_CR(a) |= BIT(2);
    while (!(A_ISR(a) & BIT(2)))
        if (T_CNT(TIM2) - start > 200u) return 0; /* reads as a shorted sensor */
    return A_DR(a) & 0xfffu;
}

/* --- the loop's side ------------------------------------------------------------------------------------ */

static volatile uint32_t ticks;
static uint32_t dock_counts;

void SysTick_Handler(void) { ticks++; }

uint32_t board_wait_tick(void) {
    uint32_t was = ticks;
    while (ticks == was) __asm volatile("wfi");
    return ticks;
}

static uint32_t was_cut;
uint32_t board_was_cut(void) { return was_cut; }

uint32_t board_seed(void) { return CHIP_ID(0) ^ CHIP_ID(1) ^ T_CNT(TIM2) ^ adc_read(ADC1, 4) << 5; }

#ifndef MIRROR_AXES /* make target MIRROR_AXES=2 for a projector behind a steered mirror */
#define MIRROR_AXES 0u
#endif
uint32_t board_mirror_axes(void) { return MIRROR_AXES; }

int32_t board_dock_mv(void) { return (int32_t)(dock_counts * 3300u / 4096u * 118u / 18u); } /* 100k over 18k */

void board_read(ilk_in_t *in) {
    static uint32_t turn;
    static uint32_t battery = 2048, head = 2048, answers;
    uint8_t b[6];
    int32_t v;

    in->accel_new = in->power_new = 0;
    in->key_run = KEY_RUN;
    in->key_arm = KEY_ARM;
    in->stop1_ok = COIL_OK;
    in->stop2_ok = ESTOP2_OK;
    in->cover_ok = COVER_A;
    in->filter_ok = FILTER_OK;
    in->relay_nc = RELAY_NC;
    __asm volatile("cpsid i");
    sense_take(&light_a, T_CNT(TIM2), PD_A != 0, &in->light[0]);
    sense_take(&light_b, T_CNT(TIM2), PD_B != 0, &in->light[1]);
    __asm volatile("cpsie i");

    /* One conversation on the bus in each tick: every sensor is read every 5 ms. */
    switch (turn++ % 5) {
    case 0:
        if (i2c_read(LIS2DW12, 0x28, b, 6)) {
            int32_t x = (int16_t)(uint16_t)(b[1] << 8 | b[0]) / 4;
            int32_t y = (int16_t)(uint16_t)(b[3] << 8 | b[2]) / 4;
            int32_t z = (int16_t)(uint16_t)(b[5] << 8 | b[4]) / 4;
            /* The board stands on end in the sled: its long side, the sensor's Y, points up. Check on the bench. */
            in->ax = x, in->ay = z, in->az = y;
            in->accel_new = 1;
        }
        dock_counts = adc_read(ADC1, 4); /* PA3 */
        break;
    case 1:
        answers = 0;
        if (ina(0x02, &v)) in->pack_mv = v, answers++; /* 8 mV in bit 3, so the register reads as millivolts */
        if (ina(0x01, &v)) in->pack_ma = v;            /* 5 uV a count across 5 milliohm */
        battery = adc_read(ADC2, 17);       /* PA4 */
        break;
    case 2:
        if (ina(0x04, &v)) in->switch_mv = v, answers++;
        head = adc_read(ADC2, 13); /* PA5 */
        break;
    case 3:
        if (ina(0x03, &v)) in->laser_ma = v / 4, answers++; /* 5 uV a count across 20 milliohm */
        break;
    default:
        if (ina(0x06, &v)) {
            in->laser_mv = v;
            in->power_new = answers == 3; /* all four, or it does not count */
        }
    }
    in->battery_dc = sense_ntc(battery);
    in->head_dc = sense_ntc(head);
}

void board_write(const ilk_out_t *out) {
    set(PB, 5, out->solid);
    pulses(out->pump);
    set(PA, 11, !out->light_ok); /* open drain: low allows light */
    set(PB, 0, out->sys_hold);
    set(PB, 3, (ticks / (out->state == ILK_FAULT ? 100u : 500u)) & 1u);
}

void board_feed_watchdog(void) { IWDG_KR = 0xaaaa; }

void board_init(void) {
    RCC_AHB2ENR |= BIT(0) | BIT(1) | BIT(5) | BIT(13);           /* ports A, B, F; ADC */
    RCC_APB1ENR1 |= BIT(0) | BIT(1) | BIT(17) | BIT(21) | BIT(28); /* timers 2, 3; USART2; I2C1; power */
    RCC_APB2ENR |= BIT(0) | BIT(11) | BIT(14);                   /* system, timer 1, USART1 */
    (void)RCC_APB2ENR;
    PWR_CR3 |= BIT(14); /* no USB-C pull-downs on PB4 and PB6 */

    was_cut = (RCC_CSR & BIT(27)) != 0;
    RCC_CSR |= BIT(23); /* or the next reset would look like a power cut too */

    /* Outputs first, all in their safe state before they are driven. After a mere reset the main supply is held from
     * the first moment, because a small capacitor bridges about 13 ms and no more. After a power cut the key's own
     * pulse feeds the staff, and interlock_fsm.c decides when to hold. */
    set(PB, 5, 0), set(PB, 0, !was_cut), set(PA, 11, 1);
    OTYPER(PA) |= BIT(11);
    pin(PB, 5, OUT, 0, 0), pin(PB, 0, OUT, 0, 0), pin(PA, 11, OUT, 0, 0), pin(PB, 3, OUT, 0, 0);
    pulses_start();
    pin(PA, 8, ALT, 6, 2);

    pin(PA, 12, IN, 0, 2), pin(PB, 6, IN, 0, 2), pin(PF, 0, IN, 0, 2), pin(PF, 1, IN, 0, 2);
    pin(PA, 1, IN, 0, 2), pin(PA, 7, IN, 0, 2), pin(PA, 2, IN, 0, 2);
    pin(PA, 0, ALT, 1, 2), pin(PA, 6, ALT, 2, 2);
    pin(PA, 3, ANALOG, 0, 0), pin(PA, 4, ANALOG, 0, 0), pin(PA, 5, ANALOG, 0, 0);
    pin(PA, 9, ALT, 7, 0), pin(PA, 10, ALT, 7, 1), pin(PB, 4, ALT, 7, 1);
    OTYPER(PA) |= BIT(15);
    OTYPER(PB) |= BIT(7);
    pin(PA, 15, ALT, 4, 0), pin(PB, 7, ALT, 4, 0);

    capture_start(TIM2, 0xffffffffu);
    capture_start(TIM3, 0xffffu);
    serial_start(USART1, 1);
    serial_start(USART2, 0);
    ADC12_CCR = 2u << 16; /* half the bus clock */
    adc_start(ADC1);
    adc_start(ADC2);
    I_TIMINGR = 0x10320309; /* 400 kHz from 16 MHz */
    I_CR1 = 1;
    sensors_start();

    SYST_RVR = CPU_HZ / 1000u - 1;
    SYST_CVR = 0;
    SYST_CSR = 7;
    NVIC_ISER(0) = BIT(IRQ_TIM2) | BIT(IRQ_TIM3);
    NVIC_ISER(1) = BIT(IRQ_USART1 - 32) | BIT(IRQ_USART2 - 32);

    IWDG_KR = 0xcccc; /* on, and nothing but a reset can turn it off */
    IWDG_KR = 0x5555;
    IWDG_PR = 0;   /* 8 kHz */
    IWDG_RLR = 80; /* 10 ms */
    while (IWDG_SR & 3u) {}
    IWDG_KR = 0xaaaa;
}
