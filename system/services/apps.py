from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any

@dataclass
class AppManifest:
    id: str
    name: str
    icon: str
    entry: str
    description: str = ""
    permissions: list[str] = field(default_factory=list)


class AppLifecycleService:
    def __init__(self):
        self.installed: dict[str, AppManifest] = {}
        self.running: list[str] = []
        self.frontmost: str | None = None
        self.state: dict[str, dict[str, Any]] = {}

    def install_builtin(self, manifest: AppManifest) -> None:
        self.installed[manifest.id] = manifest
        self.state.setdefault(manifest.id, {})

    def list_apps(self) -> list[AppManifest]:
        return sorted(self.installed.values(), key=lambda a: a.name.lower())

    def launch(self, app_id: str) -> AppManifest:
        if app_id not in self.installed:
            raise KeyError(f"App not installed: {app_id}")
        if app_id in self.running:
            self.running.remove(app_id)
        self.running.insert(0, app_id)
        self.frontmost = app_id
        return self.installed[app_id]

    def close(self, app_id: str) -> None:
        if app_id in self.running:
            self.running.remove(app_id)
        if self.frontmost == app_id:
            self.frontmost = self.running[0] if self.running else None

    def recent(self) -> list[AppManifest]:
        return [self.installed[i] for i in self.running if i in self.installed]

    def is_running(self, app_id: str) -> bool:
        return app_id in self.running
