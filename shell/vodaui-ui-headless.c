/* Headless/text VodaUI shell for ARM/host testing - no SDL2 dependency.
 * Uses same IPC contract and UI state model as graphical shell.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "ipc.h"
#include "vodaui_ui_state.h"

static void get_setting(const char *sock, const char *sec,const char *key,char *out,size_t n){
    char req[256], resp[1024]; snprintf(req,sizeof(req),"{\"section\":\"%s\",\"key\":\"%s\"}",sec,key);
    if(vodaui_ipc_call(sock,"settings.get",req,resp,sizeof(resp))==0 && vodaui_ipc_ok(resp)){
        const char *p=strstr(resp,"\"result\":"); if(p){ p+=9; while(*p==' '||*p=='\"')p++; size_t i=0; while(*p && *p!='\"' && *p!='}' && i+1<n) out[i++]=*p++; out[i]=0; return; }
    }
    if(n) out[0]=0;
}

static void render(const VodauiUiState *s){
    printf("== VODAUI UI ==\n");
    printf("page=%s\n", s->page==0?"dashboard":s->page==1?"settings":"apps");
    printf("screen_on=%s\n", s->screen_on?"true":"false");
    printf("power_menu=%s\n", s->show_power?"true":"false");
    printf("theme=%s\n", s->theme);
    printf("volume=%s\n", s->volume);
    printf("status=%s\n", s->status);
    printf("== END UI ==\n");
    fflush(stdout);
}

int main(int argc,char**argv){
    const char *sock="/run/vodaui/vodaui.sock";
    int once=0;
    for(int i=1;i<argc;i++){
        if(strcmp(argv[i],"--socket")==0 && i+1<argc) sock=argv[++i];
        else if(strcmp(argv[i],"--once")==0) once=1;
        else if(strcmp(argv[i],"--help")==0){ printf("usage: vodaui-ui-headless --socket PATH [--once]\n"); return 0; }
    }
    VodauiUiState st; vodaui_ui_state_init(&st);
    get_setting(sock,"appearance","theme",st.theme,sizeof(st.theme));
    get_setting(sock,"sound","volume",st.volume,sizeof(st.volume));
    render(&st);
    if(once) return 0;

    char line[128];
    while(fgets(line,sizeof(line),stdin)){
        int key=line[0];
        const char *a=vodaui_ui_key_action(&st,key);
        if(!a) { render(&st); continue; }
        if(strcmp(a,"quit")==0) break;
        else if(strcmp(a,"page_dashboard")==0) st.page=0;
        else if(strcmp(a,"page_settings")==0) st.page=1;
        else if(strcmp(a,"page_apps")==0) st.page=2;
        else if(strcmp(a,"toggle_power_menu")==0) st.show_power=!st.show_power;
        else if(strcmp(a,"toggle_screen")==0){ st.screen_on=!st.screen_on; if(st.screen_on) st.show_power=0; }
        else if(strcmp(a,"volume_up")==0 || strcmp(a,"volume_down")==0){ int v=atoi(st.volume); v += (strcmp(a,"volume_up")==0)?10:-10; if(v<0)v=0; if(v>100)v=100; snprintf(st.volume,sizeof(st.volume),"%d",v); char req[128],resp[1024]; snprintf(req,sizeof(req),"{\"section\":\"sound\",\"key\":\"volume\",\"value\":%s}",st.volume); vodaui_ipc_call(sock,"settings.set",req,resp,sizeof(resp)); }
        else if(strcmp(a,"open_gallery")==0){ char resp[2048]; vodaui_ipc_call(sock,"apps.launch","{\"app_id\":\"com.vodaui.vallery\"}",resp,sizeof(resp)); snprintf(st.status,sizeof(st.status),"gallery"); }
        else if(strcmp(a,"power_sleep")==0){ char resp[2048]; vodaui_ipc_call(sock,"power.action","{\"action\":\"sleep\"}",resp,sizeof(resp)); st.screen_on=0; st.show_power=0; }
        else if(strcmp(a,"power_cancel")==0){ st.show_power=0; }
        else if(strcmp(a,"power_restart")==0 || strcmp(a,"power_off")==0){ char req[128],resp[2048]; const char *actx=(strcmp(a,"power_restart")==0)?"restart":"power_off"; snprintf(req,sizeof(req),"{\"action\":\"%s\"}",actx); vodaui_ipc_call(sock,"power.action",req,resp,sizeof(resp)); snprintf(st.status,sizeof(st.status),"%.32s requested",actx); }
        render(&st);
    }
    return 0;
}
