"""Shared test fixtures — mock Hermes agent modules and set up plugin package."""
import sys
import os
import importlib.util
from unittest.mock import MagicMock

# ---------------------------------------------------------------------------
# 1. Mock Hermes agent modules (not available outside agent runtime)
# ---------------------------------------------------------------------------
for mod in (
    "agent",
    "agent.transcription_registry",
    "agent.tts_registry",
    "agent.tts_provider",
):
    if mod not in sys.modules:
        sys.modules[mod] = MagicMock()

# Make TranscriptionProvider and TTSProvider behave like base classes
sys.modules["agent.transcription_registry"].TranscriptionProvider = type(
    "TranscriptionProvider", (), {},
)
sys.modules["agent.tts_provider"].TTSProvider = type(
    "TTSProvider", (), {},
)

# ---------------------------------------------------------------------------
# 2. Register the plugin as an importable package (handles relative imports)
# ---------------------------------------------------------------------------
PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKAGE_NAME = "xiaomi_mimo_plugin"


def _load_module(name: str, filepath: str):
    """Load a .py file as a module under the given fully-qualified name."""
    spec = importlib.util.spec_from_file_location(name, filepath)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# Register parent package first (empty — __init__.py will re-register)
pkg = type(sys)("__init__")
pkg.__path__ = [PLUGIN_ROOT]
pkg.__package__ = PACKAGE_NAME
sys.modules[PACKAGE_NAME] = pkg

# Load sub-modules with correct package context so relative imports resolve
_load_module(f"{PACKAGE_NAME}.utils", os.path.join(PLUGIN_ROOT, "utils.py"))
_load_module(f"{PACKAGE_NAME}.transcriber", os.path.join(PLUGIN_ROOT, "transcriber.py"))
_load_module(f"{PACKAGE_NAME}.tts", os.path.join(PLUGIN_ROOT, "tts.py"))
