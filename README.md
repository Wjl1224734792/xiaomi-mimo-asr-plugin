# Xiaomi MiMo ASR — Hermes Agent Plugin

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Hermes Plugin](https://img.shields.io/badge/Hermes-Plugin-8A2BE2)](https://hermes-agent.nousresearch.com)

Speech recognition plugin for [Hermes Agent](https://github.com/NousResearch/hermes-agent), powered by **Xiaomi MiMo V2.5 ASR**.

## Highlights

| Feature | Detail |
|---------|--------|
| 🀄 **Chinese-first** | Mandarin, Cantonese, Wu, Minnan, Sichuan — with dialect-native recognition |
| 🌐 **Multilingual** | Also supports English and automatic language detection |
| 🎵 **Music + noise** | Lyrics transcription over backing tracks; robust in noisy environments |
| 📝 **Smart formatting** | Automatic punctuation, named entity recognition |

## Quick Start

```bash
# 1. Install
hermes plugins install Wjl1224734792/xiaomi-mimo-asr-plugin

# 2. Add your API key to ~/.hermes/.env
XIAOMI_API_KEY=***# 3. (Optional) Choose API endpoint
XIAOMI_BASE_URL=***

# 4. Restart Hermes, then:
/voice on
```

## API Endpoints

Xiaomi MiMo offers two billing modes:

| Mode | Base URL | Auth Header | Set in `.env` |
|------|----------|-------------|---------------|
| **按量付费** (Pay-per-call) | `https://api.xiaomimimo.com/v1` | `api-key` | *(default)* |
| **Token Plan** (Prepaid) | `https://token-plan-cn.xiaomimimo.com/v1` | `Authorization: Bearer` | `XIAOMI_BASE_URL=https://token-plan-cn.xiaomimimo.com/v1` |

The plugin auto-detects the auth mode from the URL. If you don't set `XIAOMI_BASE_URL`, it defaults to the standard pay-per-call endpoint.

> **Note**: Your API key must match the endpoint type. Keys from the Token Plan console only work with the Token Plan endpoint.

## Requirements

- **[Xiaomi MiMo API Key](https://mimo.mi.com)** — free registration

> **ffmpeg** is auto-installed on first use via system package manager:
> - Windows: `winget install Gyan.FFmpeg`
> - macOS: `brew install ffmpeg`
> - Linux: `sudo apt install ffmpeg`
>
> No manual setup needed — happens automatically on the first `/voice on`.

## Manual Configuration

If you prefer manual setup, add to `~/.hermes/config.yaml`:

```yaml
stt:
  provider: xiaomi-mimo-asr

plugins:
  enabled:
    - xiaomi-mimo-asr
```

## How It Works

```
Voice recording (.webm) 
  → ffmpeg converts to .wav
  → Base64 encode
  → POST /v1/chat/completions (input_audio message)
  → Extract transcript from response
```

See [MiMo Speech Recognition docs](https://mimo.mi.com/docs/zh-CN/quick-start/usage-guide/audio/Speech-Recognition) for API details.

## Configuration

The plugin appears in **Settings → Speech-to-Text** after install. You can:

- **Select** Xiaomi MiMo ASR as the active provider
- **Set model** — currently `mimo-v2.5-asr` (Chinese + English + dialects)
- **Set API Key** and **Base URL** directly from the UI

Or configure manually in `~/.hermes/config.yaml` + `~/.hermes/.env`.

## License

MIT — see [LICENSE](LICENSE).
