from pathlib import Path
import sys


def get_project_root(script_file: str | Path) -> Path:
    """Writable project root for source runs and PyInstaller-frozen runs."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(script_file).resolve().parent
