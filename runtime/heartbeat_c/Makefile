# make            build the program that answers the interlock board
# make install    copy it and its systemd service on the staff's computer (run as root)

FIRMWARE = ../../firmware/interlock_mcu
SOURCES  = main.c heartbeat.c $(FIRMWARE)/link.c $(FIRMWARE)/interlock_fsm.c
WARN     = -std=c11 -Wall -Wextra -Wconversion -Wsign-conversion -Wshadow -Werror

all: build/heartbeat

build/heartbeat: $(SOURCES) heartbeat.h $(FIRMWARE)/*.h
	mkdir -p build
	$(CC) $(WARN) -O2 $(SOURCES) -o $@

install: build/heartbeat
	install -m 755 build/heartbeat /usr/local/bin/technostaff-heartbeat
	install -m 644 technostaff-heartbeat.service /etc/systemd/system/

clean:
	rm -f build/heartbeat

.PHONY: all install clean
