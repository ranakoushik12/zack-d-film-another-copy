"""Modular TTS, procedural SFX/music synthesis, and FFmpeg audio mixing."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from studio_core.adapters import AdapterNotConfiguredError
from studio_core.approval import require_user_approval
from studio_core.config_loader import get_studio_root, load_studio_config


def _write_wav(path: Path, samples: np.ndarray, sample_rate: int = 44100) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(samples, -0.98, 0.98)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())


def _synthesize_spoken_cadence_wav(
    text: str,
    duration_sec: float,
    output_path: Path,
    sample_rate: int = 44100,
) -> None:
    """Offline deterministic speech-cadence guide track (used when online TTS is not chosen)."""
    n_samples = max(int(sample_rate * 0.2), int(round(duration_sec * sample_rate)))
    t = np.linspace(0.0, duration_sec, n_samples, endpoint=False)
    words = max(1, len(text.split()))
    # Gentle syllabic envelope modulating a warm mid-low harmonic pad so audio is clearly audible & non-harsh
    syllable_hz = max(2.2, min(4.5, (words * 1.4) / max(0.5, duration_sec)))
    env = 0.5 + 0.5 * np.sin(2.0 * np.pi * syllable_hz * t)
    fade = np.minimum(1.0, np.minimum(t / 0.05, (duration_sec - t) / 0.05))
    fade = np.maximum(0.0, fade)
    carrier = (
        0.55 * np.sin(2.0 * np.pi * 196.0 * t)
        + 0.28 * np.sin(2.0 * np.pi * 293.66 * t)
        + 0.17 * np.sin(2.0 * np.pi * 392.0 * t)
    )
    signal = 0.22 * carrier * env * fade
    _write_wav(output_path, signal, sample_rate)


def synthesize_sfx_library(sfx_dir: Path, sample_rate: int = 44100) -> Dict[str, Path]:
    """Generate clean public-domain procedural SFX WAVs into assets/sound_effects/."""
    sfx_dir.mkdir(parents=True, exist_ok=True)
    specs = {
        "whoosh_in": (0.35, "sweep_up"),
        "attention_chime": (0.45, "chime"),
        "soft_pop": (0.14, "pop"),
        "rising_tension": (0.75, "sweep_up"),
        "tick_pulse": (0.18, "tick"),
        "impact_sub": (0.40, "impact"),
        "reveal_chime": (0.65, "chime"),
    }
    paths: Dict[str, Path] = {}
    for name, (dur, kind) in specs.items():
        p = sfx_dir / f"{name}.wav"
        n = int(round(dur * sample_rate))
        t = np.linspace(0.0, dur, n, endpoint=False)
        env = np.exp(-5.0 * t / dur)
        if kind == "sweep_up":
            freq = np.linspace(140.0, 620.0, n)
            phase = 2.0 * np.pi * np.cumsum(freq) / sample_rate
            sig = 0.35 * np.sin(phase) * np.sin(np.pi * t / dur)
        elif kind == "chime":
            sig = 0.32 * (np.sin(2 * np.pi * 523.25 * t) + 0.6 * np.sin(2 * np.pi * 783.99 * t)) * env
        elif kind == "pop":
            freq = np.linspace(380.0, 120.0, n)
            sig = 0.40 * np.sin(2 * np.pi * np.cumsum(freq) / sample_rate) * env
        elif kind == "tick":
            sig = 0.35 * np.sin(2 * np.pi * 1100.0 * t) * np.exp(-22.0 * t)
        else:  # impact
            freq = np.linspace(130.0, 48.0, n)
            sig = 0.48 * np.sin(2 * np.pi * np.cumsum(freq) / sample_rate) * env
        _write_wav(p, sig, sample_rate)
        paths[name] = p
    return paths


def synthesize_ambient_music(music_path: Path, duration_sec: float, sample_rate: int = 44100) -> Path:
    """Create a subtle, royalty-free ambient chord pad matching total video duration."""
    n = max(sample_rate, int(round(duration_sec * sample_rate)))
    t = np.linspace(0.0, duration_sec, n, endpoint=False)
    # Warm C-minor/F-major curiosity ambient drone
    pad = (
        0.35 * np.sin(2 * np.pi * 130.81 * t)
        + 0.25 * np.sin(2 * np.pi * 196.00 * t)
        + 0.20 * np.sin(2 * np.pi * 233.08 * t)
        + 0.15 * np.sin(2 * np.pi * 261.63 * t)
    )
    pulse = 0.75 + 0.25 * np.sin(2 * np.pi * 0.35 * t)
    fade = np.minimum(1.0, np.minimum(t / 0.8, (duration_sec - t) / 0.8))
    fade = np.maximum(0.0, fade)
    _write_wav(music_path, 0.14 * pad * pulse * fade, sample_rate)
    return music_path


def _generate_tts_clip(
    text: str,
    target_duration: float,
    out_wav: Path,
    provider: str,
    voice: str,
    approved: bool = False,
) -> Path:
    prov = provider.lower().strip()
    if prov == "openai_tts":
        require_user_approval("Call external OpenAI TTS API", approved_flag=approved)
        api_key = os.environ.get("OPENAI_TTS_KEY") or os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise AdapterNotConfiguredError(
                "OpenAI TTS requested but OPENAI_TTS_KEY/OPENAI_API_KEY is not set."
            )
        raise NotImplementedError("OpenAI TTS HTTP integration requires configuring your API client.")

    if prov == "edge_tts":
        edge_bin = shutil.which("edge-tts")
        if not edge_bin:
            raise RuntimeError("edge-tts CLI not found on PATH.")
        mp3_tmp = out_wav.with_suffix(".mp3")
        cmd = [edge_bin, "--voice", voice, "--text", text, "--write-media", str(mp3_tmp)]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if proc.returncode != 0 or not mp3_tmp.exists():
            raise RuntimeError(f"edge-tts failed: {proc.stderr.strip()}")
        conv = subprocess.run(
            ["ffmpeg", "-y", "-i", str(mp3_tmp), "-ar", "44100", "-ac", "1", str(out_wav)],
            capture_output=True,
            text=True,
        )
        if conv.returncode != 0:
            raise RuntimeError(f"FFmpeg WAV conversion failed: {conv.stderr.strip()}")
        return out_wav

    if prov == "espeak":
        espeak_bin = shutil.which("espeak-ng") or shutil.which("espeak")
        if not espeak_bin:
            raise RuntimeError("espeak / espeak-ng binary not found.")
        subprocess.run([espeak_bin, "-w", str(out_wav), text], check=True)
        return out_wav

    # Default offline deterministic fallback: local_synth
    _synthesize_spoken_cadence_wav(text, target_duration, out_wav)
    return out_wav


def _read_wav_mono(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        frames = wf.readframes(wf.getnframes())
        arr = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32767.0
        if wf.getnchannels() > 1:
            arr = arr.reshape(-1, wf.getnchannels()).mean(axis=1)
        return arr


def build_project_audio(
    project_dir: Path,
    storyboard: Dict[str, Any],
    tts_provider: Optional[str] = None,
    approved: bool = False,
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Generate voiceover, SFX, ambient music, and normalized master audio for a project."""
    studio_root = root or get_studio_root()
    cfg = load_studio_config(studio_root)
    audio_cfg = cfg.get("audio", {})
    sample_rate = int(audio_cfg.get("sample_rate", 44100))
    provider = tts_provider or audio_cfg.get("tts_provider", "local_synth")
    voice = audio_cfg.get("edge_tts_voice", "en-US-AndrewNeural")

    audio_dir = project_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    sfx_lib = synthesize_sfx_library(studio_root / "assets" / "sound_effects", sample_rate)

    scenes = storyboard.get("scenes", [])
    total_dur = float(storyboard.get("total_duration_sec", sum(float(s["duration"]) for s in scenes)))
    total_samples = max(sample_rate, int(round(total_dur * sample_rate)))

    voice_track = np.zeros(total_samples, dtype=np.float32)
    sfx_track = np.zeros(total_samples, dtype=np.float32)

    cursor_sec = 0.0
    actual_provider = provider
    for sc in scenes:
        sc_num = int(sc["scene_number"])
        dur = float(sc["duration"])
        vo_wav = audio_dir / f"voice_scene_{sc_num:02d}.wav"
        try:
            _generate_tts_clip(
                text=sc.get("narration", ""),
                target_duration=dur,
                out_wav=vo_wav,
                provider=provider,
                voice=voice,
                approved=approved,
            )
        except Exception:
            if provider == "edge_tts":
                actual_provider = "local_synth_fallback"
                _synthesize_spoken_cadence_wav(sc.get("narration", ""), dur, vo_wav, sample_rate)
            else:
                raise

        clip = _read_wav_mono(vo_wav)
        start_idx = int(round(cursor_sec * sample_rate))
        end_idx = min(total_samples, start_idx + len(clip))
        if end_idx > start_idx:
            voice_track[start_idx:end_idx] += clip[: end_idx - start_idx]

        # Overlay scene SFX at start of scene
        for sfx_idx, sfx_name in enumerate(sc.get("sound_effects", [])):
            sfx_path = sfx_lib.get(sfx_name, sfx_lib["soft_pop"])
            sfx_arr = _read_wav_mono(sfx_path)
            sfx_start = min(total_samples - 1, start_idx + int(sfx_idx * 0.2 * sample_rate))
            sfx_end = min(total_samples, sfx_start + len(sfx_arr))
            if sfx_end > sfx_start:
                sfx_track[sfx_start:sfx_end] += 0.45 * sfx_arr[: sfx_end - sfx_start]

        cursor_sec += dur

    music_path = studio_root / "assets" / "music" / "curiosity_ambient_bed.wav"
    synthesize_ambient_music(music_path, total_dur, sample_rate)
    music_arr = _read_wav_mono(music_path)[:total_samples]
    if len(music_arr) < total_samples:
        music_arr = np.pad(music_arr, (0, total_samples - len(music_arr)))

    raw_mix = voice_track * 0.90 + sfx_track * 0.55 + music_arr * 0.25
    raw_mix_path = audio_dir / "raw_mix.wav"
    _write_wav(raw_mix_path, raw_mix, sample_rate)

    master_wav = audio_dir / "master_audio.wav"
    norm_cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(raw_mix_path),
        "-af",
        "loudnorm=I=-14:TP=-1.5:LRA=11",
        "-ar",
        str(sample_rate),
        "-ac",
        "1",
        str(master_wav),
    ]
    proc = subprocess.run(norm_cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not master_wav.exists():
        raise RuntimeError(f"FFmpeg audio normalization failed: {proc.stderr[-300:]}")

    meta = {
        "tts_provider_requested": provider,
        "tts_provider_used": actual_provider,
        "duration_sec": round(total_dur, 2),
        "sample_rate": sample_rate,
        "master_audio_path": str(master_wav),
    }
    (audio_dir / "audio_manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta
