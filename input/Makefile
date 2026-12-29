CC ?= gcc
CFLAGS ?= -O2 -Wall -Wextra -std=c11
all: voneui-inputd
voneui-inputd: voneui_inputd.c
	$(CC) $(CFLAGS) -o $@ $<
clean:
	rm -f voneui-inputd
.PHONY: all clean
