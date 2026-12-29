from __future__ import annotations
import json, os, math, time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

class AppError(RuntimeError):
    pass


def _ensure_dir(p: Path) -> Path:
    p.mkdir(parents=True, exist_ok=True)
    return p


class NotesApp:
    def __init__(self, root: Path):
        self.root = _ensure_dir(root / "notes")

    def list(self) -> list[dict[str, Any]]:
        notes = []
        for p in sorted(self.root.glob("*.json")):
            notes.append(json.loads(p.read_text()))
        return sorted(notes, key=lambda n: n.get("updated_at", 0), reverse=True)

    def create(self, title: str, body: str = "") -> dict[str, Any]:
        nid = str(int(time.time() * 1000))
        note = {"id": nid, "title": title.strip() or "Untitled", "body": body, "updated_at": time.time()}
        (self.root / f"{nid}.json").write_text(json.dumps(note, indent=2))
        return note

    def save(self, nid: str, title: str, body: str) -> dict[str, Any]:
        p = self.root / f"{nid}.json"
        if not p.exists():
            raise AppError("Note not found")
        note = {"id": nid, "title": title.strip() or "Untitled", "body": body, "updated_at": time.time()}
        p.write_text(json.dumps(note, indent=2))
        return note

    def delete(self, nid: str) -> bool:
        p = self.root / f"{nid}.json"
        if p.exists():
            p.unlink()
            return True
        return False

    def search(self, query: str) -> list[dict[str, Any]]:
        q = query.lower().strip()
        return [n for n in self.list() if q in n["title"].lower() or q in n["body"].lower()]


class CalendarApp:
    def __init__(self, root: Path):
        self.path = _ensure_dir(root) / "calendar.json"
        self.events: list[dict[str, Any]] = []
        self._load()

    def _load(self):
        if self.path.exists():
            self.events = json.loads(self.path.read_text())

    def _save(self):
        self.path.write_text(json.dumps(self.events, indent=2))

    def list(self) -> list[dict[str, Any]]:
        return sorted(self.events, key=lambda e: (e.get("date",""), e.get("time","")))

    def create(self, title: str, date: str, time_str: str = "", notes: str = "") -> dict[str, Any]:
        ev = {"id": str(int(time.time()*1000)), "title": title.strip() or "Event", "date": date, "time": time_str, "notes": notes}
        self.events.append(ev); self._save(); return ev

    def update(self, eid: str, **fields) -> dict[str, Any]:
        for e in self.events:
            if e["id"] == eid:
                e.update({k:v for k,v in fields.items() if k in {"title","date","time","notes"}})
                self._save(); return e
        raise AppError("Event not found")

    def delete(self, eid: str) -> bool:
        before = len(self.events)
        self.events = [e for e in self.events if e["id"] != eid]
        if len(self.events) != before: self._save(); return True
        return False


class CalculatorApp:
    def evaluate(self, expression: str) -> str:
        allowed = set("0123456789+-*/(). %")
        if not expression or any(c not in allowed for c in expression):
            raise AppError("Invalid expression")
        try:
            # safe eval for arithmetic only
            val = eval(expression, {"__builtins__": {}}, {})  # noqa: S307 - constrained charset
        except Exception as e:
            raise AppError("Calculation error") from e
        if isinstance(val, float):
            if val.is_integer():
                return str(int(val))
            return str(round(val, 10)).rstrip('0').rstrip('.')
        return str(val)


class FilesApp:
    def __init__(self, root: Path):
        self.root = _ensure_dir(root)

    def _resolve(self, rel: str) -> Path:
        p = (self.root / rel).resolve()
        if self.root.resolve() not in p.parents and p != self.root.resolve():
            raise AppError("Invalid path")
        return p

    def list(self, rel: str = "") -> list[dict[str, Any]]:
        p = self._resolve(rel)
        if not p.exists():
            _ensure_dir(p)
        items = []
        for child in sorted(p.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower())):
            st = child.stat()
            items.append({"name": child.name, "path": str(child.relative_to(self.root)), "is_dir": child.is_dir(), "size": st.st_size})
        return items

    def mkdir(self, rel: str) -> str:
        p = self._resolve(rel); p.mkdir(parents=True, exist_ok=False); return str(p.relative_to(self.root))

    def rename(self, rel: str, new_name: str) -> str:
        p = self._resolve(rel)
        if "/" in new_name or "\\" in new_name:
            raise AppError("Invalid name")
        n = p.with_name(new_name); p.rename(n); return str(n.relative_to(self.root))

    def delete(self, rel: str, confirmed: bool=False) -> bool:
        if not confirmed:
            raise AppError("Deletion requires confirmation")
        p = self._resolve(rel)
        if p.is_dir():
            import shutil; shutil.rmtree(p)
        else:
            p.unlink()
        return True

    def info(self, rel: str) -> dict[str, Any]:
        p = self._resolve(rel); st = p.stat()
        return {"name": p.name, "path": str(p.relative_to(self.root)), "is_dir": p.is_dir(), "size": st.st_size, "mtime": st.st_mtime}


class GalleryApp:
    def __init__(self, root: Path):
        self.root = _ensure_dir(root)

    def list_images(self) -> list[dict[str, Any]]:
        exts = {".jpg", ".jpeg", ".png", ".bmp"}
        items = []
        for p in sorted(self.root.rglob("*")):
            if p.suffix.lower() in exts and p.is_file():
                st = p.stat()
                items.append({"name": p.name, "path": str(p.relative_to(self.root)), "size": st.st_size, "mtime": st.st_mtime})
        return sorted(items, key=lambda x: x["mtime"], reverse=True)

    def delete(self, rel: str, confirmed: bool=False) -> bool:
        if not confirmed: raise AppError("Deletion requires confirmation")
        p = (self.root / rel).resolve()
        if self.root.resolve() not in p.parents: raise AppError("Invalid path")
        if p.exists(): p.unlink(); return True
        return False


class AudioApp:
    def __init__(self, root: Path):
        self.root = _ensure_dir(root)
        self.state = {"playing": False, "track": None, "position": 0}

    def library(self) -> list[dict[str, Any]]:
        exts = {".mp3", ".wav", ".ogg", ".m4a"}
        return [{"name": p.name, "path": str(p.relative_to(self.root)), "size": p.stat().st_size}
                for p in sorted(self.root.rglob("*")) if p.suffix.lower() in exts and p.is_file()]

    def play(self, track: str | None = None) -> dict[str, Any]:
        if track: self.state["track"] = track
        if not self.state["track"]: raise AppError("No track selected")
        self.state["playing"] = True; return dict(self.state)

    def pause(self) -> dict[str, Any]:
        self.state["playing"] = False; return dict(self.state)

    def stop(self) -> dict[str, Any]:
        self.state.update({"playing": False, "position": 0}); return dict(self.state)


class RecorderApp:
    def __init__(self, root: Path):
        self.root = _ensure_dir(root)
        self.recording = False
        self.current = None

    def recordings(self) -> list[dict[str, Any]]:
        return [{"name": p.name, "size": p.stat().st_size} for p in sorted(self.root.glob("*.wav"))]

    def start(self) -> dict[str, Any]:
        if self.recording: raise AppError("Already recording")
        self.recording = True
        self.current = self.root / f"recording-{int(time.time())}.wav"
        # Real audio capture requires verified microphone driver; we create a placeholder file only in simulation.
        self.current.write_bytes(b"RIFF....WAVEfmt ")
        return {"status": "recording", "file": self.current.name, "hardware_note": "Microphone capture requires verified DSC-T90 audio driver; simulation file created."}

    def stop(self) -> dict[str, Any]:
        if not self.recording: raise AppError("Not recording")
        self.recording = False
        name = self.current.name if self.current else None
        self.current = None
        return {"status": "stopped", "file": name}


class CameraApp:
    def __init__(self, root: Path):
        self.root = _ensure_dir(root)
        self.settings = {"mode": "photo", "resolution": "default", "timer": "off"}
        self.last_capture = None

    def status(self) -> dict[str, Any]:
        return {"available": False, "reason": "DSC-T90 camera pipeline/sensor drivers not verified for VodaUI runtime", "settings": dict(self.settings)}

    def capture(self) -> dict[str, Any]:
        # No fake capture on real hardware path. Simulation creates a metadata record only.
        rec = {"status": "simulated", "file": None, "message": "Camera hardware not verified; no image captured from sensor."}
        self.last_capture = rec
        return rec


class TransferApp:
    def status(self) -> dict[str, Any]:
        return {"usb_connected": "unknown", "mode": "unknown", "note": "USB mode depends on target gadget/host stack; no camera USB mode changes performed."}


class MonitorApp:
    def snapshot(self) -> dict[str, Any]:
        st = os.statvfs('/')
        total = st.f_frsize * st.f_blocks
        free = st.f_frsize * st.f_bavail
        return {
            "os": "VodaUI", "version": "0.1.0-alpha",
            "memory_bytes": self._mem_available(),
            "storage_total": total, "storage_free": free,
            "cpu": self._cpu_model(),
            "battery": {"status": "unknown", "percent": None, "note": "Battery telemetry requires target power driver integration."},
        }

    def _mem_available(self):
        try:
            for line in Path('/proc/meminfo').read_text().splitlines():
                if line.startswith('MemAvailable:'):
                    return int(line.split()[1]) * 1024
        except Exception:
            return None
        return None

    def _cpu_model(self):
        try:
            for line in Path('/proc/cpuinfo').read_text().splitlines():
                if ':' in line and line.lower().startswith('model name'):
                    return line.split(':',1)[1].strip()
        except Exception:
            pass
        return "unknown"
