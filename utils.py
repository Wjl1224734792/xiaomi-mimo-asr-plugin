"""Shared utilities for Xiaomi MiMo speech plugin."""

from __future__ import annotations

import io
import logging
import os
import platform
import shutil
import subprocess
import tempfile
import zipfile
from typing import Optional
from urllib.request import urlopen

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
# ffmpeg helpers (cached + auto-download)
# ---------------------------------------------------------------------------

_ffmpeg_cache: Optional[str] = None  # module-level cache

# Download URLs per platform — essentials/minimal builds only
_FFMPEG_URLS = {
    "Windows": "https://www.gyan.dev/ffmpeg/builds/packages/ffmpeg-8.1.2-essentials_build.zip",
    "Linux": "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-linux64-lgpl-shared.tar.xz",
    "Darwin": "https://evermeet.cx/ffmpeg/ffmpeg-7.1.2.zip",
}


def _hermes_tools_dir() -> str:
    """Return the Hermes tools directory path."""
    return os.path.join(
        os.environ.get("HERMES_HOME", os.path.expanduser("~/.hermes")),
        "tools",
    )


def find_ffmpeg() -> Optional[str]:
    """Locate ffmpeg binary, auto-downloading if missing.  Result is cached."""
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

    # 2. Check Hermes tools dir (previously downloaded)
    tools_dir = _hermes_tools_dir()
    ffmpeg_dir = os.path.join(tools_dir, "ffmpeg")
    ffmpeg_exe = os.path.join(
        ffmpeg_dir, "ffmpeg.exe" if os.name == "nt" else "ffmpeg",
    )
    if os.path.exists(ffmpeg_exe):
        _ffmpeg_cache = ffmpeg_exe
        return ffmpeg_exe

    # 3. Auto-download minimal build
    result = _download_ffmpeg(tools_dir)
    if result:
        _ffmpeg_cache = result
    return result


def _download_ffmpeg(tools_dir: str) -> Optional[str]:
    """Download a minimal ffmpeg binary for the current platform.

    Extracts to ``<tools_dir>/ffmpeg/`` and returns the path to the binary.
    Returns None on failure.
    """
    system = platform.system()
    url = _FFMPEG_URLS.get(system)
    if not url:
        logger.warning("No ffmpeg download available for platform: %s", system)
        return None

    ffmpeg_dir = os.path.join(tools_dir, "ffmpeg")
    os.makedirs(ffmpeg_dir, exist_ok=True)
    ffmpeg_name = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    ffmpeg_exe = os.path.join(ffmpeg_dir, ffmpeg_name)

    # Skip if already exists (race-safe)
    if os.path.exists(ffmpeg_exe):
        return ffmpeg_exe

    logger.info("Downloading ffmpeg for %s (one-time, ~80 MB)...", system)
    logger.info("Source: %s", url)

    try:
        req = urlopen(url, timeout=300)
        data = req.read()
        logger.info("Downloaded %d bytes, extracting...", len(data))

        if url.endswith(".zip"):
            _extract_zip(data, ffmpeg_dir, ffmpeg_name)
        elif url.endswith(".tar.xz"):
            _extract_tar_xz(data, ffmpeg_dir, ffmpeg_name)
        else:
            logger.error("Unknown archive format: %s", url)
            return None

        # Verify the binary works
        if os.path.exists(ffmpeg_exe):
            # Make executable on Unix
            if os.name != "nt":
                os.chmod(ffmpeg_exe, 0o755)

            result = subprocess.run(
                [ffmpeg_exe, "-version"], capture_output=True, timeout=10,
            )
            if result.returncode == 0:
                logger.info("ffmpeg ready at %s", ffmpeg_exe)
                return ffmpeg_exe

        logger.error("Downloaded ffmpeg binary is not working")
        return None

    except Exception as e:
        logger.error("Failed to download ffmpeg: %s", e)
        # Clean up partial download
        if os.path.exists(ffmpeg_dir):
            shutil.rmtree(ffmpeg_dir, ignore_errors=True)
        return None


def _extract_zip(data: bytes, target_dir: str, binary_name: str) -> None:
    """Extract ffmpeg binary from a zip archive."""
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        # Find ffmpeg binary inside the archive (may be in a subdirectory)
        for name in zf.namelist():
            if name.endswith(binary_name) and not name.startswith("__MACOSX"):
                # Extract just the binary
                with zf.open(name) as src:
                    out_path = os.path.join(target_dir, binary_name)
                    with open(out_path, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                return
    raise RuntimeError("ffmpeg binary not found in zip archive")


def _extract_tar_xz(data: bytes, target_dir: str, binary_name: str) -> None:
    """Extract ffmpeg binary from a tar.xz archive."""
    import tarfile

    # Write to temp file (tarfile needs seekable stream for xz)
    with tempfile.NamedTemporaryFile(suffix=".tar.xz", delete=False) as tmp:
        tmp.write(data)
        tmp_path = tmp.name

    try:
        with tarfile.open(tmp_path, "r:xz") as tf:
            for member in tf.getmembers():
                if member.name.endswith(binary_name) and member.isfile():
                    # Extract just the binary
                    src = tf.extractfile(member)
                    if src:
                        out_path = os.path.join(target_dir, binary_name)
                        with open(out_path, "wb") as dst:
                            shutil.copyfileobj(src, dst)
                        return
        raise RuntimeError("ffmpeg binary not found in tar.xz archive")
    finally:
        os.unlink(tmp_path)
