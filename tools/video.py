# SPDX-License-Identifier: MIT
"""Render pages 1–11 with desktop PowerPoint and mix their stereo sound effects."""

import argparse
import json
import os
import shutil
import subprocess
import tempfile
import time
import wave
from pathlib import Path

import numpy as np
from effects import ROOT, R, mix, pad, quiet, ripple

FPS = 30
GAINS = (1.75, 2.4, 1.08, 2.06, 1.25, 1.57, 0.94, 1.52, 1.86, 1.29, 1.83)


def render_slides(deck_path, target):
    """Use PowerPoint's own animation engine. Leave any other open documents alone."""
    import win32com.client

    if not deck_path.is_file():
        raise FileNotFoundError(f"Build the presentation first: {deck_path}")
    app = win32com.client.Dispatch("PowerPoint.Application")
    # Open a read-only, untitled copy, without a new window.
    deck = app.Presentations.Open(str(deck_path.resolve()), -1, -1, 0)
    try:
        if deck.Slides.Count != 12:
            raise ValueError("Expected 11 movie scenes plus the interactive map.")
        deck.Slides.Item(12).SlideShowTransition.Hidden = -1
        deck.SlideShowSettings.AdvanceMode = 2
        deck.CreateVideo(str(target), True, 5, 1080, FPS, 95)
        started = time.monotonic()
        while True:
            time.sleep(2)
            status = deck.CreateVideoStatus
            if status == 3:
                break
            if status == 4 or time.monotonic() - started > 900:
                raise RuntimeError(
                    f"PowerPoint export failed or timed out (status {status})."
                )
        if not target.is_file() or target.stat().st_size < 20000:
            raise ValueError("PowerPoint did not export a usable video.")
    finally:
        deck.Saved = -1
        deck.Close()


def measure(ffmpeg, movie, scenes):
    """Find actual crossfades. PowerPoint may round transitions to video frames."""
    raw = subprocess.check_output(
        [
            ffmpeg,
            "-v",
            "error",
            "-threads",
            "3",
            "-i",
            str(movie),
            "-vf",
            f"fps={FPS},scale=96:54:flags=area,format=rgb24",
            "-f",
            "rawvideo",
            "-",
        ]
    )
    frames = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 54, 96, 3)
    motion = np.abs(np.diff(frames.astype("int16"), axis=0)).mean(axis=(1, 2, 3))
    expected = 0.0
    entries = []
    for index, scene in enumerate(scenes):
        if index == 0:
            start = end = 0.0
        else:
            center = round(expected * FPS)
            left = max(center - 36, 0)
            window = motion[left : center + 42]
            moving = np.flatnonzero(window > max(1.0, 0.20 * window.max(initial=0.0)))
            if not len(moving):
                raise ValueError(
                    f"No scene change detected for {scene['shot']} near {expected:.2f}s"
                )
            start = (left + int(moving[0]) + 1) / FPS
            end = (left + int(moving[-1]) + 1) / FPS
        entries.append({"shot": scene["shot"], "start": start, "end": end})
        expected = end + scene["seconds"]
    duration = len(frames) / FPS
    if abs(expected - duration) > 2.0:
        raise ValueError(
            "Expected the first 11 slides only. Check timings and the last frame."
        )
    return duration, entries


def read_clip(path):
    with wave.open(str(path), "rb") as stream:
        if (stream.getframerate(), stream.getnchannels(), stream.getsampwidth()) != (
            R,
            2,
            2,
        ):
            raise ValueError(f"Expected a 44.1 kHz, 16-bit stereo WAV: {path}")
        raw = stream.readframes(stream.getnframes())
    return np.frombuffer(raw, dtype="<i2").reshape(-1, 2).astype(float) / 32768


def mix_audio(entries, duration, sounds, target):
    master = np.zeros((round(duration * R), 2))
    for index, scene in enumerate(entries):
        a, b = scene["start"], scene["end"]
        shift = min(0.50, (b - a) * 0.47)
        # The record button, alarm and ferry horn follow their visual cues.
        if index == 4:
            shift = b - a - 0.30
        elif index == 8:
            shift = b - a - 0.12
        elif index in (2, 9):
            shift = (b - a) * 0.68
        scene["sound"] = a + shift
        path = sounds / (scene["shot"] + ".wav")
        mix(master, read_clip(path), scene["sound"], GAINS[index])
        if index:
            gain = (
                1.20
                if index in (2, 3, 4, 5, 6)
                else 0.84
                if index in (1, 7, 10)
                else 0.35
            )
            # Carry the river ambience across each cut.
            bed_start = a - 0.86
            ambience = ripple(b + 0.79 - bed_start, gain)
            mix(master, pad(ambience, 0.58, 0.9), bed_start)
    mix(master, quiet(duration), 0, 0.48)
    limited = 0.95 * np.tanh(1.36 * pad(master, 0.37, 0.83) / 0.95)
    with wave.open(str(target), "wb") as stream:
        stream.setframerate(R)
        stream.setnchannels(2)
        stream.setsampwidth(2)
        stream.writeframes(np.round(limited * 32767).astype("<i2").tobytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deck", type=Path, default=ROOT / "build/echo-city.pptx")
    parser.add_argument(
        "--input", type=Path, help="Already rendered video of pages 1–11. Skips Office."
    )
    parser.add_argument("--sounds", type=Path, default=ROOT / "sounds")
    parser.add_argument("--story", type=Path, default=ROOT / "story.json")
    parser.add_argument("--ffmpeg", default=os.environ.get("FFMPEG", "ffmpeg"))
    parser.add_argument(
        "-o", "--output", type=Path, default=ROOT / "build/echo-city.mp4"
    )
    args = parser.parse_args()
    ffmpeg = shutil.which(args.ffmpeg)
    if not ffmpeg:
        parser.error("Install FFmpeg or pass its executable path with --ffmpeg.")
    output = args.output.resolve()
    if output.suffix.lower() != ".mp4" or (
        args.input and output == args.input.resolve()
    ):
        parser.error("Use a distinct .mp4 output path.")
    output.parent.mkdir(parents=True, exist_ok=True)
    scenes = json.loads(args.story.read_text("utf-8"))[:11]
    if len(scenes) != 11 or any(not scene["shot"].isalnum() for scene in scenes):
        parser.error("Check the 11 source scene IDs in story.json.")
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        work = Path(temp)
        picture = args.input or work / "picture.mp4"
        if not args.input:
            print("Rendering in PowerPoint…", flush=True)
            render_slides(args.deck, picture)
        print("Measuring transitions and mixing audio…", flush=True)
        duration, entries = measure(ffmpeg, picture, scenes)
        sound = work / "mix.wav"
        mix_audio(entries, duration, args.sounds, sound)
        result = work / "output.mp4"
        fade_out = round(duration - 0.83, 2)
        subprocess.run(
            [
                ffmpeg,
                "-v",
                "error",
                "-i",
                str(picture),
                "-i",
                str(sound),
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-vf",
                f"fps={FPS},fade=t=in:st=0:d=0.32,fade=t=out:st={fade_out}:d=0.80",
                "-c:v",
                "libx264",
                "-threads",
                "3",
                "-preset",
                "veryfast",
                "-crf",
                "16",
                "-profile:v",
                "high",
                "-level:v",
                "4.1",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "224k",
                "-ar",
                "48000",
                "-movflags",
                "+faststart",
                "-metadata",
                "title=听见一座城",
                "-metadata",
                "artist=回响",
                "-metadata",
                "comment=城市声音地图概念短片",
                "-shortest",
                str(result),
            ],
            check=True,
        )
        result.replace(output)
        cues = {"duration": duration, "scenes": entries}
        output.with_suffix(".json").write_text(
            json.dumps(cues, indent=2) + "\n", encoding="utf-8"
        )
        print(f"{output} ({duration:.2f} s)")


if __name__ == "__main__":
    main()
