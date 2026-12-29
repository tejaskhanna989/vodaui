from system.services.apps import AppManifest

BUILTIN_APPS = [
    AppManifest("com.voneui.vallery", "Vallery", "camera", "apps.vallery", "Camera capture and camera settings.", ["camera", "storage"]),
    AppManifest("com.voneui.vettings", "Vettings", "settings", "apps.vettings", "System settings.", ["system"]),
    AppManifest("com.voneui.vontrol", "Vontrol Center", "toggles", "apps.vontrol", "Quick settings and status.", ["system"]),
    AppManifest("com.voneui.view", "View", "gallery", "apps.view", "Photo gallery and media viewer.", ["storage"]),
    AppManifest("com.voneui.vudio", "Vudio", "music", "apps.vudio", "Audio player.", ["storage", "audio"]),
    AppManifest("com.voneui.viles", "Viles", "files", "apps.viles", "File manager.", ["storage"]),
    AppManifest("com.voneui.votes", "Votes", "mic", "apps.votes", "Voice recorder.", ["microphone", "storage"]),
    AppManifest("com.voneui.valendar", "Valendar", "calendar", "apps.valendar", "Calendar and events.", ["storage"]),
    AppManifest("com.voneui.vath", "Vath", "calculator", "apps.vath", "Calculator.", []),
    AppManifest("com.voneui.vext", "Vext", "notes", "apps.vext", "Notes.", ["storage"]),
    AppManifest("com.voneui.vransfer", "Vransfer", "transfer", "apps.vransfer", "File transfer and USB status.", ["usb", "storage"]),
    AppManifest("com.voneui.vonitor", "Vonitor", "monitor", "apps.vonitor", "System monitor and diagnostics.", ["system"]),
]
