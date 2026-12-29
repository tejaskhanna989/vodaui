from system.services.apps import AppManifest

BUILTIN_APPS = [
    AppManifest("com.vodaui.vallery", "Vallery", "camera", "apps.vallery", "Camera capture and camera settings.", ["camera", "storage"]),
    AppManifest("com.vodaui.vettings", "Vettings", "settings", "apps.vettings", "System settings.", ["system"]),
    AppManifest("com.vodaui.vontrol", "Vontrol Center", "toggles", "apps.vontrol", "Quick settings and status.", ["system"]),
    AppManifest("com.vodaui.view", "View", "gallery", "apps.view", "Photo gallery and media viewer.", ["storage"]),
    AppManifest("com.vodaui.vudio", "Vudio", "music", "apps.vudio", "Audio player.", ["storage", "audio"]),
    AppManifest("com.vodaui.viles", "Viles", "files", "apps.viles", "File manager.", ["storage"]),
    AppManifest("com.vodaui.votes", "Votes", "mic", "apps.votes", "Voice recorder.", ["microphone", "storage"]),
    AppManifest("com.vodaui.valendar", "Valendar", "calendar", "apps.valendar", "Calendar and events.", ["storage"]),
    AppManifest("com.vodaui.vath", "Vath", "calculator", "apps.vath", "Calculator.", []),
    AppManifest("com.vodaui.vext", "Vext", "notes", "apps.vext", "Notes.", ["storage"]),
    AppManifest("com.vodaui.vransfer", "Vransfer", "transfer", "apps.vransfer", "File transfer and USB status.", ["usb", "storage"]),
    AppManifest("com.vodaui.vonitor", "Vonitor", "monitor", "apps.vonitor", "System monitor and diagnostics.", ["system"]),
]
