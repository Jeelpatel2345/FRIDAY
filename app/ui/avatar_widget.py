from __future__ import annotations

import math
import random
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QConicalGradient,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import QSizePolicy, QWidget


class AvatarState(str, Enum):
    """Real operational visual states for FRIDAY's holographic avatar."""

    IDLE = "idle"
    LISTENING = "listening"
    THINKING = "thinking"
    SPEAKING = "speaking"
    ERROR = "error"


@dataclass
class _HoloParticle:
    x_norm: float
    y_norm: float
    speed_y: float
    drift_phase: float
    radius: float
    alpha: float
    hue_shift: float


class HolographicAvatarWidget(QWidget):
    """Layered 2.5D holographic female digital-human stage powered by QPainter."""

    _AVATAR_RESOURCE = (
        Path(__file__).resolve().parent / "resources" / "friday_avatar.png"
    )

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.setMinimumSize(320, 380)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        self._state = AvatarState.IDLE
        self._error_message = ""
        self._audio_level = 0.0
        self._target_audio_level = 0.0
        self._speech_energy = 0.0
        self._particles_enabled = True
        self._glow_intensity = 0.85

        self._phase = 0.0
        self._blink_timer = 0.0
        self._next_blink_at = 3.8
        self._blink_amount = 0.0

        self._rng = random.Random(42)
        self._particles = [
            self._spawn_particle(initial=True) for _ in range(38)
        ]

        self._avatar_pixmap: QPixmap | None = None
        self._load_avatar_asset()

        self._frame_timer = QTimer(self)
        self._frame_timer.setInterval(33)  # ~30 FPS smooth, low CPU
        self._frame_timer.timeout.connect(self._advance_frame)
        self._frame_timer.start()

    def _load_avatar_asset(self) -> None:
        if self._AVATAR_RESOURCE.is_file():
            pixmap = QPixmap(str(self._AVATAR_RESOURCE))
            if not pixmap.isNull():
                self._avatar_pixmap = pixmap

    def _spawn_particle(self, initial: bool = False) -> _HoloParticle:
        return _HoloParticle(
            x_norm=self._rng.uniform(0.18, 0.82),
            y_norm=self._rng.uniform(0.10, 0.92) if initial else self._rng.uniform(0.76, 0.92),
            speed_y=self._rng.uniform(0.06, 0.16),
            drift_phase=self._rng.uniform(0.0, math.tau),
            radius=self._rng.uniform(1.2, 3.0),
            alpha=self._rng.uniform(0.25, 0.82),
            hue_shift=self._rng.uniform(0.0, 1.0),
        )

    @property
    def state(self) -> AvatarState:
        return self._state

    @property
    def error_message(self) -> str:
        return self._error_message

    def set_state(self, state: AvatarState | str, error_message: str = "") -> None:
        if isinstance(state, str):
            state = AvatarState(state.lower())
        self._state = state
        self._error_message = error_message.strip() if state == AvatarState.ERROR else ""
        if state not in (AvatarState.LISTENING, AvatarState.SPEAKING):
            self._target_audio_level = 0.0
        if state != AvatarState.SPEAKING:
            self._speech_energy = 0.0
        self.update()

    def set_audio_level(self, level: float) -> None:
        """Update live microphone RMS amplitude in [0.0, 1.0]."""
        clamped = max(0.0, min(1.0, float(level)))
        # Boost quiet mic RMS so normal speech produces rich visual motion.
        boosted = min(1.0, math.sqrt(clamped) * 1.45)
        self._target_audio_level = boosted

    def pulse_speech_word(self, word: str = "") -> None:
        """Pulse speaking mouth/vocal energy on TTS word events."""
        weight = min(1.0, 0.45 + len(word.strip()) * 0.07)
        self._speech_energy = max(self._speech_energy, weight)

    def set_appearance(
        self,
        *,
        particles_enabled: bool = True,
        glow_intensity: int = 85,
    ) -> None:
        self._particles_enabled = bool(particles_enabled)
        self._glow_intensity = max(0.2, min(1.0, glow_intensity / 100.0))
        self.update()

    def stop_animations(self) -> None:
        if self._frame_timer.isActive():
            self._frame_timer.stop()

    def _advance_frame(self) -> None:
        dt = 0.033
        speed = {
            AvatarState.IDLE: 1.0,
            AvatarState.LISTENING: 1.5,
            AvatarState.THINKING: 2.2,
            AvatarState.SPEAKING: 1.9,
            AvatarState.ERROR: 1.4,
        }[self._state]
        self._phase += dt * speed

        # Smooth audio & speech energy envelopes
        self._audio_level += (self._target_audio_level - self._audio_level) * 0.35
        if self._state == AvatarState.SPEAKING:
            # Decay speech pulse naturally between word events while keeping gentle cadence
            cadence = 0.25 + 0.22 * abs(math.sin(self._phase * 6.5))
            self._speech_energy = max(cadence, self._speech_energy * 0.86)
        else:
            self._speech_energy *= 0.80

        # Natural eye blink cycle
        self._blink_timer += dt
        if self._blink_timer >= self._next_blink_at:
            blink_progress = (self._blink_timer - self._next_blink_at) / 0.17
            if blink_progress >= 1.0:
                self._blink_amount = 0.0
                self._blink_timer = 0.0
                self._next_blink_at = self._rng.uniform(3.2, 5.6)
            else:
                self._blink_amount = math.sin(blink_progress * math.pi)
        else:
            self._blink_amount = 0.0

        # Update drifting particles
        if self._particles_enabled:
            for idx, p in enumerate(self._particles):
                p.y_norm -= p.speed_y * dt * (1.3 if self._state != AvatarState.IDLE else 0.85)
                p.x_norm += math.sin(self._phase * 1.4 + p.drift_phase) * 0.0009
                if p.y_norm < 0.08:
                    self._particles[idx] = self._spawn_particle(initial=False)

        self.update()

    def _palette_for_state(self) -> tuple[QColor, QColor, QColor]:
        if self._state == AvatarState.ERROR:
            return (
                QColor(248, 113, 113),   # primary coral/red
                QColor(251, 146, 60),    # amber accent
                QColor(185, 28, 28),     # deep glow
            )
        if self._state == AvatarState.THINKING:
            return (
                QColor(56, 189, 248),    # cyan
                QColor(167, 139, 250),   # vibrant violet
                QColor(99, 102, 241),    # indigo
            )
        if self._state == AvatarState.SPEAKING:
            return (
                QColor(34, 211, 238),    # bright cyan
                QColor(139, 92, 246),    # purple highlight
                QColor(14, 165, 233),    # blue
            )
        if self._state == AvatarState.LISTENING:
            return (
                QColor(56, 189, 248),    # vivid sky blue
                QColor(34, 211, 238),    # bright cyan
                QColor(124, 58, 237),    # violet rim
            )
        return (
            QColor(56, 189, 248),        # calm cyan
            QColor(139, 92, 246),        # subtle purple
            QColor(30, 64, 175),         # deep holographic blue
        )

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        w = float(self.width())
        h = float(self.height())
        cx = w * 0.5
        primary, secondary, deep = self._palette_for_state()
        glow = self._glow_intensity

        # 1. Deep holographic backdrop aura behind avatar
        aura_center_y = h * 0.44
        aura = QRadialGradient(cx, aura_center_y, min(w, h) * 0.56)
        c1 = QColor(primary)
        c1.setAlpha(int(58 * glow))
        c2 = QColor(secondary)
        c2.setAlpha(int(26 * glow))
        aura.setColorAt(0.0, c1)
        aura.setColorAt(0.5, c2)
        aura.setColorAt(1.0, QColor(4, 9, 22, 0))
        painter.fillRect(self.rect(), aura)

        # 2. Upward volumetric hologram cone from platform
        platform_y = h * 0.86
        cone_path = QPainterPath()
        cone_path.moveTo(cx - w * 0.24, platform_y)
        cone_path.lineTo(cx - w * 0.36, h * 0.10)
        cone_path.lineTo(cx + w * 0.36, h * 0.10)
        cone_path.lineTo(cx + w * 0.24, platform_y)
        cone_path.closeSubpath()

        cone_grad = QLinearGradient(cx, platform_y, cx, h * 0.10)
        base_cone = QColor(primary)
        base_cone.setAlpha(int(48 * glow))
        top_cone = QColor(secondary)
        top_cone.setAlpha(0)
        cone_grad.setColorAt(0.0, base_cone)
        cone_grad.setColorAt(0.55, QColor(primary.red(), primary.green(), primary.blue(), int(14 * glow)))
        cone_grad.setColorAt(1.0, top_cone)
        painter.fillPath(cone_path, cone_grad)

        # 3. Circular futuristic holographic platform (3D perspective ellipses)
        self._draw_holographic_platform(painter, cx, platform_y, w, h, primary, secondary, deep, glow)

        # 4. Background holographic particles (behind bust)
        if self._particles_enabled:
            self._draw_particles(painter, w, h, primary, secondary, glow, foreground=False)

        # 5. Digital human avatar bust with smooth breathing/attentive kinematics
        avatar_rect = self._draw_avatar_figure(painter, cx, w, h, platform_y, primary, secondary, glow)

        # 6. Holographic scanline overlay & THINKING scan beam
        if avatar_rect is not None:
            self._draw_hologram_effects(painter, avatar_rect, primary, secondary, glow)

        # 7. Foreground luminous motes
        if self._particles_enabled:
            self._draw_particles(painter, w, h, primary, secondary, glow, foreground=True)

        # 8. Live Audio Waveform across platform edge
        self._draw_waveform(painter, cx, platform_y + 2.0, min(w * 0.62, 340.0), primary, secondary, glow)

    def _draw_holographic_platform(
        self,
        painter: QPainter,
        cx: float,
        py: float,
        w: float,
        h: float,
        primary: QColor,
        secondary: QColor,
        deep: QColor,
        glow: float,
    ) -> None:
        rx = min(w * 0.38, 220.0)
        ry = max(18.0, rx * 0.20)

        # Platform pool glow
        pool = QRadialGradient(cx, py, rx * 1.15)
        p_core = QColor(primary)
        p_core.setAlpha(int(120 * glow))
        p_mid = QColor(secondary)
        p_mid.setAlpha(int(45 * glow))
        pool.setColorAt(0.0, p_core)
        pool.setColorAt(0.55, p_mid)
        pool.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.save()
        painter.translate(cx, py)
        painter.scale(1.0, ry / rx)
        painter.setBrush(pool)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(0, 0), rx * 1.15, rx * 1.15)
        painter.restore()

        # Concentric glowing rings
        pulse = 1.0 + 0.03 * math.sin(self._phase * 2.4)
        if self._state == AvatarState.LISTENING:
            pulse += self._audio_level * 0.08
        elif self._state == AvatarState.SPEAKING:
            pulse += self._speech_energy * 0.06

        ring_specs = [
            (1.00 * pulse, 2.2, primary, 185),
            (0.84, 1.5, secondary, 150),
            (0.65 * pulse, 1.8, primary, 200),
            (0.42, 1.4, QColor(224, 242, 254), 170),
        ]
        for factor, width, color, alpha in ring_specs:
            c = QColor(color)
            c.setAlpha(int(alpha * glow))
            pen = QPen(c, width)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPointF(cx, py), rx * factor, ry * factor)

        # Rotating segmented orbital ticks on outer ring
        painter.save()
        painter.translate(cx, py)
        painter.scale(1.0, ry / rx)
        angle_deg = (self._phase * 26.0) % 360.0
        painter.rotate(angle_deg)
        tick_color = QColor(primary)
        tick_color.setAlpha(int(210 * glow))
        painter.setPen(QPen(tick_color, 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for i in range(6):
            start_angle = i * 60 * 16
            painter.drawArc(
                QRectF(-rx * 0.92, -rx * 0.92, rx * 1.84, rx * 1.84),
                start_angle,
                26 * 16,
            )
        painter.restore()

    def _draw_avatar_figure(
        self,
        painter: QPainter,
        cx: float,
        w: float,
        h: float,
        platform_y: float,
        primary: QColor,
        secondary: QColor,
        glow: float,
    ) -> QRectF | None:
        if self._avatar_pixmap is None:
            return None

        # Kinematics per real state
        float_y = math.sin(self._phase * 1.8) * 4.5
        breath_scale = 1.0 + 0.008 * math.sin(self._phase * 1.8 + 0.4)

        if self._state == AvatarState.LISTENING:
            breath_scale += 0.024 + self._audio_level * 0.015
            float_y -= 4.0
        elif self._state == AvatarState.SPEAKING:
            breath_scale += 0.012 + self._speech_energy * 0.012
            float_y += math.sin(self._phase * 4.2) * 1.8
        elif self._state == AvatarState.THINKING:
            float_y += math.sin(self._phase * 2.5) * 3.0

        max_h = max(210.0, platform_y - h * 0.06)
        max_w = w * 0.78
        base_size = min(max_h, max_w) * breath_scale
        img_w = base_size
        img_h = base_size

        left = cx - img_w * 0.5
        top = platform_y - img_h * 0.95 + float_y
        target_rect = QRectF(left, top, img_w, img_h)

        # Draw subtle holographic rim halo behind silhouette
        halo = QRadialGradient(cx, top + img_h * 0.42, img_w * 0.44)
        hc = QColor(primary)
        hc.setAlpha(int((70 if self._state == AvatarState.IDLE else 105) * glow))
        halo.setColorAt(0.0, hc)
        halo.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setBrush(halo)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(cx, top + img_h * 0.42), img_w * 0.44, img_h * 0.44)

        painter.drawPixmap(target_rect.toRect(), self._avatar_pixmap)

        # Subtle natural blink overlay mapped to verified eye centers
        if self._blink_amount > 0.05:
            self._draw_blink_overlay(painter, target_rect)

        # Synchronized vocal energy / subtle speaking highlight around lips & collar
        if self._state == AvatarState.SPEAKING and self._speech_energy > 0.05:
            self._draw_speaking_overlay(painter, target_rect, primary)

        return target_rect

    def _draw_blink_overlay(self, painter: QPainter, rect: QRectF) -> None:
        """Draw soft upper-eyelid blink matching the avatar's natural eyelid tone."""
        painter.save()
        lid_color = QColor(92, 62, 44, int(215 * self._blink_amount))
        lash_color = QColor(28, 20, 20, int(190 * self._blink_amount))
        eye_w = rect.width() * 0.058
        eye_h = rect.height() * 0.022 * self._blink_amount

        for norm_x, norm_y in ((0.4316, 0.3350), (0.5684, 0.3379)):
            ex = rect.left() + rect.width() * norm_x
            ey = rect.top() + rect.height() * norm_y
            painter.setBrush(lid_color)
            painter.setPen(QPen(lash_color, 1.2))
            painter.drawEllipse(
                QRectF(ex - eye_w * 0.5, ey - eye_h * 0.45, eye_w, eye_h)
            )
        painter.restore()

    def _draw_speaking_overlay(
        self,
        painter: QPainter,
        rect: QRectF,
        primary: QColor,
    ) -> None:
        """Render subtle lip cadence modulation and holographic vocal luminescence."""
        painter.save()
        energy = self._speech_energy
        mx = rect.left() + rect.width() * 0.500
        my = rect.top() + rect.height() * 0.4834

        # Subtle mouth aperture shadow (tiny and soft so expression stays natural)
        aperture_w = rect.width() * (0.044 + 0.006 * energy)
        aperture_h = rect.height() * (0.003 + 0.006 * energy)
        inner_mouth = QColor(42, 18, 24, int(115 * energy))
        painter.setBrush(inner_mouth)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(
            QRectF(mx - aperture_w * 0.5, my - aperture_h * 0.4, aperture_w, aperture_h)
        )

        # Soft cyan holographic voice glow near collar emitter
        collar_x = rect.left() + rect.width() * 0.50
        collar_y = rect.top() + rect.height() * 0.67
        collar_glow = QRadialGradient(collar_x, collar_y, rect.width() * 0.16)
        gc = QColor(primary)
        gc.setAlpha(int(75 * energy * self._glow_intensity))
        collar_glow.setColorAt(0.0, gc)
        collar_glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setBrush(collar_glow)
        painter.drawEllipse(QPointF(collar_x, collar_y), rect.width() * 0.16, rect.width() * 0.11)
        painter.restore()

    def _draw_hologram_effects(
        self,
        painter: QPainter,
        rect: QRectF,
        primary: QColor,
        secondary: QColor,
        glow: float,
    ) -> None:
        painter.save()
        # Clip scanlines to an organic oval matching the avatar bust so no rectangle appears.
        clip_path = QPainterPath()
        clip_path.addEllipse(
            QRectF(
                rect.left() + rect.width() * 0.14,
                rect.top() + rect.height() * 0.08,
                rect.width() * 0.72,
                rect.height() * 0.84,
            )
        )
        painter.setClipPath(clip_path)

        scan_alpha = 14 if self._state != AvatarState.THINKING else 24
        scan_color = QColor(primary)
        scan_color.setAlpha(int(scan_alpha * glow))
        painter.setPen(QPen(scan_color, 1.0))

        y = rect.top() + 8.0
        step = 6.0
        while y < rect.bottom() - 20.0:
            painter.drawLine(
                QPointF(rect.left() + rect.width() * 0.14, y),
                QPointF(rect.right() - rect.width() * 0.14, y),
            )
            y += step

        # Active holographic vertical scan beam during THINKING
        if self._state == AvatarState.THINKING:
            scan_pos = 0.5 + 0.42 * math.sin(self._phase * 2.2)
            beam_y = rect.top() + rect.height() * scan_pos
            beam_grad = QLinearGradient(rect.left(), beam_y - 16, rect.left(), beam_y + 16)
            bc = QColor(secondary)
            bc.setAlpha(int(120 * glow))
            beam_grad.setColorAt(0.0, QColor(0, 0, 0, 0))
            beam_grad.setColorAt(0.5, bc)
            beam_grad.setColorAt(1.0, QColor(0, 0, 0, 0))
            painter.fillRect(
                QRectF(rect.left() + rect.width() * 0.12, beam_y - 16, rect.width() * 0.76, 32),
                beam_grad,
            )

        painter.restore()

        if self._state == AvatarState.THINKING:
            painter.save()
            ring_c = QColor(primary)
            ring_c.setAlpha(int(140 * glow))
            painter.setPen(QPen(ring_c, 1.6, Qt.PenStyle.DashLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            head_center = QPointF(rect.center().x(), rect.top() + rect.height() * 0.34)
            painter.drawEllipse(head_center, rect.width() * 0.28, rect.width() * 0.28)
            painter.restore()

    def _draw_particles(
        self,
        painter: QPainter,
        w: float,
        h: float,
        primary: QColor,
        secondary: QColor,
        glow: float,
        *,
        foreground: bool,
    ) -> None:
        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        for idx, p in enumerate(self._particles):
            if (idx % 2 == 0) != foreground:
                continue
            x = p.x_norm * w
            y = p.y_norm * h
            base_c = primary if p.hue_shift < 0.65 else secondary
            c = QColor(base_c)
            c.setAlpha(int(p.alpha * 255 * glow * (0.7 if not foreground else 1.0)))
            painter.setBrush(c)
            painter.drawEllipse(QPointF(x, y), p.radius, p.radius)
        painter.restore()

    def _draw_waveform(
        self,
        painter: QPainter,
        cx: float,
        cy: float,
        total_width: float,
        primary: QColor,
        secondary: QColor,
        glow: float,
    ) -> None:
        painter.save()
        num_bars = 36
        bar_spacing = total_width / num_bars
        bar_w = max(2.2, bar_spacing * 0.48)
        start_x = cx - total_width * 0.5

        for i in range(num_bars):
            norm = (i / (num_bars - 1)) * 2.0 - 1.0  # -1..1
            envelope = max(0.15, 1.0 - norm * norm)

            if self._state == AvatarState.LISTENING:
                amp = (0.18 + self._audio_level * 0.82) * envelope
                wave = 0.55 + 0.45 * abs(math.sin(self._phase * 6.5 + i * 0.42))
                bar_h = 4.0 + 34.0 * amp * wave
            elif self._state == AvatarState.SPEAKING:
                amp = (0.20 + self._speech_energy * 0.80) * envelope
                wave = 0.50 + 0.50 * abs(math.sin(self._phase * 7.8 + i * 0.52))
                bar_h = 4.0 + 30.0 * amp * wave
            elif self._state == AvatarState.THINKING:
                scan_wave = max(0.0, 1.0 - abs(norm - math.sin(self._phase * 2.6)) * 2.8)
                bar_h = 4.0 + 20.0 * (0.25 + scan_wave * 0.75) * envelope
            elif self._state == AvatarState.ERROR:
                bar_h = 4.0 + 10.0 * abs(math.sin(self._phase * 3.0 + i * 0.5)) * envelope
            else:
                bar_h = 3.0 + 5.0 * abs(math.sin(self._phase * 2.0 + i * 0.35)) * envelope

            color = primary if i % 3 != 0 else secondary
            c = QColor(color)
            c.setAlpha(int((215 if self._state in (AvatarState.LISTENING, AvatarState.SPEAKING) else 140) * glow))
            painter.setBrush(c)
            painter.setPen(Qt.PenStyle.NoPen)
            bx = start_x + i * bar_spacing
            painter.drawRoundedRect(
                QRectF(bx, cy - bar_h * 0.5, bar_w, bar_h),
                bar_w * 0.5,
                bar_w * 0.5,
            )
        painter.restore()
