"""Tests for XiaomiTTSProvider."""
import os
from unittest.mock import patch
import pytest

from xiaomi_mimo_plugin.tts import XiaomiTTSProvider, MAX_TEXT_LENGTH, SUPPORTED_FORMATS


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
        # Check Chinese and English voices exist
        zh_voices = [v for v in voices if v["language"] == "zh"]
        en_voices = [v for v in voices if v["language"] == "en"]
        assert len(zh_voices) == 4
        assert len(en_voices) == 4

    def test_default_voice(self):
        assert self.provider.default_voice() == "冰糖"

    def test_default_model(self):
        assert self.provider.default_model() == "mimo-v2.5-tts"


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
