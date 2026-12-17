# Changelog

All notable changes to this project are documented in this file. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-17

### Added

- `VoicemakerHttpTTSService`: Voicemaker text-to-speech over HTTP, streaming raw 16-bit mono PCM
  from `POST /api/v1/voice/convert`.
- `VoicemakerHttpTTSService.Settings` with voice, language, ProPlus engine (`model`), speed,
  volume, pitch, effect and ProPlus voice controls, changeable during a call.
- Requests the pipeline's sample rate when Voicemaker supports it, and 24 kHz otherwise.
- A foundational example bot (`examples/voicemaker-tts.py`).
