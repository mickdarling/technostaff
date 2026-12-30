/* Start-up and interrupt table for the STM32G431. Any interrupt that is not expected drops the laser and waits for the
 * watchdog. */
#include <stdint.h>

extern uint32_t _stack_top, _data_load, _data_start, _data_end, _bss_start, _bss_end;
int main(void);

void Reset_Handler(void) {
    uint32_t *from = &_data_load;
    for (uint32_t *to = &_data_start; to < &_data_end;) *to++ = *from++;
    for (uint32_t *to = &_bss_start; to < &_bss_end;) *to++ = 0;
    main();
    for (;;) {}
}

void Default_Handler(void) {
    *(volatile uint32_t *)0x48000418u = 1u << (5 + 16);  /* PB5, SOLID, low */
    *(volatile uint32_t *)0x40012c00u = 0;               /* timer 1 off: no more relay pulses */
    for (;;) {}
}

void SysTick_Handler(void);
void TIM2_IRQHandler(void);
void TIM3_IRQHandler(void);
void USART1_IRQHandler(void);
void USART2_IRQHandler(void);

typedef void (*handler_t)(void);

typedef struct {
    uint32_t *stack;
    handler_t core[15];
    handler_t irq[102];
} vectors_t;

#define D Default_Handler
__attribute__((section(".vectors"), used)) const vectors_t vectors = {
    .stack = &_stack_top,
    .core = {Reset_Handler, D, D, D, D, D, D, D, D, D, D, D, D, D, SysTick_Handler},
    .irq = {D, D, D, D, D, D, D, D, D, D, D, D, D, D, D, D, D, D, D, D, D, D, D, D, D, D, D, D,
            [28] = TIM2_IRQHandler, [29] = TIM3_IRQHandler, [30] = D, [31] = D, [32] = D, [33] = D, [34] = D,
            [35] = D, [36] = D, [37] = USART1_IRQHandler, [38] = USART2_IRQHandler},
};
