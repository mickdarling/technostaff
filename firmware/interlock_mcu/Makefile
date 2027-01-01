# make          compile the logic for this computer, with every warning on
# make target   build interlock.bin for the NUCLEO-G431KB (needs arm-none-eabi-gcc)
#               with MIRROR_AXES=2 for a projector behind a steered mirror
#               with AIM_MODE=1 for a staff that may be held level (docs/AXIAL_FLASHLIGHT_MODE.md)
# make flash    copy it to the board through its USB drive; set DRIVE to where that is mounted
#
# The tests are in tests/test_firmware.py and need no make.

LOGIC   = interlock_fsm.c motion.c sense.c link.c main.c
WARN    = -std=c99 -Wall -Wextra -Wpedantic -Wconversion -Wsign-conversion -Wshadow -Werror
CROSS  ?= arm-none-eabi-
CPU     = -mcpu=cortex-m4 -mthumb -mfloat-abi=soft
DRIVE  ?= /Volumes/NOD_G431KB
MIRROR_AXES ?= 0
AIM_MODE ?= 0

all: $(LOGIC:%.c=build/%.o)

build/%.o: %.c *.h | build
	$(CC) $(WARN) -c $< -o $@

target: build/interlock.bin

build/interlock.elf: $(LOGIC) port_stm32g431/port.c port_stm32g431/startup.c port_stm32g431/stm32g431kb.ld *.h | build
	$(CROSS)gcc $(CPU) -std=c99 -Os -g -Wall -Wextra -DINTERLOCK_TARGET -DMIRROR_AXES=$(MIRROR_AXES)u \
	  -DAIM_MODE=$(AIM_MODE)u -ffreestanding -ffunction-sections -Wl,--gc-sections \
	  -nostartfiles --specs=nano.specs -T port_stm32g431/stm32g431kb.ld \
	  $(LOGIC) port_stm32g431/port.c port_stm32g431/startup.c -o $@
	$(CROSS)size $@

build/interlock.bin: build/interlock.elf
	$(CROSS)objcopy -O binary $< $@

flash: build/interlock.bin
	cp $< $(DRIVE)/

build:
	mkdir -p build

clean:
	rm -f build/*.o build/interlock.elf build/interlock.bin

.PHONY: all target flash clean
