from __future__ import annotations

import math
import sys
from threading import Event
from pathlib import Path

from PySide6.QtCore import QObject, QSettings, QSize, Qt, QThread, QTimer, Signal, Slot
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QFontComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QPlainTextEdit,
    QProgressBar,
    QSpinBox,
    QDoubleSpinBox,
    QSplitter,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from animated_text_cover.models import ANIMATION_PRESETS, RenderSettings
from animated_text_cover.render.pipeline import RenderError, render_webm


class PreviewWidget(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(QSize(320, 560))
        self.text = "YOUR\nTEXT HERE"
        self.font_family = "Arial"
        self.font_size = 110
        self.text_color = QColor("#FFFFFF")
        self.stroke_color = QColor("#000000")
        self.stroke_width = 4
        self.duration = 3.0
        self.intro = 0.6
        self.outro = 0.6
        self.max_width_ratio = 0.85
        self.line_spacing = 0.85
        self.animation_preset_id = "fade_scale"
        self.asset_mode = "none"
        self.asset_path = ""
        self.asset_emoji = ""
        self.asset_size_ratio = 0.18
        self.asset_position = "top"
        self.time = 0.0

    def set_state(self, settings: RenderSettings) -> None:
        self.text = settings.text
        self.font_family = settings.font_family
        self.font_size = int(settings.font_size)
        self.text_color = QColor(settings.text_color)
        self.stroke_color = QColor(settings.stroke_color)
        self.stroke_width = int(settings.stroke_width)
        self.duration = settings.duration
        self.intro = settings.intro_duration
        self.outro = settings.outro_duration
        self.max_width_ratio = settings.max_text_width_ratio
        self.line_spacing = settings.line_spacing
        self.animation_preset_id = settings.animation_preset_id
        self.asset_mode = settings.asset_mode
        self.asset_path = str(settings.asset_path) if settings.asset_path else ""
        self.asset_emoji = settings.asset_emoji
        self.asset_size_ratio = settings.asset_size_ratio
        self.asset_position = settings.asset_position
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        self._paint_checkerboard(painter)

        margin = 18
        target_aspect = 1080 / 1920
        available_w = self.width() - margin * 2
        available_h = self.height() - margin * 2
        canvas_h = available_h
        canvas_w = int(canvas_h * target_aspect)
        if canvas_w > available_w:
            canvas_w = available_w
            canvas_h = int(canvas_w / target_aspect)
        canvas_x = (self.width() - canvas_w) // 2
        canvas_y = (self.height() - canvas_h) // 2
        canvas = self.rect().adjusted(canvas_x, canvas_y, -(self.width() - canvas_x - canvas_w), -(self.height() - canvas_y - canvas_h))

        painter.fillRect(canvas, QColor(22, 24, 28, 28))
        painter.setPen(QPen(QColor(255, 255, 255, 110), 1))
        painter.drawRect(canvas.adjusted(0, 0, -1, -1))

        safe = canvas.adjusted(int(canvas_w * 0.08), int(canvas_h * 0.08), -int(canvas_w * 0.08), -int(canvas_h * 0.08))
        painter.setPen(QPen(QColor(80, 180, 255, 140), 1, Qt.DashLine))
        painter.drawRect(safe)

        progress = self._animation_progress()
        opacity = progress["opacity"]
        scale = progress["scale"]
        y_shift = progress["y_shift"] * canvas_h / 1920
        if opacity <= 0:
            return

        painter.save()
        painter.setOpacity(opacity)
        text_rect = canvas.adjusted(int(canvas_w * (1 - self.max_width_ratio) / 2), 0, -int(canvas_w * (1 - self.max_width_ratio) / 2), 0)
        if self.asset_mode != "none":
            self._draw_asset(painter, canvas, canvas_w, canvas_h, has_text=bool(self.text.strip()))
            text_rect = self._adjust_text_rect_for_asset(text_rect, canvas_h)
        painter.translate(0, y_shift)
        painter.translate(canvas.center())
        painter.scale(scale, scale)
        painter.translate(-canvas.center())

        pixel_size = max(10, int(self.font_size * canvas_h / 1920))
        font = QFont(self.font_family)
        font.setPixelSize(pixel_size)
        font.setWeight(QFont.Weight.Bold)
        painter.setFont(font)

        flags = Qt.AlignCenter | Qt.TextWordWrap
        if not self.text.strip():
            pass
        elif self.animation_preset_id == "word_by_word":
            self._draw_word_by_word_text(painter, text_rect, flags, canvas_h)
        elif self.animation_preset_id == "typewriter":
            self._draw_typewriter_text(painter, text_rect, flags, canvas_h)
        elif self.animation_preset_id == "wave":
            self._draw_wave_text(painter, text_rect, flags, canvas_h)
        elif self.animation_preset_id == "glitch_snap":
            self._draw_glitch_snap_text(painter, text_rect, flags, canvas_h)
        elif self.animation_preset_id == "signal_flicker":
            self._draw_signal_flicker_text(painter, text_rect, flags, canvas_h)
        elif self.animation_preset_id == "echo_trail":
            self._draw_echo_trail_text(painter, text_rect, flags, canvas_h)
        else:
            self._draw_text(painter, text_rect, flags, canvas_h)
        painter.restore()

    def _draw_text(self, painter: QPainter, text_rect, flags, canvas_h: int, text: str | None = None) -> None:
        text_to_draw = self.text if text is None else text
        if self.stroke_width > 0:
            pen_width = max(1, int(self.stroke_width * canvas_h / 1920))
            painter.setPen(QPen(self.stroke_color, pen_width))
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                self._draw_centered_lines(painter, text_rect.translated(dx * pen_width, dy * pen_width), text_to_draw)

        painter.setPen(self.text_color)
        self._draw_centered_lines(painter, text_rect, text_to_draw)

    def _draw_centered_lines(self, painter: QPainter, text_rect, text: str) -> None:
        lines = text.split("\n")
        metrics = painter.fontMetrics()
        line_height = metrics.height() * self.line_spacing
        total_height = line_height * max(0, len(lines) - 1) + metrics.height()
        y = text_rect.center().y() - total_height / 2
        for line in lines:
            line_rect = text_rect
            line_rect.setTop(int(y))
            line_rect.setHeight(metrics.height())
            painter.drawText(line_rect, Qt.AlignCenter | Qt.TextSingleLine, line)
            y += line_height

    def _draw_word_by_word_text(self, painter: QPainter, text_rect, flags, canvas_h: int) -> None:
        words_by_line = [[word for word in line.split() if word] for line in self.text.split("\n")]
        flat_words = [word for line in words_by_line for word in line]
        words = flat_words
        if not words:
            return
        t = max(0.0, min(self.time, self.intro))
        visible_count = len(words)
        if self.intro > 0 and self.time < self.intro:
            visible_count = max(1, int((t / self.intro) * len(words) + 0.999))
        hold_end = max(self.intro, self.duration - self.outro)
        if self.outro > 0 and self.time > hold_end:
            outro_progress = min(1.0, (self.time - hold_end) / self.outro)
            visible_count = max(0, int(len(words) * (1 - outro_progress) + 0.999))
        remaining = visible_count
        shown_lines = []
        for line_words in words_by_line:
            line_count = max(0, min(len(line_words), remaining))
            shown_lines.append(" ".join(line_words[:line_count]))
            remaining -= line_count
        shown = "\n".join(shown_lines)
        if self.stroke_width > 0:
            pen_width = max(1, int(self.stroke_width * canvas_h / 1920))
            painter.setPen(QPen(self.stroke_color, pen_width))
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                self._draw_centered_lines(painter, text_rect.translated(dx * pen_width, dy * pen_width), shown)
        painter.setPen(self.text_color)
        self._draw_centered_lines(painter, text_rect, shown)

    def _draw_typewriter_text(self, painter: QPainter, text_rect, flags, canvas_h: int) -> None:
        chars = list(self.text)
        if not chars:
            return
        visible_count = len(chars)
        if self.intro > 0 and self.time < self.intro:
            visible_count = max(1, int((self.time / self.intro) * len(chars) + 0.999))
        hold_end = max(self.intro, self.duration - self.outro)
        if self.outro > 0 and self.time > hold_end:
            outro_progress = min(1.0, (self.time - hold_end) / self.outro)
            visible_count = max(0, int(len(chars) * (1 - outro_progress) + 0.999))
        self._draw_text(painter, text_rect, flags, canvas_h, "".join(chars[:visible_count]))

    def _draw_wave_text(self, painter: QPainter, text_rect, flags, canvas_h: int) -> None:
        lines = self.text.split("\n")
        metrics = painter.fontMetrics()
        line_height = metrics.height() * self.line_spacing
        total_height = line_height * max(0, len(lines) - 1) + metrics.height()
        y = text_rect.center().y() - total_height / 2
        for index, line in enumerate(lines):
            offset = int(math.sin(self.time * 10 + index * 0.9) * canvas_h * 0.01)
            line_rect = text_rect
            line_rect.setTop(int(y + offset))
            line_rect.setHeight(metrics.height())
            if self.stroke_width > 0:
                pen_width = max(1, int(self.stroke_width * canvas_h / 1920))
                painter.setPen(QPen(self.stroke_color, pen_width))
                for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    painter.drawText(line_rect.translated(dx * pen_width, dy * pen_width), Qt.AlignCenter | Qt.TextSingleLine, line)
            painter.setPen(self.text_color)
            painter.drawText(line_rect, Qt.AlignCenter | Qt.TextSingleLine, line)
            y += line_height

    def _draw_glitch_snap_text(self, painter: QPainter, text_rect, flags, canvas_h: int) -> None:
        hold_end = max(self.intro, self.duration - self.outro)
        active = (self.intro > 0 and self.time < self.intro) or (self.outro > 0 and self.time > hold_end)
        if active:
            shake = int(math.sin(self.time * 90) * canvas_h * 0.012)
            old_opacity = painter.opacity()
            painter.setOpacity(min(1.0, old_opacity * 0.75))
            painter.setPen(QColor("#ff2d55"))
            self._draw_centered_lines(painter, text_rect.translated(-abs(shake) - 3, shake), self.text)
            painter.setPen(QColor("#00ffff"))
            self._draw_centered_lines(painter, text_rect.translated(abs(shake) + 3, -shake), self.text)
            painter.setOpacity(old_opacity)
        self._draw_text(painter, text_rect, flags, canvas_h)

    def _draw_signal_flicker_text(self, painter: QPainter, text_rect, flags, canvas_h: int) -> None:
        phase = self._phase_progress()
        old_opacity = painter.opacity()
        if phase is not None:
            flicker = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(self.time * 72))
            painter.setOpacity(old_opacity * flicker)
        self._draw_text(painter, text_rect, flags, canvas_h)
        painter.setOpacity(old_opacity)

    def _draw_echo_trail_text(self, painter: QPainter, text_rect, flags, canvas_h: int) -> None:
        old_opacity = painter.opacity()
        offsets = [
            (-int(canvas_h * 0.036), int(canvas_h * 0.008), 0.18),
            (-int(canvas_h * 0.07), int(canvas_h * 0.016), 0.11),
            (-int(canvas_h * 0.104), int(canvas_h * 0.024), 0.07),
        ]
        for dx, dy, opacity in reversed(offsets):
            painter.setOpacity(old_opacity * opacity)
            self._draw_text(painter, text_rect.translated(dx, dy), flags, canvas_h)
        painter.setOpacity(old_opacity)
        self._draw_text(painter, text_rect, flags, canvas_h)

    def _phase_progress(self) -> float | None:
        hold_end = max(self.intro, self.duration - self.outro)
        if self.intro > 0 and self.time < self.intro:
            return max(0.0, min(1.0, self.time / self.intro))
        if self.outro > 0 and self.time > hold_end:
            return max(0.0, min(1.0, (self.time - hold_end) / self.outro))
        return None

    def _draw_asset(self, painter: QPainter, canvas, canvas_w: int, canvas_h: int, has_text: bool) -> None:
        asset_size = max(24, int(canvas_w * self.asset_size_ratio))
        center_x, center_y = self._asset_center(canvas, canvas_w, canvas_h, asset_size, has_text)
        if self.asset_mode == "emoji":
            font = QFont(self.font_family)
            font.setPixelSize(asset_size)
            painter.setFont(font)
            rect = canvas
            rect.setTop(center_y - asset_size)
            rect.setBottom(center_y + asset_size)
            painter.setPen(self.text_color)
            painter.drawText(rect, Qt.AlignCenter | Qt.TextSingleLine, self.asset_emoji)
            return
        if self.asset_mode == "image" and self.asset_path:
            pixmap = QPixmap(self.asset_path)
            if pixmap.isNull():
                return
            scaled = pixmap.scaled(asset_size, asset_size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            painter.drawPixmap(center_x - scaled.width() // 2, center_y - scaled.height() // 2, scaled)

    def _asset_center(self, canvas, canvas_w: int, canvas_h: int, asset_size: int, has_text: bool) -> tuple[int, int]:
        center = canvas.center()
        if not has_text or self.asset_position == "center":
            return center.x(), center.y()
        gap = int(asset_size * 0.85)
        if self.asset_position == "bottom":
            return center.x(), center.y() + gap
        if self.asset_position == "left":
            return center.x() - int(canvas_w * 0.26), center.y()
        if self.asset_position == "right":
            return center.x() + int(canvas_w * 0.26), center.y()
        return center.x(), center.y() - gap

    def _adjust_text_rect_for_asset(self, text_rect, canvas_h: int):
        if not self.text.strip() or self.asset_position == "center":
            return text_rect
        offset = int(canvas_h * self.asset_size_ratio * 0.55)
        if self.asset_position == "bottom":
            text_rect.translate(0, -offset)
        elif self.asset_position == "left":
            text_rect.translate(int(text_rect.width() * 0.12), 0)
        elif self.asset_position == "right":
            text_rect.translate(-int(text_rect.width() * 0.12), 0)
        else:
            text_rect.translate(0, offset)
        return text_rect

    def _paint_checkerboard(self, painter: QPainter) -> None:
        size = 16
        light = QColor(56, 58, 64)
        dark = QColor(42, 44, 50)
        for y in range(0, self.height(), size):
            for x in range(0, self.width(), size):
                painter.fillRect(x, y, size, size, light if (x // size + y // size) % 2 == 0 else dark)

    def _animation_progress(self) -> dict[str, float]:
        t = max(0.0, min(self.time, self.duration))
        hold_end = max(self.intro, self.duration - self.outro)
        if self.animation_preset_id == "slide_up":
            if self.intro > 0 and t < self.intro:
                p = self._ease_out(t / self.intro)
                return {"opacity": p, "scale": 1.0, "y_shift": 170 * (1 - p)}
            if self.outro > 0 and t > hold_end:
                p = self._ease_in((t - hold_end) / self.outro)
                return {"opacity": 1.0 - p, "scale": 1.0, "y_shift": -130 * p}
            return {"opacity": 1.0, "scale": 1.0, "y_shift": 0.0}
        if self.animation_preset_id == "signal_flicker":
            if self.intro > 0 and t < self.intro:
                p = self._ease_out(t / self.intro)
                flicker = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(t * 72))
                return {"opacity": p * flicker, "scale": 1.0, "y_shift": 0.0}
            if self.outro > 0 and t > hold_end:
                p = self._ease_in((t - hold_end) / self.outro)
                flicker = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(t * 72))
                return {"opacity": (1.0 - p) * flicker, "scale": 1.0, "y_shift": 0.0}
            return {"opacity": 1.0, "scale": 1.0, "y_shift": 0.0}
        if self.animation_preset_id == "wave":
            if self.intro > 0 and t < self.intro:
                p = self._ease_out(t / self.intro)
                return {"opacity": p, "scale": 1.0, "y_shift": 0.0}
            if self.outro > 0 and t > hold_end:
                p = self._ease_in((t - hold_end) / self.outro)
                return {"opacity": 1.0 - p, "scale": 1.0, "y_shift": 0.0}
            return {"opacity": 1.0, "scale": 1.0, "y_shift": 0.0}
        if self.animation_preset_id == "glitch_snap":
            if self.intro > 0 and t < self.intro:
                p = self._ease_out(t / self.intro)
                return {"opacity": p, "scale": 1.0, "y_shift": math.sin(t * 80) * 8}
            if self.outro > 0 and t > hold_end:
                p = self._ease_in((t - hold_end) / self.outro)
                return {"opacity": 1.0 - p, "scale": 1.0, "y_shift": math.sin(t * 80) * 8}
            return {"opacity": 1.0, "scale": 1.0, "y_shift": 0.0}
        if self.animation_preset_id == "echo_trail":
            if self.intro > 0 and t < self.intro:
                p = self._ease_out(t / self.intro)
                return {"opacity": p, "scale": 1.0, "y_shift": -14 * (1 - p)}
            if self.outro > 0 and t > hold_end:
                p = self._ease_in((t - hold_end) / self.outro)
                return {"opacity": 1.0 - p, "scale": 1.0, "y_shift": 14 * p}
            return {"opacity": 1.0, "scale": 1.0, "y_shift": 0.0}
        if self.intro > 0 and t < self.intro:
            p = self._ease_out(t / self.intro)
            return {"opacity": p, "scale": 0.9 + 0.1 * p, "y_shift": 0.0}
        if self.outro > 0 and t > hold_end:
            p = self._ease_in((t - hold_end) / self.outro)
            return {"opacity": 1.0 - p, "scale": 1.0 - 0.05 * p, "y_shift": 0.0}
        if self.animation_preset_id == "word_by_word":
            return {"opacity": 1.0, "scale": 1.0, "y_shift": 0.0}
        return {"opacity": 1.0, "scale": 1.0, "y_shift": 0.0}

    @staticmethod
    def _ease_out(value: float) -> float:
        return 1 - (1 - value) ** 3

    @staticmethod
    def _ease_in(value: float) -> float:
        return value**3


class RenderWorker(QObject):
    finished = Signal(str)
    failed = Signal(str)
    cancelled = Signal()
    progress_changed = Signal(int, str)

    def __init__(self, settings: RenderSettings) -> None:
        super().__init__()
        self.settings = settings
        self._cancel_requested = Event()

    def cancel(self) -> None:
        self._cancel_requested.set()

    @Slot()
    def run(self) -> None:
        try:
            result = render_webm(
                self.settings,
                cancel_requested=self._cancel_requested.is_set,
                progress_callback=self._report_progress,
            )
        except RenderError as exc:
            if "cancelled" in str(exc).lower():
                self.cancelled.emit()
                return
            self.failed.emit(str(exc))
            return
        self.finished.emit(str(result.output_path))

    def _report_progress(self, percent: int, phase: str) -> None:
        self.progress_changed.emit(percent, phase)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Animated Text Cover")
        self.setWindowIcon(_app_icon())
        self.settings_store = QSettings("AnimatedTextCover", "AnimatedTextCover")
        self.text_color = QColor(self.settings_store.value("text_color", "#FFFFFF"))
        self.stroke_color = QColor(self.settings_store.value("stroke_color", "#000000"))
        self.render_thread: QThread | None = None
        self.render_worker: RenderWorker | None = None
        self.preview_timer = QTimer(self)
        self.preview_timer.setInterval(33)
        self.preview_timer.timeout.connect(self._tick_preview)
        self.preview_start_ms = 0
        self.loop_enabled = True

        self.preview = PreviewWidget()
        self._build_ui()
        self._load_settings()
        self._sync_preview()

    def _build_ui(self) -> None:
        self.text_edit = QPlainTextEdit()
        self.text_edit.setPlainText("YOUR\nTEXT HERE")
        self.text_edit.textChanged.connect(self._sync_preview)

        self.font_combo = QFontComboBox()
        self.font_combo.currentFontChanged.connect(self._sync_preview)

        self.font_size = QSpinBox()
        self.font_size.setRange(12, 360)
        self.font_size.setValue(110)
        self.font_size.valueChanged.connect(self._sync_preview)

        self.color_button = QPushButton()
        self.color_button.clicked.connect(self._choose_text_color)
        self.stroke_button = QPushButton()
        self.stroke_button.clicked.connect(self._choose_stroke_color)

        self.stroke_width = QDoubleSpinBox()
        self.stroke_width.setRange(0, 30)
        self.stroke_width.setValue(4)
        self.stroke_width.valueChanged.connect(self._sync_preview)

        self.line_spacing = QDoubleSpinBox()
        self.line_spacing.setRange(0.5, 2.5)
        self.line_spacing.setSingleStep(0.05)
        self.line_spacing.setValue(0.85)
        self.line_spacing.valueChanged.connect(self._sync_preview)

        self.duration = QDoubleSpinBox()
        self.duration.setRange(0.5, 30)
        self.duration.setSingleStep(0.1)
        self.duration.setValue(3.0)
        self.duration.valueChanged.connect(self._sync_preview)

        self.intro = QDoubleSpinBox()
        self.intro.setRange(0, 10)
        self.intro.setSingleStep(0.1)
        self.intro.setValue(0.6)
        self.intro.valueChanged.connect(self._sync_preview)

        self.outro = QDoubleSpinBox()
        self.outro.setRange(0, 10)
        self.outro.setSingleStep(0.1)
        self.outro.setValue(0.6)
        self.outro.valueChanged.connect(self._sync_preview)

        self.resolution = QComboBox()
        self.resolution.addItems(["1080x1920", "1440x2560", "1920x1080", "1080x1080"])
        self.resolution.currentTextChanged.connect(self._sync_preview)

        self.animation_combo = QComboBox()
        for preset_id, label in ANIMATION_PRESETS.items():
            self.animation_combo.addItem(label, preset_id)
        self.animation_combo.currentIndexChanged.connect(self._sync_preview)

        self.asset_mode_combo = QComboBox()
        self.asset_mode_combo.addItem("None", "none")
        self.asset_mode_combo.addItem("Emoji", "emoji")
        self.asset_mode_combo.addItem("Image / SVG", "image")
        self.asset_mode_combo.currentIndexChanged.connect(self._asset_mode_changed)

        self.asset_emoji_edit = QLineEdit()
        self.asset_emoji_edit.setPlaceholderText("🔥")
        self.asset_emoji_edit.textChanged.connect(self._sync_preview)

        self.asset_path_edit = QLineEdit()
        self.asset_path_edit.setPlaceholderText("Path to .png, .jpg, .webp, .svg")
        self.asset_path_edit.textChanged.connect(self._sync_preview)
        self.asset_browse_button = QPushButton("Browse")
        self.asset_browse_button.clicked.connect(self._choose_asset)

        self.asset_size = QDoubleSpinBox()
        self.asset_size.setRange(0.05, 0.5)
        self.asset_size.setSingleStep(0.01)
        self.asset_size.setValue(0.18)
        self.asset_size.valueChanged.connect(self._sync_preview)

        self.asset_position_combo = QComboBox()
        self.asset_position_combo.addItem("Top", "top")
        self.asset_position_combo.addItem("Bottom", "bottom")
        self.asset_position_combo.addItem("Left", "left")
        self.asset_position_combo.addItem("Right", "right")
        self.asset_position_combo.addItem("Center", "center")
        self.asset_position_combo.currentIndexChanged.connect(self._sync_preview)

        self.format_combo = QComboBox()
        self.format_combo.addItems(["mov", "webm"])
        self.format_combo.currentTextChanged.connect(self._sync_output_extension)

        self.output_edit = QLineEdit(str(Path("exports/demo.mov")))
        browse = QPushButton("Browse")
        browse.clicked.connect(self._choose_output)

        self.play_button = QToolButton()
        self.play_button.setText("Play")
        self.play_button.clicked.connect(self._play_preview)
        self.restart_button = QToolButton()
        self.restart_button.setText("Restart")
        self.restart_button.clicked.connect(self._restart_preview)
        self.loop_check = QCheckBox("Loop")
        self.loop_check.setChecked(True)
        self.loop_check.toggled.connect(lambda checked: setattr(self, "loop_enabled", checked))

        self.export_button = QPushButton("Export")
        self.export_button.clicked.connect(self._export)
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self._cancel_export)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setFormat("%p%")
        self.status_label = QLabel("Ready")

        form = QFormLayout()
        form.setSpacing(12)
        form.setVerticalSpacing(12)
        form.setHorizontalSpacing(14)
        form.setContentsMargins(14, 14, 14, 14)
        form.addRow("Text", self.text_edit)
        form.addRow("Font", self.font_combo)
        form.addRow("Font size", self.font_size)
        form.addRow("Text color", self.color_button)
        form.addRow("Stroke color", self.stroke_button)
        form.addRow("Stroke width", self.stroke_width)
        form.addRow("Line spacing", self.line_spacing)
        form.addRow("Resolution", self.resolution)
        form.addRow("Animation", self.animation_combo)
        form.addRow("Asset", self.asset_mode_combo)
        form.addRow("Emoji", self.asset_emoji_edit)
        asset_path_row = QHBoxLayout()
        asset_path_row.addWidget(self.asset_path_edit)
        asset_path_row.addWidget(self.asset_browse_button)
        form.addRow("Image", asset_path_row)
        form.addRow("Asset size", self.asset_size)
        form.addRow("Asset position", self.asset_position_combo)
        form.addRow("Duration", self.duration)
        form.addRow("Intro", self.intro)
        form.addRow("Outro", self.outro)
        form.addRow("Format", self.format_combo)

        output_row = QHBoxLayout()
        output_row.addWidget(self.output_edit)
        output_row.addWidget(browse)
        form.addRow("Output", output_row)

        controls = QWidget()
        controls.setLayout(form)

        preview_controls = QHBoxLayout()
        preview_controls.addWidget(self.play_button)
        preview_controls.addWidget(self.restart_button)
        preview_controls.addWidget(self.loop_check)
        preview_controls.addStretch()

        export_row = QHBoxLayout()
        export_row.addWidget(self.export_button)
        export_row.addWidget(self.cancel_button)
        export_row.addWidget(self.progress)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setSpacing(12)
        right_layout.setContentsMargins(14, 14, 14, 14)
        right_layout.addWidget(self.preview, 1)
        right_layout.addLayout(preview_controls)
        right_layout.addLayout(export_row)
        right_layout.addWidget(self.status_label)

        splitter = QSplitter()
        splitter.addWidget(controls)
        splitter.addWidget(right)
        splitter.setSizes([400, 660])
        self.setCentralWidget(splitter)

        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(self.close)
        self.addAction(quit_action)
        self._update_color_buttons()

    def _load_settings(self) -> None:
        self.resize(self.settings_store.value("window_size", QSize(1180, 820)))
        self.text_edit.setPlainText(self.settings_store.value("text", "YOUR\nTEXT HERE"))
        self.font_combo.setCurrentFont(QFont(self.settings_store.value("font_family", "Arial")))
        self.font_size.setValue(int(self.settings_store.value("font_size", 110)))
        self.stroke_width.setValue(float(self.settings_store.value("stroke_width", 4.0)))
        self.line_spacing.setValue(float(self.settings_store.value("line_spacing", 0.85)))
        self.duration.setValue(float(self.settings_store.value("duration", 3.0)))
        self.intro.setValue(float(self.settings_store.value("intro", 0.6)))
        self.outro.setValue(float(self.settings_store.value("outro", 0.6)))
        self.output_edit.setText(self.settings_store.value("output", str(Path("exports/demo.mov"))))
        animation = self.settings_store.value("animation_preset_id", "fade_scale")
        index = self.animation_combo.findData(animation)
        if index >= 0:
            self.animation_combo.setCurrentIndex(index)
        asset_mode = self.settings_store.value("asset_mode", "none")
        asset_index = self.asset_mode_combo.findData(asset_mode)
        if asset_index >= 0:
            self.asset_mode_combo.setCurrentIndex(asset_index)
        self.asset_emoji_edit.setText(self.settings_store.value("asset_emoji", ""))
        self.asset_path_edit.setText(self.settings_store.value("asset_path", ""))
        self.asset_size.setValue(float(self.settings_store.value("asset_size_ratio", 0.18)))
        asset_position = self.settings_store.value("asset_position", "top")
        asset_position_index = self.asset_position_combo.findData(asset_position)
        if asset_position_index >= 0:
            self.asset_position_combo.setCurrentIndex(asset_position_index)
        self._asset_mode_changed()
        self._center_on_screen()

    def closeEvent(self, event) -> None:  # noqa: N802
        self.settings_store.setValue("window_size", self.size())
        self.settings_store.setValue("text", self.text_edit.toPlainText())
        self.settings_store.setValue("font_family", self.font_combo.currentFont().family())
        self.settings_store.setValue("font_size", self.font_size.value())
        self.settings_store.setValue("stroke_width", self.stroke_width.value())
        self.settings_store.setValue("line_spacing", self.line_spacing.value())
        self.settings_store.setValue("duration", self.duration.value())
        self.settings_store.setValue("intro", self.intro.value())
        self.settings_store.setValue("outro", self.outro.value())
        self.settings_store.setValue("animation_preset_id", self.animation_combo.currentData())
        self.settings_store.setValue("asset_mode", self.asset_mode_combo.currentData())
        self.settings_store.setValue("asset_emoji", self.asset_emoji_edit.text())
        self.settings_store.setValue("asset_path", self.asset_path_edit.text())
        self.settings_store.setValue("asset_size_ratio", self.asset_size.value())
        self.settings_store.setValue("asset_position", self.asset_position_combo.currentData())
        self.settings_store.setValue("text_color", self.text_color.name())
        self.settings_store.setValue("stroke_color", self.stroke_color.name())
        self.settings_store.setValue("output", self.output_edit.text())
        super().closeEvent(event)

    def _settings(self) -> RenderSettings:
        width, height = [int(part) for part in self.resolution.currentText().split("x")]
        return RenderSettings(
            text=self.text_edit.toPlainText(),
            output_path=Path(self.output_edit.text()),
            width=width,
            height=height,
            duration=float(self.duration.value()),
            intro_duration=float(self.intro.value()),
            outro_duration=float(self.outro.value()),
            font_family=self.font_combo.currentFont().family(),
            font_size=float(self.font_size.value()),
            text_color=self.text_color.name(),
            stroke_color=self.stroke_color.name(),
            stroke_width=float(self.stroke_width.value()),
            line_spacing=float(self.line_spacing.value()),
            animation_preset_id=str(self.animation_combo.currentData()),
            asset_mode=str(self.asset_mode_combo.currentData()),
            asset_path=Path(self.asset_path_edit.text()) if self.asset_path_edit.text().strip() else None,
            asset_emoji=self.asset_emoji_edit.text(),
            asset_size_ratio=float(self.asset_size.value()),
            asset_position=str(self.asset_position_combo.currentData()),
        )

    def _sync_preview(self) -> None:
        try:
            settings = self._settings()
            settings.validate()
            self.preview.set_state(settings)
            self.status_label.setText("Ready")
        except ValueError as exc:
            self.status_label.setText(str(exc))
        self._update_color_buttons()

    def _choose_text_color(self) -> None:
        color = QColorDialog.getColor(self.text_color, self, "Text color")
        if color.isValid():
            self.text_color = color
            self._sync_preview()

    def _choose_stroke_color(self) -> None:
        color = QColorDialog.getColor(self.stroke_color, self, "Stroke color")
        if color.isValid():
            self.stroke_color = color
            self._sync_preview()

    def _update_color_buttons(self) -> None:
        self.color_button.setText(self.text_color.name().upper())
        self.color_button.setStyleSheet(f"background: {self.text_color.name()}; color: #111;")
        self.stroke_button.setText(self.stroke_color.name().upper())
        self.stroke_button.setStyleSheet(f"background: {self.stroke_color.name()}; color: #fff;")

    def _choose_output(self) -> None:
        suffix = self.format_combo.currentText()
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export overlay",
            self.output_edit.text(),
            f"{suffix.upper()} files (*.{suffix})",
        )
        if path:
            self.output_edit.setText(path)
            self._sync_output_extension()

    def _choose_asset(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Choose asset",
            self.asset_path_edit.text() or str(Path.cwd()),
            "Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif *.svg);;All files (*.*)",
        )
        if path:
            self.asset_path_edit.setText(path)
            self._sync_preview()

    def _asset_mode_changed(self) -> None:
        mode = self.asset_mode_combo.currentData()
        self.asset_emoji_edit.setEnabled(mode == "emoji")
        self.asset_path_edit.setEnabled(mode == "image")
        self.asset_browse_button.setEnabled(mode == "image")
        self.asset_size.setEnabled(mode != "none")
        self.asset_position_combo.setEnabled(mode != "none")
        self._sync_preview()

    def _center_on_screen(self) -> None:
        screen = self.screen() or QApplication.primaryScreen()
        if not screen:
            return
        available = screen.availableGeometry()
        frame = self.frameGeometry()
        frame.moveCenter(available.center())
        self.move(frame.topLeft())

    def _sync_output_extension(self) -> None:
        path = Path(self.output_edit.text())
        desired = "." + self.format_combo.currentText()
        if path.suffix.lower() != desired:
            self.output_edit.setText(str(path.with_suffix(desired)))
        self._sync_preview()

    def _play_preview(self) -> None:
        if self.preview_timer.isActive():
            self.preview_timer.stop()
            self.play_button.setText("Play")
            return
        self.preview_start_ms = self._now_ms() - int(self.preview.time * 1000)
        self.preview_timer.start()
        self.play_button.setText("Pause")

    def _restart_preview(self) -> None:
        self.preview.time = 0.0
        self.preview_start_ms = self._now_ms()
        self.preview.update()

    def _tick_preview(self) -> None:
        elapsed = (self._now_ms() - self.preview_start_ms) / 1000
        duration = max(0.1, self.duration.value())
        if elapsed >= duration:
            if self.loop_enabled:
                self.preview_start_ms = self._now_ms()
                elapsed = 0.0
            else:
                elapsed = duration
                self.preview_timer.stop()
                self.play_button.setText("Play")
        self.preview.time = elapsed
        self.preview.update()

    @staticmethod
    def _now_ms() -> int:
        return QApplication.instance().property("clock").elapsed() if QApplication.instance().property("clock") else 0

    def _export(self) -> None:
        try:
            settings = self._settings()
            settings.validate()
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid settings", str(exc))
            return

        self.export_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setFormat("0%")
        self.status_label.setText("Preparing render... 0%")

        self.render_thread = QThread(self)
        self.render_worker = RenderWorker(settings)
        self.render_worker.moveToThread(self.render_thread)
        self.render_thread.started.connect(self.render_worker.run)
        self.render_worker.progress_changed.connect(self._render_progress_changed)
        self.render_worker.finished.connect(self._render_finished)
        self.render_worker.failed.connect(self._render_failed)
        self.render_worker.cancelled.connect(self._render_cancelled)
        self.render_worker.finished.connect(self.render_thread.quit)
        self.render_worker.failed.connect(self.render_thread.quit)
        self.render_worker.cancelled.connect(self.render_thread.quit)
        self.render_thread.finished.connect(self.render_worker.deleteLater)
        self.render_thread.finished.connect(self.render_thread.deleteLater)
        self.render_thread.start()

    def _cancel_export(self) -> None:
        if self.render_worker:
            self.cancel_button.setEnabled(False)
            self.status_label.setText("Cancelling...")
            self.render_worker.cancel()

    @Slot(int, str)
    def _render_progress_changed(self, percent: int, phase: str) -> None:
        percent = max(0, min(100, percent))
        self.progress.setValue(percent)
        self.progress.setFormat(f"{percent}%")
        self.status_label.setText(f"{phase}... {percent}%")

    @Slot(str)
    def _render_finished(self, path: str) -> None:
        self.progress.setRange(0, 100)
        self.progress.setValue(100)
        self.progress.setFormat("100%")
        self.export_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        self.status_label.setText(f"Rendered: {path}")
        self.render_thread = None
        self.render_worker = None

    @Slot(str)
    def _render_failed(self, message: str) -> None:
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setFormat("0%")
        self.export_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        self.status_label.setText("Render failed")
        QMessageBox.critical(self, "Render failed", message)
        self.render_thread = None
        self.render_worker = None

    @Slot()
    def _render_cancelled(self) -> None:
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setFormat("0%")
        self.export_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        self.status_label.setText("Render cancelled")
        self.render_thread = None
        self.render_worker = None


def run_gui() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    from PySide6.QtCore import QElapsedTimer

    clock = QElapsedTimer()
    clock.start()
    app.setProperty("clock", clock)
    app.setApplicationName("Animated Text Cover")
    app.setWindowIcon(_app_icon())
    app.setStyleSheet(_stylesheet())
    window = MainWindow()
    window.show()
    return app.exec()


def _app_icon() -> QIcon:
    icon_path = Path(__file__).resolve().parents[1] / "assets" / "app-icon.svg"
    return QIcon(str(icon_path))


def _stylesheet() -> str:
    return """
    QWidget {
        background: #111827;
        color: #e5e7eb;
        font-family: Segoe UI, Arial, sans-serif;
        font-size: 10pt;
    }
    QMainWindow, QSplitter {
        background: #0f172a;
    }
    QLabel {
        color: #cbd5e1;
    }
    QPlainTextEdit, QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QFontComboBox {
        background: #1f2937;
        color: #f8fafc;
        border: 1px solid #374151;
        border-radius: 6px;
        padding: 7px 9px;
        selection-background-color: #2563eb;
    }
    QComboBox, QFontComboBox {
        padding-right: 30px;
    }
    QPlainTextEdit:focus, QLineEdit:focus, QComboBox:focus, QSpinBox:focus,
    QDoubleSpinBox:focus, QFontComboBox:focus {
        border-color: #38bdf8;
    }
    QPushButton, QToolButton {
        background: #2563eb;
        color: #ffffff;
        border: 0;
        border-radius: 6px;
        padding: 8px 14px;
        font-weight: 600;
    }
    QPushButton:hover, QToolButton:hover {
        background: #1d4ed8;
    }
    QPushButton:pressed, QToolButton:pressed {
        background: #1e40af;
    }
    QPushButton:disabled, QToolButton:disabled {
        background: #334155;
        color: #94a3b8;
    }
    QCheckBox {
        spacing: 8px;
    }
    QProgressBar {
        background: #1f2937;
        border: 1px solid #374151;
        border-radius: 6px;
        min-height: 14px;
        text-align: center;
    }
    QProgressBar::chunk {
        background: #38bdf8;
        border-radius: 5px;
    }
    QComboBox::drop-down {
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 28px;
        border-left: 1px solid #374151;
        border-top-right-radius: 6px;
        border-bottom-right-radius: 6px;
        background: #243244;
    }
    QComboBox::down-arrow {
        image: none;
        width: 0;
        height: 0;
        border-left: 5px solid transparent;
        border-right: 5px solid transparent;
        border-top: 6px solid #cbd5e1;
        margin-right: 8px;
    }
    QComboBox QAbstractItemView {
        background: #1f2937;
        color: #f8fafc;
        border: 1px solid #374151;
        selection-background-color: #2563eb;
        padding: 6px;
    }
    """
