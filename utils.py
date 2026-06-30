"""Shared utilities for Xiaomi MiMo speech plugin."""

from __future__ import annotations

import logging
import os
import subprocess
from typing import Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Config helpers (shared by ASR + TTS)
# ---------------------------------------------------------------------------

DEFAULT_BASE_URL = "https://api.xiaomimimo.com/v1"


def get_api_key() -> str:
    """Read XIAOMI_API_KEY from environment."""
    return os.environ.get("XIAOMI_API_KEY", "").strip()


def get_base_url() -> str:
    """Read XIAOMI_BASE_URL from environment, falling back to default."""
    return os.environ.get("XIAOMI_BASE_URL", DEFAULT_BASE_URL).rstrip("/")


def is_token_plan(base_url: str) -> bool:
    """Detect whether the base URL is a Token Plan endpoint."""
    return "token-plan" in base_url


def build_auth_headers(api_key: str, base_url: str) -> dict[str, str]:
    """Build HTTP headers with correct auth mode for the given base URL.

    Token Plan endpoints use ``Authorization: Bearer``, standard endpoints
    use the ``api-key`` header.
    """
    common = {"Content-Type": "application/json"}
    if is_token_plan(base_url):
        return {"Authorization": f"Bearer {api_key}", **common}
    return {"api-key": api_key, **common}


# ---------------------------------------------------------------------------
# ffmpeg helpers (cached)
# ---------------------------------------------------------------------------

_ffmpeg_cache: Optional[str] = None  # module-level cache


def find_ffmpeg() -> Optional[str]:
    """Locate ffmpeg binary, auto-installing if missing.  Result is cached."""
    global _ffmpeg_cache
    if _ffmpeg_cache is not None:
        return _ffmpeg_cache

    # 1. Check PATH
    for name in ("ffmpeg", "ffmpeg.exe"):
        try:
            result = subprocess.run(
                [name, "-version"], capture_output=True, timeout=10,
            )
            if result.returncode == 0:
                _ffmpeg_cache = name
                return name
        except Exception:
            continue

    # 2. Check Hermes tools dir (legacy manual install)
    tools_dir = os.path.join(
        os.environ.get("HERMES_HOME", os.path.expanduser("~/.hermes")),
        "tools",
    )
    ffmpeg_exe = os.path.join(
        tools_dir, "ffmpeg.exe" if os.name == "nt" else "ffmpeg",
    )
    if os.path.exists(ffmpeg_exe):
        _ffmpeg_cache = ffmpeg_exe
        return ffmpeg_exe

    # 3. Auto-install via system package manager
    result = _auto_install_ffmpeg(tools_dir)
    if result:
        _ffmpeg_cache = result
    return result


def _auto_install_ffmpeg(tools_dir: str) -> Optional[str]:
    """Attempt one-time ffmpeg install.  Returns path on success, None on failure."""
    import platform

    system = platform.system()
    install_cmds: list[list[str]] = []

    if system == "Windows":
        install_cmds = [
            ["winget", "install", "--id", "Gyan.FFmpeg",
             "--accept-source-agreements", "--accept-package-agreements"],
        ]
    elif system == "Darwin":
        install_cmds = [["brew", "install", "ffmpeg"]]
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
                for name in ("ffmpeg", "ffmpeg.exe"):
                    try:
                        subprocess.run(
                            [name, "-version"],
                            capture_output=True, timeout=10, check=True,
                        )
                        logger.info("ffmpeg installed successfully via %s", cmd[0])
                        return name
                    except Exception:
                        continue
            else:
                logger.debug(
                    "%s failed (rc=%d): %s", cmd[0], result.returncode,
                    result.stderr[:200],
                )
        except Exception as e:
            logger.debug("%s not available: %s", cmd[0], e)
            continue

    return None
