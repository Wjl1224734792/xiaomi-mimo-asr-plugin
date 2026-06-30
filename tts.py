"""Xiaomi MiMo TTS Provider — text-to-speech via Chat Completions API."""
from __future__ import annotations

import base64
import json
import logging
import os
from typing import Any, Dict, Iterator, List, Optional
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from agent.tts_provider import TTSProvider
from .utils import get_api_key, get_base_url, build_auth_headers

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "mimo-v2.5-tts"
DEFAULT_VOICE = "冰糖"

MAX_TEXT_LENGTH = 5000  # MiMo TTS API 文本长度上限（字符）
SUPPORTED_FORMATS = {"wav", "mp3", "pcm"}

TTS_MODELS: List[Dict[str, Any]] = [
    {"id": "mimo-v2.5-tts", "display": "MiMo TTS (Preset Voices)", "languages": ["zh", "en"]},
    {"id": "mimo-v2.5-tts-voicedesign", "display": "MiMo TTS (Voice Design)", "languages": ["zh", "en"]},
    {"id": "mimo-v2.5-tts-voiceclone", "display": "MiMo TTS (Voice Clone)", "languages": ["zh", "en"]},
]

TTS_VOICES: List[Dict[str, Any]] = [
    {"id": "冰糖", "display": "冰糖 (中文·女)", "language": "zh", "gender": "female"},
    {"id": "茉莉", "display": "茉莉 (中文·女)", "language": "zh", "gender": "female"},
    {"id": "苏打", "display": "苏打 (中文·男)", "language": "zh", "gender": "male"},
    {"id": "白桦", "display": "白桦 (中文·男)", "language": "zh", "gender": "male"},
    {"id": "Mia",   "display": "Mia (English·Female)", "language": "en", "gender": "female"},
    {"id": "Chloe", "display": "Chloe (English·Female)", "language": "en", "gender": "female"},
    {"id": "Milo",  "display": "Milo (English·Male)",   "language": "en", "gender": "male"},
    {"id": "Dean",  "display": "Dean (English·Male)",   "language": "en", "gender": "male"},
]


class XiaomiTTSProvider(TTSProvider):
    """Text-to-speech via Xiaomi MiMo Chat Completions API."""

    @property
    def name(self) -> str:
        return "xiaomi"

    @property
    def display_name(self) -> str:
        return "Xiaomi"

    @property
    def voice_compatible(self) -> bool:
        return True

    def is_available(self) -> bool:
        return bool(self._get_api_key())

    def list_models(self) -> List[Dict[str, Any]]:
        return TTS_MODELS

    def list_voices(self) -> List[Dict[str, Any]]:
        return TTS_VOICES

    def default_model(self) -> str:
        return os.environ.get("XIAOMI_TTS_MODEL", DEFAULT_MODEL)

    def default_voice(self) -> str:
        return os.environ.get("XIAOMI_TTS_VOICE", DEFAULT_VOICE)

    def get_setup_schema(self) -> Dict[str, Any]:
        return {
            "name": "Xiaomi",
            "badge": "paid / free",
            "tag": "MiMo V2.5 speech synthesis (8 voices, 3 models)",
            "env_vars": [
                {"key": "XIAOMI_API_KEY",  "prompt": "Xiaomi API Key",           "url": "https://mimo.mi.com"},
                {"key": "XIAOMI_BASE_URL", "prompt": "API Base URL (default: api.xiaomimimo.com)"},
                {"key": "XIAOMI_TTS_MODEL","prompt": "TTS Model",                "default": DEFAULT_MODEL},
                {"key": "XIAOMI_TTS_VOICE","prompt": "Voice (id from voice list)", "default": DEFAULT_VOICE},
            ],
        }

    # ------------------------------------------------------------------
    def synthesize(
        self,
        text: str,
        output_path: str,
        *,
        voice: Optional[str] = None,
        model: Optional[str] = None,
        speed: Optional[float] = None,
        format: str = "wav",
        **extra: Any,
    ) -> str:
        api_key = self._get_api_key()
        if not api_key:
            raise RuntimeError("XIAOMI_API_KEY not set")

        # Validate format
        if format not in SUPPORTED_FORMATS:
            raise ValueError(
                f"Unsupported audio format '{format}'. "
                f"Supported: {', '.join(sorted(SUPPORTED_FORMATS))}"
            )

        # Validate text length
        if not text or not text.strip():
            raise ValueError("TTS text must not be empty")
        if len(text) > MAX_TEXT_LENGTH:
            raise ValueError(
                f"TTS text too long ({len(text)} chars, max {MAX_TEXT_LENGTH}). "
                "Split into shorter segments."
            )

        base_url = self._get_base_url()
        model_name = model or self.default_model()
        voice_id = voice or self.default_voice()

        body: Dict[str, Any] = {
            "model": model_name,
            "messages": [
                {"role": "user", "content": ""},
                {"role": "assistant", "content": text},
            ],
            "audio": {
                "format": format,
                "voice": voice_id,
            },
        }
        if speed is not None:
            body["audio"]["speed"] = speed

        url = f"{base_url}/chat/completions"
        headers = build_auth_headers(api_key, base_url)

        logger.debug(
            "Xiaomi TTS: POST %s (model=%s, voice=%s, fmt=%s, chars=%d)",
            url, model_name, voice_id, format, len(text),
        )

        try:
            req = Request(url, data=json.dumps(body).encode("utf-8"), headers=headers)
            with urlopen(req, timeout=60) as resp:
                result = json.loads(resp.read().decode("utf-8"))

            choices = result.get("choices", [])
            if not choices:
                raise RuntimeError("Empty response from MiMo TTS API")

            msg = choices[0].get("message", {})
            audio_data = msg.get("audio", {})
            audio_b64 = audio_data.get("data", "")

            if not audio_b64:
                raise RuntimeError("No audio data in MiMo TTS response")

            audio_bytes = base64.b64decode(audio_b64)

            # Ensure parent directory exists
            out_dir = os.path.dirname(output_path)
            if out_dir:
                os.makedirs(out_dir, exist_ok=True)

            with open(output_path, "wb") as f:
                f.write(audio_bytes)

            logger.info("Xiaomi TTS: %d chars → %d bytes %s", len(text), len(audio_bytes), format)
            return output_path

        except HTTPError as e:
            err = e.read().decode("utf-8", errors="replace")[:500]
            raise RuntimeError(f"MiMo TTS API error {e.code}: {err}")
        except RuntimeError:
            raise
        except Exception as e:
            raise RuntimeError(f"TTS synthesis failed: {e}")

    # ------------------------------------------------------------------
    @staticmethod
    def _get_api_key() -> str:
        return get_api_key()

    @staticmethod
    def _get_base_url() -> str:
        return get_base_url()
