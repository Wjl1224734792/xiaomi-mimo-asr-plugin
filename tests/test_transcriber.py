"""Tests for XiaomiASRProvider."""
import os
import json
import base64
from unittest.mock import patch, MagicMock
from urllib.error import HTTPError
from io import BytesIO
import pytest

from xiaomi_mimo_plugin.transcriber import XiaomiASRProvider
import xiaomi_mimo_plugin.transcriber as transcriber_mod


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


# ---------------------------------------------------------------------------
# _convert_to_wav tests
# ---------------------------------------------------------------------------

class TestConvertToWav:
    """_convert_to_wav should pass through supported formats and convert others."""

    def test_wav_passthrough(self, tmp_path):
        """WAV files should be returned as-is."""
        wav = tmp_path / "test.wav"
        wav.write_bytes(b"RIFF....")
        assert XiaomiASRProvider._convert_to_wav(str(wav)) == str(wav)

    def test_mp3_passthrough(self, tmp_path):
        """MP3 files should be returned as-is."""
        mp3 = tmp_path / "test.mp3"
        mp3.write_bytes(b"ID3....")
        assert XiaomiASRProvider._convert_to_wav(str(mp3)) == str(mp3)

    def test_raises_when_ffmpeg_missing(self, monkeypatch, tmp_path):
        """Should raise RuntimeError if ffmpeg not found for unsupported format."""
        ogg = tmp_path / "test.ogg"
        ogg.write_bytes(b"OggS....")

        monkeypatch.setattr(transcriber_mod, "find_ffmpeg", lambda: None)

        with pytest.raises(RuntimeError, match="ffmpeg not found"):
            XiaomiASRProvider._convert_to_wav(str(ogg))

    def test_calls_ffmpeg_for_unsupported_format(self, monkeypatch, tmp_path):
        """Should call ffmpeg with correct args for OGG input."""
        ogg = tmp_path / "test.ogg"
        ogg.write_bytes(b"OggS....")

        mock_result = MagicMock()
        mock_result.returncode = 0

        captured_cmd = []
        def mock_run(cmd, **kw):
            captured_cmd.extend(cmd)
            return mock_result

        monkeypatch.setattr(transcriber_mod, "find_ffmpeg", lambda: "/usr/bin/ffmpeg")
        monkeypatch.setattr(transcriber_mod.subprocess, "run", mock_run)

        result = XiaomiASRProvider._convert_to_wav(str(ogg))
        assert result == str(tmp_path / "test_conv.wav")
        assert "/usr/bin/ffmpeg" in captured_cmd
        assert "-ar" in captured_cmd
        assert "16000" in captured_cmd

    def test_raises_on_ffmpeg_failure(self, monkeypatch, tmp_path):
        """Should raise RuntimeError if ffmpeg returns non-zero."""
        ogg = tmp_path / "test.ogg"
        ogg.write_bytes(b"OggS....")

        mock_result = MagicMock()
        mock_result.returncode = 1
        mock_result.stderr = "conversion error"

        monkeypatch.setattr(transcriber_mod, "find_ffmpeg", lambda: "/usr/bin/ffmpeg")
        monkeypatch.setattr(transcriber_mod.subprocess, "run", lambda *a, **kw: mock_result)

        with pytest.raises(RuntimeError, match="ffmpeg conversion failed"):
            XiaomiASRProvider._convert_to_wav(str(ogg))


# ---------------------------------------------------------------------------
# transcribe() integration tests (mocked HTTP)
# ---------------------------------------------------------------------------

class TestTranscribeFlow:
    """Test transcribe() with mocked HTTP responses."""

    def setup_method(self):
        self.provider = XiaomiASRProvider()
        os.environ["XIAOMI_API_KEY"] = "test-key"

    def teardown_method(self):
        os.environ.pop("XIAOMI_API_KEY", None)

    def _make_wav(self, tmp_path, size=100, name="test.wav"):
        """Create a fake WAV file."""
        wav = tmp_path / name
        wav.write_bytes(b"RIFF" + b"\x00" * (size - 4))
        return str(wav)

    def _mock_urlopen(self, response_body, monkeypatch):
        """Mock urlopen to return a fixed response."""
        resp = MagicMock()
        resp.read.return_value = json.dumps(response_body).encode()
        resp.__enter__ = lambda s: s
        resp.__exit__ = MagicMock(return_value=False)
        monkeypatch.setattr(transcriber_mod, "urlopen", lambda *a, **kw: resp)

    def test_successful_transcription(self, monkeypatch, tmp_path):
        """Should return transcript on successful API call."""
        wav = self._make_wav(tmp_path)

        self._mock_urlopen({
            "choices": [{"message": {"content": "你好世界"}}]
        }, monkeypatch)
        monkeypatch.setattr(transcriber_mod, "find_ffmpeg", lambda: "ffmpeg")

        result = self.provider.transcribe(wav, model="mimo-v2.5-asr", language="zh")

        assert result["success"] is True
        assert result["transcript"] == "你好世界"
        assert result["provider"] == "xiaomi"

    def test_file_not_found(self, monkeypatch, tmp_path):
        """Should return error when audio file doesn't exist."""
        monkeypatch.setattr(transcriber_mod, "find_ffmpeg", lambda: "ffmpeg")
        result = self.provider.transcribe("/nonexistent/path.wav")

        assert result["success"] is False
        assert "not found" in result["error"].lower()

    def test_audio_too_large(self, monkeypatch, tmp_path):
        """Should return error when audio exceeds 10 MB limit."""
        large = tmp_path / "large.wav"
        large.write_bytes(b"RIFF" + b"\x00" * (11 * 1024 * 1024))

        monkeypatch.setattr(transcriber_mod, "find_ffmpeg", lambda: "ffmpeg")

        result = self.provider.transcribe(str(large))

        assert result["success"] is False
        assert "too large" in result["error"]

    def test_http_error(self, monkeypatch, tmp_path):
        """Should return error on HTTP 401."""
        wav = self._make_wav(tmp_path)

        def mock_urlopen(req, timeout=60):
            raise HTTPError(
                url="https://api.xiaomimimo.com/v1/chat/completions",
                code=401,
                msg="Unauthorized",
                hdrs=None,
                fp=BytesIO(b"Invalid API key"),
            )

        monkeypatch.setattr(transcriber_mod, "urlopen", mock_urlopen)
        monkeypatch.setattr(transcriber_mod, "find_ffmpeg", lambda: "ffmpeg")

        result = self.provider.transcribe(str(wav))

        assert result["success"] is False
        assert "401" in result["error"]

    def test_empty_response(self, monkeypatch, tmp_path):
        """Should return error when API returns empty choices."""
        wav = self._make_wav(tmp_path)

        self._mock_urlopen({"choices": []}, monkeypatch)
        monkeypatch.setattr(transcriber_mod, "find_ffmpeg", lambda: "ffmpeg")

        result = self.provider.transcribe(str(wav))

        assert result["success"] is False
        assert "Empty response" in result["error"]

    def test_token_plan_auth_header(self, monkeypatch, tmp_path):
        """Should use Bearer auth for Token Plan URLs."""
        wav = self._make_wav(tmp_path)

        captured_headers = {}

        def mock_urlopen(req, timeout=60):
            captured_headers.update(req.headers)
            resp = MagicMock()
            resp.read.return_value = json.dumps(
                {"choices": [{"message": {"content": "test"}}]}
            ).encode()
            resp.__enter__ = lambda s: s
            resp.__exit__ = MagicMock(return_value=False)
            return resp

        monkeypatch.setattr(transcriber_mod, "urlopen", mock_urlopen)
        monkeypatch.setattr(transcriber_mod, "find_ffmpeg", lambda: "ffmpeg")
        monkeypatch.setattr(transcriber_mod, "get_base_url", lambda: "https://token-plan-cn.xiaomimimo.com/v1")

        result = self.provider.transcribe(str(wav))

        assert result["success"] is True
        assert "Authorization" in captured_headers

    def test_temp_file_cleanup(self, monkeypatch, tmp_path):
        """Should clean up converted temp file after transcription."""
        ogg = tmp_path / "test.ogg"
        ogg.write_bytes(b"OggS" + b"\x00" * 100)

        conv_path = tmp_path / "test_conv.wav"

        def mock_run(cmd, **kw):
            conv_path.write_bytes(b"RIFF" + b"\x00" * 100)
            return MagicMock(returncode=0)

        def mock_urlopen(req, timeout=60):
            resp = MagicMock()
            resp.read.return_value = json.dumps(
                {"choices": [{"message": {"content": "test"}}]}
            ).encode()
            resp.__enter__ = lambda s: s
            resp.__exit__ = MagicMock(return_value=False)
            return resp

        monkeypatch.setattr(transcriber_mod, "find_ffmpeg", lambda: "ffmpeg")
        monkeypatch.setattr(transcriber_mod.subprocess, "run", mock_run)
        monkeypatch.setattr(transcriber_mod, "urlopen", mock_urlopen)

        assert conv_path.exists() is False
        result = self.provider.transcribe(str(ogg))
        # After transcribe, the converted temp file should be cleaned up
        assert conv_path.exists() is False
