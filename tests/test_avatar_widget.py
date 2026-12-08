
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from app.ui.avatar_widget import AvatarState, HolographicAvatarWidget


from PySide6.QtGui import QImage


def render_avatar(avatar, width=500, height=600):
    image = QImage(
        width,
        height,
        QImage.Format.Format_ARGB32,
    )
    image.fill(0)

    # Let QWidget manage its own painter.
    avatar.render(image)

    return image

@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture
def avatar(qapp):
    widget = HolographicAvatarWidget()
    yield widget
    widget.stop_animations()
    widget.close()
    widget.deleteLater()
    qapp.processEvents()


def test_avatar_initialization(avatar):
    assert avatar.state == AvatarState.IDLE
    assert avatar.error_message == ""
    assert len(avatar._particles) == 38
    assert avatar._frame_timer.isActive()


def test_avatar_minimum_size(avatar):
    assert avatar.minimumWidth() == 320
    assert avatar.minimumHeight() == 380


def test_avatar_initial_appearance(avatar):
    assert avatar._particles_enabled is True
    assert avatar._glow_intensity == 0.85


@pytest.mark.parametrize(
    "state",
    [
        AvatarState.IDLE,
        AvatarState.LISTENING,
        AvatarState.THINKING,
        AvatarState.SPEAKING,
        AvatarState.ERROR,
    ],
)
def test_avatar_set_state_enum(avatar, state):
    avatar.set_state(state)
    assert avatar.state == state


def test_avatar_set_state_from_string(avatar):
    avatar.set_state("listening")
    assert avatar.state == AvatarState.LISTENING


def test_avatar_error_message(avatar):
    avatar.set_state(AvatarState.ERROR, "  Something went wrong  ")
    assert avatar.error_message == "Something went wrong"


def test_avatar_clears_error_message_when_not_in_error(avatar):
    avatar.set_state(AvatarState.ERROR, "Test error")
    avatar.set_state(AvatarState.IDLE)
    assert avatar.error_message == ""


def test_avatar_resets_target_audio_outside_listening_and_speaking(avatar):
    avatar._target_audio_level = 0.8
    avatar.set_state(AvatarState.THINKING)
    assert avatar._target_audio_level == 0.0


def test_avatar_resets_speech_energy_outside_speaking(avatar):
    avatar._speech_energy = 0.9
    avatar.set_state(AvatarState.LISTENING)
    assert avatar._speech_energy == 0.0


@pytest.mark.parametrize(
    ("level", "expected"),
    [
        (-1.0, 0.0),
        (0.0, 0.0),
        (0.25, 0.725),
        (1.0, 1.0),
        (2.0, 1.0),
    ],
)
def test_avatar_audio_level_clamping(avatar, level, expected):
    avatar.set_audio_level(level)
    assert avatar._target_audio_level == pytest.approx(expected)


def test_avatar_pulse_speech_word(avatar):
    avatar.pulse_speech_word("Hello")
    assert avatar._speech_energy == pytest.approx(0.80)


def test_avatar_speech_energy_does_not_decrease(avatar):
    avatar._speech_energy = 0.95
    avatar.pulse_speech_word("Hi")
    assert avatar._speech_energy == 0.95


def test_avatar_long_speech_word_caps_energy(avatar):
    avatar.pulse_speech_word("This is a very long sentence")
    assert avatar._speech_energy == 1.0


def test_avatar_set_appearance(avatar):
    avatar.set_appearance(
        particles_enabled=False,
        glow_intensity=50,
    )
    assert avatar._particles_enabled is False
    assert avatar._glow_intensity == 0.5


@pytest.mark.parametrize(
    ("intensity", "expected"),
    [
        (-100, 0.2),
        (0, 0.2),
        (50, 0.5),
        (100, 1.0),
        (200, 1.0),
    ],
)
def test_avatar_glow_intensity_clamping(avatar, intensity, expected):
    avatar.set_appearance(glow_intensity=intensity)
    assert avatar._glow_intensity == pytest.approx(expected)


def test_avatar_stop_animations(avatar):
    assert avatar._frame_timer.isActive()
    avatar.stop_animations()
    assert not avatar._frame_timer.isActive()


def test_avatar_stop_animations_when_already_stopped(avatar):
    avatar.stop_animations()
    avatar.stop_animations()
    assert not avatar._frame_timer.isActive()


def test_avatar_palette_for_each_state(avatar):
    for state in AvatarState:
        avatar.set_state(state)
        primary, secondary, deep = avatar._palette_for_state()

        assert primary.isValid()
        assert secondary.isValid()
        assert deep.isValid()


def test_advance_frame_updates_phase(avatar):
    initial_phase = avatar._phase

    avatar._advance_frame()

    assert avatar._phase > initial_phase


def test_advance_frame_smooths_audio_level(avatar):
    avatar._audio_level = 0.0
    avatar._target_audio_level = 1.0

    avatar._advance_frame()

    assert avatar._audio_level == pytest.approx(0.35)


@pytest.mark.parametrize(
    "state",
    list(AvatarState),
)
def test_advance_frame_uses_state_speed(avatar, state):
    avatar.set_state(state)
    initial_phase = avatar._phase

    avatar._advance_frame()

    expected_speed = {
        AvatarState.IDLE: 1.0,
        AvatarState.LISTENING: 1.5,
        AvatarState.THINKING: 2.2,
        AvatarState.SPEAKING: 1.9,
        AvatarState.ERROR: 1.4,
    }[state]

    assert avatar._phase == pytest.approx(
        initial_phase + 0.033 * expected_speed
    )


def test_speaking_frame_updates_speech_cadence(avatar):
    avatar.set_state(AvatarState.SPEAKING)
    avatar._speech_energy = 0.0

    avatar._advance_frame()

    assert avatar._speech_energy >= 0.25


def test_non_speaking_frame_decays_speech_energy(avatar):
    avatar.set_state(AvatarState.IDLE)
    avatar._speech_energy = 0.8

    avatar._advance_frame()

    assert avatar._speech_energy == pytest.approx(0.64)


def test_blink_frame_starts_blink(avatar):
    avatar._blink_timer = 3.8
    avatar._next_blink_at = 3.8

    avatar._advance_frame()

    assert avatar._blink_amount > 0.0


def test_blink_frame_finishes_blink(avatar):
    avatar._blink_timer = 3.8
    avatar._next_blink_at = 3.8

    # Force blink progress beyond its 0.17-second duration.
    avatar._blink_timer = 4.0

    avatar._advance_frame()

    assert avatar._blink_amount == 0.0
    assert avatar._blink_timer == 0.0
    assert 3.2 <= avatar._next_blink_at <= 5.6


def test_particles_move_when_enabled(avatar):
    particle = avatar._particles[0]
    initial_y = particle.y_norm
    initial_x = particle.x_norm

    avatar._advance_frame()

    assert particle.y_norm < initial_y
    assert particle.x_norm != initial_x


def test_particles_do_not_move_when_disabled(avatar):
    avatar.set_appearance(particles_enabled=False)

    particle = avatar._particles[0]
    initial_y = particle.y_norm
    initial_x = particle.x_norm

    avatar._advance_frame()

    assert particle.y_norm == initial_y
    assert particle.x_norm == initial_x


def test_particle_respawns_when_reaching_top(avatar):
    particle = avatar._particles[0]
    particle.y_norm = 0.081
    particle.speed_y = 0.16

    avatar._advance_frame()

    replacement = avatar._particles[0]

    assert replacement is not particle
    assert 0.76 <= replacement.y_norm <= 0.92


from PySide6.QtCore import QPointF
from PySide6.QtGui import QImage, QPainter


@pytest.mark.parametrize("state", list(AvatarState))
def test_avatar_paint_event(avatar, state):
    avatar.set_state(state)
    avatar.resize(500, 600)

    image = render_avatar(avatar)

    assert not image.isNull()


def test_avatar_paint_without_avatar_asset(avatar):
    avatar._avatar_pixmap = None

    image = render_avatar(avatar)

    assert not image.isNull()


def test_avatar_paint_with_particles_disabled(avatar):
    avatar.set_appearance(particles_enabled=False)

    image = render_avatar(avatar)

    assert not image.isNull()
def test_avatar_holographic_platform_draws(avatar):
    image = QImage(500, 600, QImage.Format.Format_ARGB32)
    image.fill(0)

    painter = QPainter(image)
    primary, secondary, deep = avatar._palette_for_state()

    avatar._draw_holographic_platform(
        painter,
        250.0,
        500.0,
        500.0,
        600.0,
        primary,
        secondary,
        deep,
        0.85,
    )

    painter.end()

    assert not image.isNull()


@pytest.mark.parametrize(
    "state",
    [AvatarState.LISTENING, AvatarState.SPEAKING],
)
def test_platform_audio_pulse_states(avatar, state):
    avatar.set_state(state)
    avatar._audio_level = 0.8
    avatar._speech_energy = 0.8

    image = QImage(500, 600, QImage.Format.Format_ARGB32)
    image.fill(0)

    painter = QPainter(image)
    primary, secondary, deep = avatar._palette_for_state()

    avatar._draw_holographic_platform(
        painter, 250.0, 500.0, 500.0, 600.0,
        primary, secondary, deep, 0.85,
    )

    painter.end()
    assert not image.isNull()

from PySide6.QtGui import QPixmap


def test_avatar_figure_with_pixmap(avatar):
    avatar._avatar_pixmap = QPixmap(200, 200)
    avatar._avatar_pixmap.fill()

    image = render_avatar(avatar)

    assert not image.isNull()

@pytest.mark.parametrize(
    "state",
    [AvatarState.IDLE, AvatarState.THINKING, AvatarState.SPEAKING],
)
def test_avatar_figure_across_states(avatar, state):
    avatar._avatar_pixmap = QPixmap(200, 200)
    avatar._avatar_pixmap.fill()

    avatar.set_state(state)
    image = render_avatar(avatar)

    assert not image.isNull()
    
@pytest.mark.parametrize(
    "state",
    [AvatarState.IDLE, AvatarState.THINKING, AvatarState.SPEAKING],
)
def test_avatar_blink_overlay_rendering(avatar, state):
    avatar._avatar_pixmap = QPixmap(200, 200)
    avatar._avatar_pixmap.fill()

    avatar.set_state(state)
    avatar._blink_amount = 0.8

    image = render_avatar(avatar)

    assert not image.isNull()


def test_avatar_speaking_overlay_rendering(avatar):
    avatar._avatar_pixmap = QPixmap(200, 200)
    avatar._avatar_pixmap.fill()

    avatar.set_state(AvatarState.SPEAKING)
    avatar._speech_energy = 0.8

    image = render_avatar(avatar)

    assert not image.isNull()

def test_avatar_thinking_hologram_effects(avatar):
    avatar._avatar_pixmap = QPixmap(200, 200)
    avatar._avatar_pixmap.fill()

    avatar.set_state(AvatarState.THINKING)

    image = render_avatar(avatar)

    assert not image.isNull()