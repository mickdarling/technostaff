# make                    compile the logic for this computer, with every warning on
# make target AXIS=PAN    build drive_pan.bin for the pan motor's B-G431B-ESC1 (needs arm-none-eabi-gcc)
# make target AXIS=TILT   build drive_tilt.bin for the tilt motor's
# make flash AXIS=...     copy it to the board through its USB drive; set DRIVE to where that is mounted
#
# The tests are in tests/test_motor_drive.py and need no make. The Makefile knows no default axis: the wrong program on
# a board drives two pins against its sensor.

LOGIC   = drive.c ../interlock_mcu/link.c
HOST    = drive.c port_host/port.c
WARN    = -std=c99 -Wall -Wextra -Wpedantic -Wconversion -Wsign-conversion -Wshadow -Werror
CROSS  ?= arm-none-eabi-
CPU     = -mcpu=cortex-m4 -mthumb -mfloat-abi=hard -mfpu=fpv4-sp-d16
DRIVE  ?= /Volumes/DIS_G431CB
PORT    = port_stm32g431cb
NAME    = drive_$(shell echo $(AXIS) | tr A-Z a-z)

all: $(HOST:%.c=build/%.o)

build/%.o: %.c *.h ../interlock_mcu/*.h
	mkdir -p $(@D)
	$(CC) $(WARN) -c $< -o $@

target: axis build/$(NAME).bin

axis:
	@case "$(AXIS)" in PAN|TILT) ;; *) echo "say which: make target AXIS=PAN, or AXIS=TILT"; exit 1;; esac

build/$(NAME).elf: $(LOGIC) $(PORT)/port.c $(PORT)/startup.c $(PORT)/stm32g431cb.ld *.h ../interlock_mcu/*.h
	mkdir -p build
	$(CROSS)gcc $(CPU) -std=c99 -Os -g -Wall -Wextra -Wdouble-promotion -DAXIS=DRIVE_$(AXIS) -ffreestanding \
	  -ffunction-sections -fdata-sections -Wl,--gc-sections -nostartfiles --specs=nano.specs -T $(PORT)/stm32g431cb.ld \
	  $(LOGIC) $(PORT)/port.c $(PORT)/startup.c -o $@
	$(CROSS)size $@

build/$(NAME).bin: build/$(NAME).elf
	$(CROSS)objcopy -O binary $< $@

flash: axis build/$(NAME).bin
	cp build/$(NAME).bin $(DRIVE)/

clean:
	rm -f $(HOST:%.c=build/%.o) build/drive_pan.* build/drive_tilt.*

.PHONY: all target axis flash clean
