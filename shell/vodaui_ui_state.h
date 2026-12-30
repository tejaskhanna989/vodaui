#ifndef VODAUI_UI_STATE_H
#define VODAUI_UI_STATE_H
typedef struct {
    int screen_on;
    int show_power;
    int page; /* 0 dashboard 1 settings 2 apps */
    char volume[16];
    char theme[16];
    char status[128];
} VodauiUiState;

static inline void vodaui_ui_state_init(VodauiUiState *s){
    s->screen_on=1; s->show_power=0; s->page=0;
    s->volume[0]='6'; s->volume[1]='0'; s->volume[2]=0;
    s->theme[0]='l';s->theme[1]='i';s->theme[2]='g';s->theme[3]='h';s->theme[4]='t';s->theme[5]=0;
    s->status[0]=0;
}
/* returns action name for a key, or NULL. caller performs action via IPC. */
static inline const char *vodaui_ui_key_action(const VodauiUiState *s, int key){
    /* keys: 'q'=quit,'1'..'3'=pages,'p'=power,'s'=screen,'u'=volup,'d'=voldown,'g'=gallery */
    if(key=='q') return "quit";
    if(key=='1') return "page_dashboard";
    if(key=='2') return "page_settings";
    if(key=='3') return "page_apps";
    if(key=='p') return "toggle_power_menu";
    if(key=='s') return "toggle_screen";
    if(s->screen_on==0) return NULL;
    if(key=='u') return "volume_up";
    if(key=='d') return "volume_down";
    if(key=='g') return "open_gallery";
    if(s->show_power){
        if(key=='l') return "power_sleep";
        if(key=='r') return "power_restart";
        if(key=='o') return "power_off";
        if(key=='c') return "power_cancel";
    }
    return NULL;
}
#endif
