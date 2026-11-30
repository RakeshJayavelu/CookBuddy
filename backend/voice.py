"""Voice endpoints: edge-tts text-to-speech and Whisper API speech-to-text."""

from __future__ import annotations

import os

import httpx
from fastapi import APIRouter, File, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

router = APIRouter()

TTS_VOICE = os.getenv("TTS_VOICE", "en-IN-NeerjaNeural")


class TTSRequest(BaseModel):
    text: str


def stt_provider() -> tuple[str, str, str] | None:
    """Return (url, api_key, model) for the configured Whisper provider, or None."""
    groq = (os.getenv("GROQ_API_KEY") or "").strip()
    if groq:
        return ("https://api.groq.com/openai/v1/audio/transcriptions", groq, "whisper-large-v3-turbo")
    openai = (os.getenv("OPENAI_API_KEY") or "").strip()
    if openai:
        return ("https://api.openai.com/v1/audio/transcriptions", openai, "whisper-1")
    return None


def stt_configured() -> bool:
    return stt_provider() is not None


@router.post("/api/tts")
async def tts(req: TTSRequest):
    text = req.text.strip()
    if not text:
        return JSONResponse(status_code=400, content={"error": "empty_text", "message": "No text to speak."})
    try:
        import edge_tts

        communicate = edge_tts.Communicate(text[:3000], voice=TTS_VOICE)
        audio = bytearray()
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio":
                audio.extend(chunk["data"])
        if not audio:
            raise RuntimeError("edge-tts returned no audio")
        return Response(content=bytes(audio), media_type="audio/mpeg")
    except Exception as exc:
        return JSONResponse(
            status_code=503,
            content={"error": "tts_unavailable", "message": f"Cloud TTS unavailable: {exc}"},
        )


@router.post("/api/stt")
async def stt(file: UploadFile = File(...)):
    provider = stt_provider()
    if provider is None:
        return JSONResponse(status_code=400, content={"error": "key_not_set", "message": "STT API key not set"})
    url, key, model = provider
    audio = await file.read()
    if not audio:
        return JSONResponse(status_code=400, content={"error": "empty_audio", "message": "No audio received."})
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                url,
                headers={"Authorization": f"Bearer {key}"},
                files={"file": (file.filename or "speech.webm", audio, file.content_type or "audio/webm")},
                data={"model": model, "language": "en", "response_format": "json"},
            )
        if resp.status_code != 200:
            return JSONResponse(
                status_code=502,
                content={"error": "stt_failed", "message": f"Transcription failed ({resp.status_code})."},
            )
        return {"text": (resp.json().get("text") or "").strip()}
    except Exception as exc:
        return JSONResponse(status_code=502, content={"error": "stt_failed", "message": f"Transcription failed: {exc}"})
