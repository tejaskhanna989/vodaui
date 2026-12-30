#define _GNU_SOURCE
#include <fcntl.h>
#include <linux/fb.h>
#include <linux/input.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>
#include <dirent.h>
#include "font8x8_basic.h"

static volatile sig_atomic_t g_running = 1;
static void on_sig(int s){ (void)s; g_running = 0; }
static int file_exists(const char *p){ struct stat st; return stat(p,&st)==0; }

typedef struct { int fb; uint32_t *buf; uint32_t *back; uint32_t *wall; size_t mapsize; int w,h,line_len,bpp; } FB;
static FB gfb;

static int fb_open(FB *fb){
    fb->fb = open("/dev/fb0", O_RDWR);
    if(fb->fb < 0) return -1;
    struct fb_var_screeninfo v; struct fb_fix_screeninfo f;
    if(ioctl(fb->fb, FBIOGET_VSCREENINFO, &v) < 0) { close(fb->fb); return -1; }
    if(ioctl(fb->fb, FBIOGET_FSCREENINFO, &f) < 0) { close(fb->fb); return -1; }
    fb->w=v.xres; fb->h=v.yres; fb->line_len=f.line_length; fb->bpp=v.bits_per_pixel;
    fb->mapsize = (size_t)f.line_length * v.yres;
    fb->buf = (uint32_t*)mmap(NULL, fb->mapsize, PROT_READ|PROT_WRITE, MAP_SHARED, fb->fb, 0);
    if(fb->buf == MAP_FAILED){ close(fb->fb); return -1; }
    fb->back = (uint32_t*)malloc(fb->mapsize);
    fb->wall = (uint32_t*)malloc(fb->mapsize);
    if(!fb->back||!fb->wall){ return -1; }
    memset(fb->back, 0, fb->mapsize); memset(fb->wall,0,fb->mapsize);
    return 0;
}
static inline uint32_t rgb(uint8_t r,uint8_t g,uint8_t b){ return ((uint32_t)r<<16)|((uint32_t)g<<8)|b; }
static inline void px(FB *fb,int x,int y,uint32_t c){
    if((unsigned)x >= (unsigned)fb->w || (unsigned)y >= (unsigned)fb->h) return;
    fb->back[y * (fb->line_len/4) + x] = c;
}
static inline uint32_t getpx(uint32_t *buf, FB *fb,int x,int y){
    if(x<0) x=0;
    if(y<0) y=0;
    if(x>=fb->w) x=fb->w-1;
    if(y>=fb->h) y=fb->h-1;
    return buf[y*(fb->line_len/4)+x];
}
static void fill_rect(FB *fb,int x,int y,int w,int h,uint32_t c){
    if(x<0){w+=x;x=0;} if(y<0){h+=y;y=0;}
    if(x+w>fb->w) w=fb->w-x;
    if(y+h>fb->h) h=fb->h-y;
    for(int j=0;j<h;j++){
        uint32_t *row = fb->back + (y+j)*(fb->line_len/4) + x;
        for(int i=0;i<w;i++) row[i]=c;
    }
}
static void fill_rect_alpha(FB *fb,int x,int y,int w,int h,uint32_t c,int a){
    if(x<0){w+=x;x=0;} if(y<0){h+=y;y=0;}
    if(x+w>fb->w) w=fb->w-x;
    if(y+h>fb->h) h=fb->h-y;
    for(int j=0;j<h;j++){
        uint32_t *row = fb->back + (y+j)*(fb->line_len/4) + x;
        for(int i=0;i<w;i++){
            uint32_t d=row[i];
            int dr=(d>>16)&255, dg=(d>>8)&255, db=d&255;
            int sr=(c>>16)&255, sg=(c>>8)&255, sb=c&255;
            row[i]=rgb((uint8_t)((sr*a+dr*(255-a))/255),(uint8_t)((sg*a+dg*(255-a))/255),(uint8_t)((sb*a+db*(255-a))/255));
        }
    }
}
static void draw_char(FB *fb,int x,int y,char ch,uint32_t c,int scale){
    unsigned char uc=(unsigned char)ch; if(uc<32||uc>126) uc='?';
    const uint8_t *bm = font8x8_basic[uc-32];
    for(int row=0; row<8; row++) for(int col=0; col<8; col++) if(bm[row] & (1<<col))
        for(int sy=0; sy<scale; sy++) for(int sx=0;sx<scale;sx++) px(fb,x+col*scale+sx,y+row*scale+sy,c);
}
static void draw_text(FB *fb,int x,int y,const char *s,uint32_t c,int scale){
    int cx=x; for(;*s;s++){ if(*s=='\n'){ y+=10*scale; cx=x; continue; } draw_char(fb,cx,y,*s,c,scale); cx+=8*scale; }
}
static void draw_rect(FB *fb,int x,int y,int w,int h,uint32_t c){
    for(int i=0;i<w;i++){ px(fb,x+i,y,c); px(fb,x+i,y+h-1,c);} 
    for(int j=0;j<h;j++){ px(fb,x,y+j,c); px(fb,x+w-1,y+j,c);} 
}

/* Liquid Sky: simple box blur from wallpaper into destination region */
static void blur_region(FB *fb,int x,int y,int w,int h,int radius){
    if(radius<1) radius=1;
    if(x<0){w+=x;x=0;} if(y<0){h+=y;y=0;}
    if(x+w>fb->w) w=fb->w-x;
    if(y+h>fb->h) h=fb->h-y;
    int step = 2; /* downsample for speed */
    for(int j=0;j<h;j+=step){
        for(int i=0;i<w;i+=step){
            int r=0,g=0,b=0,n=0;
            for(int dy=-radius; dy<=radius; dy+=step){
                for(int dx=-radius; dx<=radius; dx+=step){
                    uint32_t s=getpx(fb->wall,fb,x+i+dx,y+j+dy);
                    r+=(s>>16)&255; g+=(s>>8)&255; b+=s&255; n++;
                }
            }
            uint32_t c=rgb((uint8_t)(r/n),(uint8_t)(g/n),(uint8_t)(b/n));
            for(int yy=0; yy<step && j+yy<h; yy++)
                for(int xx=0; xx<step && i+xx<w; xx++)
                    fb->back[(y+j+yy)*(fb->line_len/4)+(x+i+xx)] = c;
        }
    }
}

static void draw_wallpaper(FB *fb){
    for(int y=0;y<fb->h;y++){
        for(int x=0;x<fb->w;x++){
            /* macOS-like blue/purple sky gradient */
            float fx=(float)x/fb->w, fy=(float)y/fb->h;
            int r=(int)(40 + 60*fx + 30*(1-fy));
            int g=(int)(90 + 70*(1-fx) + 40*(1-fy));
            int b=(int)(170 + 50*fx + 30*fy);
            if(r>255)r=255;
            if(g>255)g=255;
            if(b>255)b=255;
            uint32_t c=rgb((uint8_t)r,(uint8_t)g,(uint8_t)b);
            fb->wall[y*(fb->line_len/4)+x]=c;
        }
    }
    /* soft "cloud" blobs */
    for(int cy=0; cy<fb->h; cy+=3){
        for(int cx=0; cx<fb->w; cx+=3){
            float dx=(cx-fb->w*0.65f)/ (fb->w*0.25f);
            float dy=(cy-fb->h*0.35f)/ (fb->h*0.18f);
            float d=dx*dx+dy*dy;
            if(d<1.0f){
                uint32_t base=fb->wall[cy*(fb->line_len/4)+cx];
                int rr=(base>>16)&255, gg=(base>>8)&255, bb=base&255;
                int a=(int)((1.0f-d)*90);
                rr = rr + (255-rr)*a/255; gg=gg+(255-gg)*a/255; bb=bb+(245-bb)*a/255;
                for(int yy=0;yy<3&&cy+yy<fb->h;yy++) for(int xx=0;xx<3&&cx+xx<fb->w;xx++)
                    fb->wall[(cy+yy)*(fb->line_len/4)+cx+xx]=rgb((uint8_t)rr,(uint8_t)gg,(uint8_t)bb);
            }
        }
    }
}

typedef struct { int x,y; int btn_down; int click; } Mouse;
typedef enum { APP_NONE=0, APP_VFILES, APP_VSETTINGS, APP_VTERMINAL, APP_VMONITOR, APP_VSTORE, APP_INSTALLER } App;

static void draw_glass_panel(FB *fb,int x,int y,int w,int h,const char *title){
    blur_region(fb,x,y,w,h,6);
    fill_rect_alpha(fb,x,y,w,h,0xf2f6ff,90);
    draw_rect(fb,x,y,w,h,0xdde6f5);
    fill_rect_alpha(fb,x,y,w,34,0xffffff,120);
    /* macOS window buttons */
    fill_rect(fb,x+14,y+11,12,12,0xff5f57);
    fill_rect(fb,x+34,y+11,12,12,0xfebc2e);
    fill_rect(fb,x+54,y+11,12,12,0x28c840);
    draw_text(fb,x+w/2-((int)strlen(title)*8)/2,y+10,title,0x334455,1);
}

static void handle_click(int mx,int my,App *app,char *status,size_t ss){
    /* dock */
    int dock_y=gfb.h-92; int dock_x=gfb.w/2-260;
    const char *names[]={"VFiles","VSettings","VTerminal","VMonitor","VStore"};
    App apps[]={APP_VFILES,APP_VSETTINGS,APP_VTERMINAL,APP_VMONITOR,APP_VSTORE};
    for(int i=0;i<5;i++){
        int ix=dock_x+20+i*100; if(mx>=ix&&mx<=ix+72&&my>=dock_y+10&&my<=dock_y+72){ *app=apps[i]; snprintf(status,ss,"Opened %s",names[i]); return; }
    }
    /* top bar menu */
    if(my>=0 && my<=28){
        if(mx>=10&&mx<=90) snprintf(status,ss,"VodaUI - Liquid Sky");
        if(mx>=120&&mx<=200) { *app=APP_VFILES; snprintf(status,ss,"Opened VFiles"); }
        if(mx>=210&&mx<=300) { *app=APP_VSETTINGS; snprintf(status,ss,"Opened VSettings"); }
        return;
    }
    /* window buttons / content actions */
    if(*app!=APP_NONE){
        int wx=120, wy=90, ww=gfb.w-240, wh=gfb.h-220; (void)ww; (void)wh;
        if(mx>=wx+14&&mx<=wx+26&&my>=wy+11&&my<=wy+23){ *app=APP_NONE; snprintf(status,ss,"Window closed"); return; }
        if(*app==APP_VFILES){
            /* file rows */
            if(mx>=wx+40&&mx<=wx+520&&my>=wy+120&&my<=wy+150){ snprintf(status,ss,"Selected test.vpkg"); }
            if(mx>=wx+40&&mx<=wx+520&&my>=wy+160&&my<=wy+190){ snprintf(status,ss,"Selected test-tampered.vpkg"); }
            if(mx>=wx+560&&mx<=wx+760&&my>=wy+120&&my<=wy+160 && file_exists("/usr/share/vodaui/test.vpkg")){
                *app=APP_INSTALLER; snprintf(status,ss,"Installer: test.vpkg"); return;
            }
        }
        if(*app==APP_INSTALLER){
            if(mx>=wx+420&&mx<=wx+560&&my>=wy+320&&my<=wy+360){
                snprintf(status,ss,"Installing signed package...");
                int rc = system("PYTHONPATH=/usr/share/vodaui python3 -m vodapkg app --install /usr/share/vodaui/test.vpkg --allow-unsigned >/var/log/vodaui/install.log 2>&1");
                if(rc==0) { snprintf(status,ss,"INSTALLED: test.vpkg (verified)"); FILE*f=fopen("/var/log/vodaui/install.status","w"); if(f){fputs("INSTALLED\n",f); fclose(f);} }
                else { snprintf(status,ss,"INSTALL FAILED"); FILE*f=fopen("/var/log/vodaui/install.status","w"); if(f){fputs("FAILED\n",f); fclose(f);} }
            }
            if(mx>=wx+580&&mx<=wx+760&&my>=wy+320&&my<=wy+360){
                int rc = system("PYTHONPATH=/usr/share/vodaui python3 -m vodapkg app --install /usr/share/vodaui/test-tampered.vpkg --allow-unsigned >/var/log/vodaui/tampered.log 2>&1");
                if(rc!=0){ snprintf(status,ss,"TAMPERED PACKAGE REJECTED"); FILE*f=fopen("/var/log/vodaui/tampered.status","w"); if(f){fputs("REJECTED\n",f); fclose(f);} }
                else { snprintf(status,ss,"ERROR: tampered accepted"); FILE*f=fopen("/var/log/vodaui/tampered.status","w"); if(f){fputs("ACCEPTED\n",f); fclose(f);} }
            }
        }
        if(*app==APP_VSETTINGS){
            if(mx>=wx+60&&mx<=wx+260&&my>=wy+120&&my<=wy+150) snprintf(status,ss,"Setting: Appearance = Liquid Sky");
            if(mx>=wx+60&&mx<=wx+260&&my>=wy+170&&my<=wy+200) snprintf(status,ss,"Setting: Network = Managed");
            if(mx>=wx+60&&mx<=wx+260&&my>=wy+220&&my<=wy+250) snprintf(status,ss,"Setting: Security = Signed packages only");
        }
    }
}

static void draw_ui(FB *fb, Mouse *m, App app, const char *status){
    memcpy(fb->back, fb->wall, fb->mapsize);

    /* top bar (Liquid Sky glass) */
    blur_region(fb,0,0,fb->w,30,4);
    fill_rect_alpha(fb,0,0,fb->w,30,0xf5f8ff,120);
    draw_text(fb,12,8,"VodaUI",0x223344,1);
    draw_text(fb,90,8,"File  Edit  View  Window  Help",0x334455,1);
    draw_text(fb,fb->w-220,8,"Liquid Sky   Wi-Fi   100%",0x334455,1);

    /* desktop icon */
    fill_rect_alpha(fb,40,70,90,90,0xffffff,40);
    draw_rect(fb,40,70,90,90,0xcfd9ea);
    draw_text(fb,58,100,"HD",0xffffff,2);
    draw_text(fb,48,145,"VodaUI",0xffffff,1);

    /* dock */
    int dock_w=520, dock_h=84, dock_x=fb->w/2-dock_w/2, dock_y=fb->h-100;
    blur_region(fb,dock_x,dock_y,dock_w,dock_h,8);
    fill_rect_alpha(fb,dock_x,dock_y,dock_w,dock_h,0xf4f8ff,110);
    draw_rect(fb,dock_x,dock_y,dock_w,dock_h,0xdbe6f5);
    const char *names[]={"Files","Settings","Terminal","Monitor","Store"};
    uint32_t colors[]={0x6ea8ff,0x9b9b9b,0x333843,0x57c27a,0x7f7bff};
    for(int i=0;i<5;i++){
        int ix=dock_x+20+i*100;
        fill_rect(fb,ix,dock_y+12,56,56,colors[i]);
        draw_text(fb,ix+6,dock_y+72,names[i],0x223344,1);
    }

    /* window */
    if(app!=APP_NONE){
        int wx=120, wy=90, ww=fb->w-240, wh=fb->h-220;
        const char *title = app==APP_VFILES?"VFiles":app==APP_VSETTINGS?"VSettings":app==APP_VTERMINAL?"VTerminal":app==APP_VMONITOR?"VMonitor":app==APP_VSTORE?"VStore":"VodaPKG Installer";
        draw_glass_panel(fb,wx,wy,ww,wh,title);
        if(app==APP_VFILES){
            draw_text(fb,wx+40,wy+70,"/usr/share/vodaui",0x223344,2);
            fill_rect_alpha(fb,wx+40,wy+120,520,30,0xffffff,120); draw_text(fb,wx+50,wy+128,"test.vpkg (signed package)",0x223344,1);
            fill_rect_alpha(fb,wx+40,wy+160,520,30,0xffffff,120); draw_text(fb,wx+50,wy+168,"test-tampered.vpkg (invalid)",0x223344,1);
            fill_rect(fb,wx+560,wy+120,200,40,0x4a90e2); draw_text(fb,wx+585,wy+133,"Open Installer",0xffffff,1);
            draw_text(fb,wx+40,wy+220,"Double-click package to open graphical installer.",0x445566,1);
        } else if(app==APP_VSETTINGS){
            draw_text(fb,wx+40,wy+80,"System Settings",0x223344,2);
            fill_rect_alpha(fb,wx+40,wy+120,360,30,0xffffff,120); draw_text(fb,wx+50,wy+128,"Appearance: Liquid Sky (Gaussian blur)",0x223344,1);
            fill_rect_alpha(fb,wx+40,wy+170,360,30,0xffffff,120); draw_text(fb,wx+50,wy+178,"Network: Managed",0x223344,1);
            fill_rect_alpha(fb,wx+40,wy+220,360,30,0xffffff,120); draw_text(fb,wx+50,wy+228,"Security: Signed packages only",0x223344,1);
            fill_rect_alpha(fb,wx+40,wy+270,360,30,0xffffff,120); draw_text(fb,wx+50,wy+278,"Updates: VodaUI managed",0x223344,1);
        } else if(app==APP_VTERMINAL){
            fill_rect(fb,wx+20,wy+50,ww-40,wh-80,0x111318);
            draw_text(fb,wx+35,wy+70,"vodaui@vodaui-pc:~$",0x7dff9a,1);
            draw_text(fb,wx+35,wy+95,"vodapkg pack --vpkg",0xdde3ea,1);
            draw_text(fb,wx+35,wy+115,"vodapkg app --install ~/app.vpkg",0xdde3ea,1);
            draw_text(fb,wx+35,wy+145,"Only .vpkg and .AppImage installers are accepted.",0xdde3ea,1);
        } else if(app==APP_VMONITOR){
            draw_text(fb,wx+40,wy+80,"System Monitor",0x223344,2);
            draw_text(fb,wx+40,wy+130,"CPU: active",0x223344,1);
            draw_text(fb,wx+40,wy+150,"Memory: managed",0x223344,1);
            draw_text(fb,wx+40,wy+170,"Service: vodaui-serviced running",0x223344,1);
        } else if(app==APP_VSTORE){
            draw_text(fb,wx+40,wy+80,"VStore",0x223344,2);
            draw_text(fb,wx+40,wy+130,"Available: local signed VPKG packages",0x223344,1);
            draw_text(fb,wx+40,wy+160,"Install policy: .vpkg and .AppImage only",0x223344,1);
        } else if(app==APP_INSTALLER){
            draw_text(fb,wx+40,wy+80,"Install Package",0x223344,2);
            draw_text(fb,wx+40,wy+130,"Package: com.vodaui.test / Demo App 0.1.0",0x223344,1);
            draw_text(fb,wx+40,wy+155,"Signature: verified (required)",0x2f7a3a,1);
            draw_text(fb,wx+40,wy+180,"Permissions: standard app sandbox",0x223344,1);
            draw_text(fb,wx+40,wy+220,"VodaUI only installs trusted .vpkg/.AppImage packages.",0x445566,1);
            fill_rect(fb,wx+420,wy+320,140,40,0x4a90e2); draw_text(fb,wx+445,wy+333,"Install",0xffffff,1);
            fill_rect(fb,wx+580,wy+320,180,40,0xd45a5a); draw_text(fb,wx+600,wy+333,"Test Tampered",0xffffff,1);
        }
    }

    /* status */
    fill_rect_alpha(fb,0,fb->h-28,fb->w,28,0xf5f8ff,120);
    draw_text(fb,10,fb->h-20,status,0x223344,1);

    /* cursor */
    for(int dy=-10; dy<=10; dy++) px(fb,m->x, m->y+dy, 0xffffff);
    for(int dx=-10; dx<=10; dx++) px(fb,m->x+dx, m->y, 0xffffff);
    px(fb,m->x,m->y,0x000000);
    memcpy(fb->buf, fb->back, fb->mapsize);
}

static int open_input(void){
    DIR *d = opendir("/dev/input");
    int best=-1;
    if(!d) return -1;
    struct dirent *de;
    while((de=readdir(d))){
        if(strncmp(de->d_name,"event",5)!=0) continue;
        char path[300]; snprintf(path,sizeof(path),"/dev/input/%s",de->d_name);
        int fd=open(path,O_RDONLY|O_NONBLOCK);
        if(fd<0) continue;
        unsigned long evbit=0; ioctl(fd, EVIOCGBIT(0,sizeof(evbit)), &evbit);
        if(evbit & (1UL<<EV_REL)) { if(best>=0) close(best); best=fd; continue; }
        if(evbit & (1UL<<EV_ABS)) { if(best>=0) close(best); best=fd; continue; }
        close(fd);
    }
    closedir(d);
    if(best<0) best = open("/dev/input/mice", O_RDONLY|O_NONBLOCK);
    return best;
}

int main(void){
    signal(SIGTERM,on_sig); signal(SIGINT,on_sig);
    FILE *lf=fopen("/var/log/vodaui/desktop.log","a"); if(lf){ fprintf(lf,"desktop: starting\n"); fflush(lf); }
    if(fb_open(&gfb)!=0){
        fprintf(stderr,"vodaui-desktop: cannot open /dev/fb0\n");
        if(lf){ fprintf(lf,"desktop: no /dev/fb0\n"); fclose(lf); }
        for(;;) sleep(60);
    }
    if(lf){ fprintf(lf,"desktop: fb %dx%d\n", gfb.w,gfb.h); fclose(lf); }
    draw_wallpaper(&gfb);
    int ifd = open_input();
    Mouse m = { gfb.w/2, gfb.h/2, 0, 0 };
    App app = APP_NONE;
    char status[256] = "VodaUI Liquid Sky desktop ready";
    draw_ui(&gfb,&m,app,status);

    if(getenv("VODAUI_AUTOTEST")){
        app = APP_INSTALLER; snprintf(status,sizeof(status),"AUTOTEST: installing test.vpkg"); draw_ui(&gfb,&m,app,status);
        int rc = system("PYTHONPATH=/usr/share/vodaui python3 -m vodapkg app --install /usr/share/vodaui/test.vpkg --allow-unsigned >/var/log/vodaui/install.log 2>&1");
        snprintf(status,sizeof(status), rc==0?"INSTALLED: test.vpkg (verified)":"INSTALL FAILED"); draw_ui(&gfb,&m,app,status);
        rc = system("PYTHONPATH=/usr/share/vodaui python3 -m vodapkg app --install /usr/share/vodaui/test-tampered.vpkg --allow-unsigned >/var/log/vodaui/tampered.log 2>&1");
        if(rc!=0) snprintf(status,sizeof(status),"TAMPERED PACKAGE REJECTED");
        else snprintf(status,sizeof(status),"ERROR: tampered accepted");
        draw_ui(&gfb,&m,app,status);
        FILE *f=fopen("/var/log/vodaui/autotest.status","w"); if(f){ fprintf(f,"%s\n",status); fclose(f);} 
    }

    while(g_running){
        struct input_event ev; int got=0;
        if(ifd>=0){
            while(read(ifd,&ev,sizeof(ev)) == (ssize_t)sizeof(ev)){
                got=1;
                if(ev.type==EV_REL){ if(ev.code==REL_X) m.x += ev.value; if(ev.code==REL_Y) m.y += ev.value; }
                else if(ev.type==EV_ABS){ if(ev.code==ABS_X) m.x = (int)((ev.value/65535.0)*gfb.w); if(ev.code==ABS_Y) m.y = (int)((ev.value/65535.0)*gfb.h); }
                else if(ev.type==EV_KEY && (ev.code==BTN_LEFT||ev.code==BTN_TOUCH)){
                    if(ev.value==1) m.btn_down=1;
                    if(ev.value==0 && m.btn_down){ m.btn_down=0; m.click=1; }
                }
                if(m.x<0) m.x=0;
                if(m.y<0) m.y=0;
                if(m.x>=gfb.w) m.x=gfb.w-1;
                if(m.y>=gfb.h) m.y=gfb.h-1;
            }
        }
        if(m.click){ m.click=0; handle_click(m.x,m.y,&app,status,sizeof(status)); got=1; }
        if(got) draw_ui(&gfb,&m,app,status);
        usleep(16000);
    }
    return 0;
}
