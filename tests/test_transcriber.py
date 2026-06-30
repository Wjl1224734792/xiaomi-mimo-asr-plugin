"""Tests for XiaomiASRProvider."""
import os
from unittest.mock import patch, MagicMock
import pytest

from xiaomi_mimo_plugin.transcriber import XiaomiASRProvider


class TestXiaomiASRProvider:
    def setup_method(self):
        self.provider = XiaomiASRProvider()

    def test_name(self):
        assert self.provider.name == "xiaomi"

    def test_display_name(self):
        assert self.provider.display_name == "Xiaomi (ASR)"

    def test_is_available_with_key(self):
        with patch.dict(os.environ, {"XIAOMI_API_KEY": "test-key"}):
            assert self.provider.is_available() is True

    def test_is_available_without_key(self):
        with patch.dict(os.environ, {}, clear=True):
            assert self.provider.is_available() is False

    def test_default_model(self):
        assert self.provider.default_model() == "mimo-v2.5-asr"

    def test_list_models(self):
        models = self.provider.list_models()
        assert len(models) == 1
        assert models[0]["id"] == "mimo-v2.5-asr"

    def test_setup_schema_has_env_vars(self):
        schema = self.provider.get_setup_schema()
        keys = [v["key"] for v in schema["env_vars"]]
        assert "XIAOMI_API_KEY" in keys
        assert "XIAOMI_BASE_URL" in keys


class TestTranscribeWithoutApiKey:
    def test_returns_error_when_no_key(self):
        provider = XiaomiASRProvider()
        with patch.dict(os.environ, {}, clear=True):
            result = provider.transcribe("/nonexistent/file.wav")
            assert result["success"] is False
            assert "XIAOMI_API_KEY" in result["error"]
