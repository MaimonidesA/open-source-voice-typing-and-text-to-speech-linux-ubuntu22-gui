"""Small OS boundary shared by the desktop controllers.

Linux keeps its existing tools and Unix sockets. Windows uses a bundled audio
worker and authenticated loopback sockets stored in the user's local app data.
"""
from __future__ import annotations

import hmac
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys

WINDOWS = sys.platform == "win32"
ASSETS = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
DATA = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "VoiceStudio"
STATE = DATA / "runtime" if WINDOWS else Path("/tmp/voice_typing")


def ipc_path(name: str) -> str:
    return str(STATE / name) if WINDOWS else f"/tmp/{name}"


def local_socket():
    return LocalSocket() if WINDOWS else socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)


class LocalSocket:
    """Socket-shaped transport; the app's JSON protocol remains unchanged."""

    def __init__(self):
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.token = ""

    def __getattr__(self, name):
        return getattr(self.socket, name)

    def bind(self, endpoint):
        self.socket.bind(("127.0.0.1", 0))
        self.token = secrets.token_hex(32)
        target = Path(endpoint)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(".tmp")
        temporary.write_text(json.dumps({"port": self.socket.getsockname()[1], "token": self.token}))
        os.chmod(temporary, 0o600)
        temporary.replace(target)

    def connect(self, endpoint):
        data = json.loads(Path(endpoint).read_text())
        self.socket.connect(("127.0.0.1", int(data["port"])))
        self.socket.sendall(data["token"].encode("ascii"))
        if self._read(self.socket, 2) != b"OK":
            raise ConnectionError("Local app authentication failed")

    @staticmethod
    def _read(connection, size):
        data = b""
        while len(data) < size:
            part = connection.recv(size - len(data))
            if not part:
                break
            data += part
        return data

    def accept(self):
        connection, address = self.socket.accept()
        connection.settimeout(1.0)
        try:
            if not hmac.compare_digest(self._read(connection, 64), self.token.encode("ascii")):
                raise ValueError("Invalid local token")
            connection.sendall(b"OK")
            connection.settimeout(3.0)
            return connection, address
        except (OSError, ValueError):
            connection.close()
            raise socket.timeout("Unauthenticated local connection") from None


def lock_file(file, unlock=False):
    if WINDOWS:
        import msvcrt
        file.seek(0)
        try:
            msvcrt.locking(file.fileno(), msvcrt.LK_UNLCK if unlock else msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise BlockingIOError(str(exc)) from exc
    else:
        import fcntl
        fcntl.flock(file.fileno(), fcntl.LOCK_UN if unlock else fcntl.LOCK_EX | fcntl.LOCK_NB)


def worker_command(mode, wav_path, device="", seconds=0):
    entry = [str(Path(sys.executable).with_name("VoiceAudio.exe"))] if getattr(sys, "frozen", False) else [sys.executable, str(ASSETS / "windows_launcher.py")]
    return entry + ["--audio-worker", mode, str(wav_path), "--device", str(device), "--seconds", str(seconds)]


class AudioProcess(subprocess.Popen):
    """Graceful recording finalization and pause/resume on Windows."""

    def control(self, command):
        if self.poll() is None and self.stdin:
            try:
                self.stdin.write(command + "\n")
                self.stdin.flush()
            except (OSError, ValueError):
                pass

    def terminate(self):
        self.control("stop")

    def communicate(self, input=None, timeout=None):
        # Popen.communicate closes stdin, which is the worker's control pipe.
        # Keep it open until playback is over. Worker errors are small.
        self.wait(timeout=timeout)
        if self.stdin:
            self.stdin.close()
        return None, self.stderr.read() if self.stderr else ""


def audio_process(command, **kwargs):
    if WINDOWS and "--audio-worker" in command:
        kwargs.update(stdin=subprocess.PIPE, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
        return AudioProcess(command, **kwargs)
    return subprocess.Popen(command, **kwargs)


def record_process(sox_command, output, config, seconds=0, **kwargs):
    if WINDOWS:
        command = worker_command("record", output, config.get("audio_input_device", ""), seconds)
        return audio_process(command, **kwargs)
    return subprocess.Popen(sox_command, **kwargs)


def pause_process(process, paused):
    if WINDOWS:
        process.control("pause" if paused else "resume")
    else:
        import signal
        os.killpg(os.getpgid(process.pid), signal.SIGSTOP if paused else signal.SIGCONT)


def gui_command(*args):
    if WINDOWS:
        entry = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, str(ASSETS / "windows_launcher.py")]
        return entry + list(args)
    return [sys.executable, str(ASSETS / "voice_studio.py"), *args]


def run_audio(command, **kwargs):
    if WINDOWS:
        from windows_pcm import run_sox_operation
        return run_sox_operation(command)
    return subprocess.run(command, **kwargs)
