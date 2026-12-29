CC ?= gcc
CFLAGS ?= -O2 -Wall -Wextra -std=c11
SDL2_CFLAGS := $(shell pkg-config --cflags sdl2 2>/dev/null)
SDL2_LIBS := $(shell pkg-config --libs sdl2 2>/dev/null)

all: voneui-shell voneui-ipc

voneui-shell: voneui-shell.c
	$(CC) $(CFLAGS) $(SDL2_CFLAGS) -o $@ $< $(SDL2_LIBS) -lm

clean:
	rm -f voneui-shell voneui-ipc

voneui-ipc: voneui_ipc_cli.c ipc.h
	$(CC) $(CFLAGS) -o $@ $<

.PHONY: all clean
