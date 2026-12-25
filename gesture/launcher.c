// The program inside Gesture.app. It runs Python within the app itself, so that macOS
// asks for permissions in Gesture's own name. The code it runs is kept outside the app,
// so updating the code does not reset those permissions.

#include <CoreFoundation/CoreFoundation.h>
#include <dlfcn.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

static int fail(const char *reason) {
    fprintf(stderr, "%s\n", reason);
    CFUserNotificationDisplayAlert(
        0, kCFUserNotificationStopAlertLevel, NULL, NULL, NULL, CFSTR("Gesture could not start"),
        CFSTR("Install it again by running this in the project folder:\n\n"
              "uv run python -m gesture.install"),
        NULL, NULL, NULL, NULL);
    return 1;
}

int main(void) {
    const char *home = getenv("HOME");
    char runtime[PATH_MAX], path[2 * PATH_MAX + 64];
    if (!home) return fail("HOME is not set.");
    snprintf(runtime, sizeof runtime, "%s/Library/Application Support/Gesture/runtime", home);

    snprintf(path, sizeof path, "%s/Library/Logs/Gesture.log", home);
    if (freopen(path, "w", stderr)) {
        setvbuf(stderr, NULL, _IOLBF, 0);
        dup2(fileno(stderr), fileno(stdout));
    }

    snprintf(path, sizeof path, "%s:%s/packages", runtime, runtime);
    setenv("PYTHONPATH", path, 1);
    snprintf(path, sizeof path, "%s/python", runtime);
    setenv("PYTHONHOME", path, 1);
    setenv("PYTHONSAFEPATH", "1", 1);
    setenv("PYTHONNOUSERSITE", "1", 1);

    snprintf(path, sizeof path, "%s/python/lib/libpython3.12.dylib", runtime);
    void *python = dlopen(path, RTLD_NOW | RTLD_GLOBAL);
    if (!python) return fail(dlerror());
    int (*run)(int, char **) = (int (*)(int, char **))dlsym(python, "Py_BytesMain");
    if (!run) return fail("This Python cannot be run inside an app.");
    char *arguments[] = {"Gesture", "-m", "gesture", NULL};
    return run(3, arguments);
}
