from types import SimpleNamespace
import struct
import sys
import threading
import wave

import windows_audio
from windows_pcm import run_sox_operation


def write_wav(path, samples, rate=16000):
    with wave.open(str(path), "wb") as target:
        target.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        target.writeframes(struct.pack(f"<{len(samples)}h", *samples))


def test_pcm_quiet_speech_is_not_digital_silence(tmp_path):
    path = tmp_path / "quiet.wav"
    write_wav(path, [0] * 100 + [1, -1])
    result = run_sox_operation(["sox", str(path), "-n", "stats"])
    assert result.returncode == 0
    assert "Pk lev dB -inf" not in result.stderr
    write_wav(path, [0] * 100)
    assert "Pk lev dB -inf" in run_sox_operation(["sox", str(path), "-n", "stats"]).stderr


def test_pcm_trim_join_and_normalize(tmp_path):
    original, first, second, joined, normalized = [tmp_path / f"{name}.wav" for name in ("original", "first", "second", "joined", "normalized")]
    write_wav(original, [100, -100] * 16000)
    for output, start in ((first, 0), (second, 1)):
        assert run_sox_operation(["sox", str(original), str(output), "trim", str(start), "1"]).returncode == 0
    assert run_sox_operation(["sox", str(first), str(second), str(joined)]).returncode == 0
    assert joined.read_bytes() == original.read_bytes()
    assert run_sox_operation(["sox", str(joined), str(normalized), "norm", "-3"]).returncode == 0
    with wave.open(str(normalized), "rb") as result:
        assert result.getnframes() == 32000
        assert 23000 < struct.unpack("<h", result.readframes(1))[0] < 23300


class Stream:
    def __init__(self, sink, **kwargs):
        self.sink = sink
    def __enter__(self):
        return self
    def __exit__(self, *args):
        pass
    def read(self, frames):
        return struct.pack(f"<{frames}h", *([100] * frames)), False
    def write(self, data):
        self.sink.extend(data)


def fake_audio(monkeypatch, sink):
    monkeypatch.setitem(sys.modules, "sounddevice", SimpleNamespace(
        check_input_settings=lambda **kwargs: None,
        check_output_settings=lambda **kwargs: None,
        RawInputStream=lambda **kwargs: Stream(sink, **kwargs),
        RawOutputStream=lambda **kwargs: Stream(sink, **kwargs),
    ))


def test_capture_finalizes_a_valid_wav(monkeypatch, tmp_path):
    fake_audio(monkeypatch, bytearray())
    calls = iter([True, True, False])
    destination = tmp_path / "recording.wav"
    windows_audio.record(str(destination), None, 0, SimpleNamespace(ready=lambda *args: next(calls)))
    with wave.open(str(destination), "rb") as result:
        assert result.getnframes() == 1600
        assert result.getframerate() == 16000
        assert len(result.readframes(1600)) == 3200


def test_playback_does_not_skip_pcm_frames(monkeypatch, tmp_path):
    captured = bytearray()
    fake_audio(monkeypatch, captured)
    source = tmp_path / "speech.wav"
    samples = list(range(2400))
    write_wav(source, samples)
    windows_audio.play(str(source), None, 0, SimpleNamespace(ready=lambda *args: True))
    assert captured == struct.pack("<2400h", *samples)


def test_pause_drains_then_resumes_without_skipping(monkeypatch, tmp_path):
    commands = windows_audio.Commands.__new__(windows_audio.Commands)
    commands.stop, commands.pause = threading.Event(), threading.Event()
    captured, transitions = bytearray(), []
    class PausingStream(Stream):
        def write(self, data):
            if not self.sink:
                commands.pause.set()
            super().write(data)
        def stop(self):
            transitions.append("pause")
            threading.Timer(0.02, commands.pause.clear).start()
        def start(self):
            transitions.append("resume")
    fake_audio(monkeypatch, captured)
    sys.modules["sounddevice"].RawOutputStream = lambda **kwargs: PausingStream(captured, **kwargs)
    source = tmp_path / "speech.wav"
    samples = list(range(2400))
    write_wav(source, samples)
    windows_audio.play(str(source), None, 0, commands)
    assert transitions == ["pause", "resume"]
    assert captured == struct.pack("<2400h", *samples)
