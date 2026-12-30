/* Headless shell-action smoke: exercises same IPC/action contract as vodaui-shell.
 * Not a graphical renderer; used for ARM guest integration proof. */
#include "ipc.h"
#include <stdio.h>
#include <string.h>

static int must_ok(const char *label, const char *resp){
    if(!vodaui_ipc_ok(resp)){ fprintf(stderr,"FAIL:%s:%s\n",label,resp); return 0; }
    return 1;
}

int main(int argc, char **argv){
    const char *sock = "/run/vodaui/vodaui.sock";
    for(int i=1;i<argc;i++){ if(strcmp(argv[i],"--socket")==0 && i+1<argc) sock=argv[++i]; }
    char out[4096];

    if(vodaui_ipc_call(sock,"health","{}",out,sizeof(out))!=0 || !must_ok("health",out)) return 1;
    printf("GUEST_SHELL_IPC_OK\n");

    if(vodaui_ipc_call(sock,"settings.set","{\"section\":\"appearance\",\"key\":\"theme\",\"value\":\"dark\"}",out,sizeof(out))!=0 || !must_ok("set_theme",out)) return 1;
    if(vodaui_ipc_call(sock,"settings.get","{\"section\":\"appearance\",\"key\":\"theme\"}",out,sizeof(out))!=0 || !strstr(out,"dark")) return 1;
    printf("GUEST_SHELL_SETTINGS_OK\n");

    if(vodaui_ipc_call(sock,"settings.set","{\"section\":\"sound\",\"key\":\"volume\",\"value\":55}",out,sizeof(out))!=0 || !must_ok("set_vol",out)) return 1;
    if(vodaui_ipc_call(sock,"settings.get","{\"section\":\"sound\",\"key\":\"volume\"}",out,sizeof(out))!=0 || !strstr(out,"55")) return 1;
    printf("GUEST_SHELL_VOLUME_OK\n");

    if(vodaui_ipc_call(sock,"apps.launch","{\"app_id\":\"com.vodaui.view\"}",out,sizeof(out))!=0 || !must_ok("launch",out)) return 1;
    if(vodaui_ipc_call(sock,"apps.recent","{}",out,sizeof(out))!=0 || !strstr(out,"com.vodaui.view")) return 1;
    printf("GUEST_SHELL_APP_OK\n");

    if(vodaui_ipc_call(sock,"notifications.push","{\"app_id\":\"com.vodaui.shell\",\"title\":\"ShellSmoke\",\"body\":\"ok\"}",out,sizeof(out))!=0 || !must_ok("notif",out)) return 1;
    if(vodaui_ipc_call(sock,"notifications.list","{}",out,sizeof(out))!=0 || !strstr(out,"ShellSmoke")) return 1;
    printf("GUEST_SHELL_NOTIFY_OK\n");

    if(vodaui_ipc_call(sock,"power.action","{\"action\":\"sleep\"}",out,sizeof(out))!=0 || !must_ok("power",out)) return 1;
    if(vodaui_ipc_call(sock,"power.state","{}",out,sizeof(out))!=0 || !strstr(out,"sleep")) return 1;
    printf("GUEST_SHELL_POWER_OK\n");

    printf("GUEST_SHELL_SMOKE_DONE\n");
    return 0;
}
