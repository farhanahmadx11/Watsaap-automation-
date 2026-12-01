from pathlib import Path
import app.runtime_paths as runtime_paths


def test_source_mode_uses_script_directory(tmp_path, monkeypatch):
    monkeypatch.setattr(runtime_paths.sys, "frozen", False, raising=False)
    script = tmp_path / "source" / "main.py"
    assert runtime_paths.get_project_root(script) == script.parent.resolve()


def test_frozen_mode_uses_executable_directory(tmp_path, monkeypatch):
    exe = tmp_path / "installed" / "WhatsAppAutomation.exe"
    monkeypatch.setattr(runtime_paths.sys, "frozen", True, raising=False)
    monkeypatch.setattr(runtime_paths.sys, "executable", str(exe), raising=False)
    assert runtime_paths.get_project_root("ignored/main.py") == exe.parent.resolve()
