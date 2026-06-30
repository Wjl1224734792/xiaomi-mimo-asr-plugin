"""Xiaomi MiMo V2.5 ASR TranscriptionProvider implementation."""

from __future__ import annotations

import base64
import json
import logging
import os
import subprocess
import tempfile
from typing import Any, Dict, Optional
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from agent.transcription_registry import TranscriptionProvider
from .utils import get_api_key, get_base_url, build_auth_headers, find_ffmpeg

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "mimo-v2.5-asr"
DEFAULT_LANGUAGE = "zh"

SUPPORTED_FORMATS = {".wav", ".mp3"}


class XiaomiASRProvider(TranscriptionProvider):
    """Speech recognition via Xiaomi MiMo Chat Completions API."""

    @property
    def name(self) -> str:
        return "xiaomi"

    @property
    def display_name(self) -> str:
        return "Xiaomi (ASR)"

    def is_available(self) -> bool:
        """Check whether the API key is configured."""
        return bool(self._get_api_key())

    def list_models(self):
        return [
            {"id": "mimo-v2.5-asr", "display": "MiMo V2.5 ASR (Chinese + English + Dialects)", "languages": ["zh", "en", "auto"]},
        ]

    def default_model(self):
        return "mimo-v2.5-asr"

    def get_setup_schema(self) -> Dict[str, Any]:
        return {
            "name": "Xiaomi (ASR)",
            "badge": "paid",
            "tag": "MiMo V2.5 speech recognition (Standard / Token Plan)",
            "env_vars": [
                {
                    "key": "XIAOMI_API_KEY",
                    "prompt": "Xiaomi MiMo API Key",
                    "url": "https://mimo.mi.com",
                },
                {
                    "key": "XIAOMI_BASE_URL",
                    "prompt": "API base URL (default: api.xiaomimimo.com/v1, Token Plan: token-plan-cn.xiaomimimo.com/v1)",
                    "url": "https://mimo.mi.com/docs/zh-CN/quick-start/usage-guide/audio/Speech-Recognition",
                },
            ],
        }

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _get_api_key() -> str:
        return get_api_key()

    @staticmethod
    def _get_base_url() -> str:
        return get_base_url()

    @staticmethod
    def _convert_to_wav(input_path: str) -> str:
        """Convert audio to WAV, returning path to the WAV file."""
        ext = os.path.splitext(input_path)[1].lower()
        if ext in SUPPORTED_FORMATS:
            return input_path

        ffmpeg = find_ffmpeg()
        if not ffmpeg:
            raise RuntimeError(
                f"Cannot convert {ext} audio — ffmpeg not found. "
                "Install it: winget install Gyan.FFmpeg (Windows), "
                "brew install ffmpeg (macOS), or apt install ffmpeg (Linux)."
            )

        output_path = os.path.splitext(input_path)[0] + "_conv.wav"
        cmd = [
            ffmpeg, "-y", "-i", input_path,
            "-ar", "16000", "-ac", "1", "-sample_fmt", "s16",
            output_path,
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode != 0:
            raise RuntimeError(
                f"ffmpeg conversion failed: {result.stderr[:300]}"
            )
        return output_path

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def transcribe(
        self,
        file_path: str,
        *,
        model: Optional[str] = None,
        language: Optional[str] = None,
        **extra: Any,
    ) -> Dict[str, Any]:
        """Transcribe audio via Xiaomi (ASR)."""

        api_key = self._get_api_key()
        if not api_key:
            return {
                "success": False,
                "transcript": "",
                "error": "XIAOMI_API_KEY not set in environment",
                "provider": self.name,
            }

        base_url = self._get_base_url()
        model_name = model or DEFAULT_MODEL
        lang = language or DEFAULT_LANGUAGE

        converted = None
        try:
            # Convert to supported format if needed
            converted = self._convert_to_wav(file_path)
            actual_path = converted

            if not os.path.exists(actual_path):
                return {
                    "success": False,
                    "transcript": "",
                    "error": f"Audio file not found: {actual_path}",
                    "provider": self.name,
                }

            # Read and encode
            with open(actual_path, "rb") as f:
                audio_bytes = f.read()

            ext = os.path.splitext(actual_path)[1].lower()
            mime_map = {".wav": "audio/wav", ".mp3": "audio/mpeg"}
            mime_type = mime_map.get(ext, "audio/wav")

            audio_b64 = base64.b64encode(audio_bytes).decode("utf-8")

            # 10 MB limit (check raw bytes, not base64)
            max_bytes = 10 * 1024 * 1024
            if len(audio_bytes) > max_bytes:
                return {
                    "success": False,
                    "transcript": "",
                    "error": f"Audio too large ({len(audio_bytes):,} bytes, max {max_bytes:,} bytes)",
                    "provider": self.name,
                }

            # Build Chat Completions request
            body = {
                "model": model_name,
                "messages": [{
                    "role": "user",
                    "content": [{
                        "type": "input_audio",
                        "input_audio": {
                            "data": f"data:{mime_type};base64,{audio_b64}",
                        },
                    }],
                }],
                "asr_options": {"language": lang},
            }

            url = f"{base_url}/chat/completions"
            headers = build_auth_headers(api_key, base_url)

            logger.debug("Xiaomi ASR: POST %s (model=%s, lang=%s)", url, model_name, lang)

            req = Request(url, data=json.dumps(body).encode("utf-8"), headers=headers)
            with urlopen(req, timeout=60) as resp:
                result = json.loads(resp.read().decode("utf-8"))

            # Extract transcript from response
            transcript = ""
            choices = result.get("choices", [])
            if choices:
                msg = choices[0].get("message", {})
                transcript = msg.get("content", "")

            if transcript:
                logger.info(
                    "Xiaomi (ASR): %d chars via %s",
                    len(transcript), model_name,
                )
                return {
                    "success": True,
                    "transcript": transcript,
                    "provider": self.name,
                }

            return {
                "success": False,
                "transcript": "",
                "error": "Empty response from MiMo ASR API",
                "provider": self.name,
            }

        except HTTPError as e:
            err = e.read().decode("utf-8", errors="replace")[:500]
            return {
                "success": False,
                "transcript": "",
                "error": f"MiMo API error {e.code}: {err}",
                "provider": self.name,
            }
        except RuntimeError as e:
            return {
                "success": False,
                "transcript": "",
                "error": str(e),
                "provider": self.name,
            }
        except Exception as e:
            logger.error("Xiaomi (ASR) failed: %s", e, exc_info=True)
            return {
                "success": False,
                "transcript": "",
                "error": f"Transcription failed: {e}",
                "provider": self.name,
            }
        finally:
            # Clean up converted temp file
            if converted and converted != file_path and os.path.exists(converted):
                try:
                    os.remove(converted)
                except OSError:
                    pass
