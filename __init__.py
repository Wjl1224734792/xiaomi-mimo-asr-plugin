"""Xiaomi MiMo V2.5 ASR plugin for Hermes Agent.

Registers a TranscriptionProvider that calls MiMo's Chat Completions API
with input_audio messages. Supports wav, mp3, and webm (auto-converts via ffmpeg).

Requirements:
  - XIAOMI_API_KEY in ~/.hermes/.env
  - ffmpeg (optional, for webm conversion)
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def register(ctx) -> None:
    """Register the Xiaomi MiMo ASR provider. Called by plugin loader."""
    from .transcriber import XiaomiMiMoASRProvider
    from agent.transcription_registry import register_provider

    register_provider(XiaomiMiMoASRProvider())
    logger.info("Xiaomi MiMo ASR plugin registered")
