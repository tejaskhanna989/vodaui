/* VodaUI stock-runtime probe (no camera writes, no firmware interaction).
 * Purpose: smallest reversible process to verify execution on stock Linux.
 * Prints deterministic markers and exits 0.
 */
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <sys/utsname.h>
#include <sys/stat.h>

int main(int argc, char **argv) {
    const char *base = ".";
    const char *socket_path = "/tmp/vodaui.sock";
    const char *data_dir = "/tmp/vodaui-data";
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--base") == 0 && i + 1 < argc) base = argv[++i];
        else if (strcmp(argv[i], "--socket") == 0 && i + 1 < argc) socket_path = argv[++i];
        else if (strcmp(argv[i], "--data-dir") == 0 && i + 1 < argc) data_dir = argv[++i];
    }
    printf("VODAUI_PROBE_OK\n");
    printf("argc=%d\n", argc);
    printf("base=%s\n", base);
    printf("socket=%s\n", socket_path);
    printf("data_dir=%s\n", data_dir);
    printf("pid=%ld\n", (long)getpid());
    printf("uid=%ld\n", (long)getuid());
    printf("euid=%ld\n", (long)geteuid());
    {
        struct utsname u;
        if (uname(&u) == 0) {
            printf("uname.sysname=%s\n", u.sysname);
            printf("uname.release=%s\n", u.release);
            printf("uname.machine=%s\n", u.machine);
        }
    }
    {
        struct stat st;
        printf("tmp.exists=%s\n", stat("/tmp", &st) == 0 ? "yes" : "no");
    }
    printf("VODAUI_PROBE_DONE\n");
    return 0;
}
