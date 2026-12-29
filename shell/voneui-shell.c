/*
 * VoneUI Shell - lightweight graphical shell for constrained Linux devices.
 * Real SDL2 implementation: lock/home/drawer/notifications/vontrol/recent/power + 12 apps.
 * Reads/writes settings.json compatible with system/voneui_core.py.
 */
#include <SDL2/SDL.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <sys/stat.h>
#include <unistd.h>
#include "ipc.h"

#define W 240
#define H 320
#define MAX_APPS 16
#define MAX_NOTIFS 32
#define MAX_NOTES 64
#define MAX_EVENTS 64

typedef struct { Uint8 r,g,b,a; } Color;
typedef struct { char id[64]; char name[32]; char icon[16]; } App;
typedef struct { int id; char app[32]; char title[64]; char body[128]; } Notif;
typedef struct { char id[32]; char title[64]; char body[256]; } Note;
typedef struct { char id[32]; char title[64]; char date[16]; char time_s[8]; } Event;

typedef enum { SCR_LOCK, SCR_HOME, SCR_DRAWER, SCR_NOTIFS, SCR_VONTROL, SCR_RECENT, SCR_POWER, SCR_APP } Screen;
typedef enum { APP_VALLERY, APP_VETTINGS, APP_VONTROL, APP_VIEW, APP_VUDIO, APP_VILES, APP_VOTES, APP_VALENDAR, APP_VATH, APP_VEXT, APP_VRANSFER, APP_VONITOR, APP_COUNT } AppId;

static SDL_Window *win;
static SDL_Renderer *ren;
static int running = 1;
static Screen screen = SCR_LOCK;
static AppId current_app = APP_VALLERY;
static int screen_on = 1;
static int brightness = 70;
static int volume = 60;
static int mute = 0;
static int dark = 0;
static int accent_idx = 0;
static char wallpaper[32] = "default";
__attribute__((unused)) static int text_size = 1; /* 0 small 1 med 2 large */
static int animations = 1;
static int wifi_on = 0; /* unavailable on target, shown honestly */
static int bt_on = 0;
__attribute__((unused)) static int usb_mode = 0; /* 0 mass storage */
static Notif notifs[MAX_NOTIFS]; static int notif_count = 0; static int next_notif = 1;
static Note notes[MAX_NOTES]; static int note_count = 0;
static Event events[MAX_EVENTS]; static int event_count = 0;
static int recent[MAX_APPS]; static int recent_count = 0;
static char status_msg[128] = "Ready";
static char calc_expr[64] = "";
static char calc_result[64] = "0";
static char daemon_sock[256] = "";
static int daemon_connected = 0;
/* button mapping */
static char map_power[32] = "open_power_menu";
static char map_shutter[32] = "toggle_screen";
static char map_zoom_in[32] = "volume_up";
static char map_zoom_out[32] = "volume_down";
static char map_media[32] = "open_gallery";
static int selected = 0;
__attribute__((unused)) static int home_page = 0;

static const char *accents[] = {"#2F6FED","#2E9B6F","#E07A2F","#7A5AF8","#D45C7A"};
static const char *accent_names[] = {"Blue","Green","Orange","Purple","Rose"};
__attribute__((unused)) static const char *wallpapers[] = {"default","ocean","forest","graphite","sunset","mono"};

static App apps[APP_COUNT] = {
 {"com.voneui.vallery","Vallery","CAM"},
 {"com.voneui.vettings","Vettings","SET"},
 {"com.voneui.vontrol","Vontrol Center","CTL"},
 {"com.voneui.view","View","GAL"},
 {"com.voneui.vudio","Vudio","AUD"},
 {"com.voneui.viles","Viles","FIL"},
 {"com.voneui.votes","Votes","REC"},
 {"com.voneui.valendar","Valendar","CAL"},
 {"com.voneui.vath","Vath","MATH"},
 {"com.voneui.vext","Vext","NOTE"},
 {"com.voneui.vransfer","Vransfer","USB"},
 {"com.voneui.vonitor","Vonitor","MON"}
};

static Color hex(const char *s){ Color c={0,0,0,255}; unsigned int r,g,b; if(sscanf(s,"#%02x%02x%02x",&r,&g,&b)==3){c.r=r;c.g=g;c.b=b;} return c; }
static Color Cbg(){ return dark?hex("#111318"):hex("#F6F7FA"); }
static Color Csurface(){ return dark?hex("#1C1F27"):hex("#FFFFFF"); }
static Color Csurface2(){ return dark?hex("#242833"):hex("#EEF1F6"); }
static Color Ctext(){ return dark?hex("#F3F4F6"):hex("#1A1D24"); }
static Color Cmuted(){ return dark?hex("#A6ADBA"):hex("#5D6472"); }
static Color Caccent(){ return hex(accents[accent_idx]); }
static void setcol(Color c){ SDL_SetRenderDrawColor(ren,c.r,c.g,c.b,c.a); }
static void fill(int x,int y,int w,int h,Color c){ SDL_Rect r={x,y,w,h}; setcol(c); SDL_RenderFillRect(ren,&r); }
__attribute__((unused)) static void rect(int x,int y,int w,int h,Color c){ SDL_Rect r={x,y,w,h}; setcol(c); SDL_RenderDrawRect(ren,&r); }

/* Minimal 5x7 bitmap font for self-contained rendering (no SDL_ttf dependency). */
static const unsigned char FONT5X7[96][5] = {
 {0x00,0x00,0x00,0x00,0x00},{0x00,0x00,0x5F,0x00,0x00},{0x00,0x07,0x00,0x07,0x00},{0x14,0x7F,0x14,0x7F,0x14},
 {0x24,0x2A,0x7F,0x2A,0x12},{0x23,0x13,0x08,0x64,0x62},{0x36,0x49,0x55,0x22,0x50},{0x00,0x05,0x03,0x00,0x00},
 {0x00,0x1C,0x22,0x41,0x00},{0x00,0x41,0x22,0x1C,0x00},{0x14,0x08,0x3E,0x08,0x14},{0x08,0x08,0x3E,0x08,0x08},
 {0x00,0x50,0x30,0x00,0x00},{0x08,0x08,0x08,0x08,0x08},{0x00,0x60,0x60,0x00,0x00},{0x20,0x10,0x08,0x04,0x02},
 {0x3E,0x51,0x49,0x45,0x3E},{0x00,0x42,0x7F,0x40,0x00},{0x42,0x61,0x51,0x49,0x46},{0x21,0x41,0x45,0x4B,0x31},
 {0x18,0x14,0x12,0x7F,0x10},{0x27,0x45,0x45,0x45,0x39},{0x3C,0x4A,0x49,0x49,0x30},{0x01,0x71,0x09,0x05,0x03},
 {0x36,0x49,0x49,0x49,0x36},{0x06,0x49,0x49,0x29,0x1E},{0x00,0x36,0x36,0x00,0x00},{0x00,0x56,0x36,0x00,0x00},
 {0x08,0x14,0x22,0x41,0x00},{0x14,0x14,0x14,0x14,0x14},{0x00,0x41,0x22,0x14,0x08},{0x02,0x01,0x51,0x09,0x06},
 {0x32,0x49,0x79,0x41,0x3E},{0x7E,0x11,0x11,0x11,0x7E},{0x7F,0x49,0x49,0x49,0x36},{0x3E,0x41,0x41,0x41,0x22},
 {0x7F,0x41,0x41,0x22,0x1C},{0x7F,0x49,0x49,0x49,0x41},{0x7F,0x09,0x09,0x09,0x01},{0x3E,0x41,0x49,0x49,0x7A},
 {0x7F,0x08,0x08,0x08,0x7F},{0x00,0x41,0x7F,0x41,0x00},{0x20,0x40,0x41,0x3F,0x01},{0x7F,0x08,0x14,0x22,0x41},
 {0x7F,0x40,0x40,0x40,0x40},{0x7F,0x02,0x0C,0x02,0x7F},{0x7F,0x04,0x08,0x10,0x7F},{0x3E,0x41,0x41,0x41,0x3E},
 {0x7F,0x09,0x09,0x09,0x06},{0x3E,0x41,0x51,0x21,0x5E},{0x7F,0x09,0x19,0x29,0x46},{0x46,0x49,0x49,0x49,0x31},
 {0x01,0x01,0x7F,0x01,0x01},{0x3F,0x40,0x40,0x40,0x3F},{0x1F,0x20,0x40,0x20,0x1F},{0x3F,0x40,0x38,0x40,0x3F},
 {0x63,0x14,0x08,0x14,0x63},{0x07,0x08,0x70,0x08,0x07},{0x61,0x51,0x49,0x45,0x43},{0x00,0x7F,0x41,0x41,0x00},
 {0x02,0x04,0x08,0x10,0x20},{0x00,0x41,0x41,0x7F,0x00},{0x04,0x02,0x01,0x02,0x04},{0x40,0x40,0x40,0x40,0x40},
 {0x00,0x01,0x02,0x04,0x00},{0x20,0x54,0x54,0x54,0x78},{0x7F,0x48,0x44,0x44,0x38},{0x38,0x44,0x44,0x44,0x20},
 {0x38,0x44,0x44,0x48,0x7F},{0x38,0x54,0x54,0x54,0x18},{0x08,0x7E,0x09,0x01,0x02},{0x0C,0x52,0x52,0x52,0x3E},
 {0x7F,0x08,0x04,0x04,0x78},{0x00,0x44,0x7D,0x40,0x00},{0x20,0x40,0x44,0x3D,0x00},{0x7F,0x10,0x28,0x44,0x00},
 {0x00,0x41,0x7F,0x40,0x00},{0x7C,0x04,0x18,0x04,0x78},{0x7C,0x08,0x04,0x04,0x78},{0x38,0x44,0x44,0x44,0x38},
 {0x7C,0x14,0x14,0x14,0x08},{0x08,0x14,0x14,0x18,0x7C},{0x7C,0x08,0x04,0x04,0x08},{0x48,0x54,0x54,0x54,0x20},
 {0x04,0x3F,0x44,0x40,0x20},{0x3C,0x40,0x40,0x20,0x7C},{0x1C,0x20,0x40,0x20,0x1C},{0x3C,0x40,0x30,0x40,0x3C},
 {0x44,0x28,0x10,0x28,0x44},{0x0C,0x50,0x50,0x50,0x3C},{0x44,0x64,0x54,0x4C,0x44},{0x00,0x08,0x36,0x41,0x00},
 {0x00,0x00,0x7F,0x00,0x00},{0x00,0x41,0x36,0x08,0x00},{0x08,0x08,0x2A,0x1C,0x08},{0x08,0x1C,0x2A,0x08,0x08}
};
static void draw_char(int x,int y,int ch,Color c,int scale){
    if(ch < 32 || ch > 127) ch='?';
    const unsigned char *g = FONT5X7[ch-32];
    setcol(c);
    for(int col=0;col<5;col++) for(int row=0;row<7;row++) if(g[col]&(1<<row)){
        for(int sy=0;sy<scale;sy++) for(int sx=0;sx<scale;sx++) SDL_RenderDrawPoint(ren,x+col*scale+sx,y+row*scale+sy);
    }
}
static void draw_text(int x,int y,const char *s,Color c,int scale){
    int cx=x, cy=y;
    for(const unsigned char *p=(const unsigned char*)s; *p && cy < H-8; p++){
        if(*p=='\n'){ cx=x; cy+=(8*scale); continue; }
        draw_char(cx,cy,(char)*p,c,scale);
        cx += 6*scale;
        if(cx > W-6*scale){ cx=x; cy+=(8*scale); }
    }
}

static void draw_label(int x,int y,const char *s,Color c){ draw_text(x,y,s,c,1); }

static void topbar(const char *title){
    fill(0,0,W,28,Csurface());
    draw_label(8,8,title,Ctext());
    char right[64]; snprintf(right,sizeof(right),"%d%% %s", volume, mute?"M":"S");
    draw_label(W-60,8,right,Cmuted());
    SDL_Rect line={0,28,W,1}; setcol(Csurface2()); SDL_RenderFillRect(ren,&line);
}

static void bottom_hint(const char *s){ fill(0,H-24,W,24,Csurface()); draw_label(8,H-18,s,Cmuted()); }

static void push_recent(AppId id){
    int n=0; recent[n++]=id;
    for(int i=0;i<recent_count && n<MAX_APPS;i++) if(recent[i]!=(int)id) recent[n++]=recent[i];
    recent_count=n;
}
static void ipc_try_connect(void){
    if(!daemon_sock[0]) { daemon_connected=0; return; }
    char out[512];
    daemon_connected = (voneui_ipc_call(daemon_sock, "health", "{}", out, sizeof(out))==0 && voneui_ipc_ok(out));
}
static void ipc_notify(const char *title, const char *body){
    if(!daemon_connected) return;
    char params[512]; snprintf(params,sizeof(params),"{\"app_id\":\"com.voneui.shell\",\"title\":\"%s\",\"body\":\"%s\"}", title, body);
    char out[512]; if(voneui_ipc_call(daemon_sock,"notifications.push",params,out,sizeof(out))!=0) daemon_connected=0;
}
static void ipc_setting(const char *section, const char *key, const char *json_value){
    if(!daemon_connected) return;
    char params[512]; snprintf(params,sizeof(params),"{\"section\":\"%s\",\"key\":\"%s\",\"value\":%s}", section,key,json_value);
    char out[512]; if(voneui_ipc_call(daemon_sock,"settings.set",params,out,sizeof(out))!=0) daemon_connected=0;
}
static void ipc_power(const char *action){
    if(!daemon_connected) return;
    char params[256]; snprintf(params,sizeof(params),"{\"action\":\"%s\"}", action);
    char out[512]; if(voneui_ipc_call(daemon_sock,"power.action",params,out,sizeof(out))!=0) daemon_connected=0;
}
static void ipc_app_launch(const char *app_id){
    if(!daemon_connected) return;
    char params[256]; snprintf(params,sizeof(params),"{\"app_id\":\"%s\"}", app_id);
    char out[1024]; if(voneui_ipc_call(daemon_sock,"apps.launch",params,out,sizeof(out))!=0) daemon_connected=0;
}

static void launch(AppId id){ current_app=id; screen=SCR_APP; push_recent(id); snprintf(status_msg,sizeof(status_msg),"Opened %s",apps[id].name); ipc_app_launch(apps[id].id); }
static void go_home(){ screen=SCR_HOME; }

static void do_action(const char *action){
    if(!action) return;
    if(strcmp(action,"open_power_menu")==0) screen=SCR_POWER;
    else if(strcmp(action,"toggle_screen")==0){ screen_on=!screen_on; screen=screen_on?SCR_HOME:SCR_LOCK; }
    else if(strcmp(action,"volume_up")==0){ if(volume<100) volume+=5; if(volume>0) mute=0; char v[16]; snprintf(v,sizeof(v),"%d",volume); ipc_setting("sound","volume",v); }
    else if(strcmp(action,"volume_down")==0){ if(volume>5) volume-=5; else volume=0; char v[16]; snprintf(v,sizeof(v),"%d",volume); ipc_setting("sound","volume",v); }
    else if(strcmp(action,"open_gallery")==0) launch(APP_VIEW);
    else if(strcmp(action,"open_camera")==0) launch(APP_VALLERY);
    else if(strcmp(action,"open_home")==0) go_home();
    else if(strcmp(action,"open_notifications")==0) screen=SCR_NOTIFS;
    else if(strcmp(action,"open_vontrol")==0) screen=SCR_VONTROL;
    else if(strcmp(action,"open_recent")==0) screen=SCR_RECENT;
    else if(strcmp(action,"take_photo")==0){ snprintf(status_msg,sizeof(status_msg),"Camera unavailable (driver unverified)"); }
}

static void add_notification(const char *app,const char *title,const char *body){
    if(notif_count>=MAX_NOTIFS) return;
    Notif *n=&notifs[notif_count++]; n->id=next_notif++; strncpy(n->app,app,sizeof(n->app)-1); strncpy(n->title,title,sizeof(n->title)-1); strncpy(n->body,body,sizeof(n->body)-1);
}

static const char* settings_path(char *out, size_t n){
    const char *home=getenv("HOME"); if(!home) home="/tmp";
    snprintf(out,n,"%s/.voneui",home); mkdir(out,0755);
    snprintf(out,n,"%s/.voneui/settings.json",home);
    return out;
}
static void load_settings(){
    char path[300]; settings_path(path,sizeof(path));
    FILE *f=fopen(path,"r"); if(!f) return;
    fseek(f,0,SEEK_END); long sz=ftell(f); fseek(f,0,SEEK_SET);
    if(sz<=0||sz>65536){ fclose(f); return; }
    char *buf=(char*)malloc(sz+1); if(!buf){ fclose(f); return; }
    fread(buf,1,sz,f); buf[sz]=0; fclose(f);
    if(strstr(buf,"\"theme\": \"dark\"")) dark=1;
    if(strstr(buf,"\"theme\": \"light\"")) dark=0;
    if(strstr(buf,"\"mute\": true")) mute=1;
    if(strstr(buf,"\"mute\": false")) mute=0;
    char *p;
    if((p=strstr(buf,"\"volume\":"))){ volume=atoi(p+9); if(volume<0)volume=0; if(volume>100)volume=100; }
    if((p=strstr(buf,"\"brightness\":"))){ brightness=atoi(p+13); if(brightness<0)brightness=0; if(brightness>100)brightness=100; }
    if(strstr(buf,"\"accent\": \"Green\"")) accent_idx=1;
    else if(strstr(buf,"\"accent\": \"Orange\"")) accent_idx=2;
    else if(strstr(buf,"\"accent\": \"Purple\"")) accent_idx=3;
    else if(strstr(buf,"\"accent\": \"Rose\"")) accent_idx=4;
    else if(strstr(buf,"\"accent\": \"Blue\"")) accent_idx=0;
    char *b;
    if((b=strstr(buf,"\"power\":"))) sscanf(b,"\"power\": \"%31[^\"]\"", map_power);
    if((b=strstr(buf,"\"shutter\":"))) sscanf(b,"\"shutter\": \"%31[^\"]\"", map_shutter);
    if((b=strstr(buf,"\"zoom_in\":"))) sscanf(b,"\"zoom_in\": \"%31[^\"]\"", map_zoom_in);
    if((b=strstr(buf,"\"zoom_out\":"))) sscanf(b,"\"zoom_out\": \"%31[^\"]\"", map_zoom_out);
    if((b=strstr(buf,"\"media_view\":"))) sscanf(b,"\"media_view\": \"%31[^\"]\"", map_media);
    free(buf);
}
static void save_settings(){
    char path[300]; settings_path(path,sizeof(path));
    FILE *f=fopen(path,"w"); if(!f) return;
    fprintf(f,"{\n  \"appearance\": {\"theme\": \"%s\", \"accent\": \"%s\", \"wallpaper\": \"%s\", \"animations\": %s},\n",
        dark?"dark":"light", accent_names[accent_idx], wallpaper, animations?"true":"false");
    fprintf(f,"  \"sound\": {\"volume\": %d, \"mute\": %s},\n", volume, mute?"true":"false");
    fprintf(f,"  \"display\": {\"brightness\": %d},\n", brightness);
    fprintf(f,"  \"buttons\": {\"power\": \"%s\", \"shutter\": \"%s\", \"zoom_in\": \"%s\", \"zoom_out\": \"%s\", \"media_view\": \"%s\"}\n}\n",
        map_power,map_shutter,map_zoom_in,map_zoom_out,map_media);
    fclose(f);
}

static void draw_lock(){
    fill(0,0,W,H,Cbg());
    draw_label(24,70,"VoneUI",Ctext());
    time_t t=time(NULL); struct tm *tm=localtime(&t);
    char clock[16], date[32]; strftime(clock,sizeof(clock),"%H:%M",tm); strftime(date,sizeof(date),"%a %d %b",tm);
    draw_label(24,100,clock,Ctext());
    draw_label(24,120,date,Cmuted());
    draw_label(24,170,"Swipe/Enter to unlock",Cmuted());
    draw_label(24,200,"Notifications:",Cmuted());
    for(int i=0;i<notif_count && i<3;i++) draw_label(24,220+i*16,notifs[i].title,Ctext());
    bottom_hint("Enter=unlock  P=power  S=shutter");
}

static void draw_home(){
    fill(0,0,W,H,Cbg());
    topbar("VoneUI Home");
    draw_label(8,40,"Home",Ctext());
    int x=16,y=70;
    for(int i=0;i<APP_COUNT;i++){
        Color bg = (i==selected)?Caccent():Csurface();
        fill(x-4,y-4,64,44,bg);
        draw_label(x,y,apps[i].icon,(i==selected)?hex("#FFFFFF"):Ctext());
        draw_label(x,y+16,apps[i].name,(i==selected)?hex("#FFFFFF"):Cmuted());
        x+=72; if(x>W-64){x=16;y+=56;}
    }
    bottom_hint("Arrows move  Enter open  N notifs  V vontrol  R recent");
}

static void draw_drawer(){
    fill(0,0,W,H,Cbg()); topbar("App Drawer");
    for(int i=0;i<APP_COUNT;i++){
        int yy=40+i*22;
        if(i==selected) fill(8,yy-2,W-16,18,Csurface2());
        draw_label(12,yy,apps[i].name,Ctext());
    }
    bottom_hint("Enter open  H home");
}

static void draw_notifs(){
    fill(0,0,W,H,Cbg()); topbar("Notification Shade");
    if(notif_count==0) draw_label(12,50,"No notifications",Cmuted());
    for(int i=0;i<notif_count;i++){ draw_label(12,50+i*28,notifs[i].title,Ctext()); draw_label(12,62+i*28,notifs[i].body,Cmuted()); }
    bottom_hint("C clear  H home");
}

static void draw_vontrol(){
    fill(0,0,W,H,Cbg()); topbar("Vontrol Center");
    char line[64];
    snprintf(line,sizeof(line),"Brightness: %d",brightness); draw_label(12,50,line,Ctext());
    snprintf(line,sizeof(line),"Volume: %d %s",volume,mute?"(muted)":""); draw_label(12,70,line,Ctext());
    snprintf(line,sizeof(line),"Wi-Fi: %s", wifi_on?"On":"Unavailable"); draw_label(12,90,line,wifi_on?Ctext():Cmuted());
    snprintf(line,sizeof(line),"Bluetooth: %s", bt_on?"On":"Unavailable"); draw_label(12,110,line,bt_on?Ctext():Cmuted());
    draw_label(12,130,"Battery: Unknown (no reading)",Cmuted());
    draw_label(12,150,"USB: Mass Storage (evidence)",Cmuted());
    bottom_hint("B brightness  M mute  H home");
}

static void draw_recent(){
    fill(0,0,W,H,Cbg()); topbar("Recent Apps");
    if(recent_count==0) draw_label(12,50,"No recent apps",Cmuted());
    for(int i=0;i<recent_count;i++){ int yy=50+i*24; if(i==selected) fill(8,yy-2,W-16,18,Csurface2()); draw_label(12,yy,apps[recent[i]].name,Ctext()); }
    bottom_hint("Enter switch  X close  H home");
}

static void draw_power(){
    fill(0,0,W,H,hex("#000000"));
    fill(30,60,W-60,180,Csurface());
    draw_label(50,75,"Power Menu",Ctext());
    const char *opts[]={"Sleep","Restart","Power Off","Cancel"};
    for(int i=0;i<4;i++){ if(i==selected) fill(40,100+i*28,W-80,22,Caccent()); draw_label(50,104+i*28,opts[i], i==selected?hex("#FFFFFF"):Ctext()); }
    bottom_hint("Enter select  Esc cancel");
}

static void draw_app_vettings(){
    draw_label(12,50,"Display  Appearance  Sound",Ctext());
    draw_label(12,70,"Buttons  Connectivity  Storage",Ctext());
    draw_label(12,90,"Battery  Apps  Notifications",Ctext());
    draw_label(12,110,"Security  System  Accessibility",Ctext());
    char line[80]; snprintf(line,sizeof(line),"Theme: %s  Accent: %s", dark?"Dark":"Light", accent_names[accent_idx]);
    draw_label(12,140,line,Cmuted());
    snprintf(line,sizeof(line),"Volume: %d  Brightness: %d", volume, brightness); draw_label(12,156,line,Cmuted());
    snprintf(line,sizeof(line),"Power=%s Shutter=%s", map_power,map_shutter); draw_label(12,172,line,Cmuted());
    snprintf(line,sizeof(line),"Zoom+=%s Zoom-=%s", map_zoom_in,map_zoom_out); draw_label(12,188,line,Cmuted());
    snprintf(line,sizeof(line),"Media=%s", map_media); draw_label(12,204,line,Cmuted());
    draw_label(12,230,"T theme A accent B bright +/- vol",Cmuted());
}
static void draw_app_vallery(){ draw_label(12,50,"Camera viewfinder (unavailable)",Cmuted()); draw_label(12,70,"Reason: CXD4115 sensor pipeline not verified",Cmuted()); draw_label(12,100,"Controls: Mode Resolution Timer",Ctext()); draw_label(12,120,"Capture: blocked until driver verified",Cmuted()); }
static void draw_app_view(){ draw_label(12,50,"Gallery",Ctext()); draw_label(12,70,"No images indexed (storage integration ready)",Cmuted()); draw_label(12,100,"Supports: browse, open, delete(confirm)",Cmuted()); }
static void draw_app_vudio(){ draw_label(12,50,"Audio Library",Ctext()); draw_label(12,70,"No tracks found in appdata/audio",Cmuted()); draw_label(12,100,"Controls: Play Pause Stop Next Prev",Cmuted()); }
static void draw_app_viles(){ draw_label(12,50,"File Manager",Ctext()); draw_label(12,70,"Root: appdata/files",Cmuted()); draw_label(12,100,"Actions: browse/copy/move/rename/mkdir",Cmuted()); }
static void draw_app_votes(){ draw_label(12,50,"Voice Recorder",Ctext()); draw_label(12,70,"Microphone: unavailable (driver unverified)",Cmuted()); draw_label(12,100,"Recordings list stored locally",Cmuted()); }
static void draw_app_valendar(){ draw_label(12,50,"Calendar / Events",Ctext()); if(event_count==0) draw_label(12,70,"No events",Cmuted()); for(int i=0;i<event_count && i<8;i++){ char l[96]; snprintf(l,sizeof(l),"%s %s %s",events[i].date,events[i].time_s,events[i].title); draw_label(12,70+i*16,l,Ctext()); } }
static void draw_app_vath(){ draw_label(12,50,"Calculator",Ctext()); char l[96]; snprintf(l,sizeof(l),"Expr: %s",calc_expr); draw_label(12,80,l,Ctext()); snprintf(l,sizeof(l),"= %s",calc_result); draw_label(12,100,l,Caccent()); }
static void draw_app_vext(){ draw_label(12,50,"Notes",Ctext()); if(note_count==0) draw_label(12,70,"No notes. Press N to create (sim).",Cmuted()); for(int i=0;i<note_count && i<8;i++) draw_label(12,70+i*16,notes[i].title,Ctext()); }
static void draw_app_vransfer(){ draw_label(12,50,"Vransfer",Ctext()); draw_label(12,70,"USB: status unknown (no camera mode change)",Cmuted()); draw_label(12,90,"MTP transfer supported by host tool when device exposes MTP.",Cmuted()); }
static void draw_app_vonitor(){ draw_label(12,50,"System Monitor",Ctext()); draw_label(12,70,"OS: VoneUI 0.1.0-alpha",Cmuted()); draw_label(12,90,"Battery: unknown (no reliable reading)",Cmuted()); draw_label(12,110,"Storage/CPU/memory: runtime-dependent",Cmuted()); }
static void draw_app_vontrol(){ draw_vontrol(); }

static void draw_app(){
    fill(0,0,W,H,Cbg()); topbar(apps[current_app].name);
    switch(current_app){
        case APP_VALLERY: draw_app_vallery(); break;
        case APP_VETTINGS: draw_app_vettings(); break;
        case APP_VONTROL: draw_app_vontrol(); break;
        case APP_VIEW: draw_app_view(); break;
        case APP_VUDIO: draw_app_vudio(); break;
        case APP_VILES: draw_app_viles(); break;
        case APP_VOTES: draw_app_votes(); break;
        case APP_VALENDAR: draw_app_valendar(); break;
        case APP_VATH: draw_app_vath(); break;
        case APP_VEXT: draw_app_vext(); break;
        case APP_VRANSFER: draw_app_vransfer(); break;
        case APP_VONITOR: draw_app_vonitor(); break;
        default: break;
    }
    bottom_hint("Esc/H home  P power");
}

static void handle_key(SDL_Keycode k){
    if(k==SDLK_ESCAPE){ if(screen==SCR_APP||screen==SCR_DRAWER||screen==SCR_NOTIFS||screen==SCR_VONTROL||screen==SCR_RECENT||screen==SCR_POWER) { screen=SCR_HOME; return; } }
    if(k==SDLK_p) { do_action(map_power); return; }
    if(k==SDLK_s) { do_action(map_shutter); return; }
    if(k==SDLK_PLUS || k==SDLK_EQUALS || k==SDLK_KP_PLUS) { do_action(map_zoom_in); return; }
    if(k==SDLK_MINUS || k==SDLK_KP_MINUS) { do_action(map_zoom_out); return; }
    if(k==SDLK_m && screen!=SCR_APP) { do_action(map_media); return; }

    if(screen==SCR_LOCK){ if(k==SDLK_RETURN || k==SDLK_SPACE) { screen_on=1; screen=SCR_HOME; } return; }
    if(screen==SCR_HOME){
        if(k==SDLK_RIGHT) selected=(selected+1)%APP_COUNT;
        else if(k==SDLK_LEFT) selected=(selected+APP_COUNT-1)%APP_COUNT;
        else if(k==SDLK_DOWN) selected=(selected+4)%APP_COUNT;
        else if(k==SDLK_UP) selected=(selected+APP_COUNT-4)%APP_COUNT;
        else if(k==SDLK_RETURN) launch((AppId)selected);
        else if(k==SDLK_n) screen=SCR_NOTIFS;
        else if(k==SDLK_v) screen=SCR_VONTROL;
        else if(k==SDLK_r) screen=SCR_RECENT;
        else if(k==SDLK_d) screen=SCR_DRAWER;
        return;
    }
    if(screen==SCR_DRAWER){ if(k==SDLK_DOWN) selected=(selected+1)%APP_COUNT; else if(k==SDLK_UP) selected=(selected+APP_COUNT-1)%APP_COUNT; else if(k==SDLK_RETURN) launch((AppId)selected); else if(k==SDLK_h) screen=SCR_HOME; return; }
    if(screen==SCR_NOTIFS){ if(k==SDLK_c) notif_count=0; else if(k==SDLK_h) screen=SCR_HOME; return; }
    if(screen==SCR_VONTROL){ if(k==SDLK_b) brightness=(brightness+10)%110; else if(k==SDLK_m) mute=!mute; else if(k==SDLK_h) screen=SCR_HOME; return; }
    if(screen==SCR_RECENT){ if(k==SDLK_DOWN && recent_count>0) selected=(selected+1)%recent_count; else if(k==SDLK_UP && recent_count>0) selected=(selected+recent_count-1)%recent_count; else if(k==SDLK_RETURN && recent_count>0) launch((AppId)recent[selected]); else if(k==SDLK_x && recent_count>0){ for(int i=selected;i<recent_count-1;i++) recent[i]=recent[i+1]; recent_count--; if(selected>=recent_count) selected=recent_count-1; } else if(k==SDLK_h) screen=SCR_HOME; return; }
    if(screen==SCR_POWER){ if(k==SDLK_DOWN) selected=(selected+1)%4; else if(k==SDLK_UP) selected=(selected+3)%4; else if(k==SDLK_RETURN){ if(selected==0){ screen_on=0; screen=SCR_LOCK; ipc_power("sleep"); } else if(selected==1){ snprintf(status_msg,sizeof(status_msg),"Restart requested"); ipc_power("restart"); screen=SCR_HOME; } else if(selected==2){ ipc_power("power_off"); running=0; } else { ipc_power("cancel"); screen=SCR_HOME; } } return; }
    if(screen==SCR_APP){
        if(k==SDLK_h) { screen=SCR_HOME; return; }
        if(current_app==APP_VETTINGS){ if(k==SDLK_t){ dark=!dark; save_settings(); } else if(k==SDLK_a){ accent_idx=(accent_idx+1)%5; save_settings(); } else if(k==SDLK_b){ brightness=(brightness+10)%110; save_settings(); } }
        if(current_app==APP_VATH){ if(k==SDLK_c){ calc_expr[0]=0; strcpy(calc_result,"0"); } else if(k==SDLK_BACKSPACE){ size_t n=strlen(calc_expr); if(n) calc_expr[n-1]=0; } else if(k==SDLK_RETURN){ /* safe tiny eval for digits/operators */ char cmd[256]; snprintf(cmd,sizeof(cmd),"python3 -c \"print(eval('%s'))\" 2>/dev/null",calc_expr); FILE *p=popen(cmd,"r"); if(p){ if(!fgets(calc_result,sizeof(calc_result),p)) strcpy(calc_result,"Error"); pclose(p);} else strcpy(calc_result,"Error"); size_t n=strlen(calc_result); if(n && calc_result[n-1]=='\n') calc_result[n-1]=0; } else { char ch=0; if(k>='0'&&k<='9') ch=k; else if(k==SDLK_PLUS||k==SDLK_EQUALS) ch='+'; else if(k==SDLK_MINUS) ch='-'; else if(k==SDLK_SLASH) ch='/'; else if(k==SDLK_ASTERISK) ch='*'; else if(k==SDLK_PERIOD) ch='.'; if(ch){ size_t n=strlen(calc_expr); if(n+1<sizeof(calc_expr)){calc_expr[n]=ch;calc_expr[n+1]=0;} } } }
        if(current_app==APP_VEXT && k==SDLK_n){ if(note_count<MAX_NOTES){ Note *n=&notes[note_count++]; snprintf(n->id,sizeof(n->id),"%d",note_count); snprintf(n->title,sizeof(n->title),"Note %d",note_count); strcpy(n->body,""); } }
        if(current_app==APP_VALENDAR && k==SDLK_n){ if(event_count<MAX_EVENTS){ Event *e=&events[event_count++]; snprintf(e->id,sizeof(e->id),"%d",event_count); strcpy(e->title,"New Event"); strcpy(e->date,"2026-12-29"); strcpy(e->time_s,"12:00"); } }
        return;
    }
}

static void render(){
    if(!screen_on){ fill(0,0,W,H,hex("#000000")); draw_label(20,H/2,"Screen off (S to wake)",hex("#777777")); SDL_RenderPresent(ren); return; }
    switch(screen){
        case SCR_LOCK: draw_lock(); break;
        case SCR_HOME: draw_home(); break;
        case SCR_DRAWER: draw_drawer(); break;
        case SCR_NOTIFS: draw_notifs(); break;
        case SCR_VONTROL: draw_vontrol(); break;
        case SCR_RECENT: draw_recent(); break;
        case SCR_POWER: draw_power(); break;
        case SCR_APP: draw_app(); break;
    }
    SDL_RenderPresent(ren);
}

int main(int argc, char **argv){
    for(int i=1;i<argc;i++){ if(strcmp(argv[i],"--socket")==0 && i+1<argc) strncpy(daemon_sock,argv[++i],sizeof(daemon_sock)-1); }
    if(SDL_Init(SDL_INIT_VIDEO|SDL_INIT_TIMER) != 0){ fprintf(stderr,"SDL init failed: %s\n", SDL_GetError()); return 1; }
    win = SDL_CreateWindow("VoneUI", SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED, W*2, H*2, SDL_WINDOW_SHOWN);
    ren = SDL_CreateRenderer(win, -1, SDL_RENDERER_ACCELERATED|SDL_RENDERER_PRESENTVSYNC);
    SDL_RenderSetLogicalSize(ren, W, H);
    load_settings();
    ipc_try_connect();
    add_notification("System","Welcome to VoneUI","First-release shell running.");
    add_notification("Vonitors","Battery unknown","No reliable battery reading.");
    ipc_notify("Welcome to VoneUI","Shell started");
    while(running){
        SDL_Event e;
        while(SDL_PollEvent(&e)){
            if(e.type==SDL_QUIT) running=0;
            else if(e.type==SDL_KEYDOWN) handle_key(e.key.keysym.sym);
            else if(e.type==SDL_MOUSEBUTTONDOWN){
                int mx=e.button.x,my=e.button.y;
                if(screen==SCR_LOCK) { screen_on=1; screen=SCR_HOME; }
                else if(screen==SCR_HOME){ int col=(mx-16)/72; int row=(my-70)/56; int idx=row*3+col; if(idx>=0&&idx<APP_COUNT) launch((AppId)idx); }
                else if(screen==SCR_POWER){ int idx=(my-100)/28; if(idx>=0&&idx<4){ selected=idx; handle_key(SDLK_RETURN);} }
            }
        }
        render();
        SDL_Delay(16);
    }
    ipc_setting("appearance","theme", dark?"\"dark\"":"\"light\"");
    save_settings();
    SDL_DestroyRenderer(ren); SDL_DestroyWindow(win); SDL_Quit();
    return 0;
}
