"""Quiet captured audio must reach transcription on the first attempt."""

import json
import queue
import shutil
import struct
import wave

import pytest

import voice_typing as vt


@pytest.fixture
def audio(tmp_path):
    if shutil.which("sox") is None:
        pytest.skip("SoX is required to measure PCM levels")

    def write(name, samples):
        path = tmp_path / name
        with wave.open(str(path), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(16000)
            wav.writeframes(struct.pack(f"<{len(samples)}h", *samples))
        return path

    return {
        "quiet": write("chunk_0000.wav", [4, -4] * 8000),
        "sparse": write("sparse.wav", [0] * 15998 + [70, -70]),
        "silent": write("silent.wav", [0] * 16000),
    }


@pytest.mark.parametrize("kind,expected", [("quiet", "very_quiet"), ("sparse", "very_quiet"), ("silent", "silent")])
def test_only_digital_silence_is_rejected(audio, kind, expected):
    verdict, detail = vt.analyze_audio_quality(audio[kind])
    assert verdict == expected, detail


@pytest.fixture
def recording(tmp_path, monkeypatch):
    monkeypatch.setattr(vt, "pyatspi", None)
    monkeypatch.setattr(vt, "SentenceSpeaker", lambda config: None)
    monkeypatch.setattr(vt, "notify", lambda *a, **k: None)
    monkeypatch.setattr(vt, "log_routing", lambda message: None)
    config = tmp_path / "config.json"
    config.write_text(json.dumps({
        "recordings_dir": str(tmp_path / "archive"),
        "voice_commands_enabled": False,
    }))
    events, quality, pasted, copied = [], [], [], []
    controller = vt.RecorderController(
        vt.ConfigManager(config),
        on_transcript=lambda text, route: events.append((text, route)),
        on_audio_quality=lambda verdict, detail: quality.append(verdict),
    )
    target = vt.FocusTarget(None, "editor", 123, window_key="123:/window/1")
    controller._focus_target = target
    controller._focus_target_at_start = target
    controller._transcribing = True
    monkeypatch.setattr(controller, "restore_original_focus_target", lambda **kw: True)
    monkeypatch.setattr(vt, "capture_focus_target", lambda: target)

    def paste(text, **kwargs):
        pasted.append(text)
        copied.append(text)
        return True

    monkeypatch.setattr(vt, "paste_text_via_clipboard", paste)
    monkeypatch.setattr(vt, "copy_to_clipboard", lambda text: (copied.append(text) or True))
    return controller, events, quality, pasted, copied


@pytest.mark.parametrize("focus_moved", [False, True])
def test_first_quiet_take_is_archived_transcribed_and_delivered(audio, recording, monkeypatch, focus_moved):
    controller, events, quality, pasted, copied = recording
    monkeypatch.setattr(vt, "AUDIO_PATH", audio["quiet"])
    if focus_moved:
        monkeypatch.setattr(vt, "capture_focus_target", lambda: vt.FocusTarget(None, "other", 456, window_key="456:/window/1"))

    def transcribe(path, **kwargs):
        archived = controller.last_recording_path()
        assert archived is not None and archived.read_bytes() == path.read_bytes()
        return "Quiet words", None

    monkeypatch.setattr(controller, "_transcribe_audio_path", transcribe)
    ok, message = controller._finish_transcription("manual_stop")
    assert ok, message
    assert quality == ["very_quiet"]
    assert controller.last_transcript() == "Quiet words"
    assert ("Quiet words", "recognized") in events
    assert events[-1] == ("Quiet words", "clipboard_only" if focus_moved else "focused_target_pasted")
    assert pasted == ([] if focus_moved else ["Quiet words"])
    assert copied == ["Quiet words"]
    assert not controller.is_transcribing()


def test_digital_silence_is_archived_without_transcription_or_delivery(audio, recording, monkeypatch):
    controller, events, quality, pasted, copied = recording
    monkeypatch.setattr(vt, "AUDIO_PATH", audio["silent"])
    monkeypatch.setattr(controller, "_transcribe_audio_path", lambda *a, **k: pytest.fail("silence must not reach Whisper"))
    ok, _ = controller._finish_transcription("manual_stop")
    assert not ok
    assert quality == ["silent"]
    assert events == [("", "empty")]
    assert not pasted and not copied
    assert controller.last_recording_path().read_bytes() == audio["silent"].read_bytes()
    assert not controller.is_transcribing()


def test_quiet_streaming_chunk_is_not_discarded(audio, recording, monkeypatch):
    controller, events, quality, pasted, copied = recording
    monkeypatch.setattr(vt, "CHUNK_DIR", audio["quiet"].parent)
    submitted = []

    def transcribe(path):
        submitted.append(path)
        return "Quiet words", None

    monkeypatch.setattr(controller, "_transcribe_audio_path", transcribe)
    controller._chunk_queue = queue.Queue()
    controller._chunk_queue.put((0, audio["silent"]))
    controller._chunk_queue.put((1, audio["quiet"]))
    controller._chunk_queue.put(None)
    controller._chunk_transcribe_loop()
    assert submitted == [audio["quiet"]]
    assert quality == ["silent", "very_quiet"]
    assert controller.last_transcript() == "Quiet words"
    assert events[-1] == ("Quiet words", "focused_target_pasted")
    assert pasted == copied == ["Quiet words"]
    assert not controller.is_transcribing()
