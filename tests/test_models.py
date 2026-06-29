from pathlib import Path

import pytest

from animated_text_cover.models import RenderSettings


def test_hold_duration_is_derived_from_total_duration() -> None:
    settings = RenderSettings(
        text="Hello",
        output_path=Path("exports/demo.webm"),
        duration=3.0,
        intro_duration=0.6,
        outro_duration=0.6,
    )

    assert settings.hold_duration == pytest.approx(1.8)


def test_accepts_mov_output_for_resolve_fallback() -> None:
    settings = RenderSettings(text="Hello", output_path=Path("exports/demo.mov"))

    settings.validate()


def test_rejects_unsupported_output_for_milestone_one() -> None:
    settings = RenderSettings(text="Hello", output_path=Path("exports/demo.mp4"))

    with pytest.raises(ValueError, match=".webm or .mov"):
        settings.validate()


def test_rejects_unknown_animation_preset() -> None:
    settings = RenderSettings(
        text="Hello",
        output_path=Path("exports/demo.mov"),
        animation_preset_id="unknown",
    )

    with pytest.raises(ValueError, match="Unsupported animation preset"):
        settings.validate()


def test_rejects_missing_image_asset_path() -> None:
    settings = RenderSettings(
        text="Hello",
        output_path=Path("exports/demo.mov"),
        asset_mode="image",
    )

    with pytest.raises(ValueError, match="Image asset path is required"):
        settings.validate()


def test_rejects_empty_emoji_asset() -> None:
    settings = RenderSettings(
        text="Hello",
        output_path=Path("exports/demo.mov"),
        asset_mode="emoji",
    )

    with pytest.raises(ValueError, match="Emoji asset text is required"):
        settings.validate()


def test_allows_asset_without_text() -> None:
    settings = RenderSettings(
        text="",
        output_path=Path("exports/demo.mov"),
        asset_mode="emoji",
        asset_emoji="*",
    )

    settings.validate()


def test_rejects_empty_composition() -> None:
    settings = RenderSettings(text="", output_path=Path("exports/demo.mov"))

    with pytest.raises(ValueError, match="Text or an asset is required"):
        settings.validate()


def test_rejects_unknown_asset_position() -> None:
    settings = RenderSettings(
        text="Hello",
        output_path=Path("exports/demo.mov"),
        asset_position="diagonal",
    )

    with pytest.raises(ValueError, match="Unsupported asset position"):
        settings.validate()
