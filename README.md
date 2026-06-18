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
| 📝 **Smart formatting** | Automatic punctuation, named entity recognition, no post-processing needed |

## Quick Start

```bash
# 1. Install
hermes plugins install Wjl1224734792/xiaomi-mimo-asr-plugin

# 2. Add your API key to ~/.hermes/.env
XIAOMI_API_KEY=***

# 3. Restart Hermes, then in any session:
/voice on
```

## Requirements

- **[Xiaomi MiMo API Key](https://mimo.mi.com)** — free registration, pay-as-you-go via Token Plan
- **ffmpeg** *(optional)* — needed only if your Hermes client records in `.webm` (Desktop app default). Without it, `.wav` and `.mp3` work natively.
  ```bash
  winget install Gyan.FFmpeg   # Windows
  brew install ffmpeg           # macOS
  sudo apt install ffmpeg       # Linux
  ```

## Manual Configuration

If you prefer manual setup over `hermes plugins install`, add to `~/.hermes/config.yaml`:

```yaml
stt:
  provider: xiaomi-mimo-asr

plugins:
  enabled:
    - xiaomi-mimo-asr
```

## API

This plugin uses the [MiMo Chat Completions API](https://mimo.mi.com/docs/zh-CN/quick-start/usage-guide/audio/Speech-Recognition) with `input_audio` message type.

```
POST https://token-plan-cn.xiaomimimo.com/v1/chat/completions
Authorization: Bearer $XIAOMI_API_KEY

{
  "model": "mimo-v2.5-asr",
  "messages": [{
    "role": "user",
    "content": [{
      "type": "input_audio",
      "input_audio": {"data": "data:audio/wav;base64,..."}
    }]
  }],
  "asr_options": {"language": "zh"}
}
```

## License

MIT — see [LICENSE](LICENSE).
