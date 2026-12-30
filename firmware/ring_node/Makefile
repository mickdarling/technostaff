# make    compile the logic for this computer, with every warning on
#
# The tests are in tests/test_ring_node.py and need no make. The program for the ring itself is built with CMake, in
# port_rp2040/.

LOGIC = ring.c port_host/port.c
WARN  = -std=c99 -Wall -Wextra -Wpedantic -Wconversion -Wsign-conversion -Wshadow -Werror

all: $(LOGIC:%.c=build/%.o)

build/%.o: %.c *.h ../interlock_mcu/*.h
	mkdir -p $(@D)
	$(CC) $(WARN) -c $< -o $@

clean:
	rm -f $(LOGIC:%.c=build/%.o)

.PHONY: all clean
