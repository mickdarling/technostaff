/* Start-up for the STM32G431. The program uses no interrupt, so any that comes is a fault: all six transistors off, and
 * wait for the watchdog. */
#include <stdint.h>

extern uint32_t _stack_top, _data_load, _data_start, _data_end, _bss_start, _bss_end;
int main(void);

void Reset_Handler(void) {
    uint32_t *from = &_data_load;
    *(volatile uint32_t *)0xe000ed88u |= 15u << 20; /* the unit for fractions on, before anything uses it */
    __asm volatile("dsb");
    __asm volatile("isb");
    for (uint32_t *to = &_data_start; to < &_data_end;) *to++ = *from++;
    for (uint32_t *to = &_bss_start; to < &_bss_end;) *to++ = 0;
    main();
    for (;;) {}
}

void Default_Handler(void) {
    *(volatile uint32_t *)0x40012c44u = 0; /* timer 1 lets go of its pins, and their pull-downs hold them low */
    for (;;) {}
}

typedef void (*handler_t)(void);

typedef struct {
    uint32_t *stack;
    handler_t core[15];
} vectors_t;

#define D Default_Handler
__attribute__((section(".vectors"), used)) const vectors_t vectors = {
    .stack = &_stack_top,
    .core = {Reset_Handler, D, D, D, D, D, D, D, D, D, D, D, D, D, D},
};
