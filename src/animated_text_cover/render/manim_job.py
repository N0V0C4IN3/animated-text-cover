from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

from animated_text_cover.models import RenderSettings


class ManimError(RuntimeError):
    pass


SCENE_CLASS_NAME = "GeneratedTextOverlay"


def require_manim() -> str:
    manim = shutil.which("manim")
    if manim:
        return manim

    completed = subprocess.run(
        [sys.executable, "-m", "manim", "--version"],
        capture_output=True,
        text=True,
    )
    if completed.returncode == 0:
        return sys.executable

    raise ManimError(
        "Manim was not found. Install it in the active environment with "
        "`python -m pip install manim`, or make the `manim` CLI available on PATH."
    )


def write_scene_file(job_dir: Path, settings: RenderSettings) -> Path:
    scene_path = job_dir / "scene.py"
    payload = {
        "text": settings.text,
        "width": settings.width,
        "height": settings.height,
        "fps": settings.fps,
        "duration": settings.duration,
        "intro_duration": settings.intro_duration,
        "hold_duration": settings.hold_duration,
        "outro_duration": settings.outro_duration,
        "font_family": settings.font_family,
        "font_size": settings.font_size,
        "text_color": settings.text_color,
        "text_opacity": settings.text_opacity,
        "stroke_color": settings.stroke_color,
        "stroke_width": settings.stroke_width,
        "max_text_width_ratio": settings.max_text_width_ratio,
        "line_spacing": settings.line_spacing,
        "animation_preset_id": settings.animation_preset_id,
        "asset_mode": settings.asset_mode,
        "asset_path": str(settings.asset_path.resolve()) if settings.asset_path else "",
        "asset_emoji": settings.asset_emoji,
        "asset_size_ratio": settings.asset_size_ratio,
        "asset_position": settings.asset_position,
    }

    scene_path.write_text(_scene_source(payload), encoding="utf-8")
    return scene_path


def render_scene(
    job_dir: Path,
    scene_path: Path,
    settings: RenderSettings,
    cancel_requested: Callable[[], bool] | None = None,
    progress_callback: Callable[[int, str], None] | None = None,
) -> Path:
    manim = require_manim()
    media_dir = job_dir / "media"
    if Path(manim).resolve() == Path(sys.executable).resolve():
        command = [manim, "-m", "manim"]
    else:
        command = [manim]

    command.extend(
        [
            str(scene_path),
            SCENE_CLASS_NAME,
            "--transparent",
            "--format",
            "mov",
            "--media_dir",
            str(media_dir),
            "-r",
            f"{settings.width},{settings.height}",
            "--fps",
            str(settings.fps),
            "-q",
            "h",
        ]
    )

    returncode, stdout, stderr = _run_cancellable(
        command,
        cwd=job_dir,
        cancel_requested=cancel_requested,
        progress_callback=progress_callback,
        progress_start=8,
        progress_end=82,
        expected_seconds=max(8.0, settings.duration * 11),
        phase="Rendering with Manim",
    )
    if returncode != 0:
        raise ManimError(
            "Manim failed while rendering the transparent scene.\n"
            f"Command: {' '.join(command)}\n"
            f"STDOUT:\n{stdout.strip()}\n"
            f"STDERR:\n{stderr.strip()}"
        )

    candidates = sorted(media_dir.rglob("*.mov"), key=lambda path: path.stat().st_mtime, reverse=True)
    if not candidates:
        candidates = sorted(media_dir.rglob("*.mp4"), key=lambda path: path.stat().st_mtime, reverse=True)
    if not candidates:
        raise ManimError(f"Manim completed but no video output was found under {media_dir}.")
    return candidates[0]


def _run_cancellable(
    command: list[str],
    cwd: Path,
    cancel_requested: Callable[[], bool] | None,
    progress_callback: Callable[[int, str], None] | None = None,
    progress_start: int = 0,
    progress_end: int = 100,
    expected_seconds: float = 10.0,
    phase: str = "Rendering",
) -> tuple[int, str, str]:
    stdout_path = cwd / "manim.stdout.log"
    stderr_path = cwd / "manim.stderr.log"
    with stdout_path.open("w", encoding="utf-8", errors="replace") as stdout_file:
        with stderr_path.open("w", encoding="utf-8", errors="replace") as stderr_file:
            process = subprocess.Popen(
                command,
                cwd=cwd,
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
                    raise ManimError("Render cancelled.")
                if progress_callback:
                    elapsed = time.monotonic() - started_at
                    ratio = min(0.96, elapsed / max(0.1, expected_seconds))
                    percent = int(progress_start + (progress_end - progress_start) * ratio)
                    if percent != last_progress:
                        progress_callback(percent, phase)
                        last_progress = percent
                time.sleep(0.1)

    stdout = stdout_path.read_text(encoding="utf-8", errors="replace")
    stderr = stderr_path.read_text(encoding="utf-8", errors="replace")
    return process.returncode, stdout, stderr


def _scene_source(payload: dict[str, object]) -> str:
    settings_json = json.dumps(payload, ensure_ascii=False, indent=2)
    return f'''from manim import *

SETTINGS = {settings_json}


class {SCENE_CLASS_NAME}(Scene):
    def construct(self):
        config.background_opacity = 0.0
        self.camera.background_opacity = 0.0
        frame_width = config.frame_width

        if SETTINGS["text"].strip():
            if SETTINGS["animation_preset_id"] == "word_by_word":
                text, tokens = self._build_word_group()
            else:
                text, tokens = self._build_line_group()
        else:
            text, tokens = None, []

        content = self._with_optional_asset(text)
        if content is None:
            raise ValueError("Text or an asset is required.")

        max_width = frame_width * SETTINGS["max_text_width_ratio"]
        if content.width > max_width:
            content.scale_to_fit_width(max_width)

        content.move_to(ORIGIN)
        preset_id = SETTINGS["animation_preset_id"]
        if preset_id == "word_by_word":
            self._animate_word_by_word(content, tokens)
        elif preset_id == "typewriter":
            self._animate_typewriter(content, tokens)
        elif preset_id == "slide_up":
            self._animate_slide_up(content)
        elif preset_id == "wave":
            self._animate_wave(content)
        elif preset_id == "glitch_snap":
            self._animate_glitch_snap(content)
        elif preset_id == "signal_flicker":
            self._animate_signal_flicker(content)
        elif preset_id == "echo_trail":
            self._animate_echo_trail(content)
        else:
            self._animate_fade_scale(content)

    def _build_line_group(self):
        lines = SETTINGS["text"].split("\\n")
        line_mobjects = []
        for line in lines:
            line_mobject = self._make_text(line if line else " ")
            line_mobjects.append(line_mobject)

        group = VGroup(*line_mobjects).arrange(
            DOWN,
            buff=self._line_buff(),
            center=True,
        )
        group.move_to(ORIGIN)
        return group, line_mobjects

    def _build_word_group(self):
        line_groups = []
        tokens = []
        for line in SETTINGS["text"].split("\\n"):
            words = [word for word in line.split(" ") if word]
            if not words:
                words = [" "]
            word_mobjects = [self._make_text(word) for word in words]
            tokens.extend(word_mobjects)
            line_group = VGroup(*word_mobjects).arrange(RIGHT, buff=0.16, center=True)
            line_groups.append(line_group)

        group = VGroup(*line_groups).arrange(
            DOWN,
            buff=self._line_buff(),
            center=True,
        )
        group.move_to(ORIGIN)
        return group, tokens

    def _line_buff(self):
        return max(0.02, SETTINGS["font_size"] * SETTINGS["line_spacing"] / 500)

    def _with_optional_asset(self, text):
        asset = self._build_asset()
        if asset is None:
            return text
        if text is None:
            return asset.move_to(ORIGIN)
        position = SETTINGS["asset_position"]
        if position == "bottom":
            return Group(text, asset).arrange(DOWN, buff=0.35, center=True).move_to(ORIGIN)
        if position == "left":
            return Group(asset, text).arrange(RIGHT, buff=0.35, center=True).move_to(ORIGIN)
        if position == "right":
            return Group(text, asset).arrange(RIGHT, buff=0.35, center=True).move_to(ORIGIN)
        if position == "center":
            asset.move_to(ORIGIN)
            text.move_to(ORIGIN)
            return Group(asset, text).move_to(ORIGIN)
        return Group(asset, text).arrange(DOWN, buff=0.35, center=True).move_to(ORIGIN)

    def _build_asset(self):
        mode = SETTINGS["asset_mode"]
        if mode == "none":
            return None
        target_width = config.frame_width * SETTINGS["asset_size_ratio"]
        if mode == "emoji":
            asset = Text(
                SETTINGS["asset_emoji"],
                font=SETTINGS["font_family"],
                font_size=SETTINGS["font_size"] * 1.35,
                should_center=True,
            )
        else:
            path = SETTINGS["asset_path"]
            if path.lower().endswith(".svg"):
                asset = SVGMobject(path)
            else:
                asset = ImageMobject(path)
        if asset.width > target_width:
            asset.scale_to_fit_width(target_width)
        return asset

    def _make_text(self, value):
        text = Text(
            value,
            font=SETTINGS["font_family"],
            font_size=SETTINGS["font_size"],
            color=SETTINGS["text_color"],
            should_center=True,
        )
        text.set_opacity(SETTINGS["text_opacity"])
        text.set_stroke(
            color=SETTINGS["stroke_color"],
            width=SETTINGS["stroke_width"],
            opacity=SETTINGS["text_opacity"],
            background=True,
        )
        return text

    def _animate_fade_scale(self, text):
        text.scale(0.9)
        text.set_opacity(0)
        self.add(text)

        self.play(
            text.animate.scale(1 / 0.9).set_opacity(SETTINGS["text_opacity"]),
            run_time=SETTINGS["intro_duration"],
            rate_func=rate_functions.ease_out_cubic,
        )
        if SETTINGS["hold_duration"] > 0:
            self.wait(SETTINGS["hold_duration"])
        self.play(
            text.animate.scale(0.95).set_opacity(0),
            run_time=SETTINGS["outro_duration"],
            rate_func=rate_functions.ease_in_cubic,
        )

    def _animate_slide_up(self, text):
        text.shift(DOWN * 0.75)
        text.set_opacity(0)
        self.add(text)
        self.play(
            text.animate.shift(UP * 0.75).set_opacity(SETTINGS["text_opacity"]),
            run_time=SETTINGS["intro_duration"],
            rate_func=rate_functions.ease_out_cubic,
        )
        if SETTINGS["hold_duration"] > 0:
            self.wait(SETTINGS["hold_duration"])
        self.play(
            text.animate.shift(UP * 0.55).set_opacity(0),
            run_time=SETTINGS["outro_duration"],
            rate_func=rate_functions.ease_in_cubic,
        )

    def _animate_word_by_word(self, text, tokens):
        for token in tokens:
            token.scale(0.92)
            token.set_opacity(0)
        self.add(text)

        if tokens:
            self.play(
                LaggedStart(
                    *[
                        token.animate.scale(1 / 0.92).set_opacity(SETTINGS["text_opacity"])
                        for token in tokens
                    ],
                    lag_ratio=0.18,
                ),
                run_time=SETTINGS["intro_duration"],
                rate_func=rate_functions.ease_out_cubic,
            )
        if SETTINGS["hold_duration"] > 0:
            self.wait(SETTINGS["hold_duration"])
        self.play(
            LaggedStart(
                *[
                    token.animate.scale(0.92).set_opacity(0)
                    for token in reversed(tokens)
                ],
                lag_ratio=0.18,
            ),
            run_time=SETTINGS["outro_duration"],
            rate_func=rate_functions.ease_in_cubic,
        )

    def _animate_typewriter(self, text, line_tokens):
        glyphs = self._glyphs_from_lines(line_tokens)
        if not glyphs:
            self._animate_fade_scale(text)
            return

        for glyph in glyphs:
            glyph.set_opacity(0)
        self.add(text)

        tracker = ValueTracker(0)

        def update_intro(_mobject):
            visible_count = int(tracker.get_value())
            for index, glyph in enumerate(glyphs):
                glyph.set_opacity(SETTINGS["text_opacity"] if index < visible_count else 0)

        text.add_updater(update_intro)
        self.play(
            tracker.animate.set_value(len(glyphs)),
            run_time=SETTINGS["intro_duration"],
            rate_func=linear,
        )
        text.clear_updaters()
        for glyph in glyphs:
            glyph.set_opacity(SETTINGS["text_opacity"])

        if SETTINGS["hold_duration"] > 0:
            self.wait(SETTINGS["hold_duration"])

        tracker = ValueTracker(len(glyphs))

        def update_outro(_mobject):
            visible_count = int(tracker.get_value())
            for index, glyph in enumerate(glyphs):
                glyph.set_opacity(SETTINGS["text_opacity"] if index < visible_count else 0)

        text.add_updater(update_outro)
        self.play(
            tracker.animate.set_value(0),
            run_time=SETTINGS["outro_duration"],
            rate_func=linear,
        )
        text.clear_updaters()
        for glyph in glyphs:
            glyph.set_opacity(0)

    def _glyphs_from_lines(self, line_tokens):
        glyphs = []
        for line in line_tokens:
            for glyph in line.submobjects:
                try:
                    has_points = glyph.has_points()
                except AttributeError:
                    has_points = True
                if has_points:
                    glyphs.append(glyph)
        return glyphs

    def _animate_wave(self, text):
        text.set_opacity(0)
        self.add(text)
        self.play(
            text.animate.set_opacity(SETTINGS["text_opacity"]),
            run_time=max(0.01, SETTINGS["intro_duration"] * 0.35),
            rate_func=rate_functions.ease_out_cubic,
        )
        try:
            self.play(
                ApplyWave(text, amplitude=0.25),
                run_time=max(0.01, SETTINGS["intro_duration"] * 0.65),
                rate_func=rate_functions.ease_in_out_sine,
            )
        except TypeError:
            self.play(
                ApplyWave(text),
                run_time=max(0.01, SETTINGS["intro_duration"] * 0.65),
                rate_func=rate_functions.ease_in_out_sine,
            )
        if SETTINGS["hold_duration"] > 0:
            self.wait(SETTINGS["hold_duration"])
        self.play(
            text.animate.set_opacity(0),
            run_time=SETTINGS["outro_duration"],
            rate_func=rate_functions.ease_in_cubic,
        )

    def _animate_glitch_snap(self, text):
        ghost_a = text.copy().set_color(RED).shift(LEFT * 0.08 + UP * 0.03)
        ghost_b = text.copy().set_color("#00FFFF").shift(RIGHT * 0.08 + DOWN * 0.03)
        group = VGroup(ghost_a, ghost_b, text)
        group.set_opacity(0)
        self.add(group)
        self.play(
            ghost_a.animate.set_opacity(0.75).shift(RIGHT * 0.12),
            ghost_b.animate.set_opacity(0.75).shift(LEFT * 0.12),
            text.animate.set_opacity(SETTINGS["text_opacity"]),
            run_time=max(0.01, SETTINGS["intro_duration"] * 0.45),
            rate_func=there_and_back,
        )
        self.play(
            ghost_a.animate.set_opacity(0),
            ghost_b.animate.set_opacity(0),
            text.animate.set_opacity(SETTINGS["text_opacity"]),
            run_time=max(0.01, SETTINGS["intro_duration"] * 0.55),
            rate_func=rate_functions.ease_out_cubic,
        )
        if SETTINGS["hold_duration"] > 0:
            self.wait(SETTINGS["hold_duration"])
        self.play(
            ghost_a.animate.set_opacity(0.65).shift(LEFT * 0.08),
            ghost_b.animate.set_opacity(0.65).shift(RIGHT * 0.08),
            text.animate.set_opacity(0),
            run_time=max(0.01, SETTINGS["outro_duration"] * 0.45),
            rate_func=there_and_back,
        )
        self.play(
            group.animate.set_opacity(0),
            run_time=max(0.01, SETTINGS["outro_duration"] * 0.55),
            rate_func=rate_functions.ease_in_cubic,
        )

    def _animate_signal_flicker(self, text):
        text.set_opacity(0)
        self.add(text)
        intro_step = max(0.01, SETTINGS["intro_duration"] / 5)
        for opacity in (0.85, 0.18, 1.0, 0.45, SETTINGS["text_opacity"]):
            self.play(
                text.animate.set_opacity(opacity),
                run_time=intro_step,
                rate_func=linear,
            )
        if SETTINGS["hold_duration"] > 0:
            self.wait(SETTINGS["hold_duration"])
        outro_step = max(0.01, SETTINGS["outro_duration"] / 4)
        for opacity in (0.25, 0.9, 0.15, 0):
            self.play(
                text.animate.set_opacity(opacity),
                run_time=outro_step,
                rate_func=linear,
            )

    def _animate_echo_trail(self, text):
        echo_1 = text.copy().set_opacity(0.22).shift(LEFT * 0.34 + DOWN * 0.08)
        echo_2 = text.copy().set_opacity(0.14).shift(LEFT * 0.68 + DOWN * 0.16)
        echo_3 = text.copy().set_opacity(0.08).shift(LEFT * 1.02 + DOWN * 0.24)
        text.set_opacity(0)
        group = Group(echo_3, echo_2, echo_1, text)
        group.shift(LEFT * 0.35)
        self.add(group)
        self.play(
            group.animate.shift(RIGHT * 0.35),
            text.animate.set_opacity(SETTINGS["text_opacity"]),
            run_time=SETTINGS["intro_duration"],
            rate_func=rate_functions.ease_out_cubic,
        )
        if SETTINGS["hold_duration"] > 0:
            self.wait(SETTINGS["hold_duration"])
        self.play(
            group.animate.shift(RIGHT * 0.35).set_opacity(0),
            run_time=SETTINGS["outro_duration"],
            rate_func=rate_functions.ease_in_cubic,
        )
'''
