"""Tests for shared utility functions."""
import os
from unittest.mock import patch, MagicMock
import pytest

from xiaomi_mimo_plugin.utils import (
    get_api_key,
    get_base_url,
    is_token_plan,
    build_auth_headers,
    _hermes_tools_dir,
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
