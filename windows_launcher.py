"""Entry point for the Windows GUI and its shared audio-worker executable."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import desktop_runtime as desktop


def configure():
    bundled = desktop.ASSETS / "bundled"
    os.environ["PATH"] = os.pathsep.join([str(bundled / "piper"), str(bundled / "whisper"), os.environ.get("PATH", "")])
    # UTF-8 output from Whisper/Piper includes multilingual dictation.
    os.environ["PYTHONUTF8"] = "1"
    desktop.STATE.mkdir(parents=True, exist_ok=True)
    config = desktop.DATA / "config"
    config.mkdir(parents=True, exist_ok=True)
    for filename, values in {
        "config.json": {
            "transcription_engine": "whisper", "whisper_cli_path": str(bundled / "whisper/whisper-cli.exe"),
            "models_dir": str(bundled / "models"), "model": "ggml-small.bin", "language": "auto", "no_gpu": True,
            "recordings_dir": str(desktop.DATA / "recordings"), "copy_to_clipboard_when_started_from_gui": True,
        },
        "reading_config.json": {
            "engine": "piper", "piper_model": str(bundled / "piper_voices/en/en_GB/alba/medium/en_GB-alba-medium.onnx"),
            "reader_subtitles_enabled": True, "highlight_words_enabled": True,
        },
    }.items():
        try:
            with (config / filename).open("x", encoding="utf-8") as output:
                json.dump(values, output, indent=2)
        except FileExistsError:
            pass


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["--audio-worker"]:
        from windows_audio import worker_main
        return worker_main(argv[1:])
    if argv == ["--audio-devices"]:
        from windows_audio import devices
        print(json.dumps({kind: devices(kind) for kind in ("input", "output")}))
        return 0
    if not desktop.WINDOWS:
        raise RuntimeError("Use voice_studio.py on Linux")
    configure()
    # Windowed PyInstaller has no standard streams; keep tracebacks in a local log.
    if sys.stdout is None:
        sys.stdout = open(desktop.STATE / "studio.log", "a", encoding="utf-8", buffering=1)
    if sys.stderr is None:
        sys.stderr = sys.stdout
    # Hide console windows from bundled command-line speech engines. Keep every
    # existing call site and subprocess behavior otherwise unchanged.
    original_popen = subprocess.Popen
    class QuietProcess(original_popen):
        def __init__(self, *args, **kwargs):
            kwargs.setdefault("creationflags", subprocess.CREATE_NO_WINDOW)
            if kwargs.get("text") and "encoding" not in kwargs:
                kwargs["encoding"] = "utf-8"
                kwargs["errors"] = "replace"
            super().__init__(*args, **kwargs)
    subprocess.Popen = QuietProcess
    try:
        import voice_studio
        if argv[:1] == ["--smoke-test"]:
            # Actual packaged imports/Tk/IPC checked on a Windows runner; no mic.
            app = voice_studio.StudioApp(register_hotkeys=False)
            if len(argv) > 1:
                text, error = app.recorder._transcribe_audio_whisper(Path(argv[1]))
                assert not error and "country" in text.lower(), (text, error)
            import voice_reading
            session = voice_reading.ReadingSession(session_id=1, settings=app.reader._resolve_speech_settings(None))
            wav, duration, error, _ = app.reader._synthesize_passage(session, "Voice Studio is ready.")
            assert not error and duration > 0.5, (duration, error)
            Path(wav).unlink()
            app.root.after(500, app.quit)
            app.run()
            (desktop.STATE / "smoke-test.ok").write_text("ok")
            return 0
        return voice_studio.main(argv)
    except Exception:
        import traceback
        traceback.print_exc()
        if argv[:1] != ["--smoke-test"]:
            import tkinter.messagebox
            tkinter.messagebox.showerror("Voice Studio", f"Startup failed. Details: {desktop.STATE / 'studio.log'}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
