import json

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from pipecat.frames.frames import (
    ErrorFrame,
    TTSAudioRawFrame,
    TTSSpeakFrame,
    TTSUpdateSettingsFrame,
)
from pipecat.pipeline.worker import PipelineParams
from pipecat.tests.utils import SleepFrame, run_test
from pipecat.transcriptions.language import Language

from pipecat_voicemaker import VoicemakerHttpTTSService

API_KEY = "test-key"
# 0.1 s of 24 kHz 16-bit mono audio.
PCM = bytes(range(256)) * 18 + bytes(range(192))
assert len(PCM) == 4800


class FakeVoicemaker:
    """A local stand-in for POST /api/v1/voice/convert."""

    def __init__(self):
        self.requests: list[dict] = []
        self.headers: list[dict] = []
        self.error: tuple[int, dict] | None = None

    async def convert(self, request: web.Request) -> web.StreamResponse:
        self.requests.append(await request.json())
        self.headers.append(dict(request.headers))
        if self.error:
            status, body = self.error
            return web.json_response(body, status=status)

        response = web.StreamResponse(headers={"Content-Type": "audio/pcm"})
        await response.prepare(request)
        # Odd chunk sizes, so samples are split across chunks.
        for start in range(0, len(PCM), 777):
            await response.write(PCM[start : start + 777])
        await response.write_eof()
        return response


@pytest.fixture
async def fake():
    fake = FakeVoicemaker()
    app = web.Application()
    app.router.add_post("/api/v1/voice/convert", fake.convert)
    server = TestServer(app)
    await server.start_server()
    fake.base_url = str(server.make_url("")).rstrip("/")
    yield fake
    await server.close()


def make_tts(fake, **kwargs) -> VoicemakerHttpTTSService:
    return VoicemakerHttpTTSService(api_key=API_KEY, base_url=fake.base_url, **kwargs)


def audio_of(frames) -> list[TTSAudioRawFrame]:
    return [f for f in frames if isinstance(f, TTSAudioRawFrame)]


async def test_streams_pcm_and_sends_the_request(fake):
    down, _ = await run_test(make_tts(fake), frames_to_send=[TTSSpeakFrame("Hello there.")])

    audio = audio_of(down)
    assert audio, "no audio frames"
    assert b"".join(f.audio for f in audio) == PCM
    assert all(f.sample_rate == 24000 and f.num_channels == 1 for f in audio)

    [body] = fake.requests
    assert body["Text"].strip() == "Hello there."
    assert body["VoiceId"] == "ai3-Jony"
    assert body["LanguageCode"] == "en-US"
    assert body["OutputFormat"] == "pcm"
    assert body["SampleRate"] == "24000"
    assert body["ResponseType"] == "stream"
    assert body["MasterSpeed"] == "0"
    assert "ProEngine" not in body and "Stability" not in body
    assert fake.headers[0]["Authorization"] == f"Bearer {API_KEY}"
    assert fake.headers[0]["User-Agent"].startswith("pipecat-voicemaker/")


async def test_requests_the_pipeline_rate_when_supported(fake):
    await run_test(
        make_tts(fake),
        frames_to_send=[TTSSpeakFrame("Hello.")],
        pipeline_params=PipelineParams(audio_out_sample_rate=16000),
    )
    assert fake.requests[0]["SampleRate"] == "16000"


async def test_falls_back_to_24k_for_other_rates(fake):
    await run_test(
        make_tts(fake),
        frames_to_send=[TTSSpeakFrame("Hello.")],
        pipeline_params=PipelineParams(audio_out_sample_rate=32000),
    )
    assert fake.requests[0]["SampleRate"] == "24000"


async def test_settings_at_construction(fake):
    tts = make_tts(
        fake,
        settings=VoicemakerHttpTTSService.Settings(
            voice="proplus-Richard",
            language=Language.EN_GB,
            model="turbo",
            stability=40,
            speed=10,
        ),
    )
    await run_test(tts, frames_to_send=[TTSSpeakFrame("Hello.")])

    body = fake.requests[0]
    assert body["VoiceId"] == "proplus-Richard"
    assert body["LanguageCode"] == "en-GB"
    assert body["ProEngine"] == "turbo"
    assert body["Stability"] == 40
    assert body["MasterSpeed"] == "10"


async def test_settings_update_at_runtime(fake):
    await run_test(
        make_tts(fake),
        frames_to_send=[
            TTSSpeakFrame("First."),
            SleepFrame(0.3),
            TTSUpdateSettingsFrame(
                delta=VoicemakerHttpTTSService.Settings(
                    voice="pro1-Catherine", language="multi-lang"
                )
            ),
            TTSSpeakFrame("Second."),
        ],
    )
    assert [r["VoiceId"] for r in fake.requests] == ["ai3-Jony", "pro1-Catherine"]
    assert fake.requests[1]["LanguageCode"] == "multi-lang"


@pytest.mark.parametrize(
    ("status", "body"),
    [
        (200, {"success": False, "message": "VoiceID not found."}),
        (400, {"success": False, "message": "VoiceID not found."}),
    ],
)
async def test_api_errors_are_reported(fake, status, body):
    fake.error = (status, body)
    down, up = await run_test(make_tts(fake), frames_to_send=[TTSSpeakFrame("Hello.")])

    assert not audio_of(down)
    errors = [f for f in up if isinstance(f, ErrorFrame)]
    assert errors and "VoiceID not found." in errors[0].error
    assert f"HTTP {status}" in errors[0].error


def test_api_key_is_required(monkeypatch):
    monkeypatch.delenv("VOICEMAKER_API_KEY", raising=False)
    with pytest.raises(ValueError, match="VOICEMAKER_API_KEY"):
        VoicemakerHttpTTSService()


def test_api_key_from_environment(monkeypatch):
    monkeypatch.setenv("VOICEMAKER_API_KEY", "from-env")
    assert VoicemakerHttpTTSService()._api_key == "from-env"


def test_payload_is_json_serializable(monkeypatch):
    tts = VoicemakerHttpTTSService(api_key=API_KEY)
    json.dumps(tts._build_payload("Hi"))
