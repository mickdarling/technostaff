/* heartbeat PORT PAGE [--cpu N] [--real-time]
 *
 * PORT is the serial line to the interlock board, PAGE a file in /dev/shm that runtime/heartbeat.py shares. With
 * --real-time the program refuses to run unless Linux lets it go before everything else; the staff uses it that way.
 * It ends when the line goes away, and systemd starts it again (technostaff-heartbeat.service).
 */
#ifdef __linux__
#define _GNU_SOURCE
#include <sched.h>
#else
#define _DARWIN_C_SOURCE
#endif
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>

#include "heartbeat.h"

static uint64_t now_us(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (uint64_t)t.tv_sec * 1000000u + (uint64_t)t.tv_nsec / 1000u;
}

static int give_up(const char *what) {
    fprintf(stderr, "heartbeat: %s: %s\n", what, strerror(errno));
    return 1;
}

static int open_line(const char *path) {
    struct termios t;
    int fd = open(path, O_RDWR | O_NOCTTY | O_NONBLOCK);
    if (fd < 0 || tcgetattr(fd, &t)) return -1;
    t.c_iflag = t.c_oflag = t.c_lflag = 0;
    t.c_cflag = CS8 | CLOCAL | CREAD;
    t.c_cc[VMIN] = 1;
    t.c_cc[VTIME] = 0;
    if (cfsetispeed(&t, B230400) || cfsetospeed(&t, B230400) || tcsetattr(fd, TCSANOW, &t)) return -1;
    tcflush(fd, TCIOFLUSH);
    return fd;
}

static uint8_t *open_page(const char *path) {
    const uint32_t mine[2] = {HB_MAGIC, HB_VERSION}, fresh[2] = {0, 0};
    struct stat is;
    uint8_t *page;
    int fd = open(path, O_RDWR | O_CREAT, 0600);
    if (fd < 0 || fstat(fd, &is)) return NULL;
    errno = EINVAL; /* somebody else's file stays as it is */
    if (!S_ISREG(is.st_mode) || (is.st_size != 0 && is.st_size != HB_PAGE)) return NULL;
    if (!is.st_size && ftruncate(fd, HB_PAGE)) return NULL;
    page = mmap(NULL, HB_PAGE, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    close(fd);
    if (page == MAP_FAILED) return NULL;
    errno = EINVAL;
    if (memcmp(page, mine, sizeof mine) && memcmp(page, fresh, sizeof fresh)) return NULL;
    memcpy(page, mine, sizeof mine);
    memset(page + HB_BOARD_AT, 0, 2 * HB_SLOT); /* what the board said to an earlier run is old news */
    return page;
}

/* Stay in memory, go before everything else, and keep to one core. */
static int go_first(int cpu) {
#ifdef __linux__
    struct sched_param first = {.sched_priority = 80};
    if (cpu >= 0) {
        cpu_set_t set;
        CPU_ZERO(&set);
        CPU_SET((size_t)cpu, &set);
        if (sched_setaffinity(0, sizeof set, &set)) return -1;
    }
    if (mlockall(MCL_CURRENT | MCL_FUTURE)) return -1;
    return sched_setscheduler(0, SCHED_FIFO, &first);
#else
    (void)cpu;
    errno = ENOTSUP;
    return -1;
#endif
}

int main(int argc, char **argv) {
    static link_rx_t rx;
    static hb_news_t news;
    uint64_t answered_at = 0;
    uint8_t number = 0, *page;
    int fd, cpu = -1, real_time = 0;

    for (int i = 3; i < argc; i++) {
        if (!strcmp(argv[i], "--real-time")) real_time = 1;
        else if (!strcmp(argv[i], "--cpu") && i + 1 < argc) cpu = atoi(argv[++i]);
        else argc = 0;
    }
    if (argc < 3) {
        fprintf(stderr, "usage: heartbeat PORT PAGE [--cpu N] [--real-time]\n");
        return 2;
    }
    if ((fd = open_line(argv[1])) < 0) return give_up(argv[1]);
    if (!(page = open_page(argv[2]))) return give_up(argv[2]);
    if (real_time && go_first(cpu)) return give_up("real-time priority");

    for (;;) {
        struct pollfd wait = {.fd = fd, .events = POLLIN};
        uint8_t bytes[512];
        uint64_t came, done;
        ssize_t n;
        int asked = 0;

        if (poll(&wait, 1, 1000) < 0 && errno != EINTR) return give_up("poll");
        if (wait.revents & (POLLERR | POLLNVAL)) return give_up("the line");
        came = now_us();
        while ((n = read(fd, bytes, sizeof bytes)) > 0)
            for (ssize_t i = 0; i < n; i++)
                if (link_take(&rx, bytes[i]) == LINK_STATUS && rx.length == LINK_STATUS_BYTES) {
                    memcpy(news.status, rx.payload, LINK_STATUS_BYTES);
                    asked = 1; /* after a pause several may be waiting: only the newest question is worth an answer */
                }
        if (n == 0 || (n < 0 && errno != EAGAIN && errno != EINTR)) return give_up("the line");
        if (!asked) continue;

        {
            hb_engine_t engine;
            uint8_t frame[LINK_FRAME_MAX];
            uint32_t length = hb_engine_read(page, &engine) ? hb_answer(&engine, news.status, number, now_us(), frame) : 0;
            if (length && write(fd, frame, length) == (ssize_t)length) {
                done = now_us();
                number++;
                news.answers++;
                if (done - came > news.slowest_us) news.slowest_us = (uint32_t)(done - came);
                if (answered_at && done - answered_at > news.gap_us) news.gap_us = (uint32_t)(done - answered_at);
                answered_at = done;
            }
        }
        news.count++;
        news.at_us = came;
        hb_board_write(page, &news);
    }
}
