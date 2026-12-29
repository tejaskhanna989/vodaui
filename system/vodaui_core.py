"""VodaUI core OS model.

This module contains the host-simulatable system logic used by CI tests and by
the VodaUI shell/application layer. It is intentionally honest about hardware
capabilities: services expose availability state instead of pretending hardware
works when drivers/firmware are unavailable.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Callable

DISPLAY_WIDTH = 240
DISPLAY_HEIGHT = 320  # DSC-T90 class compact panel; actual panel timing TBD from hardware evidence
PROJECT_NAME = "VodaUI"
VERSION = "0.1.0-alpha"

# --- Settings / theme -------------------------------------------------------

DEFAULT_SETTINGS: dict[str, Any] = {
    "display": {"brightness": 70, "timeout_seconds": 30, "wallpaper": "default", "orientation": "portrait"},
    "appearance": {"theme": "light", "accent": "blue", "icon_style": "rounded", "animations": True, "text_size": "medium", "contrast": "normal"},
    "sound": {"volume": 60, "system_sounds": True, "mute": False, "output": "speaker"},
    "buttons": {
        "power": "open_power_menu",
        "shutter": "toggle_screen",
        "zoom_in": "volume_up",
        "zoom_out": "volume_down",
        "media_view": "open_gallery",
    },
    "connectivity": {"usb": "mass_storage", "wifi": "unavailable", "bluetooth": "unavailable"},
    "storage": {},
    "battery": {},
    "apps": {},
    "notifications": {"enabled": True, "show_on_lock_screen": True},
    "security": {"screen_lock": "none"},
    "system": {"device_name": "VodaUI Camera"},
    "accessibility": {"text_size": "medium", "high_contrast": False, "navigation_assist": False},
}

ACCENTS = {
    "blue": "#2F6FED",
    "green": "#2E9B6F",
    "orange": "#E07A2F",
    "purple": "#7A5AF8",
    "rose": "#D45C7A",
}
WALLPAPERS = ["default", "ocean", "forest", "graphite", "sunset", "mono"]


class SettingsStore:
    def __init__(self, path: Path):
        self.path = path
        self.data: dict[str, Any] = json.loads(json.dumps(DEFAULT_SETTINGS))
        self.load()

    def load(self) -> None:
        if self.path.exists():
            loaded = json.loads(self.path.read_text())
            self._merge(self.data, loaded)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, indent=2, sort_keys=True) + "\n")

    def _merge(self, base: dict[str, Any], override: dict[str, Any]) -> None:
        for k, v in override.items():
            if isinstance(v, dict) and isinstance(base.get(k), dict):
                self._merge(base[k], v)
            else:
                base[k] = v

    def get(self, section: str, key: str | None = None, default: Any = None) -> Any:
        sec = self.data.get(section, {})
        if key is None:
            return sec
        return sec.get(key, default)

    def set(self, section: str, key: str, value: Any) -> None:
        self.data.setdefault(section, {})[key] = value
        self.save()


# --- Themes -----------------------------------------------------------------

@dataclass
class Theme:
    name: str
    bg: str
    surface: str
    surface_alt: str
    text: str
    text_muted: str
    accent: str
    danger: str
    success: str


def resolve_theme(settings: SettingsStore) -> Theme:
    appearance = settings.get("appearance")
    dark = appearance.get("theme") == "dark"
    accent = ACCENTS.get(appearance.get("accent"), ACCENTS["blue"])
    if dark:
        return Theme("dark", "#111318", "#1C1F27", "#242833", "#F3F4F6", "#A6ADBA", accent, "#E06C6C", "#5CCB8A")
    return Theme("light", "#F6F7FA", "#FFFFFF", "#EEF1F6", "#1A1D24", "#5D6472", accent, "#D9534F", "#2E9B6F")


# --- Buttons/input ----------------------------------------------------------

BUTTONS = {
    "power": {"label": "Power button", "available": "unknown", "events": ["KEY_POWER"]},
    "shutter": {"label": "Shutter button", "available": "unknown", "events": ["KEY_CAMERA", "BTN_TRIGGER"]},
    "zoom_in": {"label": "Zoom +", "available": "unknown", "events": ["KEY_ZOOMIN"]},
    "zoom_out": {"label": "Zoom -", "available": "unknown", "events": ["KEY_ZOOMOUT"]},
    "media_view": {"label": "Media/View button", "available": "unknown", "events": ["KEY_PLAYBACK", "KEY_MEDIA"]},
}

ACTIONS = {
    "open_power_menu": "Open power menu",
    "toggle_screen": "Turn screen off / wake",
    "volume_up": "Volume up",
    "volume_down": "Volume down",
    "open_gallery": "Open View (Gallery)",
    "open_camera": "Open Vallery (Camera)",
    "open_home": "Go to Home",
    "open_notifications": "Open Notification Shade",
    "open_vontrol": "Open Vontrol Center",
    "open_recent": "Open Recent Apps",
    "take_photo": "Take photo (when camera ready)",
    "none": "No action",
}


class ButtonMapService:
    def __init__(self, settings: SettingsStore):
        self.settings = settings

    def mapping(self) -> dict[str, str]:
        return dict(self.settings.get("buttons"))

    def available_actions(self) -> dict[str, str]:
        return dict(ACTIONS)

    def remap(self, button: str, action: str) -> None:
        if button not in BUTTONS:
            raise ValueError(f"Unknown button: {button}")
        if action not in ACTIONS:
            raise ValueError(f"Unknown action: {action}")
        # conflict: same action assigned twice is allowed only for none
        current = self.mapping()
        for b, a in current.items():
            if b != button and a == action and action != "none":
                raise ValueError(f"Action '{action}' is already assigned to {b}")
        self.settings.set("buttons", button, action)

    def reset_defaults(self) -> None:
        for k, v in DEFAULT_SETTINGS["buttons"].items():
            self.settings.set("buttons", k, v)

    def inventory(self) -> list[dict[str, Any]]:
        mapping = self.mapping()
        rows = []
        for key, meta in BUTTONS.items():
            rows.append({
                "id": key,
                "label": meta["label"],
                "available": meta["available"],  # unknown until Linux input evidence on target
                "events": meta["events"],
                "action": mapping.get(key, "none"),
                "action_label": ACTIONS.get(mapping.get(key, "none"), "Unknown"),
            })
        return rows
