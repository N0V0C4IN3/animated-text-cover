# Animated Text Cover

Animated Text Cover is a Python desktop tool for creating transparent animated
text overlays for short-form videos. It is built around Manim for final renders
and PySide6 for the GUI.

The main target workflow is DaVinci Resolve with vertical TikTok, Instagram
Reels, and YouTube Shorts videos.

## Features

- PySide6 desktop GUI
- Transparent ProRes 4444 `.mov` export for DaVinci Resolve
- Optional transparent VP9 `.webm` export
- Vertical-first defaults: `1080x1920`, `30 fps`
- Multi-line text input
- Font, size, color, stroke, and line-spacing controls
- Optional emoji or image/SVG logo layer above the text
- Approximate live preview with checkerboard transparency background
- Safe-area guide for vertical video
- Play, restart, and loop preview controls
- Cancel button for active exports
- CLI render commands for smoke tests and automation

## Animation Styles

Current presets:

- `Fade Scale` - fades and scales in, then fades/scales out
- `Slide Up` - slides up into place and exits upward
- `Word by Word` - reveals words one at a time, then hides them in reverse
- `Typewriter` - reveals text letter by letter, then removes it in reverse
- `Wave` - fades in and applies a Manim wave motion
- `Glitch Snap` - RGB-offset snap/glitch intro and outro
- `Signal Flicker` - quick digital flicker intro and outro
- `Echo Trail` - text enters with trailing echoes

## Requirements

- Python 3.11+
- Manim
- FFmpeg available on `PATH`
- PySide6

On Windows, FFmpeg can be installed with Scoop:

```powershell
scoop install ffmpeg
```

## Setup

From the project folder:

```powershell
python -m pip install -e .
```

Check dependencies:

```powershell
python -m animated_text_cover doctor
```

## Run The GUI

```powershell
cd C:\Users\Кирилл\source\repos\animated-text-cover
python -m animated_text_cover gui
```

The default export format is `.mov`, because ProRes 4444 works better in
DaVinci Resolve than VP9-alpha WebM on many Windows setups.

## CLI Usage

Render a transparent alpha diagnostic:

```powershell
python -m animated_text_cover render-alpha-test --output exports/alpha-test.mov
```

Render custom text:

```powershell
python -m animated_text_cover render-demo `
  --text "FIRST LINE`nSECOND LINE" `
  --animation typewriter `
  --output exports/typewriter.mov
```

Available animation IDs:

```text
fade_scale
slide_up
word_by_word
typewriter
wave
glitch_snap
signal_flicker
echo_trail
```

Render with an SVG or image logo:

```powershell
python -m animated_text_cover render-demo `
  --text "LOGO`nTITLE" `
  --animation glitch_snap `
  --asset-mode image `
  --asset-path path\to\logo.svg `
  --output exports/logo-title.mov
```

Render with an emoji/symbol asset:

```powershell
python -m animated_text_cover render-demo `
  --text "NEW DROP" `
  --asset-mode emoji `
  --asset-emoji "🔥" `
  --output exports/emoji-title.mov
```

## DaVinci Resolve Notes

Use `.mov` exports for Resolve:

```powershell
python -m animated_text_cover render-demo --text "TITLE" --output exports/title.mov
```

The `.mov` export uses ProRes 4444 with alpha. If Resolve imports `.webm` files
as offline media, use `.mov`.

## Project Structure

```text
animated-text-cover/
  pyproject.toml
  README.md
  src/
    animated_text_cover/
      cli.py
      models.py
      gui/
        app.py
      render/
        ffmpeg.py
        manim_job.py
        pipeline.py
  tests/
```

## Development

Run tests:

```powershell
python -m pytest
```

Run syntax checks:

```powershell
python -m compileall src tests
```

## Troubleshooting

If the GUI says Manim is missing:

```powershell
python -m pip install manim
python -m animated_text_cover doctor
```

If DaVinci Resolve shows WebM files as offline media, export `.mov` instead.

If a render is taking too long, use the GUI `Cancel` button. The app terminates
the active Manim or FFmpeg subprocess.

## Roadmap

- Named user presets
- More animation controls per preset
- Transparent GIF export
- Custom output folders and recent exports
- Better preview parity with final Manim output
- Per-asset animation controls
