"""Free text-to-speech with edge-tts (Microsoft neural voices, no API key)."""
import asyncio
import time
from pathlib import Path

import edge_tts

from .config import TTS_VOICE, TTS_FALLBACK_VOICES, TTS_RATE


class TTSError(Exception):
    pass


async def _save(text, out_path, voice, rate):
    communicate = edge_tts.Communicate(text, voice, rate=rate)
    await communicate.save(str(out_path))


def synthesize(text, out_path, voice=None, rate=None, log=print):
    """Write narration audio (mp3) to out_path. Returns the voice that worked."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    text = " ".join(str(text).split())
    if not text:
        raise TTSError("empty narration text")

    primary = voice or TTS_VOICE
    voices = [primary] + [v for v in TTS_FALLBACK_VOICES if v != primary]
    last_error = None
    for attempt in range(3):
        for v in voices:
            try:
                asyncio.run(_save(text, out_path, v, rate or TTS_RATE))
                if out_path.exists() and out_path.stat().st_size > 1000:
                    return v
                last_error = TTSError("output file was empty")
            except Exception as e:  # network error, service hiccup
                last_error = e
            time.sleep(1.0 + attempt)
    raise TTSError(f"text-to-speech failed after retries: {last_error}")
