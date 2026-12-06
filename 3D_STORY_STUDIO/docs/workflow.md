# 13-Step Production Workflow

1. **Generate 20 Ideas**: `python main.py ideas` ranks 20 original ideas across 13 categories using a weighted formula (`0.25*curiosity + 0.15*emotional_engagement + 0.20*visual_potential + 0.15*simplicity + 0.15*retention_potential + 0.10*topic_originality`).
2. **Choose an Idea**: Inspect `output/scripts/ideas_latest.json` and pick a title or ID.
3. **Generate Researched Script**: `python main.py script --idea "<title>"` writes `HOOK -> CONTEXT -> ESCALATION -> PAYOFF` script + `output/projects/<timestamp_slug>/`.
4. **Analyze Retention**: `python main.py analyze --script output/scripts/latest.json` checks hook speed (<2.8s), filler words, duration (30–60s), and scene pacing.
5. **Generate Storyboard**: `python main.py storyboard --script output/scripts/latest.json` builds a 9:16 vertical storyboard.
6. **Scene Breakdown**: `scripts/scene_breakdown.py` produces frame-accurate `scene_XX_spec.json` files.
7. **Asset Check & Loading**: `rendering/render_manager.py` verifies props, environments, and character specs against `assets/models/asset_manifest.json`.
8. **Animate Scenes**: `animation/blender_scene_generator.py` writes `scene_XX_blender.py` with `character_controller`, `camera_controller`, `lighting_controller`, and `animation_presets`.
9. **Render Scenes**: `python main.py render --project output/projects/latest` renders each scene with automatic retries (`render_queue.json`).
10. **Generate Narration & Audio**: `editing/audio_manager.py` generates TTS/voiceover, mixes synthesized SFX and ambient bed, and normalizes to `-14 LUFS`.
11. **Assemble Final Video**: `editing/video_assembler.py` normalizes and concatenates scenes to `1080×1920 @ 30fps`.
12. **Quality Control**: `rendering/quality_checker.py` validates durations, assets, character consistency, `ffprobe` video/audio streams, and subtitles.
13. **Export Final MP4**: `python main.py export --project output/projects/latest` writes final MP4 to `output/final_videos/` and thumbnail concept PNG to `output/thumbnails/`.
