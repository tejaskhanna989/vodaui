/* VodaUI launcher - stock-firmware userspace process launcher (no firmware modification).
 * Intended to be built as static ARMv6K binary and deployed manually only with explicit authorization.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/stat.h>

static int exists_exec(const char *p){ struct stat st; return stat(p,&st)==0 && (st.st_mode & S_IXUSR); }

int main(int argc, char **argv){
    const char *base = ".";
    const char *sock = "/tmp/vodaui.sock";
    const char *data = "/tmp/vodaui-data";
    for(int i=1;i<argc;i++){
        if(strcmp(argv[i],"--base")==0 && i+1<argc) base=argv[++i];
        else if(strcmp(argv[i],"--socket")==0 && i+1<argc) sock=argv[++i];
        else if(strcmp(argv[i],"--data-dir")==0 && i+1<argc) data=argv[++i];
    }
    char serviced[1024], ipc[1024], smoke[1024], cmd[2048];
    snprintf(serviced,sizeof(serviced),"%s/vodaui-serviced",base);
    snprintf(ipc,sizeof(ipc),"%s/vodaui-ipc",base);
    snprintf(smoke,sizeof(smoke),"%s/vodaui-shell-smoke",base);

    printf("VODAUI_LAUNCHER_START\n");
    printf("base=%s\n",base);
    printf("socket=%s\n",sock);
    printf("data_dir=%s\n",data);

    if(!exists_exec(serviced)) { printf("MISSING:%s\n", serviced); return 2; }
    printf("FOUND_SERVICED\n");
    if(exists_exec(ipc)) printf("FOUND_IPC\n");
    if(exists_exec(smoke)) printf("FOUND_SHELL_SMOKE\n");

    snprintf(cmd,sizeof(cmd),"mkdir -p '%s' '%s'", data, "/tmp");
    system(cmd);

    snprintf(cmd,sizeof(cmd),"'%s' --socket '%s' --data-dir '%s' >/tmp/vodaui-serviced.log 2>&1 & echo $!", serviced, sock, data);
    printf("LAUNCH_SERVICED\n");
    int rc = system(cmd);
    if(rc != 0) { printf("LAUNCH_FAILED\n"); return 3; }
    printf("VODAUI_LAUNCHER_READY\n");
    return 0;
}
