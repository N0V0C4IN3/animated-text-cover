from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .models import ANIMATION_PRESETS, RenderSettings
from .render.ffmpeg import FFmpegError, require_ffmpeg
from .render.manim_job import ManimError, require_manim
from .render.pipeline import RenderError, render_webm


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="animated-text-cover",
        description="Render transparent animated text overlays.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser(
        "doctor",
        help="Check whether Manim and FFmpeg are available.",
    )

    subparsers.add_parser(
        "gui",
        help="Launch the desktop GUI.",
    )

    demo = subparsers.add_parser(
        "render-demo",
        help="Render the milestone-1 transparent WebM demo.",
    )
    demo.add_argument("--text", required=True, help="Text to render. Use \\n for line breaks.")
    demo.add_argument("--output", required=True, help="Output .mov or .webm path.")
    demo.add_argument("--font", default="Arial", help="Font family. Default: Arial.")
    demo.add_argument("--font-size", type=float, default=110.0, help="Font size. Default: 110.")
    demo.add_argument("--color", default="#FFFFFF", help="Text color. Default: #FFFFFF.")
    demo.add_argument("--stroke-color", default="#000000", help="Stroke color. Default: #000000.")
    demo.add_argument("--stroke-width", type=float, default=4.0, help="Stroke width. Default: 4.")
    demo.add_argument("--duration", type=float, default=3.0, help="Total duration in seconds.")
    demo.add_argument("--intro", type=float, default=0.6, help="Intro duration in seconds.")
    demo.add_argument("--outro", type=float, default=0.6, help="Outro duration in seconds.")
    demo.add_argument(
        "--animation",
        choices=sorted(ANIMATION_PRESETS),
        default="fade_scale",
        help="Animation preset. Default: fade_scale.",
    )
    demo.add_argument("--width", type=int, default=1080, help="Canvas width. Default: 1080.")
    demo.add_argument("--height", type=int, default=1920, help="Canvas height. Default: 1920.")
    demo.add_argument("--fps", type=int, default=30, help="Frames per second. Default: 30.")
    demo.add_argument("--asset-mode", choices=["none", "emoji", "image"], default="none")
    demo.add_argument("--asset-path", default="", help="Image/SVG asset path.")
    demo.add_argument("--asset-emoji", default="", help="Emoji asset text.")
    demo.add_argument("--asset-size", type=float, default=0.18, help="Asset width ratio. Default: 0.18.")
    demo.add_argument(
        "--asset-position",
        choices=["top", "bottom", "left", "right", "center"],
        default="top",
    )
    demo.add_argument(
        "--keep-temp",
        action="store_true",
        help="Keep the generated Manim job folder for debugging.",
    )

    alpha = subparsers.add_parser(
        "render-alpha-test",
        help="Render a transparent diagnostic WebM for checking alpha in DaVinci Resolve.",
    )
    alpha.add_argument("--output", required=True, help="Output .webm path.")
    alpha.add_argument("--keep-temp", action="store_true", help="Keep the generated Manim job folder.")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "doctor":
        return run_doctor()

    if args.command == "gui":
        from .gui.app import run_gui

        return run_gui()

    if args.command == "render-demo":
        text = args.text.replace("\\n", "\n")
        settings = RenderSettings(
            text=text,
            output_path=Path(args.output),
            width=args.width,
            height=args.height,
            fps=args.fps,
            duration=args.duration,
            intro_duration=args.intro,
            outro_duration=args.outro,
            font_family=args.font,
            font_size=args.font_size,
            text_color=args.color,
            stroke_color=args.stroke_color,
            stroke_width=args.stroke_width,
            animation_preset_id=args.animation,
            asset_mode=args.asset_mode,
            asset_path=Path(args.asset_path) if args.asset_path else None,
            asset_emoji=args.asset_emoji,
            asset_size_ratio=args.asset_size,
            asset_position=args.asset_position,
        )

        try:
            result = render_webm(settings, keep_temp=args.keep_temp)
        except RenderError as exc:
            print(f"Render failed: {exc}", file=sys.stderr)
            return 1

        print(f"Rendered: {result.output_path}")
        if result.job_dir and args.keep_temp:
            print(f"Kept temp job: {result.job_dir}")
        return 0

    if args.command == "render-alpha-test":
        settings = RenderSettings(
            text="ALPHA\nTEST",
            output_path=Path(args.output),
            font_size=140.0,
            stroke_width=5.0,
        )
        try:
            result = render_webm(settings, keep_temp=args.keep_temp)
        except RenderError as exc:
            print(f"Render failed: {exc}", file=sys.stderr)
            return 1

        print(f"Rendered alpha test: {result.output_path}")
        if result.job_dir and args.keep_temp:
            print(f"Kept temp job: {result.job_dir}")
        return 0

    parser.error(f"Unknown command: {args.command}")
    return 2


def run_doctor() -> int:
    ok = True

    try:
        manim = require_manim()
        print(f"Manim: OK ({manim})")
    except ManimError as exc:
        print(f"Manim: MISSING - {exc}")
        ok = False

    try:
        ffmpeg = require_ffmpeg()
        print(f"FFmpeg: OK ({ffmpeg})")
    except FFmpegError as exc:
        print(f"FFmpeg: MISSING - {exc}")
        ok = False

    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
