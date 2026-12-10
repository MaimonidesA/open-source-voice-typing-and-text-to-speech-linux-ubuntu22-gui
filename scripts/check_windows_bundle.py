"""Exercise the packaged GUI and both bundled engines on a Windows runner."""
import os
from pathlib import Path
import subprocess
import tempfile
import urllib.request
import wave

bundle = Path("dist/VoiceStudio").resolve()
assets = bundle / "_internal/bundled"
for engine in ("piper", "whisper"):
    assert (assets / engine / "msvcp140.dll").exists(), "MSVC runtime must be bundled for a clean Windows PC"
with tempfile.TemporaryDirectory(prefix="voice-studio-check-") as temporary:
    temporary = Path(temporary)
    sample = temporary / "jfk.wav"
    urllib.request.urlretrieve("https://raw.githubusercontent.com/ggml-org/whisper.cpp/v1.8.2/samples/jfk.wav", sample)
    result = subprocess.run([str(assets / "whisper/whisper-cli.exe"), "-m", str(assets / "models/ggml-small.bin"),
                             "-f", str(sample), "-nt", "--no-gpu"], capture_output=True, text=True, timeout=180, check=True)
    assert "country" in result.stdout.lower(), result.stdout + result.stderr
    spoken = temporary / "speech.wav"
    subprocess.run([str(assets / "piper/piper.exe"), "--model",
                    str(assets / "piper_voices/en/en_GB/alba/medium/en_GB-alba-medium.onnx"),
                    "--output_file", str(spoken)], input="Voice Studio is ready.", text=True, check=True, timeout=60)
    with wave.open(str(spoken), "rb") as audio:
        assert audio.getnframes() > 0
    environment = dict(os.environ, LOCALAPPDATA=str(temporary))
    subprocess.run([str(bundle / "VoiceStudio.exe"), "--smoke-test"], env=environment, timeout=30, check=True)
    assert (temporary / "VoiceStudio/runtime/smoke-test.ok").read_text() == "ok"
print("Packaged Tk window, IPC startup, Whisper transcription and Piper synthesis passed.")
