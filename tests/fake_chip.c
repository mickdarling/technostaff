/* A simulated STM32G431 on its B-G431B-ESC1, as far as firmware/motor_drive/port_stm32g431cb/port.c uses it: clock, timers,
 * converters, op-amps, pins, serial line, watchdog. The simulated motor of port_host/ hangs on its phases, and the angle
 * sensor on its pins. So the port is run as it is, from its first register to a mirror that stands on its mark.
 *
 * What the registers do was written down from ST's reference manual a second time, apart from port.c. It is no proof that
 * a real chip does the same.
 *
 *   fake_chip machine.bin orders.bin seconds > frames
 *
 * machine.bin is a host_t, orders.bin the frames that the computer sends, one every 10 ms, over and over. It writes what
 * the board sends, and to stderr, as JSON, what it saw.
 */
#include <setjmp.h>
#include <stdio.h>
#include <stdlib.h>

#include "../firmware/motor_drive/port_host/port.c"

int port_main(void);
volatile uint32_t *chip(uint32_t address);

#define B(n) (1u << (n))
#define HZ 144000000.0
#define TICK 9u /* cycles that pass with each access */

enum { RCC = 0x40021000, PWR = 0x40007000, FLASH = 0x40022000, GA = 0x48000000, GB = 0x48000400, GC = 0x48000800,
       T1 = 0x40012c00, T4 = 0x40000800, U2 = 0x40004400, OPA = 0x40010300, ADC = 0x50000000, WDG = 0x40003000 };

typedef struct {
    uint32_t address, shown;
    volatile uint32_t value;
} cell_t;

static cell_t cells[512], *recent[2];
static uint64_t now, stop_at, timer_from, fed, sent_at, came_at, fell_at, converted[2];
static uint32_t passes, marks, timer_flags, moe, bite, watched, adc_ready[2];
static uint32_t select_ = 1, clock_, bit_n, answer, next_answer, too_soon, strange, at_odds;
static uint8_t orders[256];
static uint32_t orders_n, order_at, zero_flag, zero_at;
static double analog[3];
static host_t motor;
static jmp_buf away;

static cell_t *find(uint32_t address) {
    uint32_t i = (address >> 2) * 2654435761u >> 23;
    while (cells[i].address && cells[i].address != address) i = (i + 1) % 512;
    cells[i].address = address;
    return &cells[i];
}
static uint32_t held(uint32_t address) { return find(address)->value; }
static uint32_t mode(uint32_t port, uint32_t pin) { return held(port) >> 2 * pin & 3u; }
static uint32_t function(uint32_t port, uint32_t pin) { return held(port + (pin < 8 ? 0x20 : 0x24)) >> 4 * (pin & 7) & 15u; }

static double hertz(void) { /* of the core, by what is in the registers */
    uint32_t p = held(RCC + 0x0c), c = held(RCC + 0x08);
    double f = 16e6;
    if ((c & 3) == 3) f = 16e6 / ((p >> 4 & 15) + 1) * (p >> 8 & 127) / (2.0 * ((p >> 25 & 3) + 1));
    return c >> 4 & 8 ? f / 2.0 : f;
}

/* Do the six gate pins really hang on timer 1? */
static int wired(void) {
    static const uint32_t PIN[6][3] = {{GA, 8, 6}, {GA, 9, 6}, {GA, 10, 6}, {GC, 13, 4}, {GA, 12, 6}, {GB, 15, 4}};
    for (int i = 0; i < 6; i++)
        if (mode(PIN[i][0], PIN[i][1]) != 2 || function(PIN[i][0], PIN[i][1]) != PIN[i][2]) return 0;
    return held(T1 + 0x20) == 0x555 && (held(T1 + 0x18) & 0x7070) == 0x6060 && (held(T1 + 0x1c) & 0x70) == 0x60
           && (held(T1 + 0x44) & 0xffu) >= 72; /* half a microsecond between two transistors at least */
}

static void step(void) { /* 0.1 ms of motor, with the phases as they are now */
    uint32_t top = held(T1 + 0x2c);
    double el, ca, sa, a, b;
    motor.out.on = moe && wired();
    for (int i = 0; i < 3; i++) motor.out.duty[i] = (uint16_t)(65535.0 * held(T1 + 0x34 + 4u * (uint32_t)i) / top);
    for (int k = 0; k < SUB; k++) turn(&motor, 1.0 / (double)DRIVE_HZ / SUB);
    el = motor.pairs * (motor.at - motor.deck) + motor.magnet_offset;
    ca = cos(el), sa = sin(el);
    a = motor.id * ca - motor.iq * sa;
    b = -0.5 * a + 0.8660254 * (motor.id * sa + motor.iq * ca);
    analog[0] = a + (motor.shorted && motor.out.on ? 9.0 : 0.0), analog[1] = b, analog[2] = -a - b;
    if (motor.steps > 0) {
        tilt_sensor(&motor);
        if (motor.in.zero_new) zero_flag = 1, zero_at = motor.in.zero_at;
    }
    passes++;
}

static uint32_t counts(double volts) {
    double c = floor(volts / 3.3 * 4096.0 + 0.5);
    return c < 0 ? 0 : c > 4095 ? 4095 : (uint32_t)c;
}

static uint32_t convert(uint32_t which, uint32_t channel) {
    static const uint32_t OFFSET[3] = {2010, 2075, 2048}; /* no two op-amps are alike */
    int phase = which == 0 && channel == 3 ? 0 : which == 1 && channel == 3 ? 1 : which == 0 && channel == 12 ? 2 : -1;
    if (phase >= 0) {
        /* on, plus input 0, gain 16 with bias on the minus input */
        if ((held(OPA + 4u * (uint32_t)phase) & 0x7c06fu) != (B(0) | B(6) | 11u << 14)) return 4095;
        return OFFSET[phase] + counts(1.65 - 0.003 * 64.0 / 7.0 * analog[phase]) - 2048;
    }
    if (which == 0 && channel == 1) return counts(1e-3 * motor.supply_mv * 18.0 / 187.0);
    if (which == 0 && channel == 5) {
        double kelvin = 0.1 * motor.board_dc + 273.15, ohm = 1e4 * exp(3425.0 * (1.0 / kelvin - 1.0 / 298.15));
        return counts(3.3 * 4700.0 / (4700.0 + ohm));
    }
    strange++;
    return 0;
}

static void wrote(uint32_t a, uint32_t v, uint32_t before) {
    uint32_t adc = a >= ADC && a < ADC + 0x200 ? (a - ADC) >> 8 : 9;
    if (adc < 2 && (a & 0xff) == 0x08) {
        if (v & B(31)) find(a)->value &= ~B(31); /* calibrated at once */
        if (v & 1) adc_ready[adc] = 1;
        if (v & B(3)) {
            find(a)->value &= ~B(3);
            converted[adc] = now + (adc ? 150 : 2400);
        }
    } else if (adc < 2 && (a & 0xff) == 0x00) {
        if (v & B(6)) converted[adc] = 0;
    } else if (a == T1 + 0x10) {
        timer_flags &= v;
    } else if (a == T1 && (v & 1) && !(before & 1)) {
        timer_from = now;
    } else if (a == T1 + 0x44) {
        moe = v >> 15 & 1;
    } else if (a == GB + 0x18 && mode(GB, 6) == 1 && mode(GB, 7) == 1) {
        if (v & B(6 + 16) && select_) {
            select_ = 0, bit_n = 0, fell_at = now;
            answer = next_answer;
        }
        if (v & B(7) && !clock_ && !select_) {
            if (now - fell_at < 50) too_soon++; /* 350 ns */
            bit_n++;
        }
        if (v & B(6) && !select_) {
            select_ = 1;
            if (bit_n != 16) too_soon++;
            pan_sensor(&motor);
            next_answer = motor.in.word;
        }
        if (v & (B(7) | B(7 + 16))) clock_ = v >> 7 & 1;
    } else if (a == U2 + 0x28) {
        putchar((int)(v & 255u));
        sent_at = (sent_at > now ? sent_at : now) + 10u * held(U2 + 0x0c);
    } else if (a == WDG) {
        if (v == 0xcccc) watched = 1;
        if (v == 0xaaaa || v == 0xcccc) fed = now;
    }
}

static uint32_t shows(uint32_t a, uint32_t v) {
    uint32_t adc = a >= ADC && a < ADC + 0x200 ? (a - ADC) >> 8 : 9, r = a & 0xff;
    if (a == 0xe000e018) return (uint32_t)(0xffffff - now) & 0xffffff;
    if (a == RCC) return v | (v & B(8) ? B(10) : 0) | (v & B(24) ? B(25) : 0);
    if (a == RCC + 0x08) return (v & ~12u) | (v & 3) << 2;
    if (a == T1 + 0x10) return timer_flags;
    if (adc < 2 && r == 0x00) return B(31) | adc_ready[adc] | (converted[adc] && now >= converted[adc] ? B(6) : 0);
    if (adc < 2 && r >= 0x80 && r < 0x90) {
        uint32_t n = (r - 0x80) / 4;
        return convert(adc, held(ADC + 0x100 * adc + 0x4c) >> (9 + 6 * n) & 31);
    }
    if (a == GB + 0x10) return !select_ && mode(GB, 8) == 0 && bit_n ? (answer >> (16 - bit_n) & 1) << 8 : B(8);
    if (a == T4 + 0x10) return zero_flag ? B(3) : 0;
    if (a == T4 + 0x3c) {
        zero_flag = 0;
        return zero_at;
    }
    if (a == T4 + 0x24) {
        int on = (held(T4 + 0x08) & 7) == 3 && (held(T4) & 1) && (held(T4 + 0x18) & 0x303) == 0x101
                 && held(T4 + 0x2c) == 0xffff && (held(T4 + 0x1c) & 3) == 1 && (held(T4 + 0x20) & B(8));
        for (uint32_t p = 6; p < 9; p++) on = on && mode(GB, p) == 2 && function(GB, p) == 2;
        return on ? motor.in.word : 0;
    }
    if (a == U2 + 0x1c) {
        uint32_t byte = 10u * held(U2 + 0x0c), space = sent_at < now + 7u * byte;
        int hears = mode(GB, 4) == 2 && function(GB, 4) == 7 && (held(U2) & 5) == 5 && orders_n;
        return (space ? B(7) : 0) | (hears && now >= came_at && order_at < orders_n ? B(5) : 0);
    }
    if (a == U2 + 0x24) {
        uint8_t byte = orders[order_at++];
        came_at += 10u * held(U2 + 0x0c);
        return byte;
    }
    if (a == U2 + 0x28 || a == GA + 0x18 || a == GB + 0x18 || a == GC + 0x18 || a == WDG) return 0xf0000000u; /* write only */
    if (a == WDG + 0x0c) return 0;
    return v;
}

volatile uint32_t *chip(uint32_t address) {
    cell_t *c;
    uint32_t top = held(T1 + 0x2c), here;
    for (int i = 0; i < 2; i++)
        if ((c = recent[i]) && c->value != c->shown) {
            uint32_t before = c->shown;
            c->shown = c->value;
            wrote(c->address, c->value, before);
        }
    now += TICK;
    if (timer_from && now - timer_from >= (uint64_t)top * (2u * marks + 1u)) { /* the middle of the lower transistors' time */
        marks++;
        timer_flags |= B(4);
        if (marks % 2 == 0) step();
        if (!(held(PWR + 0x08) & B(14)) && moe) at_odds++; /* the hidden pull-downs were left on */
    }
    if (now / 1440000u != (now - TICK) / 1440000u && now > 7200000u) order_at = 0, came_at = now; /* every 10 ms */
    here = held(WDG + 0x08);
    if (watched && (double)(now - fed) > (here ? here : 4095u) / 8000.0 * HZ) bite = 1;
    if (bite || now >= stop_at) longjmp(away, 1);
    c = find(address);
    c->value = c->shown = shows(address, c->value);
    if (recent[0] != c) recent[1] = recent[0];
    recent[0] = c;
    return &c->value;
}

extern volatile uint32_t longest;

int main(int n, char **words) {
    FILE *f;
    if (n != 4 || !(f = fopen(words[1], "rb")) || fread(&motor, sizeof motor, 1, f) != 1) return 2;
    fclose(f);
    if (!(f = fopen(words[2], "rb"))) return 2;
    orders_n = (uint32_t)fread(orders, 1, sizeof orders, f);
    fclose(f);
    stop_at = (uint64_t)(atof(words[3]) * HZ);
    motor.count = motor.power_count = (uint32_t)(int32_t)floor(motor.at / TURN * motor.steps);
    pan_sensor(&motor);
    next_answer = motor.in.word;
    if (!setjmp(away)) port_main();
    fprintf(stderr, "{\"hz\": %.0f, \"baud\": %.0f, \"passes\": %u, \"bitten\": %u, \"too_soon\": %u, \"strange\": %u, "
                    "\"pulled_down\": %u, \"shaft\": %.6f, \"driving\": %u, \"light\": %u, \"longest\": %u}\n",
            hertz(), HZ / held(U2 + 0x0c), passes, bite, too_soon, strange, at_odds, motor.at - motor.deck, moe,
            mode(GC, 6), longest);
    return 0;
}
