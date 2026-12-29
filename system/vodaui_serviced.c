/* VodaUI native service daemon - preserves IPC protocol for ARM rootfs runtime.
 * Protocol: newline-delimited JSON {"method":"...","params":{...}} -> {"ok":true,"result":...}
 */
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <signal.h>
#include <errno.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/stat.h>
#include <ctype.h>
static void scopy(char *dst,size_t dn,const char *src){ size_t n=strlen(src); if(n>=dn) n=dn-1; memcpy(dst,src,n); dst[n]=0; }

static volatile sig_atomic_t g_stop = 0;
static void on_sig(int s){ (void)s; g_stop = 1; }

typedef struct { int id; char app[64]; char title[96]; char body[192]; } Notif;
static Notif notifs[64]; static int notif_count=0, next_notif=1;
static int screen_on=1; static char last_action[32]="none";
static char recent_apps[16][64]; static int recent_count=0;
static char volume_s[16]="60"; static char theme_s[16]="light"; static char accent_s[16]="Blue";

static const char *APP_IDS[12]={"com.vodaui.vallery","com.vodaui.vettings","com.vodaui.vontrol","com.vodaui.view","com.vodaui.vudio","com.vodaui.viles","com.vodaui.votes","com.vodaui.valendar","com.vodaui.vath","com.vodaui.vext","com.vodaui.vransfer","com.vodaui.vonitor"};
static const char *APP_NAMES[12]={"Vallery","Vettings","Vontrol Center","View","Vudio","Viles","Votes","Valendar","Vath","Vext","Vransfer","Vonitor"};
static const char *BUTTONS[5]={"power","shutter","zoom_in","zoom_out","media_view"};
static char bmap[5][32]={"open_power_menu","toggle_screen","volume_up","volume_down","open_gallery"};

static void ensure_dir(const char *p){ char cmd[512]; snprintf(cmd,sizeof(cmd),"mkdir -p '%s'",p); int rc=system(cmd); (void)rc; }
static void jstr(const char *json,const char *key,char *out,size_t n){ out[0]=0; char pat[128]; snprintf(pat,sizeof(pat),"\"%s\"",key); const char *p=strstr(json,pat); if(!p) return; p=strchr(p,':'); if(!p) return; p++; while(*p && isspace((unsigned char)*p)) p++; if(*p=='\"'){ p++; size_t i=0; while(*p && *p!='\"' && i+1<n){ if(*p=='\\'&&p[1]){ out[i++]=p[1]; p+=2; } else out[i++]=*p++; } out[i]=0; } else { size_t i=0; while(*p && *p!=',' && *p!='}' && *p!=']' && !isspace((unsigned char)*p) && i+1<n) out[i++]=*p++; out[i]=0; } }
static int jint(const char *json,const char *key,int def){ char t[64]; jstr(json,key,t,sizeof(t)); if(!t[0]){ /* maybe numeric unquoted */ char pat[128]; snprintf(pat,sizeof(pat),"\"%s\"",key); const char *p=strstr(json,pat); if(!p) return def; p=strchr(p,':'); if(!p) return def; return atoi(p+1);} return atoi(t); }

static void save_settings(const char *data_dir){
    char path[512]; snprintf(path,sizeof(path),"%s/settings.json",data_dir); ensure_dir(data_dir);
    FILE *f=fopen(path,"w"); if(!f) return;
    fprintf(f,"{\"appearance\":{\"theme\":\"%s\",\"accent\":\"%s\"},\"sound\":{\"volume\":%s,\"mute\":false},\"buttons\":{\"power\":\"%s\",\"shutter\":\"%s\",\"zoom_in\":\"%s\",\"zoom_out\":\"%s\",\"media_view\":\"%s\"}}\n",
        theme_s,accent_s,volume_s,bmap[0],bmap[1],bmap[2],bmap[3],bmap[4]);
    fclose(f);
}
static void load_settings(const char *data_dir){
    char path[512], buf[4096]; snprintf(path,sizeof(path),"%s/settings.json",data_dir);
    FILE *f=fopen(path,"r"); if(!f) return; size_t n=fread(buf,1,sizeof(buf)-1,f); buf[n]=0; fclose(f);
    char v[64]; jstr(buf,"theme",v,sizeof(v)); if(v[0]) scopy(theme_s,sizeof(theme_s),v);
    jstr(buf,"accent",v,sizeof(v)); if(v[0]) scopy(accent_s,sizeof(accent_s),v);
    jstr(buf,"volume",v,sizeof(v)); if(v[0]) scopy(volume_s,sizeof(volume_s),v);
    jstr(buf,"power",v,sizeof(v)); if(v[0]) scopy(bmap[0],sizeof(bmap[0]),v);
    jstr(buf,"shutter",v,sizeof(v)); if(v[0]) scopy(bmap[1],sizeof(bmap[1]),v);
    jstr(buf,"zoom_in",v,sizeof(v)); if(v[0]) scopy(bmap[2],sizeof(bmap[2]),v);
    jstr(buf,"zoom_out",v,sizeof(v)); if(v[0]) scopy(bmap[3],sizeof(bmap[3]),v);
    jstr(buf,"media_view",v,sizeof(v)); if(v[0]) scopy(bmap[4],sizeof(bmap[4]),v);
}

static int find_button(const char *name){ for(int i=0;i<5;i++) if(strcmp(BUTTONS[i],name)==0) return i; return -1; }
static int find_app(const char *id){ for(int i=0;i<12;i++) if(strcmp(APP_IDS[i],id)==0) return i; return -1; }

static void push_recent(const char *id){ char tmp[16][64]; int n=0; scopy(tmp[n++],63+1,id); for(int i=0;i<recent_count&&n<16;i++){ if(strcmp(recent_apps[i],id)!=0){ scopy(tmp[n],sizeof(tmp[n]),recent_apps[i]); n++; } } recent_count=n; for(int i=0;i<n;i++) scopy(recent_apps[i],sizeof(recent_apps[i]),tmp[i]); }

static void send_json(int cfd,const char *json){ write(cfd,json,strlen(json)); write(cfd,"\n",1); }
static void send_ok(int cfd,const char *result){ char buf[16384]; snprintf(buf,sizeof(buf),"{\"ok\":true,\"result\":%s}",result); send_json(cfd,buf); }
static void send_err(int cfd,const char *msg){ char buf[1024]; snprintf(buf,sizeof(buf),"{\"ok\":false,\"error\":\"%s\"}",msg); send_json(cfd,buf); }

static void handle(int cfd,const char *req,const char *data_dir){
    char method[128]; jstr(req,"method",method,sizeof(method));
    /* extract params object naively by finding "params" */
    const char *params = strstr(req,"\"params\""); char pbuf[1024]="{}";
    if(params){ const char *b=strchr(params,'{'); if(b){ int depth=0; size_t i=0; while(b[i] && i+1<sizeof(pbuf)){ pbuf[i]=b[i]; if(b[i]=='{') depth++; else if(b[i]=='}'){ depth--; if(depth==0){ i++; break; } } i++; } pbuf[i]=0; } }
    if(strcmp(method,"health")==0){ send_ok(cfd,"{\"status\":\"ok\"}"); return; }
    if(strcmp(method,"settings.all")==0){ char out[2048]; snprintf(out,sizeof(out),"{\"appearance\":{\"theme\":\"%s\",\"accent\":\"%s\"},\"sound\":{\"volume\":%s},\"buttons\":{\"power\":\"%s\",\"shutter\":\"%s\",\"zoom_in\":\"%s\",\"zoom_out\":\"%s\",\"media_view\":\"%s\"}}",theme_s,accent_s,volume_s,bmap[0],bmap[1],bmap[2],bmap[3],bmap[4]); send_ok(cfd,out); return; }
    if(strcmp(method,"settings.get")==0){ char sec[64],key[64],v[128]="null"; jstr(pbuf,"section",sec,sizeof(sec)); jstr(pbuf,"key",key,sizeof(key));
        if(strcmp(sec,"appearance")==0 && strcmp(key,"theme")==0) snprintf(v,sizeof(v),"\"%s\"",theme_s);
        else if(strcmp(sec,"appearance")==0 && strcmp(key,"accent")==0) snprintf(v,sizeof(v),"\"%s\"",accent_s);
        else if(strcmp(sec,"sound")==0 && strcmp(key,"volume")==0) snprintf(v,sizeof(v),"%s",volume_s);
        else if(strcmp(sec,"buttons")==0){ int bi=find_button(key); if(bi>=0) snprintf(v,sizeof(v),"\"%s\"",bmap[bi]); }
        send_ok(cfd,v); return; }
    if(strcmp(method,"settings.set")==0){ char sec[64],key[64],val[128]; jstr(pbuf,"section",sec,sizeof(sec)); jstr(pbuf,"key",key,sizeof(key)); jstr(pbuf,"value",val,sizeof(val));
        if(strcmp(sec,"appearance")==0 && strcmp(key,"theme")==0 && val[0]) scopy(theme_s,sizeof(theme_s),val);
        else if(strcmp(sec,"appearance")==0 && strcmp(key,"accent")==0 && val[0]) scopy(accent_s,sizeof(accent_s),val);
        else if(strcmp(sec,"sound")==0 && strcmp(key,"volume")==0 && val[0]) scopy(volume_s,sizeof(volume_s),val);
        else if(strcmp(sec,"buttons")==0){ int bi=find_button(key); if(bi>=0 && val[0]) snprintf(bmap[bi],sizeof(bmap[bi]),"%s",val); }
        save_settings(data_dir); send_ok(cfd,"true"); return; }
    if(strcmp(method,"buttons.mapping")==0){ char out[512]; snprintf(out,sizeof(out),"{\"power\":\"%s\",\"shutter\":\"%s\",\"zoom_in\":\"%s\",\"zoom_out\":\"%s\",\"media_view\":\"%s\"}",bmap[0],bmap[1],bmap[2],bmap[3],bmap[4]); send_ok(cfd,out); return; }
    if(strcmp(method,"buttons.remap")==0){ char btn[64],act[64]; jstr(pbuf,"button",btn,sizeof(btn)); jstr(pbuf,"action",act,sizeof(act)); int bi=find_button(btn); if(bi<0){send_err(cfd,"Unknown button");return;} for(int i=0;i<5;i++){ if(i!=bi && strcmp(bmap[i],act)==0 && strcmp(act,"none")!=0){ send_err(cfd,"Action already assigned"); return; } } snprintf(bmap[bi],sizeof(bmap[bi]),"%s",act); save_settings(data_dir); char out[512]; snprintf(out,sizeof(out),"{\"power\":\"%s\",\"shutter\":\"%s\",\"zoom_in\":\"%s\",\"zoom_out\":\"%s\",\"media_view\":\"%s\"}",bmap[0],bmap[1],bmap[2],bmap[3],bmap[4]); send_ok(cfd,out); return; }
    if(strcmp(method,"buttons.reset")==0){ scopy(bmap[0],sizeof(bmap[0]),"open_power_menu"); scopy(bmap[1],sizeof(bmap[1]),"toggle_screen"); scopy(bmap[2],sizeof(bmap[2]),"volume_up"); scopy(bmap[3],sizeof(bmap[3]),"volume_down"); scopy(bmap[4],sizeof(bmap[4]),"open_gallery"); save_settings(data_dir); handle(cfd,"{\"method\":\"buttons.mapping\",\"params\":{}}",data_dir); return; }
    if(strcmp(method,"buttons.inventory")==0){ send_ok(cfd,"[{\"id\":\"power\",\"label\":\"Power button\",\"available\":\"unknown\",\"action\":\"open_power_menu\"}]"); return; }
    if(strcmp(method,"notifications.push")==0){ if(notif_count>=64){ send_err(cfd,"full"); return; } Notif *n=&notifs[notif_count++]; n->id=next_notif++; jstr(pbuf,"app_id",n->app,sizeof(n->app)); jstr(pbuf,"title",n->title,sizeof(n->title)); jstr(pbuf,"body",n->body,sizeof(n->body)); char out[512]; snprintf(out,sizeof(out),"{\"id\":%d,\"app_id\":\"%s\",\"title\":\"%s\",\"body\":\"%s\",\"read\":false}",n->id,n->app,n->title,n->body); send_ok(cfd,out); return; }
    if(strcmp(method,"notifications.list")==0){ char out[8192]; size_t off=0; off+=snprintf(out+off,sizeof(out)-off,"["); for(int i=0;i<notif_count;i++){ off+=snprintf(out+off,sizeof(out)-off,"%s{\"id\":%d,\"app_id\":\"%s\",\"title\":\"%s\",\"body\":\"%s\",\"read\":false}", i?",":"", notifs[i].id,notifs[i].app,notifs[i].title,notifs[i].body); } snprintf(out+off,sizeof(out)-off,"]"); send_ok(cfd,out); return; }
    if(strcmp(method,"notifications.dismiss")==0){ int id=jint(pbuf,"id",-1); int keep=0; for(int i=0;i<notif_count;i++){ if(notifs[i].id!=id) notifs[keep++]=notifs[i]; } int changed=(keep!=notif_count); notif_count=keep; send_ok(cfd, changed?"true":"false"); return; }
    if(strcmp(method,"notifications.clear")==0){ notif_count=0; send_ok(cfd,"true"); return; }
    if(strcmp(method,"power.menu")==0){ send_ok(cfd,"[{\"id\":\"sleep\",\"label\":\"Sleep\"},{\"id\":\"restart\",\"label\":\"Restart\"},{\"id\":\"power_off\",\"label\":\"Power Off\"},{\"id\":\"cancel\",\"label\":\"Cancel\"}]"); return; }
    if(strcmp(method,"power.action")==0){ char act[64]; jstr(pbuf,"action",act,sizeof(act)); scopy(last_action,sizeof(last_action),act); if(strcmp(act,"sleep")==0){ screen_on=0; send_ok(cfd,"{\"status\":\"ok\",\"action\":\"sleep\",\"message\":\"Screen sleep requested.\"}"); }
        else if(strcmp(act,"cancel")==0){ send_ok(cfd,"{\"status\":\"ok\",\"action\":\"cancel\",\"message\":\"Power menu closed.\"}"); }
        else if(strcmp(act,"restart")==0||strcmp(act,"power_off")==0){ char out[256]; snprintf(out,sizeof(out),"{\"status\":\"requested\",\"action\":\"%s\",\"message\":\"%s requested\"}",act,act); send_ok(cfd,out); }
        else { send_err(cfd,"Unknown power action"); } return; }
    if(strcmp(method,"power.state")==0){ char out[256]; snprintf(out,sizeof(out),"{\"screen_on\":%s,\"last_action\":\"%s\"}",screen_on?"true":"false",last_action); send_ok(cfd,out); return; }
    if(strcmp(method,"apps.list")==0){ char out[4096]; size_t off=0; off+=snprintf(out+off,sizeof(out)-off,"["); for(int i=0;i<12;i++){ off+=snprintf(out+off,sizeof(out)-off,"%s{\"id\":\"%s\",\"name\":\"%s\"}",i?",":"",APP_IDS[i],APP_NAMES[i]); } snprintf(out+off,sizeof(out)-off,"]"); send_ok(cfd,out); return; }
    if(strcmp(method,"apps.launch")==0){ char id[64]; jstr(pbuf,"app_id",id,sizeof(id)); int ai=find_app(id); if(ai<0){ send_err(cfd,"App not installed"); return; } push_recent(id); char out[256]; snprintf(out,sizeof(out),"{\"id\":\"%s\",\"name\":\"%s\"}",APP_IDS[ai],APP_NAMES[ai]); send_ok(cfd,out); return; }
    if(strcmp(method,"apps.recent")==0){ char out[2048]; size_t off=0; off+=snprintf(out+off,sizeof(out)-off,"["); for(int i=0;i<recent_count;i++){ int ai=find_app(recent_apps[i]); if(ai<0) continue; off+=snprintf(out+off,sizeof(out)-off,"%s{\"id\":\"%s\",\"name\":\"%s\"}", i?",":"",APP_IDS[ai],APP_NAMES[ai]); } snprintf(out+off,sizeof(out)-off,"]"); send_ok(cfd,out); return; }
    if(strcmp(method,"apps.close")==0){ char id[64]; jstr(pbuf,"app_id",id,sizeof(id)); int keep=0; for(int i=0;i<recent_count;i++) if(strcmp(recent_apps[i],id)!=0) scopy(recent_apps[keep++],sizeof(recent_apps[0]),recent_apps[i]); recent_count=keep; send_ok(cfd,"true"); return; }
    send_err(cfd,"Unknown method");
}

int main(int argc,char**argv){
    const char *sock="/run/vodaui/vodaui.sock"; const char *data="/var/lib/vodaui";
    for(int i=1;i<argc;i++){ if(strcmp(argv[i],"--socket")==0 && i+1<argc) sock=argv[++i]; else if(strcmp(argv[i],"--data-dir")==0 && i+1<argc) data=argv[++i]; }
    signal(SIGTERM,on_sig); signal(SIGINT,on_sig); signal(SIGPIPE,SIG_IGN);
    { char mk[600]; snprintf(mk,sizeof(mk),"mkdir -p '%s'",data); int rc=system(mk); (void)rc; } load_settings(data);
    char sockdir[512]; scopy(sockdir,sizeof(sockdir),sock); char *sl=strrchr(sockdir,'/'); if(sl){ *sl=0; char cmd[600]; snprintf(cmd,sizeof(cmd),"mkdir -p '%s'",sockdir); int rc=system(cmd); (void)rc; }
    unlink(sock);
    int sfd=socket(AF_UNIX,SOCK_STREAM,0); if(sfd<0){perror("socket"); return 1;}
    struct sockaddr_un addr; memset(&addr,0,sizeof(addr)); addr.sun_family=AF_UNIX; snprintf(addr.sun_path,sizeof(addr.sun_path),"%s",sock);
    if(bind(sfd,(struct sockaddr*)&addr,sizeof(addr))<0){perror("bind"); return 1;}
    chmod(sock,0600); listen(sfd,16);
    fprintf(stdout,"{\"status\":\"listening\",\"socket\":\"%s\"}\n",sock); fflush(stdout);
    while(!g_stop){
        fd_set rfds; FD_ZERO(&rfds); FD_SET(sfd,&rfds); struct timeval tv={1,0};
        int r=select(sfd+1,&rfds,NULL,NULL,&tv); if(r<=0) continue;
        int cfd=accept(sfd,NULL,NULL); if(cfd<0) continue;
        char buf[4096]; ssize_t n=read(cfd,buf,sizeof(buf)-1); if(n>0){ buf[n]=0; handle(cfd,buf,data);} close(cfd);
    }
    close(sfd); unlink(sock); return 0;
}
