#ifndef VODAUI_IPC_H
#define VODAUI_IPC_H
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <errno.h>

static int vodaui_ipc_call(const char *sock_path, const char *method, const char *params_json, char *out, size_t out_sz){
    if(!sock_path || !*sock_path) return -1;
    int fd = socket(AF_UNIX, SOCK_STREAM, 0);
    if(fd < 0) return -1;
    struct sockaddr_un addr; memset(&addr,0,sizeof(addr));
    addr.sun_family = AF_UNIX;
    size_t sl = strlen(sock_path); if(sl >= sizeof(addr.sun_path)) { close(fd); return -1; }
    memcpy(addr.sun_path, sock_path, sl + 1);
    if(connect(fd, (struct sockaddr*)&addr, sizeof(addr)) < 0){ close(fd); return -1; }
    char req[1024];
    if(!params_json || !*params_json) params_json = "{}";
    snprintf(req, sizeof(req), "{\"method\":\"%s\",\"params\":%s}\n", method, params_json);
    size_t len = strlen(req);
    if(write(fd, req, len) != (ssize_t)len){ close(fd); return -1; }
    size_t n=0; while(n+1 < out_sz){
        ssize_t r = read(fd, out+n, out_sz-1-n);
        if(r <= 0) break;
        n += (size_t)r;
        if(out[n-1]=='\n') break;
    }
    out[n]=0;
    close(fd);
    return (n>0)?0:-1;
}

static int vodaui_ipc_ok(const char *resp){
    if(!resp) return 0;
    return strstr(resp, "\"ok\":true") != NULL || strstr(resp, "\"ok\": true") != NULL;
}
#endif
