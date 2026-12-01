import json
from pathlib import Path

DEFAULTS = {
    "watch_dir": "WATCH_DIR",
    "sent_dir": "Sent",
    "problem_dir": "Problem",
    "review_dir": "Review",
    "browser": {
        "name": "Google Chrome",
        "profile_dir": "browser_profile",
        "headless": False
    },
    "sending": {
        "gap_seconds": 30,
        "same_pdf_gap_seconds": 5,
        "max_retries": 1,
        "require_manual_review_for_multiple_numbers": False
    },
    "own_numbers": [],
    "message_template": "Dear Sir/Madam, please find your document attached."
}

def load_settings(project_root: Path) -> dict:
    path = project_root / "config" / "settings.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        return DEFAULTS.copy()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return _merge(DEFAULTS, data)
    except (json.JSONDecodeError, OSError):
        backup = path.with_suffix(".invalid.json")
        try:
            path.replace(backup)
        except OSError:
            pass
        return DEFAULTS.copy()

def save_settings(project_root: Path, settings: dict) -> None:
    path = project_root / "config" / "settings.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(settings, indent=2, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)

def _merge(defaults: dict, incoming: dict) -> dict:
    result = defaults.copy()
    for key, value in incoming.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _merge(result[key], value)
        else:
            result[key] = value
    return result
