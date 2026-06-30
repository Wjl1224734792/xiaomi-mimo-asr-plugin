"""Tests for shared utility functions."""
import io
import os
import zipfile
from unittest.mock import patch, MagicMock
import pytest

from xiaomi_mimo_plugin.utils import (
    get_api_key,
    get_base_url,
    is_token_plan,
    build_auth_headers,
    _hermes_tools_dir,
    find_ffmpeg,
    _extract_zip,
)


class TestGetApiKey:
    def test_returns_key_from_env(self):
        with patch.dict(os.environ, {"XIAOMI_API_KEY": "test-key-123"}):
            assert get_api_key() == "test-key-123"

    def test_strips_whitespace(self):
        with patch.dict(os.environ, {"XIAOMI_API_KEY": "  key  "}):
            assert get_api_key() == "key"

    def test_returns_empty_when_unset(self):
        with patch.dict(os.environ, {}, clear=True):
            assert get_api_key() == ""


class TestGetBaseUrl:
    def test_returns_custom_url(self):
        with patch.dict(os.environ, {"XIAOMI_BASE_URL": "https://custom.example.com/v1"}):
            assert get_base_url() == "https://custom.example.com/v1"

    def test_strips_trailing_slash(self):
        with patch.dict(os.environ, {"XIAOMI_BASE_URL": "https://example.com/v1/"}):
            assert get_base_url() == "https://example.com/v1"

    def test_returns_default_when_unset(self):
        with patch.dict(os.environ, {}, clear=True):
            assert get_base_url() == "https://api.xiaomimimo.com/v1"


class TestIsTokenPlan:
    def test_token_plan_url(self):
        assert is_token_plan("https://token-plan-cn.xiaomimimo.com/v1") is True

    def test_standard_url(self):
        assert is_token_plan("https://api.xiaomimimo.com/v1") is False


class TestBuildAuthHeaders:
    def test_standard_mode(self):
        headers = build_auth_headers("my-key", "https://api.xiaomimimo.com/v1")
        assert headers["api-key"] == "my-key"
        assert "Authorization" not in headers
        assert headers["Content-Type"] == "application/json"

    def test_token_plan_mode(self):
        headers = build_auth_headers("my-key", "https://token-plan-cn.xiaomimimo.com/v1")
        assert headers["Authorization"] == "Bearer my-key"
        assert "api-key" not in headers


class TestHermesToolsDir:
    def test_default_path(self):
        with patch.dict(os.environ, {}, clear=True):
            result = _hermes_tools_dir()
            assert result.endswith(os.path.join(".hermes", "tools"))

    def test_custom_hermes_home(self):
        with patch.dict(os.environ, {"HERMES_HOME": "/custom/hermes"}):
            assert _hermes_tools_dir() == os.path.join("/custom/hermes", "tools")


# ---------------------------------------------------------------------------
# ffmpeg find / cache tests
# ---------------------------------------------------------------------------

class TestFindFfmpegCache:
    """find_ffmpeg() should cache the result after first successful lookup."""

    def setup_method(self):
        """Reset the global cache before each test."""
        import xiaomi_mimo_plugin.utils as u
        u._ffmpeg_cache = None

    def test_returns_cached_value(self):
        """If cache is set, should return immediately without subprocess."""
        import xiaomi_mimo_plugin.utils as u
        u._ffmpeg_cache = "/cached/ffmpeg"
        assert find_ffmpeg() == "/cached/ffmpeg"

    def test_finds_on_path(self, monkeypatch):
        """If ffmpeg is on PATH, should cache and return 'ffmpeg'."""
        import xiaomi_mimo_plugin.utils as u
        u._ffmpeg_cache = None

        mock_result = MagicMock()
        mock_result.returncode = 0
        monkeypatch.setattr(
            "subprocess.run",
            lambda *a, **kw: mock_result,
        )
        # Clear tools dir check
        monkeypatch.setattr("os.path.exists", lambda p: False)

        result = find_ffmpeg()
        assert result == "ffmpeg"
        assert u._ffmpeg_cache == "ffmpeg"

    def test_finds_in_tools_dir(self, monkeypatch, tmp_path):
        """If ffmpeg exists in tools dir, should return that path."""
        import xiaomi_mimo_plugin.utils as u
        u._ffmpeg_cache = None

        ffmpeg_dir = tmp_path / "tools" / "ffmpeg"
        ffmpeg_dir.mkdir(parents=True)
        ffmpeg_exe = ffmpeg_dir / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg")
        ffmpeg_exe.write_bytes(b"fake")

        monkeypatch.setattr(u, "_hermes_tools_dir", lambda: str(tmp_path / "tools"))

        # PATH check fails
        def mock_run(cmd, **kw):
            raise FileNotFoundError()
        monkeypatch.setattr("subprocess.run", mock_run)

        result = find_ffmpeg()
        assert result == str(ffmpeg_exe)

    def test_returns_none_when_nothing_found(self, monkeypatch, tmp_path):
        """If ffmpeg not found anywhere, should attempt download and return None."""
        import xiaomi_mimo_plugin.utils as u
        u._ffmpeg_cache = None

        monkeypatch.setattr(u, "_hermes_tools_dir", lambda: str(tmp_path / "tools"))

        # PATH check fails
        def mock_run(cmd, **kw):
            raise FileNotFoundError()
        monkeypatch.setattr("subprocess.run", mock_run)

        # Download also fails
        monkeypatch.setattr(u, "_download_ffmpeg", lambda td: None)

        result = find_ffmpeg()
        assert result is None


# ---------------------------------------------------------------------------
# Archive extraction tests
# ---------------------------------------------------------------------------

class TestExtractZip:
    """_extract_zip should find and extract the ffmpeg binary from a zip."""

    def test_extracts_binary(self, tmp_path):
        """Should extract the ffmpeg binary from a nested zip structure."""
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("ffmpeg-8.1/bin/ffmpeg.exe", b"fake-binary-content")
            zf.writestr("ffmpeg-8.1/bin/ffprobe.exe", b"not-needed")
        buf.seek(0)

        _extract_zip(buf.read(), str(tmp_path), "ffmpeg.exe")

        out = tmp_path / "ffmpeg.exe"
        assert out.exists()
        assert out.read_bytes() == b"fake-binary-content"

    def test_skips_macosx_dir(self, tmp_path):
        """Should skip __MACOSX entries and find the real binary."""
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("__MACOSX/ffmpeg-8.1/bin/._ffmpeg", b"resource-fork")
            zf.writestr("ffmpeg-8.1/bin/ffmpeg", b"real-binary")
        buf.seek(0)

        _extract_zip(buf.read(), str(tmp_path), "ffmpeg")

        out = tmp_path / "ffmpeg"
        assert out.exists()
        assert out.read_bytes() == b"real-binary"

    def test_raises_when_no_binary(self, tmp_path):
        """Should raise RuntimeError if ffmpeg not found in archive."""
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("readme.txt", b"no ffmpeg here")
        buf.seek(0)

        with pytest.raises(RuntimeError, match="not found in zip"):
            _extract_zip(buf.read(), str(tmp_path), "ffmpeg")
