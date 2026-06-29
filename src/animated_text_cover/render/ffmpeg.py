from __future__ import annotations

import shutil
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory


class FFmpegError(RuntimeError):
    pass


def require_ffmpeg() -> str:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise FFmpegError("FFmpeg was not found on PATH.")
    return ffmpeg


def encode_vp9_alpha(
    input_path: Path,
    output_path: Path,
    fps: int,
    cancel_requested: Callable[[], bool] | None = None,
    progress_callback: Callable[[int, str], None] | None = None,
) -> None:
    ffmpeg = require_ffmpeg()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    command = [
        ffmpeg,
        "-y",
        "-i",
        str(input_path),
        "-r",
        str(fps),
        "-c:v",
        "libvpx-vp9",
        "-pix_fmt",
        "yuva420p",
        "-auto-alt-ref",
        "0",
        "-an",
        str(output_path),
    ]
    returncode, stderr = _run_cancellable(command, cancel_requested, progress_callback)
    if returncode != 0:
        raise FFmpegError(
            "FFmpeg failed while encoding VP9 alpha WebM.\n"
            f"Command: {' '.join(command)}\n"
            f"STDERR:\n{stderr.strip()}"
        )


def encode_prores_4444(
    input_path: Path,
    output_path: Path,
    fps: int,
    cancel_requested: Callable[[], bool] | None = None,
    progress_callback: Callable[[int, str], None] | None = None,
) -> None:
    ffmpeg = require_ffmpeg()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    command = [
        ffmpeg,
        "-y",
        "-i",
        str(input_path),
        "-r",
        str(fps),
        "-c:v",
        "prores_ks",
        "-profile:v",
        "4444",
        "-pix_fmt",
        "yuva444p10le",
        "-vendor",
        "apl0",
        "-an",
        str(output_path),
    ]
    returncode, stderr = _run_cancellable(command, cancel_requested, progress_callback)
    if returncode != 0:
        raise FFmpegError(
            "FFmpeg failed while encoding ProRes 4444 MOV.\n"
            f"Command: {' '.join(command)}\n"
            f"STDERR:\n{stderr.strip()}"
        )


def _run_cancellable(
    command: list[str],
    cancel_requested: Callable[[], bool] | None,
    progress_callback: Callable[[int, str], None] | None = None,
) -> tuple[int, str]:
    with TemporaryDirectory(prefix="animated-text-cover-ffmpeg-") as temp_dir:
        temp_path = Path(temp_dir)
        stdout_path = temp_path / "ffmpeg.stdout.log"
        stderr_path = temp_path / "ffmpeg.stderr.log"
        with stdout_path.open("w", encoding="utf-8", errors="replace") as stdout_file:
            with stderr_path.open("w", encoding="utf-8", errors="replace") as stderr_file:
                process = subprocess.Popen(
                    command,
                    stdout=stdout_file,
                    stderr=stderr_file,
                    text=True,
                )
                started_at = time.monotonic()
                last_progress = -1
                while process.poll() is None:
                    if cancel_requested and cancel_requested():
                        process.terminate()
                        try:
                            process.wait(timeout=3)
                        except subprocess.TimeoutExpired:
                            process.kill()
                            process.wait()
                        raise FFmpegError("Render cancelled.")
                    if progress_callback:
                        elapsed = time.monotonic() - started_at
                        ratio = min(0.96, elapsed / 8.0)
                        percent = int(84 + 14 * ratio)
                        if percent != last_progress:
                            progress_callback(percent, "Encoding export")
                            last_progress = percent
                    time.sleep(0.1)

        stderr = stderr_path.read_text(encoding="utf-8", errors="replace")
        return process.returncode, stderr
