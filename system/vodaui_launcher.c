#define _GNU_SOURCE
/* VodaUI launcher - stock-firmware userspace process launcher (no firmware modification).
 * Designed to be invoked by an eventual stock init/app hook (unknown). Supports:
 *   --base DIR        runtime binary dir
 *   --socket PATH     daemon socket
 *   --data-dir DIR    data dir
 *   --check           only check binaries, do not start
 *   --smoke           after start, run vodaui-shell-smoke if present
 * No camera access, no firmware writes.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <time.h>

static int exists_exec(const char *p){ struct stat st; return stat(p,&st)==0 && (st.st_mode & S_IXUSR); }
static int exists_file(const char *p){ struct stat st; return stat(p,&st)==0 && S_ISREG(st.st_mode); }

static void join_path(char *out, size_t n, const char *base, const char *name){
    snprintf(out, n, "%s/%s", base, name);
}

int main(int argc, char **argv){
    const char *base = ".";
    const char *socket_path = "/tmp/vodaui.sock";
    const char *data_dir = "/tmp/vodaui-data";
    int check_only = 0;
    int smoke = 0;
    for(int i=1;i<argc;i++){
        if(strcmp(argv[i],"--base")==0 && i+1<argc) base=argv[++i];
        else if(strcmp(argv[i],"--socket")==0 && i+1<argc) socket_path=argv[++i];
        else if(strcmp(argv[i],"--data-dir")==0 && i+1<argc) data_dir=argv[++i];
        else if(strcmp(argv[i],"--check")==0) check_only=1;
        else if(strcmp(argv[i],"--smoke")==0) smoke=1;
    }
    char serviced[1024], ipc[1024], smokebin[1024], cmd[2048];
    join_path(serviced,sizeof(serviced),base,"vodaui-serviced");
    join_path(ipc,sizeof(ipc),base,"vodaui-ipc");
    join_path(smokebin,sizeof(smokebin),base,"vodaui-shell-smoke");

    printf("VODAUI_LAUNCHER_START\n");
    printf("base=%s\n",base);
    printf("socket=%s\n",socket_path);
    printf("data_dir=%s\n",data_dir);

    if(!exists_exec(serviced)){ printf("MISSING:vodaui-serviced\n"); return 2; }
    printf("FOUND_SERVICED\n");
    if(exists_exec(ipc)) printf("FOUND_IPC\n");
    if(exists_exec(smokebin)) printf("FOUND_SHELL_SMOKE\n");
    if(check_only){ printf("VODAUI_LAUNCHER_CHECK_OK\n"); return 0; }

    snprintf(cmd,sizeof(cmd),"mkdir -p '%s'", data_dir);
    if(system(cmd)!=0){ printf("MKDIR_FAILED\n"); return 3; }

    /* start serviced */
    snprintf(cmd,sizeof(cmd),"'%s' --socket '%s' --data-dir '%s' >/tmp/vodaui-serviced.log 2>&1 & echo PID=$!", serviced, socket_path, data_dir);
    printf("LAUNCH_SERVICED\n");
    int rc = system(cmd);
    if(rc != 0){ printf("LAUNCH_FAILED\n"); return 4; }

    /* wait for socket */
    for(int i=0;i<20;i++){
        if(exists_file(socket_path) || access(socket_path, F_OK)==0) { printf("SOCKET_READY\n"); break; }
        struct timespec ts; ts.tv_sec=0; ts.tv_nsec=200000000; nanosleep(&ts,NULL);
        if(i==19){ printf("SOCKET_TIMEOUT\n"); return 5; }
    }

    if(smoke && exists_exec(smokebin)){
        snprintf(cmd,sizeof(cmd),"'%s' --socket '%s'", smokebin, socket_path);
        printf("RUN_SMOKE\n");
        rc = system(cmd);
        if(rc != 0){ printf("SMOKE_FAILED\n"); return 6; }
        printf("SMOKE_OK\n");
    }
    printf("VODAUI_LAUNCHER_READY\n");
    return 0;
}
