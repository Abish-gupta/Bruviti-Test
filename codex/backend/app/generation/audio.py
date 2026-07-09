"""Podcast audio: two-voice offline TTS with Piper.

Each script turn is synthesised with the voice assigned to its speaker, then the
segments are stitched into a single WAV with short pauses between turns — no
ffmpeg needed (Python's ``wave`` module handles it). Voices are Piper ONNX
models (offline, no API key); they download on first use and are cached.

If Piper or its voices are unavailable, we still write a valid (silent) WAV so
the artifact contract never breaks — the returned metadata flags
``tts: "unavailable"`` so callers can surface that.

Contract (used by the artifacts route): ``generate_audio(script, output_path)``
returns ``{kind, filename, content_type, bytes, duration_seconds, ...}``.
"""

from __future__ import annotations

import io
import logging
import threading
import urllib.request
import wave
from pathlib import Path

from app.config import DATA_DIR
from app.generation.script import HOST_A, HOST_B

log = logging.getLogger(__name__)

SAMPLE_RATE = 22_050  # all Piper "medium" voices
_SILENCE_MS = 350     # pause between turns
_MODELS_DIR = DATA_DIR / "models" / "piper"
_HF_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US"

# Speaker → (voice name, HuggingFace path). Host names come from script.py.
_VOICES: dict[str, tuple[str, str]] = {
    HOST_A: ("en_US-amy-medium", "amy/medium/en_US-amy-medium"),
    HOST_B: ("en_US-ryan-medium", "ryan/medium/en_US-ryan-medium"),
}

_voice_cache: dict[str, object] = {}
_lock = threading.Lock()


# ── voice loading (lazy, cached, auto-download) ───────────────────────────────
def _ensure_model(voice_name: str, hf_path: str) -> Path:
    onnx = _MODELS_DIR / f"{voice_name}.onnx"
    cfg = _MODELS_DIR / f"{voice_name}.onnx.json"
    _MODELS_DIR.mkdir(parents=True, exist_ok=True)
    for path, url in ((onnx, f"{_HF_BASE}/{hf_path}.onnx"), (cfg, f"{_HF_BASE}/{hf_path}.onnx.json")):
        if not path.exists():
            log.info("Downloading Piper voice %s", path.name)
            urllib.request.urlretrieve(f"{url}?download=true", path)
    return onnx


def _load_voice(speaker: str):
    """Return a cached PiperVoice for the speaker, or None if unavailable."""
    name, hf_path = _VOICES.get(speaker, next(iter(_VOICES.values())))
    with _lock:
        if name in _voice_cache:
            return _voice_cache[name]
        try:
            from piper import PiperVoice

            voice = PiperVoice.load(str(_ensure_model(name, hf_path)))
            _voice_cache[name] = voice
            return voice
        except Exception as exc:  # noqa: BLE001 — degrade rather than fail
            log.warning("Piper voice %s unavailable: %s", name, exc)
            _voice_cache[name] = None
            return None


# ── synthesis ─────────────────────────────────────────────────────────────────
def _synth_frames(voice, text: str) -> bytes:
    """Synthesise text to raw int16 mono frames at SAMPLE_RATE."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        voice.synthesize_wav(text, w)
    buf.seek(0)
    with wave.open(buf, "rb") as w:
        return w.readframes(w.getnframes())


def _silence(ms: int) -> bytes:
    return b"\x00\x00" * int(SAMPLE_RATE * ms / 1000)


def _speaker_for(turn: dict, hosts: list[str]) -> str:
    speaker = str(turn.get("speaker", "")).strip()
    if speaker in _VOICES:
        return speaker
    return speaker if speaker in hosts else next(iter(_VOICES))


def generate_audio(script: dict, output_path: Path) -> dict:
    turns = [t for t in script.get("turns", []) if str(t.get("text", "")).strip()]
    hosts = script.get("hosts", [HOST_A, HOST_B])

    frames = bytearray()
    used_tts = False
    pause = _silence(_SILENCE_MS)
    for turn in turns:
        voice = _load_voice(_speaker_for(turn, hosts))
        if voice is None:
            continue
        frames += _synth_frames(voice, str(turn["text"]).strip())
        frames += pause
        used_tts = True

    if not used_tts:
        # Degrade gracefully: a short, valid silent WAV keeps the contract.
        frames = bytearray(_silence(750))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(output_path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(bytes(frames))

    duration = len(frames) / 2 / SAMPLE_RATE
    return {
        "kind": "audio",
        "filename": output_path.name,
        "content_type": "audio/wav",
        "bytes": output_path.stat().st_size,
        "duration_seconds": round(duration, 2),
        "tts": "piper" if used_tts else "unavailable",
        "voices": {h: _VOICES[h][0] for h in hosts if h in _VOICES},
    }
