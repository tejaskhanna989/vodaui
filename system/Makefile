CC ?= gcc
CFLAGS ?= -O2 -Wall -Wextra -std=c11 -Wno-stringop-truncation -Wno-format-truncation
all: vodaui-serviced
vodaui-serviced: vodaui_serviced.c
	$(CC) $(CFLAGS) -o $@ $<
clean:
	rm -f vodaui-serviced
.PHONY: all clean
