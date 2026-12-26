"""Narration, music and captions for the demo film, then the final MP4.

1. Speaks each line with a built-in Windows voice (SAPI, offline) and trims its silence.
2. Places each line on the film's timeline; fails loudly if a line would run past its scene.
3. Writes a quiet synthesised music bed that dips under the voice.
4. Writes captions.vtt and docs/NARRATION.md, and joins picture and sound with ffmpeg.

Usage:  python marketing/make_narration.py <ffmpeg.exe> <silent film .mp4>
The voice is synthetic. To use your own, record docs/NARRATION.md and replace the voice track.
"""
import os
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
VIDEO = ROOT / "website" / "assets" / "video"
VOICE, RATE = "Microsoft Zira Desktop", 0
SR = 44100
GAP, FADE = 0.25, 0.3

# Scene lengths must match SCENES in marketing/film/film.js.
NARRATION = [
    ("Title", 7, [(1.0, "QuietSOS."), (2.6, "A silent alarm, inside a face check.")]),
    ("The problem", 12, [(0.5, "At a secure door, a face check proves who you are."),
                         (4.6, "But it can't tell if someone behind you is forcing you in.")]),
    ("How the face scan works", 12, [(0.4, "First, it finds the face and five key points."),
                                     (4.1, "They become a hundred and twenty-eight numbers. No photo is kept."),
                                     (8.9, "Close enough means a match.")]),
    ("The secret signal", 18, [(0.3, "Under pressure, the user gives a secret signal."), (3.5, "Hold still for a second."),
                               (6.7, "Left."), (9.3, "Up."), (11.9, "Right."), (13.8, "Sequence matched.")]),
    ("Someone standing close", 10, [(0.5, "It also notices someone staying close for more than three seconds."),
                                    (5.5, "They are counted, never identified.")]),
    ("Four rules, one answer", 14, [(0.4, "Two signals, four fixed rules."), (4.9, "The door always says access granted."),
                                    (7.6, "Only the operator gets the alert, with a blurred clip."), (11.1, "A person decides.")]),
    ("Privacy", 11, [(0.5, "Before a clip is saved, everyone but the user is blurred."),
                     (4.8, "It's encrypted, and deleted after twenty-four hours.")]),
    ("Honest limits", 9, [(0.4, "It's a prototype."), (1.9, "A photo or video can still fool it, and it needs real trials before any accuracy claims.")]),
    ("End", 6, [(0.5, "QuietSOS."), (1.9, "Built for consenting volunteers.")]),
]

PS = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
      "$s.SelectVoice($env:TTS_VOICE); $s.Rate = [int]$env:TTS_RATE; $s.Volume = 100; "
      "$s.SetOutputToWaveFile($env:TTS_OUT); $s.Speak($env:TTS_TEXT); $s.Dispose()")


def speak(text: str, out: Path) -> np.ndarray:
    text = text.replace("QuietSOS", "Quiet S O S")   # say the name clearly
    env = dict(os.environ, TTS_VOICE=VOICE, TTS_RATE=str(RATE), TTS_OUT=str(out), TTS_TEXT=text)
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", PS], env=env, check=True, capture_output=True)
    with wave.open(str(out), "rb") as w:
        sr, x = w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    x = np.interp(np.arange(0, len(x) * SR / sr) * sr / SR, np.arange(len(x)), x).astype(np.float32)   # to 44.1 kHz
    loud = np.where(np.abs(x) > 0.01)[0]
    return x[max(loud[0] - int(0.03 * SR), 0): loud[-1] + int(0.08 * SR)]


def music(total: float, speech: np.ndarray) -> np.ndarray:
    """A slow four-chord pad (A minor, F, C, G), sine tones only, quiet, dipping while someone speaks."""
    n = int(total * SR); t = np.arange(n) / SR
    chords = [[110.0, 164.81, 220.0, 261.63], [87.31, 130.81, 174.61, 220.0], [130.81, 196.0, 261.63, 329.63], [98.0, 146.83, 196.0, 246.94]]
    bar = 8.0
    out = np.zeros(n, dtype=np.float64)
    for i in range(int(np.ceil(total / bar)) + 1):
        start = i * bar - 1.5
        env = np.clip((t - start) / 2.5, 0, 1) * np.clip((start + bar + 3.0 - t) / 2.5, 0, 1)
        env = np.sin(env * np.pi / 2) ** 2
        if not env.any():
            continue
        for j, f in enumerate(chords[i % 4]):
            vib = 1 + 0.0015 * np.sin(2 * np.pi * (0.2 + 0.05 * j) * t)
            out += env * (np.sin(2 * np.pi * f * vib * t) + 0.25 * np.sin(4 * np.pi * f * vib * t)) / (j + 1.5)
    out /= np.abs(out).max()
    k = int(0.25 * SR)   # duck under speech: follow the voice envelope, smoothed
    voice = np.convolve((np.abs(speech[:n]) > 0.02).astype(np.float32), np.ones(k, dtype=np.float32) / k, mode="same")
    duck = 1 - 0.55 * np.clip(voice * 4, 0, 1)
    fade = np.clip(t / 2.0, 0, 1) * np.clip((total - t) / 3.0, 0, 1)
    return (out * duck * fade * 10 ** (-20 / 20)).astype(np.float32)


def ts(sec: float) -> str:
    m, s = divmod(sec, 60)
    return f"00:{int(m):02d}:{s:06.3f}"


def main(ffmpeg: str, film: str):
    work = Path(tempfile.mkdtemp(prefix="quietsos-narration-"))
    total = sum(d for _, d, _ in NARRATION)
    voice = np.zeros(int(total * SR) + SR, dtype=np.float32)
    cues, start0 = [], 0.0
    for si, (title, dur, lines) in enumerate(NARRATION):
        prev = start0
        for k, (want, text) in enumerate(lines):
            x = speak(text, work / f"s{si}_{k}.wav")
            a = max(start0 + want, prev + GAP); b = a + len(x) / SR
            if b > start0 + dur - FADE:
                raise SystemExit(f"'{text}' ends {b - start0:.2f}s into '{title}', past {dur - FADE:.1f}s. Shorten it.")
            i = int(a * SR); voice[i:i + len(x)] += x
            cues.append((a, b, text)); prev = b
            print(f"  {a:5.1f}-{b:5.1f}s  {text}")
        start0 += dur
    voice = voice[: int(total * SR)]
    voice *= 0.8 / np.abs(voice).max()
    mix = voice + music(total, voice)
    mix = np.clip(mix / max(1.0, np.abs(mix).max() / 0.9), -1, 1)
    wav = work / "mix.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())

    VIDEO.mkdir(parents=True, exist_ok=True)
    (VIDEO / "captions.vtt").write_text("WEBVTT\n\n" + "\n".join(f"{ts(a)} --> {ts(b)}\n{t}\n" for a, b, t in cues), encoding="utf-8")
    md = ["# Narration script", "", "The demo film is narrated by a synthetic computer voice (Windows, offline), over a quiet synthesised music bed. "
          "To use your own voice, record this script and replace the voice track.", ""]
    for title, _, lines in NARRATION:
        md += [f"## {title}", "", " ".join(t for _, t in lines), ""]
    (ROOT / "docs" / "NARRATION.md").write_text("\n".join(md), encoding="utf-8")

    out = VIDEO / "quietsos-film.mp4"
    subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", film, "-i", str(wav), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "-shortest", str(out)], check=True)
    print(f"{len(cues)} lines, last ends at {cues[-1][1]:.1f}s of {total}s -> {out}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
