/* voneui_inputd - reads Linux evdev events and maps them to VoneUI actions.
 * Usage: ./voneui_inputd /dev/input/eventX [--mapping-json '{"power":"open_power_menu",...}']
 * Outputs JSON lines: {"type":"action","button":"power","action":"open_power_menu"}
 */
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <fcntl.h>
#include <unistd.h>
#include <linux/input.h>
#include <sys/select.h>
#include <errno.h>

struct Map { const char *button; int code; const char *action; };
#ifndef KEY_PLAYBACK
#define KEY_PLAYBACK 164
#endif
static struct Map defaults[] = {
    {"power", KEY_POWER, "open_power_menu"},
    {"shutter", KEY_CAMERA, "toggle_screen"},
    {"zoom_in", KEY_ZOOMIN, "volume_up"},
    {"zoom_out", KEY_ZOOMOUT, "volume_down"},
    {"media_view", KEY_PLAYBACK, "open_gallery"},
    {NULL,0,NULL}
};
__attribute__((unused)) static int code_for_button(const char *btn){
    if(strcmp(btn,"power")==0) return KEY_POWER;
    if(strcmp(btn,"shutter")==0) return KEY_CAMERA;
    if(strcmp(btn,"zoom_in")==0) return KEY_ZOOMIN;
    if(strcmp(btn,"zoom_out")==0) return KEY_ZOOMOUT;
    if(strcmp(btn,"media_view")==0) return KEY_PLAYBACK;
    return -1;
}
__attribute__((unused)) static struct Map* get_defaults(void){ return defaults; }
static const char* action_for_code(int code){
    if(code==KEY_POWER) return "open_power_menu";
    if(code==KEY_CAMERA || code==BTN_TRIGGER) return "toggle_screen";
    if(code==KEY_ZOOMIN) return "volume_up";
    if(code==KEY_ZOOMOUT) return "volume_down";
    if(code==KEY_PLAYBACK || code==KEY_MEDIA) return "open_gallery";
    return NULL;
}
static const char* button_for_code(int code){
    if(code==KEY_POWER) return "power";
    if(code==KEY_CAMERA || code==BTN_TRIGGER) return "shutter";
    if(code==KEY_ZOOMIN) return "zoom_in";
    if(code==KEY_ZOOMOUT) return "zoom_out";
    if(code==KEY_PLAYBACK || code==KEY_MEDIA) return "media_view";
    return "unknown";
}

int main(int argc, char **argv){
    if(argc < 2){ fprintf(stderr, "usage: %s /dev/input/eventX\n", argv[0]); return 2; }
    const char *path = argv[1];
    int fd = open(path, O_RDONLY);
    if(fd < 0){ perror("open"); return 1; }
    fprintf(stderr, "{\"status\":\"listening\",\"device\":\"%s\"}\n", path);
    struct input_event ev;
    while(1){
        ssize_t n = read(fd, &ev, sizeof(ev));
        if(n == 0) break;
        if(n < 0){ if(errno==EINTR) continue; perror("read"); break; }
        if(n != sizeof(ev)) { /* skip partial/other-sized structs */ continue; }
        if(ev.type == EV_KEY && ev.value == 1) { /* key press */
            const char *action = action_for_code(ev.code);
            const char *button = button_for_code(ev.code);
            if(action){
                printf("{\"type\":\"action\",\"button\":\"%s\",\"code\":%u,\"action\":\"%s\"}\n", button, (unsigned)ev.code, action);
                fflush(stdout);
            } else {
                printf("{\"type\":\"key\",\"code\":%u,\"value\":%d}\n", (unsigned)ev.code, ev.value);
                fflush(stdout);
            }
        }
    }
    close(fd);
    return 0;
}
