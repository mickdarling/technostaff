/* Put before the motor drive's port.c: every register access goes to the simulated chip in fake_chip.c. */
#include <stdint.h>

volatile uint32_t *chip(uint32_t address);
int port_main(void);
#define REG(address) (*chip(address))
#define main port_main
