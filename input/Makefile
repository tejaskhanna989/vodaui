CC ?= gcc
CFLAGS ?= -O2 -Wall -Wextra -std=c11
all: vodaui-inputd
vodaui-inputd: vodaui_inputd.c
	$(CC) $(CFLAGS) -o $@ $<
clean:
	rm -f vodaui-inputd
.PHONY: all clean
