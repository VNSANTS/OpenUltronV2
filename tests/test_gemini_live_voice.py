"""Unit tests: no network, microphone, speaker or real Google credentials."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from ultron import gemini_live_voice as live


def test_config_is_portuguese_and_audio_only():
    config = live.build_config()
    assert config["response_modalities"] == ["AUDIO"]
    assert "português brasileiro" in config["system_instruction"]
    assert config["input_audio_transcription"] == {}
    assert config["output_audio_transcription"] == {}
    assert "speech_config" not in config
    assert live.MODEL_DEFAULT == "gemini-4-live"


def test_optional_voice_does_not_change_safety_prompt():
    config = live.build_config(voice="Aoede")
    assert config["speech_config"]["voice_config"]["prebuilt_voice_config"] == {
        "voice_name": "Aoede"
    }
    assert "não tem ferramentas de execução" in config["system_instruction"]


def test_audio_response_and_transcriptions_are_extracted():
    msg = SimpleNamespace(
        server_content=SimpleNamespace(
            model_turn=SimpleNamespace(
                parts=[
                    SimpleNamespace(inline_data=SimpleNamespace(data=b"\x01\x02")),
                    SimpleNamespace(inline_data=None),
                ]
            ),
            input_transcription=SimpleNamespace(text="Oi"),
            output_transcription=SimpleNamespace(text="Olá"),
            interrupted=True,
        )
    )
    assert live._extract_response(msg) == ([b"\x01\x02"], "Oi", "Olá", True)
    assert live._extract_response(SimpleNamespace(server_content=None)) == (
        [], "", "", False
    )


def test_api_key_from_env(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "  synthetic-demo-key  ")
    assert live._get_api_key() == "synthetic-demo-key"


def test_api_key_from_local_file(monkeypatch, tmp_path):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    (tmp_path / "cloud-keys.env").write_text(
        "# local only\nGEMINI_API_KEY=synthetic-demo-key\n", encoding="utf-8"
    )
    monkeypatch.setattr(live, "get_config_dir", lambda: tmp_path)
    assert live._get_api_key() == "synthetic-demo-key"


@pytest.mark.asyncio
async def test_missing_api_key_aborts_before_loading_sdk(monkeypatch):
    monkeypatch.setattr(live, "_get_api_key", lambda: "")
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        await live.run_live(model=live.MODEL_DEFAULT)


@pytest.mark.asyncio
async def test_audio_queue_sends_correct_pcm_format():
    chunks = asyncio.Queue()
    called = asyncio.Event()
    seen = []

    class FakeSession:
        async def send_realtime_input(self, **kwargs):
            seen.append(kwargs["audio"])
            called.set()

    types = SimpleNamespace(Blob=lambda **kwargs: SimpleNamespace(**kwargs))
    worker = asyncio.create_task(live._send_microphone(FakeSession(), chunks, types))
    try:
        await chunks.put(b"\x00\x01")
        await asyncio.wait_for(called.wait(), timeout=1)
        assert seen[0].data == b"\x00\x01"
        assert seen[0].mime_type == "audio/pcm;rate=16000"
    finally:
        worker.cancel()
        await asyncio.gather(worker, return_exceptions=True)


def test_interrupt_discards_old_playback():
    q = asyncio.Queue()
    q.put_nowait(b"first")
    q.put_nowait(b"second")
    live._discard_pending(q)
    assert q.empty()


@pytest.mark.asyncio
async def test_speaker_writes_raw_audio(monkeypatch):
    queue = asyncio.Queue()
    event = asyncio.Event()
    loop = asyncio.get_running_loop()
    chunks = []
    stream = MagicMock()

    def write(data):
        chunks.append(data)
        loop.call_soon_threadsafe(event.set)

    stream.write.side_effect = write
    worker = asyncio.create_task(live._play_speaker(stream, queue))
    try:
        await queue.put(b"\x01\x02")
        await asyncio.wait_for(event.wait(), timeout=1)
        assert chunks == [b"\x01\x02"]
    finally:
        worker.cancel()
        await asyncio.gather(worker, return_exceptions=True)
