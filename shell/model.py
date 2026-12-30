from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any
from system.vodaui_core import SettingsStore, ButtonMapService, resolve_theme, DISPLAY_WIDTH, DISPLAY_HEIGHT, VERSION
from system.services.notifications import NotificationService
from system.services.power import PowerService
from system.services.apps import AppLifecycleService
from apps.catalog import BUILTIN_APPS
from apps.runtime import NotesApp, CalendarApp, CalculatorApp, FilesApp, GalleryApp, AudioApp, RecorderApp, CameraApp, TransferApp, MonitorApp
from pathlib import Path

SCREENS = ["lock", "home", "app_drawer", "notifications", "vontrol", "recent", "power", "app"]


class VodaUIShell:
    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.settings = SettingsStore(data_dir / "settings.json")
        self.buttons = ButtonMapService(self.settings)
        self.notifications = NotificationService()
        self.power = PowerService()
        self.apps = AppLifecycleService()
        for m in BUILTIN_APPS:
            self.apps.install_builtin(m)
        self.screen = "lock"
        self.current_app: str | None = None
        self.home_page = 0
        # app backends
        appdata = data_dir / "appdata"
        self.notes = NotesApp(appdata)
        self.calendar = CalendarApp(appdata)
        self.calc = CalculatorApp()
        self.files = FilesApp(appdata / "files")
        self.gallery = GalleryApp(appdata / "gallery")
        self.audio = AudioApp(appdata / "audio")
        self.recorder = RecorderApp(appdata / "recordings")
        self.camera = CameraApp(appdata / "gallery")
        self.transfer = TransferApp()
        self.monitor = MonitorApp()

    def theme(self):
        return resolve_theme(self.settings)

    def status(self) -> dict[str, Any]:
        return {
            "version": VERSION,
            "screen": self.screen,
            "current_app": self.current_app,
            "screen_on": self.power.screen_on,
            "theme": self.theme().name,
            "accent": self.settings.get("appearance", "accent"),
            "unread_notifications": self.notifications.unread_count(),
            "display": {"width": DISPLAY_WIDTH, "height": DISPLAY_HEIGHT},
        }

    def open_screen(self, name: str) -> None:
        if name not in SCREENS:
            raise ValueError(f"Unknown screen: {name}")
        self.screen = name
        if name != "app":
            self.current_app = None

    def go_home(self): self.open_screen("home")
    def lock(self): self.open_screen("lock")

    def launch(self, app_id: str):
        self.apps.launch(app_id)
        self.current_app = app_id
        self.screen = "app"
        return app_id

    def handle_button(self, button: str) -> dict[str, Any]:
        action = self.buttons.mapping().get(button, "none")
        return self.perform_action(action, source_button=button)

    def perform_action(self, action: str, source_button: str | None = None) -> dict[str, Any]:
        if action == "open_power_menu":
            self.open_screen("power")
        elif action == "toggle_screen":
            self.power.toggle_screen(); self.screen = "lock" if not self.power.screen_on else "home"
        elif action == "volume_up":
            v = min(100, int(self.settings.get("sound", "volume", 60)) + 5); self.settings.set("sound","volume",v)
        elif action == "volume_down":
            v = max(0, int(self.settings.get("sound", "volume", 60)) - 5); self.settings.set("sound","volume",v)
        elif action == "open_gallery":
            self.launch("com.vodaui.view")
        elif action == "open_camera":
            self.launch("com.vodaui.vallery")
        elif action == "open_home":
            self.go_home()
        elif action == "open_notifications":
            self.open_screen("notifications")
        elif action == "open_vontrol":
            self.open_screen("vontrol")
        elif action == "open_recent":
            self.open_screen("recent")
        elif action == "take_photo":
            # only meaningful in camera app and only when hardware verified
            if self.current_app == "com.vodaui.vallery":
                return {"action": action, "result": self.camera.capture(), "source_button": source_button}
            return {"action": action, "result": "ignored", "source_button": source_button}
        elif action == "none":
            pass
        else:
            raise ValueError(f"Unknown action: {action}")
        return {"action": action, "screen": self.screen, "source_button": source_button}

    def power_action(self, action: str):
        result = self.power.perform(action)
        if action == "sleep":
            self.screen = "lock"
        elif action == "cancel":
            self.screen = "home"
        return result

    # convenience views
    def home_model(self):
        apps = self.apps.list_apps()
        dock = [a.id for a in apps[:4]]
        pages = [apps[i:i+8] for i in range(0, len(apps), 8)] or [[]]
        return {"pages": pages, "page": self.home_page, "dock": dock}

    def vonitor_snapshot(self):
        return self.monitor.snapshot()
