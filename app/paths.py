from pathlib import Path

DIRECTORIES = (
    "data", "logs", "WATCH_DIR", "Sent", "Problem",
    "Review", "backups", "browser_profile"
)

def ensure_project_dirs(project_root: Path) -> None:
    for name in DIRECTORIES:
        (project_root / name).mkdir(parents=True, exist_ok=True)
