"""PortAudio worker. Stdin commands control playback without POSIX signals."""
from __future__ import annotations

import argparse
import audioop
import sys
import threading
import time
import wave


def devices(kind):
    import sounddevice as sd
    try:
        apis = sd.query_hostapis()
        return [(str(index), f'{info["name"]} [{apis[info["hostapi"]]["name"]}]')
                for index, info in enumerate(sd.query_devices()) if info[f"max_{kind}_channels"] > 0]
    except sd.PortAudioError:
        return []


class Commands:
    def __init__(self):
        self.stop = threading.Event()
        self.pause = threading.Event()
        threading.Thread(target=self.read, daemon=True).start()

    def read(self):
        try:
            for line in sys.stdin:
                if line.strip() == "pause":
                    self.pause.set()
                elif line.strip() == "resume":
                    self.pause.clear()
                elif line.strip() == "stop":
                    break
        finally:
            self.stop.set()  # Includes EOF when the parent exits.

    def ready(self, stream, deadline):
        if self.pause.is_set():
            stream.stop()  # Drain queued playback; resume from the next frame.
            while self.pause.is_set() and not self.stop.wait(0.02):
                if deadline and time.monotonic() >= deadline:
                    return False
            if not self.stop.is_set():
                stream.start()
        return not self.stop.is_set() and (not deadline or time.monotonic() < deadline)


def stream_rate(sd, device, direction, rate, channels):
    check = sd.check_input_settings if direction == "input" else sd.check_output_settings
    try:
        check(device=device, channels=channels, dtype="int16", samplerate=rate)
    except sd.PortAudioError:
        rate = int(sd.query_devices(device, direction)["default_samplerate"])
        check(device=device, channels=channels, dtype="int16", samplerate=rate)
    return rate


def record(filename, device, seconds, commands):
    import sounddevice as sd
    rate = stream_rate(sd, device, "input", 16000, 1)
    state = None
    with open(filename, "wb") as raw, wave.open(raw, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        wav.writeframes(b"")
        raw.flush()
        with sd.RawInputStream(device=device, samplerate=rate, channels=1, dtype="int16") as stream:
            deadline = time.monotonic() + seconds if seconds else None
            while commands.ready(stream, deadline):
                block, overflow = stream.read(max(1, rate // 20))
                data = bytes(block)
                if rate != 16000:
                    data, state = audioop.ratecv(data, 2, 1, rate, 16000, state)
                wav.writeframes(data)  # Update lengths so the live meter can read it.
                raw.flush()


def play(filename, device, seconds, commands):
    import sounddevice as sd
    with wave.open(filename, "rb") as wav:
        if wav.getsampwidth() != 2 or wav.getcomptype() != "NONE":
            raise ValueError("The reader requires PCM16 WAV audio")
        rate, channels = wav.getframerate(), wav.getnchannels()
        output_rate = stream_rate(sd, device, "output", rate, channels)
        state = None
        with sd.RawOutputStream(device=device, samplerate=output_rate, channels=channels,
                                dtype="int16", latency="low") as stream:
            deadline = time.monotonic() + seconds if seconds else None
            while commands.ready(stream, deadline):
                data = wav.readframes(max(1, rate // 20))
                if not data:
                    break
                if rate != output_rate:
                    data, state = audioop.ratecv(data, 2, channels, rate, output_rate, state)
                if not commands.ready(stream, deadline):
                    break
                stream.write(data)


def worker_main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["record", "play"])
    parser.add_argument("filename")
    parser.add_argument("--device", default="")
    parser.add_argument("--seconds", type=float, default=0)
    args = parser.parse_args(argv)
    device = int(args.device) if args.device.isdecimal() else args.device or None
    try:
        (record if args.mode == "record" else play)(args.filename, device, args.seconds, Commands())
        return 0
    except Exception as exc:
        print(f"Audio {args.mode} failed: {exc}", file=sys.stderr, flush=True)
        return 1
