"""Generate a seamless looping warm storybook island background music track
(`assets/bgm_story_isle.mp3`) for CityTales (童畫島).

16 bars at 96 BPM (40.0 seconds, 44.1 kHz stereo), C major:
  - Section A (8 bars): Cmaj7 -> G/B -> Am7 -> Em7 -> Fmaj7 -> C/E -> Dm7 -> G7
  - Section B (8 bars): Fmaj7 -> G6 -> Em7 -> Am7 -> Dm7 -> Em7 -> Fmaj7 -> G7
Instruments: celesta/music-box bell melody, stereo plucked harp/kalimba arpeggios,
soft warm pad, gentle bass, and subtle filtered ocean-breeze shimmer.
Circular reverb wrapping guarantees a click-free loop seam.
"""

from __future__ import annotations

import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

SR = 44100
BPM = 96.0
BEAT = 60.0 / BPM          # 0.625s
BAR = BEAT * 4.0           # 2.5s
NUM_BARS = 16
DURATION = BAR * NUM_BARS  # 40.0s exact
N_SAMPLES = int(round(DURATION * SR))

ROOT = Path(__file__).resolve().parent.parent
OUT_MP3 = ROOT / "assets" / "bgm_story_isle.mp3"

NOTE_MAP = {
    "C2": 65.41, "D2": 73.42, "E2": 82.41, "F2": 87.31, "G2": 98.00, "A2": 110.00, "B2": 123.47,
    "C3": 130.81, "D3": 146.83, "E3": 164.81, "F3": 174.61, "G3": 196.00, "A3": 220.00, "B3": 246.94,
    "C4": 261.63, "D4": 293.66, "E4": 329.63, "F4": 349.23, "G4": 392.00, "A4": 440.00, "B4": 493.88,
    "C5": 523.25, "D5": 587.33, "E5": 659.25, "F5": 698.46, "G5": 783.99, "A5": 880.00, "B5": 987.77,
    "C6": 1046.50,
}

# (bass_root, pad_chord, arp_notes)
PROGRESSION = [
    # Section A
    ("C3", ["C4", "E4", "G4", "B4"], ["C4", "E4", "G4", "B4", "G4", "E4", "C5", "G4"]),
    ("B2", ["B3", "D4", "G4", "B4"], ["B3", "D4", "G4", "D4", "B4", "G4", "D4", "G4"]),
    ("A2", ["A3", "C4", "E4", "G4"], ["A3", "C4", "E4", "G4", "E4", "C4", "A4", "E4"]),
    ("E2", ["G3", "B3", "E4", "G4"], ["E3", "B3", "E4", "G4", "E4", "B3", "G4", "B3"]),
    ("F2", ["F3", "A3", "C4", "E4"], ["F3", "A3", "C4", "E4", "C4", "A3", "F4", "C4"]),
    ("E2", ["E3", "G3", "C4", "E4"], ["E3", "G3", "C4", "E4", "C4", "G3", "E4", "G3"]),
    ("D2", ["D3", "F3", "A3", "C4"], ["D3", "F3", "A3", "C4", "A3", "F3", "D4", "A3"]),
    ("G2", ["G3", "B3", "D4", "F4"], ["G3", "B3", "D4", "F4", "D4", "B3", "G4", "D4"]),
    # Section B
    ("F2", ["F3", "A3", "C4", "E4"], ["F3", "A3", "C4", "E4", "A4", "E4", "C4", "A3"]),
    ("G2", ["G3", "B3", "D4", "E4"], ["G3", "B3", "D4", "E4", "G4", "E4", "D4", "B3"]),
    ("E2", ["E3", "G3", "B3", "D4"], ["E3", "G3", "B3", "D4", "G4", "D4", "B3", "G3"]),
    ("A2", ["A3", "C4", "E4", "G4"], ["A3", "C4", "E4", "G4", "C5", "G4", "E4", "C4"]),
    ("D2", ["D3", "F3", "A3", "C4"], ["D3", "F3", "A3", "C4", "F4", "C4", "A3", "F3"]),
    ("E2", ["E3", "G3", "B3", "D4"], ["E3", "G3", "B3", "D4", "E4", "D4", "B3", "G3"]),
    ("F2", ["F3", "A3", "C4", "E4"], ["F3", "A3", "C4", "E4", "C4", "A3", "F4", "C4"]),
    ("G2", ["G3", "B3", "D4", "F4"], ["G3", "B3", "D4", "F4", "G4", "F4", "D4", "B3"]),
]

# Gentle storybook celesta melody: (bar_idx, beat_offset, note_name, duration_beats, velocity)
MELODY = [
    # Bar 0 (Cmaj7)
    (0, 0.0, "E5", 1.5, 0.85), (0, 1.5, "G5", 0.5, 0.72), (0, 2.0, "B5", 1.0, 0.82), (0, 3.0, "G5", 1.0, 0.70),
    # Bar 1 (G/B)
    (1, 0.0, "A5", 1.0, 0.78), (1, 1.0, "G5", 1.0, 0.74), (1, 2.0, "D5", 2.0, 0.80),
    # Bar 2 (Am7)
    (2, 0.0, "E5", 1.0, 0.80), (2, 1.0, "C5", 1.0, 0.72), (2, 2.0, "G5", 1.5, 0.82), (2, 3.5, "E5", 0.5, 0.65),
    # Bar 3 (Em7)
    (3, 0.0, "D5", 1.0, 0.75), (3, 1.0, "B4", 1.0, 0.68), (3, 2.0, "E5", 2.0, 0.74),
    # Bar 4 (Fmaj7)
    (4, 0.0, "A4", 0.75, 0.72), (4, 0.75, "C5", 0.75, 0.78), (4, 1.5, "E5", 1.0, 0.84), (4, 2.5, "A5", 1.5, 0.86),
    # Bar 5 (C/E)
    (5, 0.0, "G5", 1.5, 0.82), (5, 1.5, "E5", 0.5, 0.68), (5, 2.0, "C5", 1.0, 0.76), (5, 3.0, "E5", 1.0, 0.72),
    # Bar 6 (Dm7)
    (6, 0.0, "F5", 1.0, 0.80), (6, 1.0, "E5", 0.5, 0.68), (6, 1.5, "D5", 1.0, 0.74), (6, 2.5, "C5", 1.5, 0.70),
    # Bar 7 (G7)
    (7, 0.0, "D5", 1.5, 0.78), (7, 1.5, "G4", 0.5, 0.62), (7, 2.0, "B4", 1.0, 0.72), (7, 3.0, "D5", 1.0, 0.76),

    # Bar 8 (Fmaj7)
    (8, 0.0, "A5", 1.5, 0.86), (8, 1.5, "G5", 0.5, 0.72), (8, 2.0, "E5", 1.0, 0.80), (8, 3.0, "F5", 1.0, 0.74),
    # Bar 9 (G6)
    (9, 0.0, "G5", 1.5, 0.84), (9, 1.5, "A5", 0.5, 0.76), (9, 2.0, "B5", 2.0, 0.86),
    # Bar 10 (Em7)
    (10, 0.0, "C6", 1.0, 0.82), (10, 1.0, "B5", 1.0, 0.76), (10, 2.0, "G5", 1.5, 0.80), (10, 3.5, "E5", 0.5, 0.66),
    # Bar 11 (Am7)
    (11, 0.0, "A5", 1.0, 0.82), (11, 1.0, "E5", 1.0, 0.72), (11, 2.0, "C5", 2.0, 0.74),
    # Bar 12 (Dm7)
    (12, 0.0, "F5", 1.0, 0.78), (12, 1.0, "A5", 1.0, 0.84), (12, 2.0, "G5", 1.0, 0.80), (12, 3.0, "F5", 1.0, 0.72),
    # Bar 13 (Em7)
    (13, 0.0, "E5", 1.5, 0.78), (13, 1.5, "G5", 0.5, 0.72), (13, 2.0, "B5", 1.5, 0.82), (13, 3.5, "G5", 0.5, 0.68),
    # Bar 14 (Fmaj7)
    (14, 0.0, "A5", 1.0, 0.84), (14, 1.0, "G5", 1.0, 0.76), (14, 2.0, "E5", 1.0, 0.74), (14, 3.0, "C5", 1.0, 0.68),
    # Bar 15 (G7 resolving cleanly into Bar 0 Cmaj7 E5)
    (15, 0.0, "D5", 1.5, 0.80), (15, 1.5, "E5", 0.5, 0.72), (15, 2.0, "F5", 1.0, 0.74), (15, 3.0, "D5", 1.0, 0.70),
]


def _add_circular(buf: np.ndarray, start_idx: int, sig: np.ndarray, gain_l: float, gain_r: float) -> None:
    """Add mono signal into stereo circular buffer so reverb/release tails wrap seamlessly."""
    n = len(sig)
    idx = (start_idx + np.arange(n)) % N_SAMPLES
    buf[idx, 0] += sig * gain_l
    buf[idx, 1] += sig * gain_r


def synth_celesta(freq: float, dur_s: float, vel: float = 1.0) -> np.ndarray:
    tail = min(2.2, max(dur_s + 1.0, 1.2))
    t = np.arange(int(tail * SR)) / SR
    attack = 1.0 - np.exp(-t * 140.0)
    # Soft music-box / celesta bell partials
    env1 = np.exp(-t * 2.1)
    env2 = np.exp(-t * 5.2)
    env3 = np.exp(-t * 9.5)
    sig = (
        0.66 * np.sin(2 * np.pi * freq * t) * env1
        + 0.24 * np.sin(2 * np.pi * freq * 2.0 * t) * env2
        + 0.08 * np.sin(2 * np.pi * freq * 3.0 * t) * env3
        + 0.04 * np.sin(2 * np.pi * freq * 4.0 * t) * np.exp(-t * 14.0)
    )
    return sig * attack * 0.22 * vel


def synth_harp(freq: float) -> np.ndarray:
    tail = 1.8
    t = np.arange(int(tail * SR)) / SR
    attack = 1.0 - np.exp(-t * 220.0)
    sig = (
        0.74 * np.sin(2 * np.pi * freq * t) * np.exp(-t * 2.6)
        + 0.20 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 5.4)
        + 0.06 * np.sin(2 * np.pi * freq * 3.0 * t) * np.exp(-t * 9.0)
    )
    return sig * attack * 0.115


def synth_bass(freq: float, dur_s: float) -> np.ndarray:
    n = int(dur_s * SR)
    t = np.arange(n) / SR
    env = np.minimum(t / 0.045, 1.0) * np.exp(-t * 1.35)
    sig = 0.85 * np.sin(2 * np.pi * freq * t) + 0.15 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 3.5)
    return sig * env * 0.17


def synth_pad_chord(freqs: list[float], dur_s: float) -> np.ndarray:
    pad_dur = dur_s + 0.7
    t = np.arange(int(pad_dur * SR)) / SR
    env = np.sin(np.pi * np.clip(t / pad_dur, 0.0, 1.0)) ** 0.85
    # Slight gentle detune chorus for warmth
    acc = np.zeros_like(t)
    for f in freqs:
        acc += 0.50 * np.sin(2 * np.pi * f * t)
        acc += 0.25 * np.sin(2 * np.pi * (f * 1.0022) * t)
        acc += 0.25 * np.sin(2 * np.pi * (f * 0.9978) * t)
        acc += 0.06 * np.sin(2 * np.pi * f * 2.0 * t)
    return (acc / max(1, len(freqs))) * env * 0.14


def apply_circular_reverb(stereo: np.ndarray) -> np.ndarray:
    taps = [
        (0.087, 0.22, 0.10),
        (0.143, 0.12, 0.21),
        (0.219, 0.18, 0.14),
        (0.317, 0.10, 0.16),
        (0.461, 0.09, 0.08),
    ]
    wet = np.zeros_like(stereo)
    for delay_s, gl, gr in taps:
        shift = int(delay_s * SR)
        wet[:, 0] += np.roll(stereo[:, 1], shift) * gl + np.roll(stereo[:, 0], shift) * (gl * 0.45)
        wet[:, 1] += np.roll(stereo[:, 0], shift) * gr + np.roll(stereo[:, 1], shift) * (gr * 0.45)
    return stereo * 0.80 + wet * 0.36


def gentle_ocean_shimmer(rng: np.random.Generator) -> np.ndarray:
    # Seamless pink-ish gentle surf noise modulated by slow cosine cycles (exact integer cycles in 40s)
    white_l = rng.standard_normal(N_SAMPLES)
    white_r = rng.standard_normal(N_SAMPLES)
    freqs = np.fft.rfftfreq(N_SAMPLES, d=1.0 / SR)
    # Warm low-pass shaping (peak gently around 120–420 Hz, rolling off steeply above 700 Hz)
    filt = np.exp(-((freqs / 340.0) ** 2)) * (1.0 - np.exp(-((freqs / 45.0) ** 2)))
    surf_l = np.fft.irfft(np.fft.rfft(white_l) * filt, n=N_SAMPLES)
    surf_r = np.fft.irfft(np.fft.rfft(white_r) * filt, n=N_SAMPLES)
    t = np.arange(N_SAMPLES) / SR
    lfo_l = 0.55 + 0.45 * np.sin(2 * np.pi * (4.0 / DURATION) * t)
    lfo_r = 0.55 + 0.45 * np.sin(2 * np.pi * (4.0 / DURATION) * t + 1.1)
    peak = max(np.max(np.abs(surf_l)), np.max(np.abs(surf_r)), 1e-6)
    return np.stack([(surf_l / peak) * lfo_l * 0.022, (surf_r / peak) * lfo_r * 0.022], axis=1)


def main() -> None:
    rng = np.random.default_rng(20261223)
    mix = np.zeros((N_SAMPLES, 2), dtype=np.float64)

    for bar_idx, (bass_name, chord_names, arp_names) in enumerate(PROGRESSION):
        bar_start_s = bar_idx * BAR
        bar_start = int(round(bar_start_s * SR))

        # Warm sustained pad
        pad = synth_pad_chord([NOTE_MAP[n] for n in chord_names], BAR)
        _add_circular(mix, bar_start, pad, 0.85, 0.85)

        # Gentle root bass on beats 1 and 3
        bass_f = NOTE_MAP[bass_name]
        b1 = synth_bass(bass_f, BEAT * 2.1)
        b2 = synth_bass(bass_f * 1.0, BEAT * 1.9) * 0.72
        _add_circular(mix, bar_start, b1, 0.92, 0.92)
        _add_circular(mix, bar_start + int(round(BEAT * 2.0 * SR)), b2, 0.92, 0.92)

        # Alternating stereo plucked harp / kalimba eighth-note arpeggios
        for step, nname in enumerate(arp_names):
            t_idx = bar_start + int(round(step * (BEAT * 0.5) * SR))
            vel = 1.0 if step % 4 == 0 else 0.76
            note = synth_harp(NOTE_MAP[nname]) * vel
            pan = 0.30 if step % 2 == 0 else 0.70
            _add_circular(mix, t_idx, note, 1.0 - pan * 0.55, 0.45 + pan * 0.55)

    # Celesta lead melody (centered slightly warm right/left shimmer)
    for bar_idx, beat_off, nname, dur_beats, vel in MELODY:
        t_idx = int(round((bar_idx * BAR + beat_off * BEAT) * SR))
        note = synth_celesta(NOTE_MAP[nname], dur_beats * BEAT, vel=vel)
        _add_circular(mix, t_idx, note, 0.96, 1.00)

    # Circular stereo reverb + subtle ocean breeze shimmer
    mix = apply_circular_reverb(mix)
    mix += gentle_ocean_shimmer(rng)

    # Gentle warm master limiting / normalization to ~-1.5 dBFS peak
    mix = np.tanh(mix * 1.08) / np.tanh(1.08)
    peak = float(np.max(np.abs(mix)))
    if peak > 0:
        mix = mix * (0.84 / peak)

    pcm16 = np.clip(mix * 32767.0, -32768, 32767).astype(np.int16)
    OUT_MP3.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        wav_path = Path(tf.name)
    try:
        with wave.open(str(wav_path), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            wf.writeframes(pcm16.tobytes())

        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(wav_path),
                "-codec:a",
                "libmp3lame",
                "-b:a",
                "128k",
                "-ar",
                str(SR),
                "-ac",
                "2",
                str(OUT_MP3),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
    finally:
        wav_path.unlink(missing_ok=True)

    size_b = OUT_MP3.stat().st_size
    print(f"Generated {OUT_MP3} ({size_b} bytes, target={DURATION:.1f}s)")


if __name__ == "__main__":
    main()
