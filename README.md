# pipecat-voicemaker

[Voicemaker](https://voicemaker.in) text-to-speech for [Pipecat](https://github.com/pipecat-ai/pipecat).

`VoicemakerHttpTTSService` streams raw PCM from the Voicemaker API, so your bot starts speaking while
the sentence is still being synthesized. It works with every Voicemaker voice, including your voice
clones, and with every Pipecat transport (browser, Daily, LiveKit, and phone calls over Twilio,
Telnyx, Plivo or Exotel).

This package is built and maintained by Voicemaker.

## Installation

```bash
uv add pipecat-voicemaker
```

or

```bash
pip install pipecat-voicemaker
```

## Prerequisites

- A Voicemaker API key. Create one under [API keys](https://developer.voicemaker.in/user/apikeys)
  and set it as `VOICEMAKER_API_KEY`.
- A voice. Pick a `VoiceId` such as `ai3-Jony` or `proplus-Richard`, or the ID of one of your cloned
  voices. List voices with
  [`POST /api/v1/voice/list`](https://developer.voicemaker.in/apidocs/list-of-all-voices).

## Usage

```python
import os

import aiohttp
from pipecat_voicemaker import VoicemakerHttpTTSService

async with aiohttp.ClientSession() as session:
    tts = VoicemakerHttpTTSService(
        api_key=os.environ["VOICEMAKER_API_KEY"],
        aiohttp_session=session,
        settings=VoicemakerHttpTTSService.Settings(
            voice="proplus-Richard",
            language="en-US",
            model="turbo",
        ),
    )

    pipeline = Pipeline(
        [
            transport.input(),
            stt,
            user_aggregator,
            llm,
            tts,
            transport.output(),
            assistant_aggregator,
        ]
    )
```

`aiohttp_session` is optional: without it the service opens its own session and closes it when the
pipeline ends.

### Lowest latency

Audio streams as it is produced on AI3 (`ai3-*`), Pro (`pro1-*`, `pro2-*`), ProPlus (`proplus-*`)
and FlashX (`flashx-*`) voices, with `volume` and `pitch` left at `0` (and `speed` too, except on
ProPlus voices). For voice agents, ProPlus voices with `model="turbo"`, FlashX and AI3 voices start
speaking fastest. Other settings still work, but the audio then arrives once the whole sentence is
synthesized.

### Sample rate

The service asks Voicemaker for the pipeline's output rate when Voicemaker supports it (8000, 16000,
22050, 24000, 44100 or 48000 Hz), so phone bots get 8 kHz audio directly. For any other rate it
requests 24 kHz and Pipecat resamples it.

## Settings

Pass these as `VoicemakerHttpTTSService.Settings(...)`. Change them during a call with a
`TTSUpdateSettingsFrame`, for example to switch voices.

| Setting           | Default         | Description                                                                                     |
| ----------------- | --------------- | ----------------------------------------------------------------------------------------------- |
| `voice`           | `"ai3-Jony"`    | Voicemaker `VoiceId`, including voice clone IDs.                                                |
| `language`        | `"en-US"`       | The voice's language code, or `"multi-lang"` for Pro multilingual voices. Accepts `Language`.   |
| `model`           | `None`          | ProPlus engine: `"turbo"`, `"highres"`, `"expressive"` or `"expressive-v2"`. Ignored otherwise. |
| `engine`          | `"neural"`      | `"neural"` or `"standard"`.                                                                     |
| `effect`          | `"default"`     | Voice effect. Availability depends on the voice.                                                |
| `master_settings` | `"advanced_v1"` | `"advanced_v1"` or `"advanced_v2"`.                                                             |
| `speed`           | `0`             | Speaking speed, `-100` to `100`.                                                                |
| `volume`          | `0`             | Volume, `-20` to `20`.                                                                          |
| `pitch`           | `0`             | Pitch, `-100` to `100`.                                                                         |
| `accent_code`     | `None`          | Accent or language override, such as `"fr-FR"` or `"auto"`.                                     |
| `stability`       | `None`          | ProPlus and custom Pro voices, `0` to `100`.                                                    |
| `similarity`      | `None`          | ProPlus and custom Pro voices, `0` to `100`.                                                    |
| `style`           | `None`          | ProPlus voices.                                                                                 |
| `speaker_boost`   | `None`          | ProPlus voices.                                                                                 |
| `normalization`   | `None`          | Normalize numbers, dates and similar text before synthesis.                                     |

Constructor arguments that are not settings: `api_key` (falls back to `VOICEMAKER_API_KEY`),
`aiohttp_session`, `base_url` and `sample_rate`.

## Example

[`examples/voicemaker-tts.py`](examples/voicemaker-tts.py) is a complete voice bot: Deepgram
transcribes, OpenAI answers and Voicemaker speaks. Interrupt it while it talks and it stops.

```bash
git clone https://github.com/sujitjadhav/pipecat-voicemaker.git
cd pipecat-voicemaker
cp env.example .env   # then add your keys
uv sync --group example
uv run examples/voicemaker-tts.py
```

Open http://localhost:7860 and click Connect. To run it as a phone bot over Twilio, add `-t twilio`.

## Billing

Characters are counted and charged the same as `POST /api/v1/voice/convert`, against your
Voicemaker plan.

## Compatibility

Tested with Pipecat 1.18.0 on Python 3.12 and 3.14.

## Development

```bash
uv sync --group dev
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

The tests run against a local stand-in for the Voicemaker API, so they need no API key.

## License

BSD 2-Clause. See [LICENSE](LICENSE).
