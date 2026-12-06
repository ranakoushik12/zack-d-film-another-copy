# Installation Guide

## Prerequisites
- **Python 3.10+** (tested on Python 3.12 and 3.14)
- **FFmpeg & FFprobe** on `PATH` (for video assembly, loudness normalization, subtitle burn-in, and QC probing)
- **Blender 4.2+** (optional locally; required for `blender_local` and `github_actions_cpu` rendering backends; `software_3d` preview works without Blender)

## Python Setup
```bash
cd 3D_STORY_STUDIO
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

> Note: `studio_core/config_loader.py` includes a built-in pure-Python YAML fallback, so `config.yaml` and `render.yml` load even in constrained environments without `PyYAML`.

## Optional Providers
- **Natural Online Voiceover**: Set `tts_provider: "edge_tts"` in `config.yaml` or pass `--tts edge_tts` (uses `edge-tts` CLI when online).
- **Offline Audio**: Default `local_synth` requires zero internet access and synthesizes cadence audio, SFX, and ambient music with `numpy` + `FFmpeg`.
- **External GPU / AI 3D / LLM Adapters**: Configure credentials in `.env` (never commit `.env`). Expensive operations require explicit `--approve` or interactive confirmation.
