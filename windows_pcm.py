"""The few PCM WAV operations used by dictation, without shipping SoX on Windows."""
from __future__ import annotations

import audioop
import math
from pathlib import Path
import subprocess
import wave


def run_sox_operation(command):
    try:
        args = command[1:]
        if args[-2:] == ["-n", "stats"]:
            count, squares, peak = 0, 0, 0
            with wave.open(args[0], "rb") as source:
                width = source.getsampwidth()
                while block := source.readframes(65536):
                    samples = len(block) // width
                    rms = audioop.rms(block, width)
                    squares += rms * rms * samples
                    count += samples
                    peak = max(peak, audioop.max(block, width))
            full = 2 ** (width * 8 - 1)
            rms = math.sqrt(squares / max(1, count))
            db = lambda value: 20 * math.log10(value / full) if value else float("-inf")
            return subprocess.CompletedProcess(command, 0, "", f"RMS lev dB {db(rms)}\nPk lev dB {db(peak)}\n")

        effect = next((name for name in ("norm", "trim") if name in args), None)
        index = args.index(effect) if effect else len(args)
        inputs, destination = args[:index - 1], args[index - 1]
        params = None
        multiplier = 1.0
        if effect == "norm":
            peak = 0
            with wave.open(inputs[0], "rb") as source:
                while block := source.readframes(65536):
                    peak = max(peak, audioop.max(block, source.getsampwidth()))
                multiplier = ((2 ** (source.getsampwidth() * 8 - 1) - 1) * 10 ** (float(args[index + 1]) / 20) / peak) if peak else 1
        with wave.open(destination, "wb") as target:
            for filename in inputs:
                with wave.open(filename, "rb") as source:
                    current = source.getparams()
                    if params is None:
                        params = current
                        target.setparams(params)
                    elif current[:3] != params[:3]:
                        raise ValueError("Cannot join recordings with different PCM formats")
                    remaining = source.getnframes()
                    if effect == "trim":
                        start = min(remaining, int(float(args[index + 1]) * source.getframerate()))
                        source.setpos(start)
                        remaining = min(remaining - start, int(float(args[index + 2]) * source.getframerate()))
                    while remaining > 0:
                        frames = min(65536, remaining)
                        block = source.readframes(frames)
                        if not block:
                            break
                        if effect == "norm":
                            block = audioop.mul(block, source.getsampwidth(), multiplier)
                        target.writeframes(block)
                        remaining -= frames
        return subprocess.CompletedProcess(command, 0, "", "")
    except Exception as exc:
        return subprocess.CompletedProcess(command, 1, "", str(exc))
