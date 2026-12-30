#include <SDL2/SDL.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/stat.h>

static int file_exists(const char *p){ struct stat st; return stat(p,&st)==0; }
static void run_cmd(const char *cmd){ if(system(cmd)==-1) perror("system"); }

static void fill(SDL_Renderer *r,int x,int y,int w,int h,SDL_Color c){ SDL_Rect rc={x,y,w,h}; SDL_SetRenderDrawColor(r,c.r,c.g,c.b,c.a); SDL_RenderFillRect(r,&rc); }

int main(int argc,char**argv){
    const char *pkg=""; for(int i=1;i<argc;i++){ if(strcmp(argv[i],"--package")==0 && i+1<argc) pkg=argv[++i]; }
    if(SDL_Init(SDL_INIT_VIDEO)<0){ fprintf(stderr,"SDL_Init: %s\n", SDL_GetError()); return 1; }
    SDL_Window *w=SDL_CreateWindow("VodaUI Desktop",SDL_WINDOWPOS_CENTERED,SDL_WINDOWPOS_CENTERED,1024,768,SDL_WINDOW_SHOWN);
    SDL_Renderer *r=SDL_CreateRenderer(w,-1,SDL_RENDERER_SOFTWARE);
    int running=1; char status[256]="VodaUI Desktop Ready";
    while(running){
        SDL_Event e; while(SDL_PollEvent(&e)){
            if(e.type==SDL_QUIT) running=0;
            if(e.type==SDL_MOUSEBUTTONDOWN){
                int x=e.button.x,y=e.button.y;
                if(x>=40&&x<=220&&y>=100&&y<=160){ snprintf(status,sizeof(status),"Opened VFiles"); }
                if(x>=40&&x<=220&&y>=180&&y<=240){ snprintf(status,sizeof(status),"Opened VSettings"); }
                if(x>=40&&x<=220&&y>=260&&y<=320){ snprintf(status,sizeof(status),"Opened VTerminal"); }
                if(x>=40&&x<=220&&y>=340&&y<=400){ snprintf(status,sizeof(status),"Opened VMonitor"); }
                if(x>=40&&x<=220&&y>=420&&y<=480){ if(file_exists("/usr/share/vodaui/test.vpkg")) snprintf(status,sizeof(status),"Selected test.vpkg"); else snprintf(status,sizeof(status),"No test.vpkg"); }
                if(x>=260&&x<=460&&y>=420&&y<=480 && file_exists("/usr/share/vodaui/test.vpkg")){
                    run_cmd("python3 -m vodapkg app --install /usr/share/vodaui/test.vpkg --allow-unsigned >/var/log/vodaui/install.log 2>&1 && echo INSTALLED > /var/log/vodaui/install.status || echo FAILED > /var/log/vodaui/install.status");
                    if(file_exists("/var/log/vodaui/install.status")){
                        FILE *f=fopen("/var/log/vodaui/install.status","r"); if(f){ fgets(status,sizeof(status),f); fclose(f);} }
                }
            }
        }
        fill(r,0,0,1024,768,(SDL_Color){30,40,60,255});
        fill(r,0,728,1024,40,(SDL_Color){20,20,24,255});
        fill(r,40,100,180,60,(SDL_Color){70,90,130,255});
        fill(r,40,180,180,60,(SDL_Color){70,90,130,255});
        fill(r,40,260,180,60,(SDL_Color){70,90,130,255});
        fill(r,40,340,180,60,(SDL_Color){70,90,130,255});
        fill(r,40,420,180,60,(SDL_Color){90,120,90,255});
        fill(r,260,420,200,60,(SDL_Color){120,90,60,255});
        /* status bar text rendered as simple marker line */
        if(strstr(status,"INSTALLED")) fill(r,10,735,200,20,(SDL_Color){40,160,60,255});
        SDL_RenderPresent(r);
        SDL_Delay(16);
        if(pkg && pkg[0]) { /* auto-open package mode */ }
    }
    SDL_DestroyRenderer(r); SDL_DestroyWindow(w); SDL_Quit();
    return 0;
}
