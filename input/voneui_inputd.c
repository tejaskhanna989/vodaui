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
#include <sys/socket.h>
#include <sys/un.h>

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

static int ipc_send_action(const char *sock_path, const char *button, const char *action){
    if(!sock_path || !*sock_path) return -1;
    int sfd = socket(AF_UNIX, SOCK_STREAM, 0);
    if(sfd < 0) return -1;
    struct sockaddr_un addr; memset(&addr,0,sizeof(addr)); addr.sun_family=AF_UNIX;
    size_t sl=strlen(sock_path); if(sl>=sizeof(addr.sun_path)){ close(sfd); return -1; }
    memcpy(addr.sun_path, sock_path, sl+1);
    if(connect(sfd,(struct sockaddr*)&addr,sizeof(addr))<0){ close(sfd); return -1; }
    char req[512];
    /* map action to daemon method */
    if(strcmp(action,"open_power_menu")==0){
        snprintf(req,sizeof(req),"{\"method\":\"power.action\",\"params\":{\"action\":\"cancel\"}}\n"); /* menu open is UI-side; record touch */
    } else if(strcmp(action,"volume_up")==0 || strcmp(action,"volume_down")==0){
        snprintf(req,sizeof(req),"{\"method\":\"settings.get\",\"params\":{\"section\":\"sound\",\"key\":\"volume\"}}\n");
    } else if(strcmp(action,"toggle_screen")==0){
        snprintf(req,sizeof(req),"{\"method\":\"power.action\",\"params\":{\"action\":\"sleep\"}}\n");
    } else {
        snprintf(req,sizeof(req),"{\"method\":\"notifications.push\",\"params\":{\"app_id\":\"com.voneui.input\",\"title\":\"Button %s\",\"body\":\"%s\"}}\n", button, action);
    }
    write(sfd, req, strlen(req));
    char out[256]; read(sfd,out,sizeof(out)-1);
    close(sfd);
    return 0;
}
int main(int argc, char **argv){
    if(argc < 2){ fprintf(stderr, "usage: %s /dev/input/eventX [--socket /run/voneui.sock]\n", argv[0]); return 2; }
    const char *path = argv[1];
    const char *sock = NULL;
    for(int i=2;i<argc;i++){ if(strcmp(argv[i],"--socket")==0 && i+1<argc) sock=argv[++i]; }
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
                if(sock) ipc_send_action(sock, button, action);
            } else {
                printf("{\"type\":\"key\",\"code\":%u,\"value\":%d}\n", (unsigned)ev.code, ev.value);
                fflush(stdout);
            }
        }
    }
    close(fd);
    return 0;
}
