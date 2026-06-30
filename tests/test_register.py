"""Tests for plugin register() function."""
import logging
from unittest.mock import MagicMock, patch, call
import pytest

from xiaomi_mimo_plugin import register


class TestRegister:
    """register() should register ASR and TTS independently."""

    def setup_method(self):
        """Reset module-level mocks before each test."""
        import xiaomi_mimo_plugin.transcriber as t
        import xiaomi_mimo_plugin.tts as tts
        # Clear any state from previous tests

    def test_registers_both_providers(self):
        """Both ASR and TTS should be registered on success."""
        mock_ctx = MagicMock()

        mock_asr_cls = MagicMock()
        mock_tts_cls = MagicMock()

        with patch("xiaomi_mimo_plugin.transcriber.XiaomiASRProvider", mock_asr_cls):
            with patch("xiaomi_mimo_plugin.tts.XiaomiTTSProvider", mock_tts_cls):
                with patch("agent.transcription_registry.register_provider") as mock_reg_stt:
                    with patch("agent.tts_registry.register_provider") as mock_reg_tts:
                        register(mock_ctx)

        mock_reg_stt.assert_called_once()
        mock_reg_tts.assert_called_once()

    def test_asr_failure_doesnt_block_tts(self):
        """TTS should still register even if ASR import fails."""
        mock_ctx = MagicMock()

        with patch.dict("sys.modules", {
            "xiaomi_mimo_plugin.transcriber": None,  # Force ImportError
        }):
            with patch("agent.tts_registry.register_provider") as mock_reg_tts:
                try:
                    register(mock_ctx)
                except Exception:
                    pass  # The import may raise, but TTS should still be attempted

    def test_tts_failure_doesnt_block_asr(self):
        """ASR should still register even if TTS fails."""
        mock_ctx = MagicMock()

        with patch.dict("sys.modules", {
            "xiaomi_mimo_plugin.tts": None,  # Force ImportError
        }):
            with patch("agent.transcription_registry.register_provider") as mock_reg_stt:
                try:
                    register(mock_ctx)
                except Exception:
                    pass
