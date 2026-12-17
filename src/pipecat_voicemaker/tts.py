#
# Copyright (c) 2026, Voicemaker
#
# SPDX-License-Identifier: BSD 2-Clause License
#

"""Voicemaker text-to-speech service for Pipecat.

Uses the Voicemaker ``/api/v1/voice/convert`` endpoint with ``ResponseType:
stream``, which returns raw 16-bit mono PCM while the sentence is still being
synthesized.
"""

import json
import os
from collections.abc import AsyncGenerator
from dataclasses import dataclass, field
from typing import Any

import aiohttp
from loguru import logger
from pipecat.frames.frames import ErrorFrame, Frame, StartFrame
from pipecat.services.settings import TTSSettings
from pipecat.services.tts_service import TTSService
from pipecat.transcriptions.language import Language
from pipecat.utils.tracing.service_decorators import traced_tts
from pipecat.utils.types import NOT_GIVEN, NotGiven

from .version import __version__

DEFAULT_BASE_URL = "https://developer.voicemaker.in"
CONVERT_PATH = "/api/v1/voice/convert"

DEFAULT_VOICE = "ai3-Jony"
DEFAULT_LANGUAGE = "en-US"

# The sample rates the Voicemaker API produces. Another pipeline rate gets
# 24 kHz audio, which Pipecat resamples as it plays.
SUPPORTED_SAMPLE_RATES = (8000, 16000, 22050, 24000, 44100, 48000)
FALLBACK_SAMPLE_RATE = 24000

# Text longer than this is synthesized in full before the first byte is sent.
# Pipecat sends one sentence at a time, so this only matters for very long ones.
STREAMING_TEXT_LIMIT = 3000

REQUEST_TIMEOUT_S = 60


@dataclass
class VoicemakerTTSSettings(TTSSettings):
    """Runtime-updatable settings for :class:`VoicemakerHttpTTSService`.

    ``voice`` is a Voicemaker VoiceId such as ``ai3-Jony``, ``proplus-Richard``
    or the ID of a voice clone. ``language`` is the voice's language code, such
    as ``en-US``, or ``multi-lang`` for Pro multilingual voices. ``model`` picks
    the engine of ProPlus voices (``turbo``, ``highres``, ``expressive`` or
    ``expressive-v2``) and is ignored by other voices.

    Parameters:
        engine: ``neural`` (default) or ``standard``.
        effect: Voice effect, ``default`` for none. Availability depends on the voice.
        master_settings: ``advanced_v1`` (default) or ``advanced_v2``.
        speed: Speaking speed, ``-100`` to ``100``. ``0`` is normal.
        volume: Volume, ``-20`` to ``20``. ``0`` is normal.
        pitch: Pitch, ``-100`` to ``100``. ``0`` is normal.
        accent_code: Accent or language override, e.g. ``fr-FR`` or ``auto``.
        stability: ProPlus and custom Pro voices, ``0`` to ``100``.
        similarity: ProPlus and custom Pro voices, ``0`` to ``100``.
        style: ProPlus voices.
        speaker_boost: ProPlus voices.
        normalization: Normalize numbers, dates and similar text before synthesis.
    """

    engine: str | None | NotGiven = field(default_factory=lambda: NOT_GIVEN)
    effect: str | None | NotGiven = field(default_factory=lambda: NOT_GIVEN)
    master_settings: str | None | NotGiven = field(default_factory=lambda: NOT_GIVEN)
    speed: int | None | NotGiven = field(default_factory=lambda: NOT_GIVEN)
    volume: int | None | NotGiven = field(default_factory=lambda: NOT_GIVEN)
    pitch: int | None | NotGiven = field(default_factory=lambda: NOT_GIVEN)
    accent_code: str | None | NotGiven = field(default_factory=lambda: NOT_GIVEN)
    stability: int | None | NotGiven = field(default_factory=lambda: NOT_GIVEN)
    similarity: int | None | NotGiven = field(default_factory=lambda: NOT_GIVEN)
    style: int | None | NotGiven = field(default_factory=lambda: NOT_GIVEN)
    speaker_boost: bool | None | NotGiven = field(default_factory=lambda: NOT_GIVEN)
    normalization: bool | None | NotGiven = field(default_factory=lambda: NOT_GIVEN)


class VoicemakerHttpTTSService(TTSService):
    """Voicemaker text-to-speech over HTTP, streaming raw PCM.

    Audio starts playing as soon as the first bytes arrive. It streams with the
    lowest latency on AI3 (``ai3-*``), Pro (``pro1-*``, ``pro2-*``), ProPlus
    (``proplus-*``) and FlashX (``flashx-*``) voices with ``volume`` and
    ``pitch`` left at ``0`` (and ``speed`` too, except on ProPlus voices). Other
    settings still work, but the audio arrives only after the whole sentence is
    synthesized.

    Characters are charged the same as ``POST /api/v1/voice/convert``.

    Example::

        tts = VoicemakerHttpTTSService(
            api_key=os.getenv("VOICEMAKER_API_KEY"),
            aiohttp_session=session,
            settings=VoicemakerHttpTTSService.Settings(
                voice="proplus-Richard",
                language="en-US",
                model="turbo",
            ),
        )
    """

    Settings = VoicemakerTTSSettings
    _settings: Settings

    def __init__(
        self,
        *,
        api_key: str | None = None,
        aiohttp_session: aiohttp.ClientSession | None = None,
        base_url: str = DEFAULT_BASE_URL,
        sample_rate: int | None = None,
        settings: Settings | None = None,
        **kwargs,
    ):
        """Initialize the Voicemaker TTS service.

        Args:
            api_key: Voicemaker API key. Falls back to the ``VOICEMAKER_API_KEY``
                environment variable.
            aiohttp_session: Shared aiohttp session. When None, the service
                creates one and closes it when the pipeline ends.
            base_url: Voicemaker API base URL.
            sample_rate: Output sample rate in Hz. If None, uses the pipeline's
                output rate.
            settings: Runtime-updatable settings. Fields left out keep their defaults.
            **kwargs: Additional arguments passed to :class:`TTSService`.
        """
        default_settings = self.Settings(
            model=None,
            voice=DEFAULT_VOICE,
            language=DEFAULT_LANGUAGE,
            engine="neural",
            effect="default",
            master_settings="advanced_v1",
            speed=0,
            volume=0,
            pitch=0,
            accent_code=None,
            stability=None,
            similarity=None,
            style=None,
            speaker_boost=None,
            normalization=None,
        )
        if settings is not None:
            default_settings.apply_update(settings)

        super().__init__(
            sample_rate=sample_rate,
            push_start_frame=True,
            push_stop_frames=True,
            settings=default_settings,
            **kwargs,
        )

        if isinstance(self._settings.language, str):
            self._settings.language = self._service_language(self._settings.language)

        resolved_key = api_key or os.environ.get("VOICEMAKER_API_KEY")
        if not resolved_key:
            raise ValueError(
                "Voicemaker API key is required, either as api_key or in the "
                "VOICEMAKER_API_KEY environment variable"
            )

        self._api_key = resolved_key
        self._base_url = base_url.rstrip("/")
        self._session = aiohttp_session
        self._owns_session = aiohttp_session is None
        self._request_sample_rate = FALLBACK_SAMPLE_RATE

    def can_generate_metrics(self) -> bool:
        """Check if this service can generate processing metrics.

        Returns:
            True, as Voicemaker TTS supports metrics generation.
        """
        return True

    def language_to_service_language(self, language: Language) -> str | None:
        """Convert a Pipecat language to a Voicemaker language code.

        Voicemaker uses codes such as ``en-US``; a code without a region
        (``Language.EN``) is passed as it is and should match the voice.

        Args:
            language: The language to convert.

        Returns:
            The Voicemaker language code.
        """
        return str(language.value)

    async def start(self, frame: StartFrame):
        """Start the service and pick the sample rate to request.

        Args:
            frame: The start frame containing initialization parameters.
        """
        await super().start(frame)
        if self.sample_rate in SUPPORTED_SAMPLE_RATES:
            self._request_sample_rate = self.sample_rate
        else:
            self._request_sample_rate = FALLBACK_SAMPLE_RATE
            logger.debug(
                f"{self}: Voicemaker has no {self.sample_rate} Hz output, requesting "
                f"{FALLBACK_SAMPLE_RATE} Hz and resampling"
            )

    async def cleanup(self):
        """Close the HTTP session if the service created it."""
        await super().cleanup()
        if self._owns_session and self._session is not None:
            await self._session.close()
            self._session = None

    def _ensure_session(self) -> aiohttp.ClientSession:
        if self._session is None:
            self._session = aiohttp.ClientSession()
        return self._session

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "User-Agent": f"pipecat-voicemaker/{__version__}",
        }

    def _build_payload(self, text: str) -> dict[str, Any]:
        s = self._settings
        # The API expects these numeric settings as strings.
        payload: dict[str, Any] = {
            "Engine": s.engine or "neural",
            "VoiceId": s.voice,
            "LanguageCode": s.language or DEFAULT_LANGUAGE,
            "Text": text,
            "OutputFormat": "pcm",
            "SampleRate": str(self._request_sample_rate),
            "Effect": s.effect or "default",
            "MasterSettings": s.master_settings or "advanced_v1",
            "MasterSpeed": str(s.speed or 0),
            "MasterVolume": str(s.volume or 0),
            "MasterPitch": str(s.pitch or 0),
            "ResponseType": "stream",
        }
        optional = {
            "ProEngine": s.model,
            "AccentCode": s.accent_code,
            "Stability": s.stability,
            "Similarity": s.similarity,
            "Style": s.style,
            "SpeakerBoost": s.speaker_boost,
            "Normalization": s.normalization,
        }
        for key, value in optional.items():
            if value is not None:
                payload[key] = value
        return payload

    @traced_tts
    async def run_tts(self, text: str, context_id: str) -> AsyncGenerator[Frame | None, None]:
        """Synthesize text with the Voicemaker API.

        Args:
            text: The text to synthesize into speech.
            context_id: The context ID for tracking audio frames.

        Yields:
            Frame: Audio frames containing the synthesized speech.
        """
        if not self._settings.voice:
            yield ErrorFrame(error="Voicemaker TTS voice must be specified")
            return

        if len(text) > STREAMING_TEXT_LIMIT:
            logger.warning(
                f"{self}: text is longer than {STREAMING_TEXT_LIMIT} characters, so audio "
                "starts only after the whole text is synthesized"
            )

        try:
            await self.start_ttfb_metrics()
            async with self._ensure_session().post(
                self._base_url + CONVERT_PATH,
                headers=self._headers(),
                json=self._build_payload(text),
                timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT_S),
            ) as response:
                content_type = response.headers.get("Content-Type", "").lower()
                # Errors come back as JSON, sometimes with a 200 status.
                if response.status != 200 or content_type.startswith("application/json"):
                    message = _error_message(await response.read())
                    await self.push_error(
                        error_msg=f"Voicemaker TTS error (HTTP {response.status}): {message}"
                    )
                    return

                await self.start_tts_usage_metrics(text)

                # HTTP chunk boundaries can fall mid-sample, so the helper keeps
                # frames sample-aligned, and resamples when the rates differ.
                async for frame in self._stream_audio_frames_from_iterator(
                    response.content.iter_chunked(self.chunk_size),
                    in_sample_rate=self._request_sample_rate,
                    context_id=context_id,
                ):
                    await self.stop_ttfb_metrics()
                    yield frame
        except TimeoutError as e:
            await self.push_error(error_msg="Voicemaker TTS request timed out", exception=e)
        except aiohttp.ClientError as e:
            await self.push_error(error_msg=f"Voicemaker TTS connection error: {e}", exception=e)


def _error_message(body: bytes) -> str:
    try:
        data = json.loads(body)
    except ValueError:
        return body.decode("utf-8", errors="replace")[:500] or "unknown error"
    if isinstance(data, dict):
        return str(data.get("message") or "unknown error")
    return "unknown error"
