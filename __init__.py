"""Xiaomi speech plugin for Hermes Agent — ASR + TTS via MiMo Chat Completions API.

Provides:
  - XiaomiASRProvider  (Speech-to-Text)
  - XiaomiTTSProvider  (Text-to-Speech)

Shared config: XIAOMI_API_KEY + XIAOMI_BASE_URL in ~/.hermes/.env
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def register(ctx) -> None:
    """Register both ASR and TTS providers. Called by plugin loader."""

    # ASR — independent registration
    try:
        from .transcriber import XiaomiASRProvider
        from agent.transcription_registry import register_provider as register_stt
        register_stt(XiaomiASRProvider())
        logger.info("Xiaomi ASR provider registered")
    except Exception:
        logger.exception("Failed to register Xiaomi ASR provider")

    # TTS — independent registration
    try:
        from .tts import XiaomiTTSProvider
        from agent.tts_registry import register_provider as register_tts
        register_tts(XiaomiTTSProvider())
        logger.info("Xiaomi TTS provider registered")
    except Exception:
        logger.exception("Failed to register Xiaomi TTS provider")
