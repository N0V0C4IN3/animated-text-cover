from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


ANIMATION_PRESETS = {
    "fade_scale": "Fade Scale",
    "slide_up": "Slide Up",
    "word_by_word": "Word by Word",
    "typewriter": "Typewriter",
    "wave": "Wave",
    "glitch_snap": "Glitch Snap",
    "signal_flicker": "Signal Flicker",
    "echo_trail": "Echo Trail",
}

ASSET_MODES = {"none", "image", "emoji"}
ASSET_POSITIONS = {"top", "bottom", "left", "right", "center"}


@dataclass(frozen=True)
class RenderSettings:
    text: str
    output_path: Path
    width: int = 1080
    height: int = 1920
    fps: int = 30
    duration: float = 3.0
    intro_duration: float = 0.6
    outro_duration: float = 0.6
    font_family: str = "Arial"
    font_size: float = 110.0
    text_color: str = "#FFFFFF"
    text_opacity: float = 1.0
    stroke_color: str = "#000000"
    stroke_width: float = 4.0
    max_text_width_ratio: float = 0.85
    line_spacing: float = 0.85
    animation_preset_id: str = "fade_scale"
    asset_mode: str = "none"
    asset_path: Path | None = None
    asset_emoji: str = ""
    asset_size_ratio: float = 0.18
    asset_position: str = "top"

    @property
    def hold_duration(self) -> float:
        return max(0.0, self.duration - self.intro_duration - self.outro_duration)

    def validate(self) -> None:
        has_asset = self.asset_mode != "none"
        if not self.text.strip() and not has_asset:
            raise ValueError("Text or an asset is required.")
        if self.width <= 0 or self.height <= 0:
            raise ValueError("Width and height must be positive.")
        if self.fps <= 0:
            raise ValueError("FPS must be positive.")
        if self.duration <= 0:
            raise ValueError("Duration must be positive.")
        if self.intro_duration < 0 or self.outro_duration < 0:
            raise ValueError("Intro and outro durations cannot be negative.")
        if self.intro_duration + self.outro_duration > self.duration:
            raise ValueError("Intro plus outro duration cannot exceed total duration.")
        if self.output_path.suffix.lower() not in {".webm", ".mov"}:
            raise ValueError("Milestone 1 output must use a .webm or .mov extension.")
        if self.animation_preset_id not in ANIMATION_PRESETS:
            raise ValueError(f"Unsupported animation preset: {self.animation_preset_id}.")
        if self.line_spacing < 0.5 or self.line_spacing > 2.5:
            raise ValueError("Line spacing must be between 0.5 and 2.5.")
        if self.asset_mode not in ASSET_MODES:
            raise ValueError(f"Unsupported asset mode: {self.asset_mode}.")
        if self.asset_mode == "image":
            if self.asset_path is None:
                raise ValueError("Image asset path is required.")
            if not self.asset_path.exists():
                raise ValueError(f"Image asset does not exist: {self.asset_path}.")
        if self.asset_mode == "emoji" and not self.asset_emoji.strip():
            raise ValueError("Emoji asset text is required.")
        if self.asset_size_ratio <= 0 or self.asset_size_ratio > 0.5:
            raise ValueError("Asset size ratio must be greater than 0 and at most 0.5.")
        if self.asset_position not in ASSET_POSITIONS:
            raise ValueError(f"Unsupported asset position: {self.asset_position}.")
