# Xiaomi MiMo ASR Plugin for Hermes Agent

Speech recognition plugin using **Xiaomi MiMo V2.5 ASR** via the Chat Completions API.

## Features

- High-accuracy Chinese speech recognition — Mandarin, Cantonese, Wu, Minnan, Sichuan dialects
- English & auto language detection
- Robust in noisy environments, overlapping speech, far-field, background music
- Automatic punctuation and proper noun recognition

## Installation

```bash
hermes plugins install <your-username>/xiaomi-mimo-asr-plugin
```

## Requirements

1. **Xiaomi API Key** — Get from [MiMo Console](https://mimo.mi.com) (Token Plan)
   Add to `~/.hermes/.env`:
   ```
   XIAOMI_API_KEY=your-key
   ```

2. **ffmpeg** (for webm support — Hermes Desktop records in webm):
   ```
   winget install Gyan.FFmpeg
   ```

## Configuration

Add to `~/.hermes/config.yaml`:

```yaml
stt:
  provider: xiaomi-mimo-asr

plugins:
  enabled:
    - xiaomi-mimo-asr
```

## Usage

Restart Hermes, then:
```
/voice on
```

## How It Works

```
Voice (.webm) -> ffmpeg -> .wav -> Base64 -> MiMo API -> Transcript
```

## License

MIT
