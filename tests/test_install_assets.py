import hashlib
import importlib.util
import io
from pathlib import Path
import sys

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import download_assets as assets


def test_bad_download_preserves_existing_file(monkeypatch, tmp_path):
    target = tmp_path / "model.bin"
    target.write_bytes(b"old model")
    monkeypatch.setattr(assets.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"truncated"))
    with pytest.raises(RuntimeError, match="Checksum"):
        assets.download("https://example.invalid/model", target, hashlib.sha256(b"complete").hexdigest())
    assert target.read_bytes() == b"old model"
    assert not list(tmp_path.glob("*.part"))


def test_verified_download_is_reused(monkeypatch, tmp_path):
    target = tmp_path / "model.bin"
    target.write_bytes(b"complete")
    def forbidden(*args, **kwargs):
        raise AssertionError("Unexpected download")
    monkeypatch.setattr(assets.urllib.request, "urlopen", forbidden)
    assets.download("https://example.invalid/model", target, hashlib.sha256(b"complete").hexdigest())


@pytest.mark.skipif(sys.platform == "win32", reason="Ubuntu installer")
def test_installer_dry_run_has_no_side_effects(monkeypatch, tmp_path):
    import install_ubuntu
    def forbidden(*args, **kwargs):
        raise AssertionError("Dry run executed a command or download")
    monkeypatch.setattr(install_ubuntu.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(install_ubuntu.subprocess, "run", forbidden)
    monkeypatch.setattr(install_ubuntu.subprocess, "check_output", forbidden)
    monkeypatch.setattr(assets.urllib.request, "urlopen", forbidden)
    args = type("Options", (), dict(dry_run=True, cuda=False, model="small", piper=True, no_autotype=False, autostart=True))()
    install_ubuntu.Installer(args).install()
    assert list(tmp_path.iterdir()) == []


@pytest.mark.skipif(sys.platform == "win32", reason="Ubuntu installer")
def test_installer_preserves_existing_settings(monkeypatch, tmp_path):
    import install_ubuntu
    monkeypatch.setattr(install_ubuntu.Path, "home", lambda: tmp_path)
    target = tmp_path / ".config/voice-typing/config.json"
    target.parent.mkdir(parents=True)
    target.write_bytes(b'{ "custom": true, "model": "my-model.bin" }')
    original = target.read_bytes()
    installer = install_ubuntu.Installer(type("Options", (), dict(dry_run=False))())
    installer.config("config.json", {"model": "new"})
    assert target.read_bytes() == original
