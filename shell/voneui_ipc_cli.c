#include "ipc.h"
int main(int argc, char **argv){
    if(argc < 4){ fprintf(stderr,"usage: %s <socket> <method> <params_json>\n", argv[0]); return 2; }
    char out[4096];
    if(voneui_ipc_call(argv[1], argv[2], argv[3], out, sizeof(out))!=0){ fprintf(stderr,"ipc error\n"); return 1; }
    printf("%s", out);
    return voneui_ipc_ok(out)?0:1;
}
