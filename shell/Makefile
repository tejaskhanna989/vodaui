CC ?= gcc
CFLAGS ?= -O2 -Wall -Wextra -std=c11
SDL2_CFLAGS := $(shell pkg-config --cflags sdl2 2>/dev/null)
SDL2_LIBS := $(shell pkg-config --libs sdl2 2>/dev/null)

all: vodaui-shell vodaui-ipc vodaui-shell-smoke

vodaui-shell: vodaui-shell.c
	$(CC) $(CFLAGS) $(SDL2_CFLAGS) -o $@ $< $(SDL2_LIBS) -lm

clean:
	rm -f vodaui-shell vodaui-ipc vodaui-shell-smoke

vodaui-shell-smoke: vodaui_shell_smoke.c ipc.h
	$(CC) $(CFLAGS) -o $@ $<

vodaui-ipc: vodaui_ipc_cli.c ipc.h
	$(CC) $(CFLAGS) -o $@ $<

.PHONY: all clean
