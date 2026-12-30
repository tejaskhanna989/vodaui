from pathlib import Path

def list_entries(path: str = str(Path.home())) -> list[dict]:
    p = Path(path)
    entries = []
    for child in sorted(p.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower())):
        entries.append({"name": child.name, "path": str(child), "is_dir": child.is_dir(), "is_vpkg": child.suffix.lower()=='.vpkg', "is_appimage": child.suffix.lower()=='.appimage'})
    return entries
