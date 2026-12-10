"""Download verified speech assets for installers; never replace with partial data."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tarfile
import tempfile
import urllib.request
import zipfile

WHISPER_VERSION = "v1.8.2"
MODEL_SHA1 = {
    "tiny": "bd577a113a864445d4c299885e0cb97d4ba92b5f",
    "tiny.en": "c78c86eb1a8faa21b369bcd33207cc90d64ae9df",
    "base": "465707469ff3a37a2b9b8d8f89f2f99de7299dac",
    "base.en": "137c40403d78fd54d454da0f9bd998f78703390c",
    "small": "55356645c2b361a969dfd0ef2c5a50d530afd8d5",
    "small.en": "db8a495a91d927739e50b3fc1cc4c6b8f6c2d022",
}
PIPER_VERSION = "2023.11.14-2"
PIPER_SHA256 = {
    "linux_x86_64.tar.gz": "a50cb45f355b7af1f6d758c1b360717877ba0a398cc8cbe6d2a7a3a26e225992",
    "windows_amd64.zip": "f3c58906402b24f3a96d92145f58acba6d86c9b5db896d207f78dc80811efcea",
}
VOICE = "en/en_GB/alba/medium/en_GB-alba-medium.onnx"
# v1.0.0 catalog: main now contains multi-codepoint phonemes that the legacy
# CLI cannot load. Keep the runtime and its model format matched.
VOICE_REVISION = "375a0fe641dea077c2a47b4e9a056d6da521eed3"
VOICE_BASE = f"https://huggingface.co/rhasspy/piper-voices/resolve/{VOICE_REVISION}"
VOICE_FILES = {
    VOICE: "401369c4a81d09fdd86c32c5c864440811dbdcc66466cde2d64f7133a66ad03b",
    VOICE + ".json": "aa965a2f02ecced632c2694e1fc72bbff6d65f265fab567ca945918c73dd89f4",
    "en/en_GB/alba/medium/MODEL_CARD": "fa166b1779404c470b0b6b4ba0238bc4a35bf89d2cd130c6788f697188b737d6",
}


def digest(path, algorithm):
    value = hashlib.new(algorithm)
    with Path(path).open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def download(url, destination, expected=None, algorithm="sha256"):
    destination = Path(destination)
    if destination.is_file() and (expected is None or digest(destination, algorithm) == expected):
        print(f"Using {destination}", flush=True)
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=destination.parent, suffix=".part", delete=False) as output:
            temporary = Path(output.name)
            print(f"Downloading {destination.name}", flush=True)
            with urllib.request.urlopen(url, timeout=90) as response:
                shutil.copyfileobj(response, output, length=1024 * 1024)
        if expected and digest(temporary, algorithm) != expected:
            raise RuntimeError(f"Checksum mismatch: {destination.name}")
        temporary.replace(destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def model(destination, name):
    filename = f"ggml-{name}.bin"
    download(f"https://huggingface.co/ggerganov/whisper.cpp/resolve/main/{filename}",
             Path(destination) / filename, MODEL_SHA1[name], "sha1")


def piper(destination, windows=False):
    destination = Path(destination)
    archive_name = "windows_amd64.zip" if windows else "linux_x86_64.tar.gz"
    with tempfile.TemporaryDirectory(prefix="voice-piper-") as temporary:
        archive = Path(temporary) / archive_name
        download(f"https://github.com/rhasspy/piper/releases/download/{PIPER_VERSION}/piper_{archive_name}",
                 archive, PIPER_SHA256[archive_name])
        # Fixed, checksum-verified release archives, unpacked outside the app.
        unpacked = Path(temporary) / "unpacked"
        if windows:
            with zipfile.ZipFile(archive) as source:
                source.extractall(unpacked)
        else:
            with tarfile.open(archive) as source:
                source.extractall(unpacked, filter="data")
        shutil.copytree(unpacked / "piper", destination / "piper", dirs_exist_ok=True)


def voices(destination):
    destination = Path(destination)
    download(f"{VOICE_BASE}/voices.json", destination / "index/voices.json")
    json.loads((destination / "index/voices.json").read_text(encoding="utf-8"))
    for relative, checksum in VOICE_FILES.items():
        download(f"{VOICE_BASE}/{relative}", destination / relative, checksum)


def windows_bundle(destination):
    destination = Path(destination)
    piper(destination, windows=True)
    voices(destination / "piper_voices")
    model(destination / "models", "small")
    with tempfile.TemporaryDirectory(prefix="voice-whisper-") as temporary:
        archive = Path(temporary) / "whisper.zip"
        download(f"https://github.com/ggml-org/whisper.cpp/releases/download/{WHISPER_VERSION}/whisper-bin-x64.zip",
                 archive, "b1514ebc099765e39fa37eb780b92a140a94c86bb0b3b3d98226b38825979732")
        with zipfile.ZipFile(archive) as source:
            source.extractall(temporary)
        for item in (Path(temporary) / "Release").iterdir():
            if item.suffix == ".dll" or item.name == "whisper-cli.exe":
                target = destination / "whisper" / item.name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, target)
    notices = destination / "licenses"
    for name, url in {
        "whisper.txt": f"https://raw.githubusercontent.com/ggml-org/whisper.cpp/{WHISPER_VERSION}/LICENSE",
        "piper.txt": f"https://raw.githubusercontent.com/rhasspy/piper/{PIPER_VERSION}/LICENSE.md",
        "espeak-ng.txt": "https://raw.githubusercontent.com/espeak-ng/espeak-ng/1.51/COPYING",
        "onnxruntime.txt": "https://raw.githubusercontent.com/microsoft/onnxruntime/v1.14.1/LICENSE",
    }.items():
        download(url, notices / name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    windows_bundle(args.destination)
