# 3D_STORY_STUDIO — Lumen Lab 3D Production System

An original, modular, Python + Blender + FFmpeg production studio for creating vertical `9:16` (`1080×1920`, `30 fps`) curiosity-driven 3D educational Shorts.

## Creative Identity
- **Channel / Studio Name**: Lumen Lab 3D
- **Main Character**: **Kip Lumen** (24-year-old curious field investigator in a terracotta quilted vest, slate-teal turtleneck, charcoal utility trousers, brass pocket magnifier, and tousled dark-chestnut hair with a front-left cowlick).
- **Secondary Characters**: **Dr. Mira Solis** and **Pip-Bot** (floating holographic demonstrator drone).
- **Factual Integrity**: Factual educational topics (`factual_educational`) are strictly separated from thought experiments (`hypothetical_entertainment`), and all factual topics carry verifiable public scientific citations in `research/topic_database.json`.

## Project Layout
```
3D_STORY_STUDIO/
├── main.py                  # CLI entry point
├── config.yaml              # Studio, script, audio, and export settings
├── render.yml               # Root Blender & quality preset configuration
├── .github/workflows/render.yml # CI validation & lightweight CPU render workflow
├── studio_core/             # Config/YAML loader, paths, models, approval gate, adapters
├── characters/              # Character bible, canonical JSON specs, Blender rig, consistency validator
├── scripts/                 # Idea engine, trend research, scriptwriter, retention analyzer, storyboard, metadata
├── animation/               # Blender bpy scene/character/camera/lighting controllers & software_3d preview
├── rendering/               # Render backends, persistent queue, retry orchestration, QC checker
├── editing/                 # Audio/TTS manager, SRT/ASS subtitles, FFmpeg video assembly, final export
├── assets/                  # Procedural models, materials, environments, SFX, music, fonts
├── research/                # Topic database (13 categories) & credible source registry
├── templates/               # JSON schemas for scripts, storyboards, and scenes
├── output/                  # Scripts, storyboards, scenes, renders, audio, thumbnails, final_videos
└── docs/                    # Installation, workflow, character guide, troubleshooting
```

## Quick Start
1. **Inspect Studio Status**
   ```bash
   python main.py status
   ```
2. **Generate 20 Ranked Original Ideas**
   ```bash
   python main.py ideas
   ```
3. **Generate & Analyze a Researched Script**
   ```bash
   python main.py script --idea "What Happens If You Never Sleep?"
   python main.py analyze --script output/scripts/latest.json
   ```
4. **Build the 9:16 Storyboard**
   ```bash
   python main.py storyboard --script output/scripts/latest.json
   ```
5. **Render Scenes**
   - Uses local Blender (`blender_local`) when `blender` is installed, or falls back to the honest local 3D perspective software preview renderer (`software_3d`) when Blender is unavailable:
   ```bash
   python main.py render --project output/projects/latest --backend auto --quality draft
   ```
6. **Assemble Audio, Subtitles, Thumbnail & Export Final 1080×1920 MP4**
   ```bash
   python main.py export --project output/projects/latest
   ```
7. **Run Automated Tests**
   ```bash
   python -m unittest discover -s tests -v
   ```

## Rendering Backends
- `blender_local`: Invokes local `blender --background --python ...` with Eevee Next or Cycles. Fails explicitly if Blender is missing.
- `github_actions_cpu`: Lightweight CPU Cycles render profile designed for `.github/workflows/render.yml`.
- `external_gpu`: Configurable adapter requiring `EXTERNAL_GPU_PROVIDER`, `EXTERNAL_GPU_ENDPOINT`, and `EXTERNAL_GPU_API_KEY` (via `.env` or GitHub Secrets).
- `software_3d`: Local `numpy` + `Pillow` + `FFmpeg` 3D perspective preview renderer for devices without Blender (explicitly tagged `is_blender_render: false`).

## Documentation
- [Installation Guide](docs/installation.md)
- [13-Step Production Workflow](docs/workflow.md)
- [Character Consistency Guide](docs/character_guide.md)
- [Troubleshooting](docs/troubleshooting.md)
