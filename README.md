# Xiaomi MiMo Speech — Hermes Agent Plugin

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Hermes Plugin](https://img.shields.io/badge/Hermes-Plugin-8A2BE2)](https://hermes-agent.nousresearch.com)

Unified speech plugin for [Hermes Agent](https://github.com/NousResearch/hermes-agent), powered by **Xiaomi MiMo V2.5**.

## What's Included

| Feature | Provider | Model |
|---------|----------|-------|
| 🎙️ **Speech-to-Text** | `stt: xiaomi` | `mimo-v2.5-asr` |
| 🔊 **Text-to-Speech** | `tts: xiaomi` | `mimo-v2.5-tts` (3 models, 8 voices) |

## Quick Start

```bash
# Install
hermes plugins install Wjl1224734792/xiaomi-mimo-asr-plugin

# Add API key to ~/.hermes/.env
XIAOMI_API_KEY=***# Restart Hermes, then:
/voice on
```

## API Modes

| Mode | Base URL | Auth |
|------|----------|------|
| **按量付费** | `https://api.xiaomimimo.com/v1` | `api-key` |
| **Token Plan** | `https://token-plan-cn.xiaomimimo.com/v1` | `Bearer` |

Set `XIAOMI_BASE_URL` in `.env` to switch. Auto-detects from URL.

## TTS Voices

| ID | Language | Gender |
|----|----------|--------|
| 冰糖 | 中文 | 女 |
| 茉莉 | 中文 | 女 |
| 苏打 | 中文 | 男 |
| 白桦 | 中文 | 男 |
| Mia | English | Female |
| Chloe | English | Female |
| Milo | English | Male |
| Dean | English | Male |

Set via `XIAOMI_TTS_VOICE` in `.env` or in Settings UI.

## Configuration

After install, the plugin appears in **Settings → Speech-to-Text** and **Settings → Text-to-Speech**. Configure:

- **API Key** and **Base URL** (shared for ASR + TTS)
- **ASR Model** and **Language**
- **TTS Model** and **Voice**

Or manually in `~/.hermes/config.yaml`:

```yaml
stt:
  provider: xiaomi

tts:
  provider: xiaomi

plugins:
  enabled:
    - xiaomi
```

## Requirements

- **[Xiaomi MiMo API Key](https://mimo.mi.com)** — free registration
- **ffmpeg** — auto-installed on first use (Windows: winget, macOS: brew, Linux: apt)

See [MiMo Speech Docs](https://mimo.mi.com/docs/zh-CN/quick-start/usage-guide/audio) for API details.

## Changelog

### v2.2.0
- Feat: ffmpeg auto-downloads on first use — no sudo/winget/brew needed
- Feat: downloads minimal essentials build (~80MB) directly to ~/.hermes/tools/ffmpeg/
- Feat: supports Windows/Linux/macOS with platform-specific packages

### v2.1.0
- Fix: ffmpeg finder now cached (no repeated install checks)
- Fix: `urlopen` connection leak in ASR and TTS
- Fix: audio size check now consistent (raw bytes, not base64)
- Fix: ASR/TTS registration isolated — one failure doesn't block the other
- Fix: TTS validates text length and audio format before API call
- Fix: TTS creates output directory automatically
- Fix: ffmpeg error message no longer duplicated
- Feat: `requires_env` in plugin.yaml — prompts for API key on install
- Feat: shared `utils.py` eliminates code duplication
- Feat: unit tests added (33 tests)

## License

MIT — see [LICENSE](LICENSE).
