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

logger = logging.getLogger(__name__)

# Xiaomi MiMo ASR API
DEFAULT_BASE_URL = "https://api.xiaomimimo.com/v1"
DEFAULT_MODEL = "mimo-v2.5-asr"
DEFAULT_LANGUAGE = "zh"

SUPPORTED_FORMATS = {".wav", ".mp3"}


class XiaomiMiMoASRProvider(TranscriptionProvider):
    """Speech recognition via Xiaomi MiMo Chat Completions API."""

    @property
    def name(self) -> str:
        return "xiaomi-mimo-asr"

    @property
    def display_name(self) -> str:
        return "Xiaomi MiMo ASR"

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
            "name": "Xiaomi MiMo ASR",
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
        return (
            os.environ.get("XIAOMI_API_KEY", "")
        ).strip()

    @staticmethod
    def _get_base_url() -> str:
        return os.environ.get("XIAOMI_BASE_URL", DEFAULT_BASE_URL).rstrip("/")

    @staticmethod
    def _ffmpeg_install_dir() -> str:
        return os.path.join(
            os.environ.get("HERMES_HOME", os.path.expanduser("~/.hermes")),
            "tools",
        )

    @staticmethod
    def _find_ffmpeg() -> Optional[str]:
        """Locate ffmpeg, auto-installing via system package manager if missing."""
        # Check PATH first
        for name in ("ffmpeg", "ffmpeg.exe"):
            try:
                result = subprocess.run([name, "-version"], capture_output=True, timeout=5)
                if result.returncode == 0:
                    return name
            except Exception:
                continue

        # Check tools dir (legacy install)
        tools_dir = XiaomiMiMoASRProvider._ffmpeg_install_dir()
        ffmpeg_exe = os.path.join(tools_dir, "ffmpeg.exe") if os.name == "nt" else os.path.join(tools_dir, "ffmpeg")
        if os.path.exists(ffmpeg_exe):
            return ffmpeg_exe

        # Auto-install
        return XiaomiMiMoASRProvider._auto_install_ffmpeg(tools_dir)

    @staticmethod
    def _auto_install_ffmpeg(tools_dir: str) -> Optional[str]:
        """Install ffmpeg via system package manager. One-time setup.

        Returns path to ffmpeg on success, None on failure.
        """
        import platform

        system = platform.system()
        install_cmds: list[list[str]] = []

        if system == "Windows":
            install_cmds = [
                ["winget", "install", "--id", "Gyan.FFmpeg", "--accept-source-agreements", "--accept-package-agreements"],
            ]
        elif system == "Darwin":
            install_cmds = [
                ["brew", "install", "ffmpeg"],
            ]
        elif system == "Linux":
            install_cmds = [
                ["sudo", "apt-get", "install", "-y", "ffmpeg"],
                ["sudo", "dnf", "install", "-y", "ffmpeg-free"],
                ["sudo", "pacman", "-S", "--noconfirm", "ffmpeg"],
            ]

        for cmd in install_cmds:
            try:
                logger.info("Installing ffmpeg: %s", " ".join(cmd))
                result = subprocess.run(
                    cmd, capture_output=True, text=True, timeout=300,
                )
                if result.returncode == 0:
                    # Verify it's now on PATH
                    for name in ("ffmpeg", "ffmpeg.exe"):
                        try:
                            subprocess.run([name, "-version"], capture_output=True, timeout=5, check=True)
                            logger.info("ffmpeg installed successfully via %s", cmd[0])
                            return name
                        except Exception:
                            continue
                else:
                    logger.debug("%s failed (rc=%d): %s", cmd[0], result.returncode, result.stderr[:200])
            except Exception as e:
                logger.debug("%s not available: %s", cmd[0], e)
                continue

        return None

    @staticmethod
    def _convert_to_wav(input_path: str) -> str:
        """Convert audio to WAV, returning path to the WAV file."""
        ext = os.path.splitext(input_path)[1].lower()
        if ext in SUPPORTED_FORMATS:
            return input_path

        ffmpeg = XiaomiMiMoASRProvider._find_ffmpeg()
        if not ffmpeg:
            raise RuntimeError(
                f"Cannot convert {ext} audio — ffmpeg auto-install failed. "
                f"Install manually: winget install Gyan.FFmpeg (Windows), brew install ffmpeg (macOS), or apt install ffmpeg (Linux) — ffmpeg not found. "
                "Install ffmpeg: winget install Gyan.FFmpeg"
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
        """Transcribe audio via Xiaomi MiMo ASR."""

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

            # 10 MB limit
            if len(audio_b64) > 10 * 1024 * 1024:
                return {
                    "success": False,
                    "transcript": "",
                    "error": f"Audio too large ({len(audio_bytes)} bytes, max 10 MB)",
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

            # Auth mode: Token Plan uses Bearer, standard API uses api-key
            if "token-plan" in base_url:
                headers = {
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                }
            else:
                headers = {
                    "api-key": api_key,
                    "Content-Type": "application/json",
                }

            req = Request(url, data=json.dumps(body).encode("utf-8"), headers=headers)
            resp = urlopen(req, timeout=60)
            result = json.loads(resp.read().decode("utf-8"))

            # Extract transcript from response
            transcript = ""
            choices = result.get("choices", [])
            if choices:
                msg = choices[0].get("message", {})
                transcript = msg.get("content", "")

            if transcript:
                logger.info(
                    "Xiaomi MiMo ASR: %d chars via %s",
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
            logger.error("Xiaomi MiMo ASR failed: %s", e, exc_info=True)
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
