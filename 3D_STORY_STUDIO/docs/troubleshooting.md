# Troubleshooting

## Blender Not Found Locally
If `python main.py render --backend blender_local` reports that the `blender` executable was not found:
1. Install Blender 4.2+ and add it to `PATH`, or set `BLENDER_PATH=/path/to/blender` in `.env`.
2. Alternatively, run local previews without Blender using `--backend software_3d` (or `--backend auto`).
3. Note: `software_3d` renders a real 3D perspective preview via `numpy` + `Pillow` + `FFmpeg` and explicitly records `is_blender_render: false` in `render_manifest.json`.

## Approval Gate Blocked Non-Interactive Run
Production renders (`--quality production`) and paid external APIs require confirmation. Pass `--approve` on the CLI or set `STUDIO_AUTO_APPROVE=true` in CI.

## FFmpeg Subtitle Filter Errors
Ensure `ffmpeg` is compiled with `libass` (`ffmpeg -filters | grep ass`) and that a valid font exists in `assets/fonts/font_config.json`.
