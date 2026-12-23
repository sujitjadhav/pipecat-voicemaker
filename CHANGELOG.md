# Changelog

All notable changes to this project are documented in this file. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.2.0] - 2026-12-23

### Changed

- `language` is now the language the voice speaks, and is optional. Before, it did not change what
  Pro, ProPlus, FlashX, Aura and AI1 voices spoke. If you set `language="en-US"` but want the voice
  to follow the language of the text, remove it.
- `accent_code` still works, and wins over `language`.
- `"multi-lang"` is no longer needed. It counts as no language.

### Fixed

- Pro2 voices accept languages without a region, such as `Language.FR`, and `Language.ZH_CN`.
- Switching to a voice of another type no longer sends it the previous voice's model, which the API
  rejects.

### Documentation

- The models of Pro2, Aura and AI1 voices.

## [0.1.0] - 2026-12-17

### Added

- `VoicemakerHttpTTSService`: Voicemaker text-to-speech over HTTP, streaming raw 16-bit mono PCM
  from `POST /api/v1/voice/convert`.
- `VoicemakerHttpTTSService.Settings` with voice, language, ProPlus engine (`model`), speed,
  volume, pitch, effect and ProPlus voice controls, changeable during a call.
- Requests the pipeline's sample rate when Voicemaker supports it, and 24 kHz otherwise.
- A foundational example bot (`examples/voicemaker-tts.py`).
