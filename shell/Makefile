CC ?= gcc
CFLAGS ?= -O2 -Wall -Wextra -std=c11
SDL2_CFLAGS := $(shell pkg-config --cflags sdl2 2>/dev/null)
SDL2_LIBS := $(shell pkg-config --libs sdl2 2>/dev/null)

all: vodaui-shell vodaui-ipc vodaui-shell-smoke vodaui-ui-headless vodaui-desktop

vodaui-desktop: vodaui-desktop.c
	$(CC) $(CFLAGS) $(SDL2_CFLAGS) -o $@ $< $(SDL2_LIBS) -lm

vodaui-shell: vodaui-shell.c
	$(CC) $(CFLAGS) $(SDL2_CFLAGS) -o $@ $< $(SDL2_LIBS) -lm

vodaui-ui-headless: vodaui-ui-headless.c ipc.h vodaui_ui_state.h
	$(CC) $(CFLAGS) -o $@ $<

clean:
	rm -f vodaui-shell vodaui-ipc vodaui-shell-smoke vodaui-ui-headless vodaui-desktop

vodaui-shell-smoke: vodaui_shell_smoke.c ipc.h
	$(CC) $(CFLAGS) -o $@ $<

vodaui-ipc: vodaui_ipc_cli.c ipc.h
	$(CC) $(CFLAGS) -o $@ $<

.PHONY: all clean
