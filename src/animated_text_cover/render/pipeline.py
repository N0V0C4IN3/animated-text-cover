from __future__ import annotations

import shutil
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from animated_text_cover.models import RenderSettings
from animated_text_cover.render.ffmpeg import FFmpegError, encode_prores_4444, encode_vp9_alpha
from animated_text_cover.render.manim_job import ManimError, render_scene, write_scene_file


class RenderError(RuntimeError):
    pass


@dataclass(frozen=True)
class RenderResult:
    output_path: Path
    manim_output_path: Path
    job_dir: Path | None


def render_webm(
    settings: RenderSettings,
    keep_temp: bool = False,
    cancel_requested: Callable[[], bool] | None = None,
    progress_callback: Callable[[int, str], None] | None = None,
) -> RenderResult:
    try:
        settings.validate()
    except ValueError as exc:
        raise RenderError(str(exc)) from exc

    job_dir = Path(tempfile.mkdtemp(prefix="animated-text-cover-"))
    try:
        _report(progress_callback, 2, "Preparing render")
        scene_path = write_scene_file(job_dir, settings)
        _raise_if_cancelled(cancel_requested)
        _report(progress_callback, 6, "Starting Manim")
        manim_output = render_scene(
            job_dir,
            scene_path,
            settings,
            cancel_requested=cancel_requested,
            progress_callback=progress_callback,
        )
        _raise_if_cancelled(cancel_requested)
        _report(progress_callback, 83, "Preparing export")
        suffix = settings.output_path.suffix.lower()
        if suffix == ".webm":
            encode_vp9_alpha(
                manim_output,
                settings.output_path,
                settings.fps,
                cancel_requested=cancel_requested,
                progress_callback=progress_callback,
            )
        elif suffix == ".mov":
            encode_prores_4444(
                manim_output,
                settings.output_path,
                settings.fps,
                cancel_requested=cancel_requested,
                progress_callback=progress_callback,
            )
        else:
            raise RenderError(f"Unsupported output extension: {settings.output_path.suffix}")
        _report(progress_callback, 100, "Export complete")
        return RenderResult(
            output_path=settings.output_path.resolve(),
            manim_output_path=manim_output,
            job_dir=job_dir if keep_temp else None,
        )
    except (ManimError, FFmpegError, OSError) as exc:
        raise RenderError(str(exc)) from exc
    finally:
        if not keep_temp:
            shutil.rmtree(job_dir, ignore_errors=True)


def _raise_if_cancelled(cancel_requested: Callable[[], bool] | None) -> None:
    if cancel_requested and cancel_requested():
        raise RenderError("Render cancelled.")


def _report(progress_callback: Callable[[int, str], None] | None, percent: int, phase: str) -> None:
    if progress_callback:
        progress_callback(max(0, min(100, percent)), phase)
