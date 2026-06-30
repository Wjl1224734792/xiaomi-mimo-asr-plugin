"""Tests for XiaomiTTSProvider."""
import os
import json
import base64
from unittest.mock import patch, MagicMock
from urllib.error import HTTPError
from io import BytesIO
import pytest

from xiaomi_mimo_plugin.tts import XiaomiTTSProvider, MAX_TEXT_LENGTH, SUPPORTED_FORMATS
import xiaomi_mimo_plugin.tts as tts_mod


class TestXiaomiTTSProvider:
    def setup_method(self):
        self.provider = XiaomiTTSProvider()

    def test_name(self):
        assert self.provider.name == "xiaomi"

    def test_display_name(self):
        assert self.provider.display_name == "Xiaomi"

    def test_list_models(self):
        models = self.provider.list_models()
        assert len(models) == 3

    def test_list_voices(self):
        voices = self.provider.list_voices()
        assert len(voices) == 8
        zh_voices = [v for v in voices if v["language"] == "zh"]
        en_voices = [v for v in voices if v["language"] == "en"]
        assert len(zh_voices) == 4
        assert len(en_voices) == 4

    def test_default_voice(self):
        assert self.provider.default_voice() == "冰糖"

    def test_default_model(self):
        assert self.provider.default_model() == "mimo-v2.5-tts"

    def test_voice_compatible(self):
        assert self.provider.voice_compatible is True

    def test_is_available_with_key(self):
        with patch.dict(os.environ, {"XIAOMI_API_KEY": "test-key"}):
            assert self.provider.is_available() is True

    def test_is_available_without_key(self):
        with patch.dict(os.environ, {}, clear=True):
            assert self.provider.is_available() is False

    def test_default_model_env_override(self):
        with patch.dict(os.environ, {"XIAOMI_TTS_MODEL": "custom-model"}):
            assert self.provider.default_model() == "custom-model"

    def test_default_voice_env_override(self):
        with patch.dict(os.environ, {"XIAOMI_TTS_VOICE": "Mia"}):
            assert self.provider.default_voice() == "Mia"

    def test_setup_schema_has_env_vars(self):
        schema = self.provider.get_setup_schema()
        keys = [v["key"] for v in schema["env_vars"]]
        assert "XIAOMI_API_KEY" in keys
        assert "XIAOMI_BASE_URL" in keys
        assert "XIAOMI_TTS_MODEL" in keys
        assert "XIAOMI_TTS_VOICE" in keys

    def test_list_models_have_required_fields(self):
        for model in self.provider.list_models():
            assert "id" in model
            assert "display" in model
            assert "languages" in model

    def test_list_voices_have_required_fields(self):
        for voice in self.provider.list_voices():
            assert "id" in voice
            assert "display" in voice
            assert "language" in voice
            assert "gender" in voice


class TestSynthesizeValidation:
    def setup_method(self):
        self.provider = XiaomiTTSProvider()

    def test_rejects_empty_text(self):
        with patch.dict(os.environ, {"XIAOMI_API_KEY": "test-key"}):
            with pytest.raises(ValueError, match="must not be empty"):
                self.provider.synthesize("", "/tmp/out.wav")

    def test_rejects_whitespace_only_text(self):
        with patch.dict(os.environ, {"XIAOMI_API_KEY": "test-key"}):
            with pytest.raises(ValueError, match="must not be empty"):
                self.provider.synthesize("   ", "/tmp/out.wav")

    def test_rejects_long_text(self):
        with patch.dict(os.environ, {"XIAOMI_API_KEY": "test-key"}):
            long_text = "a" * (MAX_TEXT_LENGTH + 1)
            with pytest.raises(ValueError, match="too long"):
                self.provider.synthesize(long_text, "/tmp/out.wav")

    def test_rejects_unsupported_format(self):
        with patch.dict(os.environ, {"XIAOMI_API_KEY": "test-key"}):
            with pytest.raises(ValueError, match="Unsupported audio format"):
                self.provider.synthesize("hello", "/tmp/out.ogg", format="ogg")

    def test_accepts_valid_formats(self):
        """Should not raise ValueError for valid formats (will fail at HTTP level)."""
        with patch.dict(os.environ, {"XIAOMI_API_KEY": "test-key"}):
            for fmt in SUPPORTED_FORMATS:
                with pytest.raises(RuntimeError):  # HTTP error, not ValueError
                    self.provider.synthesize("hello", f"/tmp/out.{fmt}", format=fmt)

    def test_raises_when_no_api_key(self):
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(RuntimeError, match="XIAOMI_API_KEY"):
                self.provider.synthesize("hello", "/tmp/out.wav")


class TestSupportedFormats:
    def test_includes_wav(self):
        assert "wav" in SUPPORTED_FORMATS

    def test_includes_mp3(self):
        assert "mp3" in SUPPORTED_FORMATS

    def test_includes_pcm(self):
        assert "pcm" in SUPPORTED_FORMATS


# ---------------------------------------------------------------------------
# synthesize() integration tests (mocked HTTP)
# ---------------------------------------------------------------------------

class TestSynthesizeFlow:
    """Test synthesize() with mocked HTTP responses."""

    def setup_method(self):
        self.provider = XiaomiTTSProvider()
        os.environ["XIAOMI_API_KEY"] = "test-key"

    def teardown_method(self):
        os.environ.pop("XIAOMI_API_KEY", None)

    def _mock_urlopen(self, audio_bytes, monkeypatch):
        """Mock urlopen to return a response with audio data."""
        audio_b64 = base64.b64encode(audio_bytes).decode()
        resp_body = {
            "choices": [{
                "message": {
                    "audio": {"data": audio_b64},
                },
            }],
        }
        resp = MagicMock()
        resp.read.return_value = json.dumps(resp_body).encode()
        resp.__enter__ = lambda s: s
        resp.__exit__ = MagicMock(return_value=False)
        monkeypatch.setattr(tts_mod, "urlopen", lambda *a, **kw: resp)

    def test_successful_synthesis(self, monkeypatch, tmp_path):
        """Should write audio file on successful API call."""
        out = tmp_path / "out.wav"
        self._mock_urlopen(b"RIFF-fake-audio-data", monkeypatch)

        result = self.provider.synthesize("你好世界", str(out))

        assert result == str(out)
        assert out.exists()
        assert out.read_bytes() == b"RIFF-fake-audio-data"

    def test_creates_output_directory(self, monkeypatch, tmp_path):
        """Should create parent directories for output file."""
        out = tmp_path / "subdir" / "deep" / "out.wav"
        self._mock_urlopen(b"audio-data", monkeypatch)

        result = self.provider.synthesize("hello", str(out))

        assert out.exists()
        assert out.parent.is_dir()

    def test_http_error_raises_runtime(self, monkeypatch, tmp_path):
        """Should raise RuntimeError on HTTP error."""
        out = tmp_path / "out.wav"

        def mock_urlopen(req, timeout=60):
            raise HTTPError(
                url="https://api.xiaomimimo.com/v1/chat/completions",
                code=500,
                msg="Internal Server Error",
                hdrs=None,
                fp=BytesIO(b"Server error"),
            )

        monkeypatch.setattr(tts_mod, "urlopen", mock_urlopen)

        with pytest.raises(RuntimeError, match="500"):
            self.provider.synthesize("hello", str(out))

    def test_empty_choices_raises_runtime(self, monkeypatch, tmp_path):
        """Should raise RuntimeError when API returns empty choices."""
        out = tmp_path / "out.wav"

        resp = MagicMock()
        resp.read.return_value = json.dumps({"choices": []}).encode()
        resp.__enter__ = lambda s: s
        resp.__exit__ = MagicMock(return_value=False)
        monkeypatch.setattr(tts_mod, "urlopen", lambda *a, **kw: resp)

        with pytest.raises(RuntimeError, match="Empty response"):
            self.provider.synthesize("hello", str(out))

    def test_no_audio_data_raises_runtime(self, monkeypatch, tmp_path):
        """Should raise RuntimeError when response has no audio data."""
        out = tmp_path / "out.wav"

        resp = MagicMock()
        resp.read.return_value = json.dumps({
            "choices": [{"message": {"audio": {"data": ""}}}],
        }).encode()
        resp.__enter__ = lambda s: s
        resp.__exit__ = MagicMock(return_value=False)
        monkeypatch.setattr(tts_mod, "urlopen", lambda *a, **kw: resp)

        with pytest.raises(RuntimeError, match="No audio data"):
            self.provider.synthesize("hello", str(out))

    def test_speed_parameter_in_request(self, monkeypatch, tmp_path):
        """Should include speed in request body when provided."""
        out = tmp_path / "out.wav"
        captured_body = {}

        def mock_urlopen(req, timeout=60):
            captured_body.update(json.loads(req.data))
            resp = MagicMock()
            audio_b64 = base64.b64encode(b"audio").decode()
            resp.read.return_value = json.dumps({
                "choices": [{"message": {"audio": {"data": audio_b64}}}],
            }).encode()
            resp.__enter__ = lambda s: s
            resp.__exit__ = MagicMock(return_value=False)
            return resp

        monkeypatch.setattr(tts_mod, "urlopen", mock_urlopen)

        self.provider.synthesize("hello", str(out), speed=1.5)

        assert captured_body["audio"]["speed"] == 1.5

    def test_custom_voice_and_model(self, monkeypatch, tmp_path):
        """Should use custom voice and model when provided."""
        out = tmp_path / "out.wav"
        captured_body = {}

        def mock_urlopen(req, timeout=60):
            captured_body.update(json.loads(req.data))
            resp = MagicMock()
            audio_b64 = base64.b64encode(b"audio").decode()
            resp.read.return_value = json.dumps({
                "choices": [{"message": {"audio": {"data": audio_b64}}}],
            }).encode()
            resp.__enter__ = lambda s: s
            resp.__exit__ = MagicMock(return_value=False)
            return resp

        monkeypatch.setattr(tts_mod, "urlopen", mock_urlopen)

        self.provider.synthesize(
            "hello", str(out),
            voice="Mia", model="mimo-v2.5-tts-voicedesign",
        )

        assert captured_body["model"] == "mimo-v2.5-tts-voicedesign"
        assert captured_body["audio"]["voice"] == "Mia"
