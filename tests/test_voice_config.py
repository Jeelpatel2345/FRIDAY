from app.core.config import AppConfig


def test_default_voice_configuration():
    config = AppConfig(_env_file=None)

    assert config.VOICE_ENABLED is False
    assert config.VOICE_RECOGNITION_PROVIDER == "vosk"
    assert config.VOICE_SYNTHESIS_PROVIDER == "pyttsx3"
    assert config.VOICE_LANGUAGE == "en-IN"
    assert config.VOICE_SAMPLE_RATE == 16000