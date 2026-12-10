#!/usr/bin/env python3
"""Install Voice Studio on Ubuntu 22.04/24.04 x86-64."""
import argparse
import grp
import json
import os
from pathlib import Path
import platform
import pwd
import shlex
import shutil
import subprocess
import sys
import tempfile

from download_assets import WHISPER_VERSION, MODEL_SHA1, VOICE, model, piper, voices

PACKAGES = """sox libsox-fmt-all libasound2-plugins alsa-utils pulseaudio-utils
wl-clipboard xclip libnotify-bin python3-tk python3-pyatspi
speech-dispatcher speech-dispatcher-espeak-ng speech-dispatcher-audio-plugins espeak-ng
curl git ca-certificates cmake build-essential pkg-config scdoc
desktop-file-utils x11-xserver-utils""".split()
INPUT_GROUP = "voice-typing-input"


class Installer:
    def __init__(self, args):
        self.args = args
        self.home = Path.home()
        self.repo = Path(__file__).resolve().parents[1]
        self.data = self.home / ".local/share/voice-typing"
        self.whisper = self.data / f"whisper-{WHISPER_VERSION}"

    def run(self, *command, check=True):
        command = list(map(str, command))
        print("+", shlex.join(command), flush=True)
        if not self.args.dry_run:
            return subprocess.run(command, check=check)

    def write(self, destination, text):
        print(f"Write {destination}")
        if not self.args.dry_run:
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(text)

    def system_file(self, destination, text):
        print(f"Install {destination}")
        if not self.args.dry_run:
            with tempfile.NamedTemporaryFile(mode="w") as source:
                source.write(text)
                source.flush()
                self.run("sudo", "install", "-m", "0644", source.name, destination)

    def clone(self, url, tag, destination):
        if self.args.dry_run:
            print(f"Use {url} at {tag} in {destination}")
            return
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not destination.exists():
            self.run("git", "clone", "--depth", "1", "--branch", tag, url, destination)
            return
        def git(*args):
            return subprocess.check_output(["git", "-C", str(destination), *args], text=True).strip()
        if (git("remote", "get-url", "origin") != url
                or git("rev-parse", "HEAD") != git("rev-parse", f"refs/tags/{tag}^{{commit}}")
                or git("status", "--porcelain", "--untracked-files=no")):
            raise RuntimeError(f"Existing checkout is not clean upstream {tag}: {destination}")

    def build(self, source, *options):
        self.run("cmake", "-S", source, "-B", source / "build", "-DCMAKE_BUILD_TYPE=Release", *options)
        self.run("cmake", "--build", source / "build", "--parallel", "2")

    def config(self, filename, data):
        target = self.home / ".config/voice-typing" / filename
        if target.exists():
            print(f"Preserve existing settings: {target}")
        else:
            self.write(target, json.dumps(data, indent=2) + "\n")

    def install_input(self):
        client, daemon = shutil.which("ydotool"), shutil.which("ydotoold")
        if not (client and daemon):
            source = self.data / "ydotool-v1.0.4"
            self.clone("https://github.com/ReimuNotMoe/ydotool.git", "v1.0.4", source)
            self.build(source)
            for name in ("ydotool", "ydotoold"):
                self.run("sudo", "install", "-m", "0755", source / "build" / name, Path("/usr/local/bin") / name)
            daemon = "/usr/local/bin/ydotoold"
        try:
            grp.getgrnam(INPUT_GROUP)
        except KeyError:
            self.run("sudo", "groupadd", "--system", INPUT_GROUP)
        self.run("sudo", "usermod", "-aG", INPUT_GROUP, pwd.getpwuid(os.getuid()).pw_name)
        self.system_file("/etc/udev/rules.d/70-voice-typing-uinput.rules",
                         f'KERNEL=="uinput", SUBSYSTEM=="misc", GROUP="{INPUT_GROUP}", MODE="0660", OPTIONS+="static_node=uinput"\n')
        self.system_file("/etc/modules-load.d/voice-typing.conf", "uinput\n")
        self.run("sudo", "modprobe", "uinput")
        self.run("sudo", "udevadm", "control", "--reload-rules")
        self.run("sudo", "udevadm", "trigger", "--subsystem-match=misc", "--sysname-match=uinput")
        unit = self.home / ".config/systemd/user/ydotoold.service"
        existing = False
        if not self.args.dry_run:
            existing = subprocess.run(["systemctl", "--user", "cat", "ydotoold.service"],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
        if existing:
            print("Preserving existing ydotoold service.")
        else:
            self.write(unit, "[Unit]\nDescription=Voice Studio keyboard input\n\n[Service]\n"
                       f"ExecStart={daemon} --socket-path=%t/.ydotool_socket --socket-perm=0600\n"
                       "Restart=on-failure\n\n[Install]\nWantedBy=default.target\n")
        self.run("systemctl", "--user", "daemon-reload")
        self.run("systemctl", "--user", "enable", "ydotoold.service")

    def install(self):
        self.run("sudo", "apt-get", "update")
        packages = [name for name in PACKAGES if name != "pkg-config" or not shutil.which("pkg-config")]
        self.run("sudo", "apt-get", "install", "--no-remove", "--no-install-recommends", "-y", *packages)
        self.clone("https://github.com/ggml-org/whisper.cpp.git", WHISPER_VERSION, self.whisper)
        options = [f"-DGGML_CUDA={'ON' if self.args.cuda else 'OFF'}", "-DWHISPER_BUILD_TESTS=OFF"]
        if self.args.cuda:
            options.append(f"-DCMAKE_CUDA_COMPILER={shutil.which('nvcc')}")
        self.build(self.whisper, *options)
        print(f"Download and verify Whisper {self.args.model}")
        if not self.args.dry_run:
            model(self.whisper / "models", self.args.model)
        self.config("config.json", {
            "transcription_engine": "whisper",
            "whisper_cli_path": str(self.whisper / "build/bin/whisper-cli"),
            "models_dir": str(self.whisper / "models"), "model": f"ggml-{self.args.model}.bin",
            "language": "auto", "no_gpu": not self.args.cuda,
        })
        if self.args.piper:
            print("Install optional CPU Piper, voice catalog, and Alba voice")
            if not self.args.dry_run:
                piper(self.repo / "piper_runtime")
                voices(self.repo / "piper_voices")
            self.config("reading_config.json", {"engine": "piper", "piper_model": str(self.repo / "piper_voices" / VOICE)})
        if not self.args.no_autotype:
            self.install_input()
        self.run("bash", self.repo / "scripts/install_desktop_entry.sh")
        if self.args.autostart:
            self.install_autostart()
        print("Dry run complete; nothing changed." if self.args.dry_run else "Installed. Open Voice Studio from the applications menu.")
        if not self.args.no_autotype:
            print("Log out and log back in before using automatic typing (device permission and input daemon).")
        print("Bind keyboard shortcuts as shown in INSTALL.md. Existing settings are preserved.")

    def install_autostart(self):
        target = Path(os.environ.get("XDG_CONFIG_HOME", self.home / ".config")) / "autostart/voice-studio.desktop"
        if target.exists():
            print(f"Preserve {target}")
            return
        if self.args.dry_run:
            print(f"Add {target} unless the existing GUI service is enabled")
            return
        service = subprocess.run(["systemctl", "--user", "is-enabled", "voice-typing-gui.service"], capture_output=True, text=True)
        if service.stdout.strip() in {"enabled", "enabled-runtime"}:
            print("Existing GUI service enabled; desktop autostart is unnecessary.")
            return
        source = Path(os.environ.get("XDG_DATA_HOME", self.home / ".local/share")) / "applications/voice-studio.desktop"
        self.write(target, source.read_text())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Print the plan without changing files or downloading anything")
    parser.add_argument("--model", choices=MODEL_SHA1, default="small")
    parser.add_argument("--cuda", action="store_true", help="Build using an already installed CUDA toolkit")
    parser.add_argument("--piper", action="store_true", help="Also install the compatible CPU neural reader and a British voice")
    parser.add_argument("--no-autotype", action="store_true", help="Skip keyboard injection setup; use manual copy/paste")
    parser.add_argument("--autostart", action="store_true", help="Start at desktop login")
    args = parser.parse_args(argv)
    if os.geteuid() == 0:
        parser.error("Run as your regular desktop user, without sudo.")
    release = dict(line.split("=", 1) for line in Path("/etc/os-release").read_text().splitlines() if "=" in line)
    if release.get("ID", "").strip('"') != "ubuntu" or release.get("VERSION_ID", "").strip('"') not in {"22.04", "24.04"} or platform.machine() != "x86_64":
        parser.error("Supported: Ubuntu 22.04/24.04 x86-64. See INSTALL.md for Windows.")
    if args.cuda and not shutil.which("nvcc"):
        parser.error("--cuda needs nvcc in PATH; the installer does not install GPU drivers.")
    if "microsoft" in platform.release().lower() and not args.no_autotype:
        parser.error("WSL cannot inject keys into Windows applications; use --no-autotype or the Windows installer.")
    try:
        Installer(args).install()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"Installation failed: {exc}\nFix the reported problem and rerun the same command.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
