
import pytest

from app.voice.pyttsx3_provider import Pyttsx3Provider
from types import SimpleNamespace

from app.voice.pyttsx3_provider import (
    _infer_gender,
    _normalize_languages,
    _split_sentences,
)
import sys
from types import SimpleNamespace
import threading


class FakeDriver:
    def __init__(self, fail=False):
        self.destroy_count = 0
        self.fail = fail

    def destroy(self):
        self.destroy_count += 1
        if self.fail:
            raise RuntimeError("Driver cleanup failed")


class FakePlaybackEngine:
    def __init__(self, driver=None, voice_error=False):
        self.properties = {}
        self.spoken_text = []
        self.run_count = 0
        self.callback = None
        self.proxy = SimpleNamespace(_driver=driver)
        self.voice_error = voice_error
        self.on_run = None

    def setProperty(self, name, value):
        if name == "voice" and self.voice_error:
            raise RuntimeError("Voice unavailable")
        self.properties[name] = value

    def connect(self, event, callback):
        self.callback = callback

    def say(self, text):
        self.spoken_text.append(text)

    def runAndWait(self):
        self.run_count += 1
        if self.callback:
            self.callback("Hello", 0, 5)
        if self.on_run:
            self.on_run()

    def stop(self):
        pass


def prepare_playback(monkeypatch, provider, playback_engine):
    provider._injected_engine = False

    fake_pyttsx3 = SimpleNamespace(
        Engine=lambda driverName=None, debug=False: playback_engine
    )

    fake_pythoncom = SimpleNamespace(
        initialize_count=0,
        uninitialize_count=0,
    )

    def co_initialize():
        fake_pythoncom.initialize_count += 1

    def co_uninitialize():
        fake_pythoncom.uninitialize_count += 1

    fake_pythoncom.CoInitialize = co_initialize
    fake_pythoncom.CoUninitialize = co_uninitialize

    monkeypatch.setitem(sys.modules, "pyttsx3", fake_pyttsx3)
    monkeypatch.setitem(sys.modules, "pythoncom", fake_pythoncom)

    return fake_pythoncom


class FakeSpeechEngine:

    def __init__(self):
        self.properties = {}
        self.spoken_text = []
        self.run_count = 0
        self.stop_count = 0

    def setProperty(self, name, value):
        self.properties[name] = value

    def say(self, text):
        self.spoken_text.append(text)

    def runAndWait(self):
        self.run_count += 1

    def stop(self):
        self.stop_count += 1
        
def test_non_injected_playback_and_cleanup(monkeypatch):
    provider = Pyttsx3Provider(engine=FakeSpeechEngine())
    driver = FakeDriver()
    playback = FakePlaybackEngine(driver=driver)

    pythoncom = prepare_playback(monkeypatch, provider, playback)

    received_words = []

    provider.speak(
        "Hello FRIDAY. How are you?",
        word_callback=received_words.append,
    )

    assert playback.spoken_text == [
        "Hello FRIDAY.",
        "How are you?",
    ]
    assert playback.run_count == 2
    assert received_words == ["Hello", "Hello"]
    assert driver.destroy_count == 1
    assert pythoncom.initialize_count == 1
    assert pythoncom.uninitialize_count == 1
    assert provider._active_engine is None


def test_playback_without_pythoncom(monkeypatch):
    provider = Pyttsx3Provider(engine=FakeSpeechEngine())
    playback = FakePlaybackEngine()

    prepare_playback(monkeypatch, provider, playback)

    monkeypatch.setitem(sys.modules, "pythoncom", None)

    provider.speak("Hello FRIDAY.")

    assert playback.spoken_text == ["Hello FRIDAY."]
    assert playback.run_count == 1

def test_playback_com_uninitialize_error_is_ignored(monkeypatch):
    provider = Pyttsx3Provider(engine=FakeSpeechEngine())
    playback = FakePlaybackEngine()

    prepare_playback(monkeypatch, provider, playback)

    def raise_uninitialize_error():
        raise RuntimeError("COM cleanup failed")

    monkeypatch.setitem(
        sys.modules,
        "pythoncom",
        SimpleNamespace(
            CoInitialize=lambda: None,
            CoUninitialize=raise_uninitialize_error,
        ),
    )

    provider.speak("Hello FRIDAY.")

    assert playback.spoken_text == ["Hello FRIDAY."]


def test_stop_swallows_error_for_non_injected_engine():
    class BrokenEngine(FakeSpeechEngine):
        def stop(self):
            raise RuntimeError("Stop failed")

    provider = Pyttsx3Provider(engine=BrokenEngine())
    provider._injected_engine = False

    # Non-injected engine errors should be handled safely.
    provider.stop()

    assert provider._stop_event.is_set()


def test_stop_raises_error_for_injected_engine():
    class BrokenEngine(FakeSpeechEngine):
        def stop(self):
            raise RuntimeError("Stop failed")

    provider = Pyttsx3Provider(engine=BrokenEngine())

    with pytest.raises(RuntimeError):
        provider.stop()

    assert provider._stop_event.is_set()

def test_playback_without_word_callback(monkeypatch):
    provider = Pyttsx3Provider(engine=FakeSpeechEngine())
    playback = FakePlaybackEngine()

    prepare_playback(monkeypatch, provider, playback)

    provider.speak("Hello FRIDAY.")

    assert playback.callback is None


def test_playback_callback_exception_is_ignored(monkeypatch):
    provider = Pyttsx3Provider(engine=FakeSpeechEngine())
    playback = FakePlaybackEngine()

    prepare_playback(monkeypatch, provider, playback)

    def broken_callback(word):
        raise RuntimeError("Callback failed")

    provider.speak("Hello FRIDAY.", word_callback=broken_callback)

    assert playback.run_count == 1


def test_playback_voice_configuration_failure_is_ignored(monkeypatch):
    provider = Pyttsx3Provider(
        engine=FakeSpeechEngine(),
        voice_id="custom-voice",
    )

    playback = FakePlaybackEngine(voice_error=True)

    prepare_playback(monkeypatch, provider, playback)

    provider.speak("Hello FRIDAY.")

    assert playback.run_count == 1


def test_playback_stops_when_external_event_is_set(monkeypatch):
    provider = Pyttsx3Provider(engine=FakeSpeechEngine())
    playback = FakePlaybackEngine()

    prepare_playback(monkeypatch, provider, playback)

    external_event = threading.Event()
    external_event.set()

    provider.speak("First. Second.", stop_event=external_event)

    assert playback.spoken_text == []
    assert playback.run_count == 0


def test_playback_stops_between_sentences(monkeypatch):
    provider = Pyttsx3Provider(engine=FakeSpeechEngine())
    playback = FakePlaybackEngine()

    prepare_playback(monkeypatch, provider, playback)

    playback.on_run = provider._stop_event.set

    provider.speak("First sentence. Second sentence.")

    assert playback.spoken_text == ["First sentence."]
    assert playback.run_count == 1


def test_playback_runtime_error_is_preserved(monkeypatch):
    provider = Pyttsx3Provider(engine=FakeSpeechEngine())

    class BrokenPlayback(FakePlaybackEngine):
        def say(self, text):
            raise RuntimeError("Original playback error")

    playback = BrokenPlayback()
    prepare_playback(monkeypatch, provider, playback)

    with pytest.raises(RuntimeError, match="Original playback error"):
        provider.speak("Hello FRIDAY.")

    assert provider._active_engine is None


def test_playback_generic_error_is_wrapped(monkeypatch):
    provider = Pyttsx3Provider(engine=FakeSpeechEngine())

    class BrokenPlayback(FakePlaybackEngine):
        def say(self, text):
            raise ValueError("Unexpected playback error")

    playback = BrokenPlayback()
    prepare_playback(monkeypatch, provider, playback)

    with pytest.raises(
        RuntimeError,
        match="Offline speech playback failed",
    ):
        provider.speak("Hello FRIDAY.")


def test_playback_generic_error_during_stop_is_ignored(monkeypatch):
    provider = Pyttsx3Provider(engine=FakeSpeechEngine())

    class BrokenPlayback(FakePlaybackEngine):
        def say(self, text):
            provider._stop_event.set()
            raise ValueError("Playback interrupted")

    playback = BrokenPlayback()
    prepare_playback(monkeypatch, provider, playback)

    provider.speak("Hello FRIDAY.")

    assert provider._active_engine is None


def test_playback_driver_cleanup_error_is_ignored(monkeypatch):
    provider = Pyttsx3Provider(engine=FakeSpeechEngine())
    driver = FakeDriver(fail=True)
    playback = FakePlaybackEngine(driver=driver)

    prepare_playback(monkeypatch, provider, playback)

    provider.speak("Hello FRIDAY.")

    assert driver.destroy_count == 1
    assert provider._active_engine is None


def test_should_stop_checks_internal_and_external_events():
    provider = Pyttsx3Provider(engine=FakeSpeechEngine())

    assert provider._should_stop(None) is False

    external_event = threading.Event()
    external_event.set()

    assert provider._should_stop(external_event) is True

    external_event.clear()
    provider._stop_event.set()

    assert provider._should_stop(external_event) is True


def test_configure_language_selects_voice_when_none_is_active():
    engine = VoiceSpeechEngine([
        FakeVoice("zira", "Zira", languages=["en-US"]),
    ])

    provider = Pyttsx3Provider(engine=engine)
    provider.voice_id = None

    provider.configure(language="en-US")

    assert provider.voice_id == "zira"
    assert engine.properties["voice"] == "zira"    

def test_constructor_handles_missing_pyttsx3(monkeypatch):
    monkeypatch.setitem(sys.modules, "pyttsx3", None)

    with pytest.raises(RuntimeError, match="pyttsx3 is not installed"):
        Pyttsx3Provider()


def test_constructor_handles_engine_initialization_error(monkeypatch):
    def failed_init():
        raise RuntimeError("Engine initialization failed")

    fake_module = SimpleNamespace(init=failed_init)
    monkeypatch.setitem(sys.modules, "pyttsx3", fake_module)

    with pytest.raises(
        RuntimeError,
        match="Unable to initialize the offline speech engine",
    ):
        Pyttsx3Provider()


def test_constructor_handles_engine_configuration_error():
    class BrokenConfigurationEngine(FakeSpeechEngine):
        def setProperty(self, name, value):
            raise RuntimeError("Configuration failed")

    with pytest.raises(
        RuntimeError,
        match="Unable to configure the offline speech engine",
    ):
        Pyttsx3Provider(engine=BrokenConfigurationEngine())


def test_configure_explicit_voice_id():
    engine = VoiceSpeechEngine([
        FakeVoice("zira", "Zira"),
        FakeVoice("david", "David"),
    ])

    provider = Pyttsx3Provider(engine=engine)

    provider.configure(voice_id="david")

    assert provider.voice_id == "david"
    assert engine.properties["voice"] == "david"


def test_configure_unknown_voice_uses_fallback():
    engine = VoiceSpeechEngine([
        FakeVoice("zira", "Zira"),
        FakeVoice("david", "David"),
    ])

    provider = Pyttsx3Provider(engine=engine)

    provider.configure(voice_id="missing")

    assert provider.voice_id == "zira"
    assert engine.properties["voice"] == "zira"

def test_configure_voice_id_without_discovered_voices():
    engine = FakeSpeechEngine()
    provider = Pyttsx3Provider(engine=engine)

    provider.configure(voice_id="custom-voice")

    assert provider.voice_id == "custom-voice"
    assert engine.properties["voice"] == "custom-voice"
    
def test_configure_language_does_not_override_existing_voice():
    engine = VoiceSpeechEngine([
        FakeVoice("zira", "Zira", languages=["en-US"]),
        FakeVoice("hindi", "Hindi", languages=["hi-IN"]),
    ])

    provider = Pyttsx3Provider(engine=engine, voice_id="zira")

    provider.configure(language="hi-IN")

    assert provider.voice_id == "zira"
    assert engine.properties["voice"] == "zira"


def test_injected_engine_speech_failure():
    class BrokenSpeechEngine(FakeSpeechEngine):
        def say(self, text):
            raise RuntimeError("Speech failed")

    provider = Pyttsx3Provider(engine=BrokenSpeechEngine())

    with pytest.raises(
        RuntimeError,
        match="Offline speech playback failed",
    ):
        provider.speak("Hello FRIDAY.")




class FakeVoice:
    def __init__(self, voice_id, name=None, gender=None, languages=None):
        self.id = voice_id
        self.name = name
        self.gender = gender
        self.languages = languages or []


class VoiceSpeechEngine(FakeSpeechEngine):
    def __init__(self, voices=None):
        super().__init__()
        self.voices = voices or []

    def getProperty(self, name):
        if name == "voices":
            return self.voices
        return None


def test_infer_gender_from_metadata():
    assert _infer_gender(SimpleNamespace(gender=" Female ")) == "female"
    assert _infer_gender(SimpleNamespace(gender="MALE")) == "male"


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Microsoft Zira", "female"),
        ("Microsoft David", "male"),
        ("Unknown Voice", "unknown"),
    ],
)
def test_infer_gender_from_voice_name(name, expected):
    assert _infer_gender(SimpleNamespace(name=name, id="voice-id")) == expected


def test_infer_gender_from_voice_id():
    voice = SimpleNamespace(name="Unknown", id="Microsoft Hazel")
    assert _infer_gender(voice) == "female"


def test_normalize_languages():
    voice = SimpleNamespace(
        languages=[b"\x00en-US\x00", " hi-IN ", b"\xff", ""]
    )

    assert _normalize_languages(voice) == ("en-US", "hi-IN")


def test_normalize_languages_without_metadata():
    assert _normalize_languages(SimpleNamespace()) == ()


def test_split_sentences():
    assert _split_sentences("Hello. How are you? Fine!") == [
        "Hello.",
        "How are you?",
        "Fine!",
    ]


def test_split_sentences_with_empty_text():
    assert _split_sentences("   ") == [""]


def test_discover_voices():
    engine = VoiceSpeechEngine([
        FakeVoice("zira", "Microsoft Zira", languages=[b"\x00en-US"]),
        FakeVoice("david", "Microsoft David"),
        FakeVoice("", "Invalid"),
        FakeVoice(None, "Invalid ID"),
    ])

    provider = Pyttsx3Provider(engine=engine)

    voices = provider.list_voices()

    assert len(voices) == 2
    assert voices[0].voice_id == "zira"
    assert voices[0].gender == "female"
    assert voices[0].languages == ("en-US",)
    assert voices[1].gender == "male"


def test_discover_voices_without_get_property():
    provider = Pyttsx3Provider(engine=FakeSpeechEngine())

    assert provider.list_voices() == []


def test_discover_voices_handles_engine_error():
    class BrokenEngine(FakeSpeechEngine):
        def getProperty(self, name):
            raise RuntimeError("Voice discovery failed")

    provider = Pyttsx3Provider(engine=BrokenEngine())

    assert provider.list_voices() == []


def test_voice_selection_by_requested_id():
    engine = VoiceSpeechEngine([
        FakeVoice("zira", "Zira"),
        FakeVoice("david", "David"),
    ])

    provider = Pyttsx3Provider(engine=engine, voice_id="david")

    assert provider.voice_id == "david"


def test_voice_selection_fallback_for_unknown_id():
    engine = VoiceSpeechEngine([
        FakeVoice("zira", "Zira"),
        FakeVoice("david", "David"),
    ])

    provider = Pyttsx3Provider(
        engine=engine,
        voice_id="missing",
        gender_preference="female",
    )

    assert provider.voice_id == "zira"


def test_select_preferred_voice_id_empty_list():
    assert Pyttsx3Provider.select_preferred_voice_id([]) is None


def test_select_preferred_voice_by_gender_and_language():
    voices = [
        SimpleNamespace(
            voice_id="english-male",
            gender="male",
            languages=("en-US",),
        ),
        SimpleNamespace(
            voice_id="hindi-female",
            gender="female",
            languages=("hi-IN",),
        ),
        SimpleNamespace(
            voice_id="english-female",
            gender="female",
            languages=("en-US",),
        ),
    ]

    selected = Pyttsx3Provider.select_preferred_voice_id(
        voices,
        gender_preference="female",
        language="en-US",
    )

    assert selected == "english-female"


def test_select_preferred_voice_language_prefix():
    voices = [
        SimpleNamespace(
            voice_id="hindi",
            gender="female",
            languages=("hi-IN",),
        ),
        SimpleNamespace(
            voice_id="english",
            gender="male",
            languages=("en-US",),
        ),
    ]

    selected = Pyttsx3Provider.select_preferred_voice_id(
        voices,
        gender_preference="female",
        language="hi",
    )

    assert selected == "hindi"

def test_get_current_voice():
    engine = VoiceSpeechEngine([
        FakeVoice("zira", "Zira"),
    ])

    provider = Pyttsx3Provider(engine=engine)

    current_voice = provider.get_current_voice()

    assert current_voice is not None
    assert current_voice.voice_id == "zira"
    assert current_voice.name == "Zira"

    provider.voice_id = "unknown"

    assert provider.get_current_voice() is None
def test_configure_rate_volume_and_language():
    engine = FakeSpeechEngine()
    provider = Pyttsx3Provider(engine=engine)

    provider.configure(
        rate=190,
        volume=0.7,
        language=" hi-IN ",
    )

    assert provider.rate == 190
    assert provider.volume == 0.7
    assert provider.language == "hi-IN"
    assert engine.properties["rate"] == 190
    assert engine.properties["volume"] == 0.7


@pytest.mark.parametrize("rate", [0, -1, True, 180.5])
def test_configure_rejects_invalid_rate(rate):
    provider = Pyttsx3Provider(engine=FakeSpeechEngine())

    with pytest.raises(ValueError):
        provider.configure(rate=rate)


@pytest.mark.parametrize("volume", [-0.1, 1.1, True])
def test_configure_rejects_invalid_volume(volume):
    provider = Pyttsx3Provider(engine=FakeSpeechEngine())

    with pytest.raises(ValueError):
        provider.configure(volume=volume)


def test_configure_rejects_empty_voice_id():
    provider = Pyttsx3Provider(engine=FakeSpeechEngine())

    with pytest.raises(ValueError):
        provider.configure(voice_id="   ")


def test_configure_selects_voice_after_language_change():
    engine = VoiceSpeechEngine([
        FakeVoice("zira", "Zira", languages=["en-US"]),
    ])

    provider = Pyttsx3Provider(engine=engine)

    provider.configure(language="en-US")

    assert provider.voice_id == "zira"
    assert engine.properties["voice"] == "zira"


def test_provider_initializes_engine_properties():
    engine = FakeSpeechEngine()

    provider = Pyttsx3Provider(
        rate=180,
        volume=0.8,
        voice_id="test-voice",
        engine=engine,
    )

    assert provider.engine is engine
    assert engine.properties["rate"] == 180
    assert engine.properties["volume"] == 0.8
    assert engine.properties["voice"] == "test-voice"


def test_provider_uses_default_settings():
    engine = FakeSpeechEngine()

    provider = Pyttsx3Provider(engine=engine)

    assert provider.rate == 175
    assert provider.volume == 1.0
    assert "voice" not in engine.properties


@pytest.mark.parametrize("rate", [0, -1, True, 175.5])
def test_invalid_speech_rate_is_rejected(rate):
    with pytest.raises(ValueError):
        Pyttsx3Provider(rate=rate, engine=FakeSpeechEngine())


@pytest.mark.parametrize("volume", [-0.1, 1.1, True])
def test_invalid_volume_is_rejected(volume):
    with pytest.raises(ValueError):
        Pyttsx3Provider(volume=volume, engine=FakeSpeechEngine())


def test_empty_voice_id_is_rejected():
    with pytest.raises(ValueError):
        Pyttsx3Provider(
            voice_id="   ",
            engine=FakeSpeechEngine(),
        )


def test_speak_uses_engine():
    engine = FakeSpeechEngine()
    provider = Pyttsx3Provider(engine=engine)

    provider.speak("Hello FRIDAY.")

    assert engine.spoken_text == ["Hello FRIDAY."]
    assert engine.run_count == 1


@pytest.mark.parametrize("text", ["", "   ", None, 123])
def test_speak_rejects_invalid_text(text):
    provider = Pyttsx3Provider(engine=FakeSpeechEngine())

    with pytest.raises(ValueError):
        provider.speak(text)


def test_stop_uses_engine():
    engine = FakeSpeechEngine()
    provider = Pyttsx3Provider(engine=engine)

    provider.stop()

    assert engine.stop_count == 1


def test_multiple_speech_requests():
    engine = FakeSpeechEngine()
    provider = Pyttsx3Provider(engine=engine)

    provider.speak("First message")
    provider.speak("Second message")

    assert engine.spoken_text == [
        "First message",
        "Second message",
    ]
    assert engine.run_count == 2
