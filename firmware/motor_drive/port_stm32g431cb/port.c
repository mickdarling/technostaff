/* The motor driver board: ST B-G431B-ESC1 (STM32G431CB). Built twice, with -DAXIS=DRIVE_PAN and -DAXIS=DRIVE_TILT.
 *
 * STATUS: COMPILED FOR THE CHIP, NEVER RUN ON ONE. Register addresses and bits were typed by hand and compared with ST's
 * own header; the pins are from ST's UM2516, table 4, and from the board's page in the NuttX documentation. Prove each
 * function on the bench with the laser unplugged, in the order given in ../README.md.
 *
 * There are no interrupts. One loop starts 10,000 times a second, when the timer reaches the middle of the time in which
 * all three lower transistors conduct. That is also the only time at which the current sensors see the windings.
 */
#include "../drive.h"

#ifndef REG /* tests/fake_chip.h puts a simulated chip here */
#define REG(address) (*(volatile uint32_t *)(address))
#endif
#define BIT(n) (1u << (n))

/* --- registers ------------------------------------------------------------------------------------------ */
#define RCC 0x40021000u
#define RCC_CR REG(RCC + 0x00)
#define RCC_CFGR REG(RCC + 0x08)
#define RCC_PLLCFGR REG(RCC + 0x0c)
#define RCC_AHB2ENR REG(RCC + 0x4c)
#define RCC_APB1ENR1 REG(RCC + 0x58)
#define RCC_APB2ENR REG(RCC + 0x60)
#define FLASH_ACR REG(0x40022000u)
#define PWR_CR3 REG(0x40007000u + 0x08)

#define PA 0x48000000u
#define PB 0x48000400u
#define PC 0x48000800u
#define MODER(p) REG((p) + 0x00)
#define PUPDR(p) REG((p) + 0x0c)
#define IDR(p) REG((p) + 0x10)
#define BSRR(p) REG((p) + 0x18)
#define AFR(p, pin) REG((p) + ((pin) < 8 ? 0x20u : 0x24u))

#define TIM1 0x40012c00u
#define TIM4 0x40000800u
#define T_CR1(t) REG((t) + 0x00)
#define T_SMCR(t) REG((t) + 0x08)
#define T_SR(t) REG((t) + 0x10)
#define T_EGR(t) REG((t) + 0x14)
#define T_CCMR1(t) REG((t) + 0x18)
#define T_CCMR2(t) REG((t) + 0x1c)
#define T_CCER(t) REG((t) + 0x20)
#define T_CNT(t) REG((t) + 0x24)
#define T_ARR(t) REG((t) + 0x2c)
#define T_RCR(t) REG((t) + 0x30)
#define T_CCR(t, n) REG((t) + 0x30 + 4u * (n)) /* channel 1 to 4 */
#define T_BDTR(t) REG((t) + 0x44)

#define USART2 0x40004400u
#define U_CR1 REG(USART2 + 0x00)
#define U_BRR REG(USART2 + 0x0c)
#define U_ISR REG(USART2 + 0x1c)
#define U_ICR REG(USART2 + 0x20)
#define U_RDR REG(USART2 + 0x24)
#define U_TDR REG(USART2 + 0x28)

#define OPAMP_CSR(n) REG(0x40010300u + 4u * ((n) - 1u))

#define ADC1 0x50000000u
#define ADC2 0x50000100u
#define ADC12_CCR REG(0x50000300u + 0x08)
#define A_ISR(a) REG((a) + 0x00)
#define A_CR(a) REG((a) + 0x08)
#define A_SMPR1(a) REG((a) + 0x14)
#define A_SMPR2(a) REG((a) + 0x18)
#define A_JSQR(a) REG((a) + 0x4c)
#define A_JDR(a, n) REG((a) + 0x7c + 4u * (n)) /* result 1 to 4 */

#define IWDG_KR REG(0x40003000u + 0x00)
#define IWDG_PR REG(0x40003000u + 0x04)
#define IWDG_RLR REG(0x40003000u + 0x08)
#define IWDG_SR REG(0x40003000u + 0x0c)

#define SYST_CSR REG(0xe000e010u)
#define SYST_RVR REG(0xe000e014u)
#define SYST_CVR REG(0xe000e018u)

enum { IN, OUT, ALT, ANALOG };

#define CPU_HZ 144000000u
#define PERIOD (CPU_HZ / 40000u) /* the timer counts up and down: 20 kHz, above hearing */
#define DEAD 115u                /* 0.8 us between one transistor of a phase and the other */

static void set(uint32_t port, uint32_t pin, uint32_t on) { BSRR(port) = on ? BIT(pin) : BIT(pin + 16); }

static void pin(uint32_t port, uint32_t n, uint32_t mode, uint32_t function, uint32_t pull) {
    AFR(port, n) = (AFR(port, n) & ~(15u << (4 * (n & 7)))) | function << (4 * (n & 7));
    PUPDR(port) = (PUPDR(port) & ~(3u << (2 * n))) | pull << (2 * n); /* 1 up, 2 down */
    MODER(port) = (MODER(port) & ~(3u << (2 * n))) | mode << (2 * n);
}

static uint32_t clock_now(void) { return SYST_CVR; } /* counts down, 24 bits */
static uint32_t since(uint32_t start) { return (start - SYST_CVR) & 0xffffffu; }
static void wait(uint32_t cycles) {
    uint32_t start = clock_now();
    while (since(start) < cycles) {}
}

/* --- clock ---------------------------------------------------------------------------------------------- */

/* 16 MHz from inside the chip, / 4 x 72 / 2 = 144 MHz. If it does not start, the watchdog begins again. */
static void clock_start(void) {
    RCC_CR |= BIT(8);
    while (!(RCC_CR & BIT(10))) {}
    FLASH_ACR = 4u | BIT(8) | BIT(9) | BIT(10); /* four wait states, caches on */
    while ((FLASH_ACR & 15u) != 4u) {}
    RCC_PLLCFGR = 2u | (4u - 1u) << 4 | 72u << 8 | BIT(24);
    RCC_CR |= BIT(24);
    while (!(RCC_CR & BIT(25))) {}
    RCC_CFGR = 8u << 4 | 3u; /* through 72 MHz, as ST asks for steps above 80 MHz */
    while ((RCC_CFGR >> 2 & 3u) != 3u) {}
    for (volatile uint32_t i = 0; i < 100u; i++) {}
    RCC_CFGR = 3u;
}

/* --- the three phases ----------------------------------------------------------------------------------- */

static void phases_start(void) {
    T_ARR(TIM1) = PERIOD;
    T_RCR(TIM1) = 1; /* new values are taken over once a period, in the middle of the upper transistors' time */
    T_CCMR1(TIM1) = (6u << 4 | BIT(3)) | (6u << 4 | BIT(3)) << 8;
    T_CCMR2(TIM1) = 6u << 4 | BIT(3);
    T_CCR(TIM1, 4) = PERIOD - 1u; /* no pin: it marks the middle of the lower transistors' time */
    T_BDTR(TIM1) = DEAD | BIT(10) | BIT(11); /* off means that all six pins are held low */
    T_CCER(TIM1) = 0x555;
    T_EGR(TIM1) = 1u;
    T_CR1(TIM1) = BIT(0) | BIT(5) | BIT(7);
    pin(PA, 8, ALT, 6, 2);  /* PA8   UH */
    pin(PA, 9, ALT, 6, 2);  /* PA9   VH */
    pin(PA, 10, ALT, 6, 2); /* PA10  WH */
    pin(PC, 13, ALT, 4, 2); /* PC13  UL */
    pin(PA, 12, ALT, 6, 2); /* PA12  VL */
    pin(PB, 15, ALT, 4, 2); /* PB15  WL */
}

static void phases(const drive_out_t *out) {
    for (uint32_t i = 0; i < 3; i++) T_CCR(TIM1, i + 1u) = (uint32_t)out->duty[i] * PERIOD >> 16;
    if (out->on) T_BDTR(TIM1) |= BIT(15);
    else T_BDTR(TIM1) &= ~BIT(15);
}

/* --- currents, supply and temperature ------------------------------------------------------------------- */

static uint32_t zero[3]; /* what the current sensors say when no transistor conducts, times 256 */

static void adc_start(uint32_t a) {
    A_CR(a) = 0;       /* leave deep sleep */
    A_CR(a) = BIT(28); /* regulator on */
    wait(CPU_HZ / 1000000u * 30u);
    A_CR(a) |= BIT(31); /* calibrate */
    while (A_CR(a) & BIT(31)) {}
    wait(1000);
    A_ISR(a) = 1u;
    A_CR(a) |= 1u;
    while (!(A_ISR(a) & 1u)) {}
}

static void adc_go(void) {
    A_ISR(ADC1) = BIT(6), A_ISR(ADC2) = BIT(6);
    A_CR(ADC1) |= BIT(3), A_CR(ADC2) |= BIT(3);
}

static void adc_wait(void) { /* 17 us after adc_go(). If a converter hangs, the watchdog begins again */
    while (!(A_ISR(ADC1) & BIT(6)) || !(A_ISR(ADC2) & BIT(6))) {}
}

static uint32_t shunt(uint32_t i) { return i == 0 ? A_JDR(ADC1, 1) : i == 1 ? A_JDR(ADC2, 1) : A_JDR(ADC1, 2); }

static void currents_start(void) {
    /* On, gain 16 with the shunt's bias on the minus input, fast. With the board's resistors that makes 64 / 7. */
    for (uint32_t n = 1; n <= 3; n++) OPAMP_CSR(n) = BIT(0) | 2u << 5 | BIT(7) | (BIT(3) | 3u) << 14;
    ADC12_CCR = 3u << 16; /* 36 MHz */
    adc_start(ADC1), adc_start(ADC2);
    A_SMPR1(ADC1) = 6u << 3 | 3u << 9 | 6u << 15; /* 1 us for a current, 7 us for the rest */
    A_SMPR2(ADC1) = 3u << 6;
    A_SMPR1(ADC2) = 3u << 9;
    A_JSQR(ADC1) = 3u | 3u << 9 | 12u << 15 | 1u << 21 | 5u << 27; /* PA2: U. PB1: W. PA0: supply. PB14: temperature */
    A_JSQR(ADC2) = 0u | 3u << 9;                                   /* PA6: V */
    wait(CPU_HZ / 1000u);
    for (uint32_t k = 0; k < 256; k++) {
        adc_go();
        adc_wait();
        for (uint32_t i = 0; i < 3; i++) zero[i] += shunt(i);
    }
}

/* The sensor is on top, 4.7 kilohm below it; 10 kilohm at 25 degrees, B = 3425. A straight line through 25 degrees, which
 * reads 5 to 8 degrees too much when it is hot. */
static int32_t temperature(uint32_t counts) { return 250 + ((int32_t)(counts * 3300u / 4096u) - 1055) * 10 / 23; }

static void measure(drive_in_t *in) {
    /* Current into the motor comes up through the shunt, so it reads as less than nothing. 3 milliohm x 64 / 7: one step
     * is 29.4 mA. */
    for (uint32_t i = 0; i < 3; i++)
        in->amps_ma[i] = (int16_t)(((int32_t)zero[i] - (int32_t)(shunt(i) << 8)) * 294 / 2560);
    in->supply_mv = (int32_t)(A_JDR(ADC1, 3) * 3300u / 4096u * 187u / 18u); /* 169k over 18k */
    in->board_dc = temperature(A_JDR(ADC1, 4));
}

/* --- the angle sensors ---------------------------------------------------------------------------------- */

/* Pan: AS5048A on three wires, 1 MHz. Its data input is tied high, so it hears "read the angle" every time, and each answer
 * is the angle from the time before: 0.1 ms old. It changes the data line when the clock rises. */
#define HALF (CPU_HZ / 2000000u)

static void pan_start(void) {
    set(PB, 6, 1), set(PB, 7, 0);
    pin(PB, 6, OUT, 0, 0); /* PB6, pad AP: select */
    pin(PB, 7, OUT, 0, 0); /* PB7, pad BP: clock */
    pin(PB, 8, IN, 0, 1);  /* PB8, pad ZP: data */
}

static void pan_angle(drive_in_t *in) {
    uint32_t word = 0;
    set(PB, 6, 0);
    wait(HALF); /* 350 ns at least */
    for (int k = 0; k < 16; k++) {
        set(PB, 7, 1);
        wait(HALF);
        word = word << 1 | (IDR(PB) >> 8 & 1u);
        set(PB, 7, 0);
        wait(HALF);
    }
    set(PB, 6, 1);
    in->word = (uint16_t)word;
}
/* Tilt: MT6835, two tracks into a counter, all four edges, and the zero pulse catches the counter as it rises. */
static void tilt_start(void) {
    pin(PB, 6, ALT, 2, 1); /* PB6, pad AP: A */
    pin(PB, 7, ALT, 2, 1); /* PB7, pad BP: B */
    pin(PB, 8, ALT, 2, 1); /* PB8, pad ZP: zero */
    T_ARR(TIM4) = 0xffff;
    T_CCMR1(TIM4) = (1u | 3u << 4) | (1u | 3u << 4) << 8; /* eight equal samples, 55 ns */
    T_CCMR2(TIM4) = 1u | 3u << 4;
    T_CCER(TIM4) = BIT(8);
    T_SMCR(TIM4) = 3u;
    T_CR1(TIM4) = 1u;
}

static void tilt_angle(drive_in_t *in) {
    in->zero_new = (T_SR(TIM4) & BIT(3)) != 0;
    if (in->zero_new) in->zero_at = (uint16_t)T_CCR(TIM4, 3); /* reading it clears the flag */
    in->word = (uint16_t)T_CNT(TIM4);
}

/* --- the serial line ------------------------------------------------------------------------------------- */

static uint8_t sending[LINK_FRAME_MAX];
static uint32_t to_send, sent;

static void serial_start(void) {
    pin(PB, 3, ALT, 7, 0); /* PB3, pad TX */
    pin(PB, 4, ALT, 7, 1); /* PB4, pad RX */
    U_BRR = (CPU_HZ + LINK_BAUD / 2) / LINK_BAUD;
    U_CR1 = BIT(29);                            /* eight bytes of buffer each way: two of them pass in one step */
    U_CR1 = BIT(29) | BIT(0) | BIT(2) | BIT(3); /* on, receive, send */
}

static void serial(drive_t *d, link_rx_t *line) {
    if (U_ISR & 15u) U_ICR = 15u; /* parity, framing, noise, overrun: forget them, the check sum decides */
    for (int k = 0; k < 8 && (U_ISR & BIT(5)); k++)
        if (link_take(line, (uint8_t)U_RDR)) drive_order(d, line);
    while (sent < to_send && (U_ISR & BIT(7))) U_TDR = sending[sent++];
}

/* --------------------------------------------------------------------------------------------------------- */

volatile uint32_t longest; /* cycles that one step has taken at most, for the debugger: 7,200 is half of the time */

int main(void) {
    static drive_t drive;
    static link_rx_t line;
    drive_in_t in = {0};
    drive_out_t out = {{0}, 0};

    IWDG_KR = 0x5555;
    IWDG_PR = 0;    /* 32 kHz / 4 */
    IWDG_RLR = 400; /* 50 ms, for the start */
    IWDG_KR = 0xcccc;
    SYST_RVR = 0xffffff;
    SYST_CVR = 0;
    SYST_CSR = 5; /* counts the chip's own clock, no interrupt */
    clock_start();

    RCC_AHB2ENR |= BIT(0) | BIT(1) | BIT(2) | BIT(13); /* ports A, B, C; converters */
    RCC_APB1ENR1 |= BIT(2) | BIT(17) | BIT(28);        /* timer 4, USART2, power */
    RCC_APB2ENR |= BIT(0) | BIT(11);                   /* op-amps, timer 1 */
    (void)RCC_APB2ENR;
    PWR_CR3 |= BIT(14); /* or the motor's own switching pulls down PB6 and PB4: they are USB-C pins at first */

    phases_start(); /* all six transistors off, held */
    pin(PC, 6, OUT, 0, 0); /* the board's light */
    currents_start();
    if (AXIS == DRIVE_PAN) pan_start();
    else tilt_start();
    serial_start();
    drive_init(&drive, AXIS);
    while (IWDG_SR) {}
    IWDG_KR = 0x5555;
    IWDG_RLR = 80; /* from here on 10 ms */
    IWDG_KR = 0xaaaa;

    T_SR(TIM1) = 0;
    for (uint32_t half = 0;;) {
        uint32_t start, took;
        while (!(T_SR(TIM1) & BIT(4))) {}
        T_SR(TIM1) = ~BIT(4);
        if (++half & 1u) continue; /* every second period */
        start = clock_now();
        adc_go();
        if (AXIS == DRIVE_PAN) pan_angle(&in);
        else tilt_angle(&in);
        adc_wait();
        measure(&in);
        drive_step(&drive, &in, &out);
        phases(&out);
        serial(&drive, &line);
        if (drive.now % (DRIVE_REPORT_MS * (DRIVE_HZ / 1000u)) == 0 && sent == to_send) {
            to_send = drive_report(&drive, &in, sending);
            sent = 0;
        }
        set(PC, 6, drive.state == DRIVE_RUN || (drive.state != DRIVE_OFF && (drive.now / 1000u & 1u)));
        IWDG_KR = 0xaaaa;
        took = since(start);
        if (took > longest) longest = took;
    }
}
