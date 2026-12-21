"""Optional live voice conversation through Google's Gemini Live API.

Run with: python -m ultron.gemini_live_voice

This is an isolated, opt-in conversation mode. It deliberately exposes NO PC
tools: the existing OpenUltron/Pilot authorization gates must not be bypassed.
Audio is sent to Google while the session is active. No audio is saved locally.
"""

from __future__ import annotations

import asyncio
import os
import sys
from typing import Any

from ultron.core.paths import get_config_dir

MODEL_DEFAULT = "gemini-4-live"  # Free-tier-compatible BidiGenerateContent model.
INPUT_RATE = 16_000
OUTPUT_RATE = 24_000
BLOCK_FRAMES = 1_600  # 100 ms of PCM16, mono.
IN_QUEUE_LIMIT = 24
OUT_QUEUE_LIMIT = 64

SYSTEM_INSTRUCTION = (
    "Você está no modo de conversa por voz Gemini Live do OpenUltron. "
    "Responda em português brasileiro natural, de forma clara e breve. "
    "Seu nome é Ultron. Não alegue ter aberto programas, enviado mensagens, "
    "modificado arquivos ou controlado o PC: este modo de voz ainda não tem "
    "ferramentas de execução. Para controlar a máquina, explique que o usuário "
    "deve usar o modo Pilot com confirmações de segurança."
)


def build_config(*, voice: str = "") -> dict[str, Any]:
    """Build the BidiGenerateContent config without leaking credentials."""
    config: dict[str, Any] = {
        "response_modalities": ["AUDIO"],
        "system_instruction": SYSTEM_INSTRUCTION,
        "input_audio_transcription": {},
        "output_audio_transcription": {},
    }
    if voice:
        config["speech_config"] = {
            "voice_config": {"prebuilt_voice_config": {"voice_name": voice}}
        }
    return config


def _get_api_key() -> str:
    """Read env or the user's local keys file, never the tracked repository."""
    value = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if value:
        return value.strip()
    try:
        lines = (get_config_dir() / "cloud-keys.env").read_text(
            encoding="utf-8-sig"
        ).splitlines()
    except OSError:
        return ""
    values = {}
    for line in lines:
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        key, raw = line.split("=", 1)
        if key.strip() in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
            values[key.strip()] = raw.strip().strip('"').strip("'")
    return values.get("GEMINI_API_KEY") or values.get("GOOGLE_API_KEY") or ""


def _extract_response(message: Any) -> tuple[list[bytes], str, str, bool]:
    """Return (audio chunks, user caption, model caption, interrupted)."""
    content = getattr(message, "server_content", None)
    if content is None:
        return [], "", "", False

    turn = getattr(content, "model_turn", None)
    audio: list[bytes] = []
    for part in getattr(turn, "parts", None) or ():
        inline_data = getattr(part, "inline_data", None)
        chunk = getattr(inline_data, "data", None)
        if chunk:
            audio.append(bytes(chunk))

    user = getattr(getattr(content, "input_transcription", None), "text", "") or ""
    model = getattr(getattr(content, "output_transcription", None), "text", "") or ""
    return audio, user, model, bool(getattr(content, "interrupted", False))


async def _send_microphone(session: Any, chunks: asyncio.Queue[bytes], types: Any) -> None:
    while True:
        chunk = await chunks.get()
        await session.send_realtime_input(
            audio=types.Blob(data=chunk, mime_type=f"audio/pcm;rate={INPUT_RATE}")
        )


async def _play_speaker(speaker: Any, chunks: asyncio.Queue[bytes]) -> None:
    while True:
        data = await chunks.get()
        # PortAudio.write is blocking. Keep the network receiver responsive.
        await asyncio.to_thread(speaker.write, data)


def _discard_pending(chunks: asyncio.Queue[bytes]) -> None:
    while not chunks.empty():
        chunks.get_nowait()


async def _receive_responses(
    session: Any, playback: asyncio.Queue[bytes], *, show_transcript: bool
) -> None:
    # session.receive() returns after a completed model turn; reopen the
    # iterator to receive subsequent turns without losing the session.
    while True:
        async for message in session.receive():
            audio, user, model, interrupted = _extract_response(message)
            if interrupted:
                _discard_pending(playback)
            if show_transcript:
                if user.strip():
                    print(f"\nVocê: {user.strip()}", flush=True)
                if model.strip():
                    print(f"\nUltron: {model.strip()}", flush=True)
            for chunk in audio:
                if len(chunk) >= 2:
                    await playback.put(chunk)


async def run_live(*, model: str, voice: str = "", show_transcript: bool = False) -> None:
    """Stream local PCM16 microphone audio to Google and play native PCM16 output."""
    key = _get_api_key()
    if not key:
        raise RuntimeError(
            "Configure GEMINI_API_KEY em ~/.openjarvis/cloud-keys.env "
            "ou nas variáveis de ambiente. Nunca adicione a chave ao Git."
        )

    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        raise RuntimeError(
            "SDK ausente. Instale google-genai no ambiente Python do OpenUltron."
        ) from exc

    try:
        import sounddevice as sd
    except ImportError as exc:
        raise RuntimeError(
            "Áudio indisponível. Instale sounddevice no ambiente do OpenUltron."
        ) from exc

    loop = asyncio.get_running_loop()
    microphone: asyncio.Queue[bytes] = asyncio.Queue(maxsize=IN_QUEUE_LIMIT)
    playback: asyncio.Queue[bytes] = asyncio.Queue(maxsize=OUT_QUEUE_LIMIT)
    accepting_audio = True

    def microphone_callback(indata: Any, _frames: int, _time: Any, _status: Any) -> None:
        if not accepting_audio:
            return
        chunk = bytes(indata)

        def offer() -> None:
            if microphone.full():
                microphone.get_nowait()  # Favor the newest real-time sound.
            microphone.put_nowait(chunk)

        try:
            loop.call_soon_threadsafe(offer)
        except RuntimeError:
            pass  # Session ended while PortAudio was shutting down.

    client = genai.Client(api_key=key, http_options={"api_version": "v1beta"})
    try:
        async with client.aio.live.connect(
            model=model,
            config=build_config(voice=voice),
        ) as session:
            with (
                sd.RawOutputStream(
                    samplerate=OUTPUT_RATE, channels=1, dtype="int16"
                ) as speaker,
                sd.RawInputStream(
                    samplerate=INPUT_RATE,
                    channels=1,
                    dtype="int16",
                    blocksize=BLOCK_FRAMES,
                    callback=microphone_callback,
                ),
            ):
                print(
                    "Gemini Live conectado. Fale em português. "
                    "Use fones de ouvido para evitar eco. Ctrl+C para sair.",
                    flush=True,
                )
                tasks = [
                    asyncio.create_task(_send_microphone(session, microphone, types)),
                    asyncio.create_task(_play_speaker(speaker, playback)),
                    asyncio.create_task(
                        _receive_responses(
                            session, playback, show_transcript=show_transcript
                        )
                    ),
                ]
                try:
                    done, _ = await asyncio.wait(
                        tasks, return_when=asyncio.FIRST_COMPLETED
                    )
                    for task in done:
                        if not task.cancelled():
                            exc = task.exception()
                            if exc is not None:
                                raise exc
                    raise RuntimeError("A conexão Gemini Live foi encerrada.")
                finally:
                    accepting_audio = False
                    for task in tasks:
                        task.cancel()
                    await asyncio.gather(*tasks, return_exceptions=True)
    finally:
        # Close transport (google-genai v2/v3 versions expose aclose()).
        closer = getattr(client.aio, "aclose", None)
        if callable(closer):
            await closer()


def main() -> int:
    model = os.environ.get("ULTRON_GEMINI_LIVE_MODEL", MODEL_DEFAULT).strip() or MODEL_DEFAULT
    voice = os.environ.get("ULTRON_GEMINI_LIVE_VOICE", "").strip()
    show_transcript = os.environ.get("ULTRON_GEMINI_LIVE_TRANSCRIPT", "0") == "1"
    print(
        "AVISO: neste modo, áudio do microfone será transmitido à API Gemini "
        "enquanto a sessão estiver ativa. O modo não controla o PC.",
        flush=True,
    )
    try:
        asyncio.run(run_live(model=model, voice=voice, show_transcript=show_transcript))
    except KeyboardInterrupt:
        print("\nGemini Live desligado.", flush=True)
        return 0
    except Exception as exc:
        # Do not print provider request objects/headers, which could include keys.
        print(f"Gemini Live indisponível ({type(exc).__name__}).", file=sys.stderr)
        if isinstance(exc, RuntimeError):
            print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
