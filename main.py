import os
import io
import json
import uuid
import asyncio
import tempfile
import subprocess
from typing import Any, Dict, List, Optional, Tuple

import httpx
import edge_tts
from fastapi import FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse
from pydantic import BaseModel

try:
    from groq import AsyncGroq
except Exception:
    AsyncGroq = None

try:
    from livekit import api as livekit_api
except Exception:
    livekit_api = None

app = FastAPI(title="Chat-Core API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _parse_keys(raw_multi: str, single_fallback: str = "") -> List[str]:
    keys: List[str] = []
    for source in (raw_multi, single_fallback):
        if not source:
            continue
        for part in source.replace("\n", ",").replace(";", ",").split(","):
            k = part.strip().strip('"').strip("'")
            if k and k not in keys:
                keys.append(k)
    return keys


GROQ_KEYS: List[str] = _parse_keys(
    os.getenv("GROQ_API_KEYS", ""),
    os.getenv("GROQ_API_KEY", ""),
)
OPENROUTER_KEYS: List[str] = _parse_keys(
    os.getenv("OPENROUTER_API_KEYS", ""),
    os.getenv("OPENROUTER_API_KEY", ""),
)
LIVEKIT_API_KEY: str = os.getenv("LIVEKIT_API_KEY", "").strip()
LIVEKIT_API_SECRET: str = os.getenv("LIVEKIT_API_SECRET", "").strip()
LIVEKIT_URL: str = os.getenv("LIVEKIT_URL", "").strip()
OXEN_API_KEY: str = os.getenv("OXEN_API_KEY", "").strip()

TEXT_MODELS: List[str] = [
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
    "gemma2-9b-it",
]

VISION_MODELS: List[str] = [
    "meta-llama/llama-4-scout-17b-16e-instruct",
    "meta-llama/llama-4-maverick-17b-128e-instruct",
    "llama-3.2-11b-vision-instruct",
]

OPENROUTER_TEXT_MODELS: List[str] = [
    "meta-llama/llama-3.3-70b-instruct:free",
    "google/gemma-3-27b-it:free",
    "qwen/qwen2.5-vl-72b-instruct:free",
]

VOICE_MAP: Dict[str, Dict[str, str]] = {
    "ar": {
        "woman": "ar-TN-ReemNeural",
        "man": "ar-TN-HediNeural",
        "girl": "ar-SA-ZariyahNeural",
        "child": "ar-EG-SalmaNeural",
    },
    "fr": {
        "woman": "fr-FR-DeniseNeural",
        "man": "fr-FR-HenriNeural",
        "girl": "fr-FR-EloiseNeural",
        "child": "fr-CA-SylvieNeural",
    },
    "en": {
        "woman": "en-US-JennyNeural",
        "man": "en-US-GuyNeural",
        "girl": "en-US-AriaNeural",
        "child": "en-US-AnaNeural",
    },
}

LANG_NAMES: Dict[str, str] = {
    "ar": "Arabic (including Tunisian/Maghrebi understanding)",
    "fr": "French",
    "en": "English",
    "es": "Spanish",
    "de": "German",
    "it": "Italian",
    "tr": "Turkish",
}

SESSIONS: Dict[str, List[Dict[str, Any]]] = {}
ROOMS: Dict[str, Dict[str, WebSocket]] = {}

_key_rr_index = 0
_or_key_rr_index = 0


def _next_groq_key() -> Optional[str]:
    global _key_rr_index
    if not GROQ_KEYS:
        return None
    key = GROQ_KEYS[_key_rr_index % len(GROQ_KEYS)]
    _key_rr_index += 1
    return key


def _next_openrouter_key() -> Optional[str]:
    global _or_key_rr_index
    if not OPENROUTER_KEYS:
        return None
    key = OPENROUTER_KEYS[_or_key_rr_index % len(OPENROUTER_KEYS)]
    _or_key_rr_index += 1
    return key


def _resolve_voice(lang: str = "ar", gender: str = "woman") -> str:
    code = (lang or "ar").lower()[:2]
    g = (gender or "woman").lower()
    lang_voices = VOICE_MAP.get(code, VOICE_MAP["ar"])
    return lang_voices.get(g, lang_voices["woman"])


def _lang_label(code: Optional[str]) -> str:
    if not code:
        return "the requested target language"
    return LANG_NAMES.get(code.lower()[:2], code)


def _normalize_messages(raw_messages: Any, user_message: Optional[str] = None) -> List[Dict[str, Any]]:
    normalized: List[Dict[str, Any]] = []
    if isinstance(raw_messages, list):
        for item in raw_messages:
            if not isinstance(item, dict):
                continue
            role = item.get("role", "user")
            if role not in ("system", "user", "assistant"):
                role = "user"
            content = item.get("content", "")
            if isinstance(content, list):
                cleaned_parts = []
                for p in content:
                    if isinstance(p, dict) and p.get("type") in ("text", "image_url"):
                        cleaned_parts.append(p)
                if cleaned_parts:
                    normalized.append({"role": role, "content": cleaned_parts})
            elif isinstance(content, str) and content.strip():
                normalized.append({"role": role, "content": content.strip()})
    if user_message and str(user_message).strip():
        normalized.append({"role": "user", "content": str(user_message).strip()})
    return normalized


def _strip_images_from_messages(messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for m in messages:
        c = m.get("content")
        if isinstance(c, list):
            texts = [p.get("text", "") for p in c if isinstance(p, dict) and p.get("type") == "text" and p.get("text")]
            joined = "\n".join(texts).strip() or "[Image attached]"
            out.append({"role": m["role"], "content": joined})
        else:
            out.append(m)
    return out


def _has_image(messages: List[Dict[str, Any]]) -> bool:
    for m in messages:
        c = m.get("content")
        if isinstance(c, list):
            for p in c:
                if isinstance(p, dict) and p.get("type") == "image_url":
                    return True
    return False


async def _call_groq_chat(
    api_key: str,
    model: str,
    messages: List[Dict[str, Any]],
    temperature: float = 0.25,
    max_tokens: int = 900,
    timeout_sec: float = 18.0,
) -> str:
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    async with httpx.AsyncClient(timeout=timeout_sec) as client:
        resp = await client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers=headers,
            json=payload,
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Groq {model} HTTP {resp.status_code}: {resp.text[:240]}")
        data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError(f"Groq {model} returned empty choices")
        content = (choices[0].get("message") or {}).get("content") or ""
        if not content.strip():
            raise RuntimeError(f"Groq {model} returned empty content")
        return content.strip()


async def _call_openrouter_chat(
    api_key: str,
    model: str,
    messages: List[Dict[str, Any]],
    temperature: float = 0.25,
    max_tokens: int = 900,
    timeout_sec: float = 20.0,
) -> str:
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://chat-core-tts.onrender.com",
        "X-Title": "Chat-Core",
    }
    async with httpx.AsyncClient(timeout=timeout_sec) as client:
        resp = await client.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers,
            json=payload,
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"OpenRouter {model} HTTP {resp.status_code}: {resp.text[:240]}")
        data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError(f"OpenRouter {model} returned empty choices")
        content = (choices[0].get("message") or {}).get("content") or ""
        if not content.strip():
            raise RuntimeError(f"OpenRouter {model} returned empty content")
        return content.strip()


async def _run_chat_with_fallback(
    messages: List[Dict[str, Any]],
    is_vision: bool,
    temperature: float = 0.25,
    max_tokens: int = 900,
) -> Tuple[str, str]:
    errors: List[str] = []
    models_to_try = VISION_MODELS if is_vision else TEXT_MODELS

    # 1. Try Groq keys & models
    key_attempts = max(1, len(GROQ_KEYS))
    for _ in range(key_attempts):
        g_key = _next_groq_key()
        if not g_key:
            break
        for model in models_to_try:
            try:
                reply = await _call_groq_chat(
                    api_key=g_key,
                    model=model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    timeout_sec=16.0 if not is_vision else 22.0,
                )
                return reply, f"groq/{model}"
            except Exception as exc:
                errors.append(str(exc))

    # 2. If vision failed on Groq, try stripping image and falling back to text models
    if is_vision:
        text_only_msgs = _strip_images_from_messages(messages)
        for _ in range(key_attempts):
            g_key = _next_groq_key()
            if not g_key:
                break
            for t_model in TEXT_MODELS[:2]:
                try:
                    reply = await _call_groq_chat(
                        api_key=g_key,
                        model=t_model,
                        messages=text_only_msgs,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        timeout_sec=14.0,
                    )
                    return reply, f"groq/{t_model}-text-fallback"
                except Exception as exc:
                    errors.append(str(exc))

    # 3. Try OpenRouter backup if configured
    or_attempts = max(1, len(OPENROUTER_KEYS))
    or_msgs = messages if is_vision else _strip_images_from_messages(messages)
    for _ in range(or_attempts):
        or_key = _next_openrouter_key()
        if not or_key:
            break
        for or_model in OPENROUTER_TEXT_MODELS:
            try:
                reply = await _call_openrouter_chat(
                    api_key=or_key,
                    model=or_model,
                    messages=or_msgs,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    timeout_sec=18.0,
                )
                return reply, f"openrouter/{or_model}"
            except Exception as exc:
                errors.append(str(exc))

    raise HTTPException(
        status_code=503,
        detail="All chat/translation providers are currently busy or unavailable. " + (" | ".join(errors[-3:])),
    )


def _is_likely_hallucination_or_noise(text: str, audio_bytes_len: int) -> bool:
    cleaned = (text or "").strip()
    if not cleaned:
        return True
    # Very tiny audio payload (< 4.5 KB) with common whisper silence hallucinations
    lower = cleaned.lower()
    hallucination_phrases = {
        "you", "thank you", "thanks", "thank you for watching", "thanks for watching",
        "subscribe", "subtitles by", "amara.org", "مشاهدة ممتعة", "ترجمة", "شكرا", "شكراً",
        "...", "…", ".", "bye", "bye-bye", "hmm", "uh", "um",
    }
    if audio_bytes_len < 5500 and lower in hallucination_phrases:
        return True
    if len(cleaned) <= 2 and lower not in {"ok", "no", "hi", "لا", "اه", "إي"}:
        return True
    return False


async def _whisper_transcribe_bytes(audio_bytes: bytes, filename: str, language: Optional[str] = None) -> str:
    if not GROQ_KEYS:
        raise HTTPException(status_code=500, detail="GROQ_API_KEYS is not configured")

    prompt_hint = (
        "Tunisian and Maghrebi Arabic dialect, Modern Standard Arabic, French, and English speech. "
        "Transcribe accurately only what is spoken. Do not invent words during silence or noise."
    )

    last_err: Optional[Exception] = None
    for _ in range(max(1, len(GROQ_KEYS))):
        key = _next_groq_key()
        if not key:
            break
        try:
            files = {
                "file": (filename or "audio.webm", audio_bytes, "application/octet-stream"),
            }
            data: Dict[str, Any] = {
                "model": "whisper-large-v3-turbo",
                "prompt": prompt_hint,
                "temperature": "0.0",
                "response_format": "json",
            }
            if language and language.lower() != "auto":
                data["language"] = language.lower()[:2]

            headers = {"Authorization": f"Bearer {key}"}
            async with httpx.AsyncClient(timeout=25.0) as client:
                resp = await client.post(
                    "https://api.groq.com/openai/v1/audio/transcriptions",
                    headers=headers,
                    data=data,
                    files=files,
                )
                if resp.status_code >= 400:
                    raise RuntimeError(f"Whisper HTTP {resp.status_code}: {resp.text[:220]}")
                result = resp.json()
                transcript = (result.get("text") or "").strip()
                return transcript
        except Exception as exc:
            last_err = exc

    raise HTTPException(status_code=502, detail=f"Transcription failed: {last_err}")


async def _faithful_polish_transcript(raw_text: str, source_lang: Optional[str] = None) -> str:
    """Fix obvious typos/dialect spelling without adding new facts or hallucinating."""
    if not raw_text or len(raw_text.strip()) < 2:
        return raw_text.strip()
    sys_prompt = (
        "You are a strict speech transcript cleaner. "
        "Fix obvious spelling/orthographic errors or mixed Tunisian/French/Arabic word boundaries while keeping 100% of the speaker's exact meaning and words. "
        "NEVER add new sentences, answers, guesses, or extra explanations. Output ONLY the cleaned transcript."
    )
    user_prompt = f"Source hint: {source_lang or 'auto'}\nRaw transcript: {raw_text}"
    try:
        cleaned, _ = await _run_chat_with_fallback(
            messages=[
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
            ],
            is_vision=False,
            temperature=0.0,
            max_tokens=300,
        )
        # Guard against model refusing or over-expanding
        if len(cleaned) > max(120, len(raw_text) * 2 + 40):
            return raw_text.strip()
        return cleaned.strip()
    except Exception:
        return raw_text.strip()


async def _translate_text_strict(text: str, target_lang: str, source_lang: Optional[str] = None) -> str:
    if not text.strip():
        return ""
    target_label = _lang_label(target_lang)
    source_label = _lang_label(source_lang) if source_lang and source_lang != "auto" else "detected language"
    sys_prompt = (
        f"You are a professional translator. Translate the input from {source_label} completely into {target_label}. "
        f"Every single sentence and phrase MUST be rendered in {target_label}. "
        f"Do NOT leave untranslated sentences in the source language unless it is a proper name/brand. "
        f"Do NOT add commentary, notes, or prefixes. Output ONLY the translated text."
    )
    reply, _ = await _run_chat_with_fallback(
        messages=[
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": text.strip()},
        ],
        is_vision=False,
        temperature=0.2,
        max_tokens=1200,
    )
    return reply.strip()


async def _translate_image_full(
    image_data_url: str,
    target_lang: str,
    user_note: Optional[str] = None,
) -> str:
    """Translate ALL visible text and describe visual content completely in target_lang."""
    target_label = _lang_label(target_lang)
    instruction = (
        f"Analyze this image and translate EVERY visible word, label, caption, and text inside the image completely into {target_label}. "
        f"Also describe key visual details in {target_label}. "
        f"CRITICAL RULE: Write the ENTIRE output in {target_label} only. Do NOT leave chunks in the original language mixed half-and-half. "
        f"Format cleanly with:\n"
        f"1) Full Translation ({target_label})\n"
        f"2) Visual Summary ({target_label})"
    )
    if user_note and user_note.strip():
        instruction += f"\nAdditional user instruction: {user_note.strip()}"

    messages: List[Dict[str, Any]] = [
        {
            "role": "system",
            "content": (
                f"You are an exact multimodal translator. Your entire response MUST be written in {target_label}."
            ),
        },
        {
            "role": "user",
            "content": [
                {"type": "text", "text": instruction},
                {"type": "image_url", "image_url": {"url": image_data_url}},
            ],
        },
    ]
    reply, _ = await _run_chat_with_fallback(
        messages=messages,
        is_vision=True,
        temperature=0.2,
        max_tokens=1400,
    )
    return reply.strip()


def _extract_audio_from_video_bytes(video_bytes: bytes, suffix: str = ".mp4") -> Optional[bytes]:
    """Extract mono 16kHz WAV audio from video using ffmpeg if available."""
    with tempfile.TemporaryDirectory() as tmpdir:
        in_path = os.path.join(tmpdir, f"input{suffix if suffix.startswith('.') else '.mp4'}")
        out_path = os.path.join(tmpdir, "audio.wav")
        with open(in_path, "wb") as f:
            f.write(video_bytes)

        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            in_path,
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-f",
            "wav",
            out_path,
        ]
        try:
            proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=35)
            if proc.returncode == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 500:
                with open(out_path, "rb") as af:
                    return af.read()
        except Exception:
            return None
    return None


@app.get("/")
async def root() -> Dict[str, Any]:
    return {
        "status": "ok",
        "service": "Chat-Core",
        "version": "2.0.0",
        "endpoints": ["/health", "/chat", "/transcribe", "/tts", "/translate-video", "/rooms/create", "/ws/{room_code}"],
    }


@app.api_route("/health", methods=["GET", "HEAD"])
async def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "groq_keys_count": len(GROQ_KEYS),
        "openrouter_keys_count": len(OPENROUTER_KEYS),
        "livekit_configured": bool(LIVEKIT_API_KEY and LIVEKIT_API_SECRET),
        "oxen_configured": bool(OXEN_API_KEY),
    }


@app.post("/chat")
async def chat_endpoint(payload: Dict[str, Any]) -> JSONResponse:
    session_id = str(payload.get("session_id") or payload.get("sessionId") or "default")
    mode = str(payload.get("mode") or "chat").lower()
    target_lang = str(payload.get("target_lang") or payload.get("targetLang") or "").strip()
    source_lang = str(payload.get("source_lang") or payload.get("sourceLang") or "auto").strip()
    user_msg = payload.get("message") or payload.get("prompt") or payload.get("text")
    image_url = payload.get("image_url") or payload.get("image")

    history = SESSIONS.get(session_id, [])
    incoming_msgs = _normalize_messages(payload.get("messages"), user_message=user_msg)

    if image_url and isinstance(image_url, str) and image_url.strip():
        img_str = image_url.strip()
        if not img_str.startswith("data:image/") and not img_str.startswith("http"):
            img_str = f"data:image/jpeg;base64,{img_str}"
        prompt_txt = str(user_msg or f"Translate and explain this image in {_lang_label(target_lang or 'ar')}.").strip()
        incoming_msgs.append({
            "role": "user",
            "content": [
                {"type": "text", "text": prompt_txt},
                {"type": "image_url", "image_url": {"url": img_str}},
            ],
        })

    if not incoming_msgs:
        raise HTTPException(status_code=400, detail="No message or image provided")

    is_vision = _has_image(incoming_msgs)

    # Dedicated full-image translation path when image + target_lang or translate mode is requested
    if is_vision and (target_lang or mode in ("translate", "image_translate", "face_to_face")):
        img_data = ""
        note_txt = ""
        for m in reversed(incoming_msgs):
            c = m.get("content")
            if isinstance(c, list):
                for part in c:
                    if isinstance(part, dict) and part.get("type") == "image_url" and not img_data:
                        img_data = ((part.get("image_url") or {}).get("url") or "").strip()
                    elif isinstance(part, dict) and part.get("type") == "text" and not note_txt:
                        note_txt = (part.get("text") or "").strip()
                if img_data:
                    break
        if img_data:
            translated_img = await _translate_image_full(
                image_data_url=img_data,
                target_lang=target_lang or "ar",
                user_note=note_txt,
            )
            return JSONResponse({
                "reply": translated_img,
                "response": translated_img,
                "translated_text": translated_img,
                "model": "vision-full-translator",
                "session_id": session_id,
            })

    # Dedicated text translation path
    if not is_vision and mode == "translate" and target_lang:
        last_user_text = ""
        for m in reversed(incoming_msgs):
            if m.get("role") == "user" and isinstance(m.get("content"), str):
                last_user_text = m["content"]
                break
        translated = await _translate_text_strict(last_user_text, target_lang=target_lang, source_lang=source_lang)
        return JSONResponse({
            "reply": translated,
            "response": translated,
            "translated_text": translated,
            "model": "strict-translator",
            "session_id": session_id,
        })

    system_parts = [
        "You are Chat-Core, a fast, accurate multilingual assistant and conversational translator.",
        "Support Arabic (including Tunisian/Maghrebi dialect), French, and English naturally.",
        "Be clear, concise, and helpful.",
    ]
    if target_lang:
        system_parts.append(f"When translating or replying in translation mode, write fully in {_lang_label(target_lang)}.")

    final_messages: List[Dict[str, Any]] = [{"role": "system", "content": " ".join(system_parts)}]
    if not is_vision and history:
        final_messages.extend(history[-8:])
    final_messages.extend(incoming_msgs)

    reply_text, used_model = await _run_chat_with_fallback(
        messages=final_messages,
        is_vision=is_vision,
        temperature=0.3,
        max_tokens=1000,
    )

    if not is_vision:
        safe_history = _strip_images_from_messages(history + incoming_msgs + [{"role": "assistant", "content": reply_text}])
        SESSIONS[session_id] = safe_history[-14:]

    return JSONResponse({
        "reply": reply_text,
        "response": reply_text,
        "model": used_model,
        "session_id": session_id,
    })


@app.post("/transcribe")
async def transcribe_endpoint(
    file: UploadFile = File(...),
    language: Optional[str] = Form(default=None),
    target_lang: Optional[str] = Form(default=None),
    polish: Optional[str] = Form(default="true"),
    translate: Optional[str] = Form(default="false"),
) -> JSONResponse:
    audio_bytes = await file.read()
    if not audio_bytes or len(audio_bytes) < 1200:
        return JSONResponse({
            "text": "",
            "transcript": "",
            "translated_text": "",
            "ignored_noise": True,
        })

    raw_text = await _whisper_transcribe_bytes(
        audio_bytes=audio_bytes,
        filename=file.filename or "recording.webm",
        language=language,
    )

    if _is_likely_hallucination_or_noise(raw_text, len(audio_bytes)):
        return JSONResponse({
            "text": "",
            "transcript": "",
            "translated_text": "",
            "ignored_noise": True,
        })

    final_transcript = raw_text.strip()
    should_polish = str(polish).lower() in ("1", "true", "yes", "on")
    if should_polish:
        final_transcript = await _faithful_polish_transcript(final_transcript, source_lang=language)

    translated_out = ""
    should_translate = str(translate).lower() in ("1", "true", "yes", "on") or bool(target_lang)
    if should_translate and target_lang and final_transcript:
        translated_out = await _translate_text_strict(
            final_transcript,
            target_lang=target_lang,
            source_lang=language,
        )

    return JSONResponse({
        "text": final_transcript,
        "transcript": final_transcript,
        "raw_text": raw_text,
        "translated_text": translated_out,
        "ignored_noise": False,
    })


@app.post("/tts")
async def tts_endpoint(payload: Dict[str, Any]) -> Response:
    text = str(payload.get("text") or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text is required for TTS")

    # Limit runaway text length for fast synthesis
    text = text[:1800]
    lang = str(payload.get("lang") or payload.get("language") or "ar")
    gender = str(payload.get("gender") or payload.get("voice_gender") or "woman")
    explicit_voice = str(payload.get("voice") or "").strip()
    voice = explicit_voice if explicit_voice else _resolve_voice(lang=lang, gender=gender)

    try:
        communicate = edge_tts.Communicate(text=text, voice=voice)
        audio_buffer = io.BytesIO()
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio":
                audio_buffer.write(chunk["data"])
        audio_bytes = audio_buffer.getvalue()
        if not audio_bytes:
            raise RuntimeError("Empty TTS output")
        return Response(content=audio_bytes, media_type="audio/mpeg")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"TTS generation error: {exc}")


@app.post("/translate-video")
async def translate_video_endpoint(
    file: UploadFile = File(...),
    target_lang: str = Form(default="ar"),
    source_lang: Optional[str] = Form(default=None),
) -> JSONResponse:
    video_bytes = await file.read()
    if not video_bytes:
        raise HTTPException(status_code=400, detail="Empty video file")

    # Guard size on free/standard Render containers (~35MB limit)
    if len(video_bytes) > 35 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Video file is too large for server processing (max 35MB)")

    filename = file.filename or "video.mp4"
    ext = os.path.splitext(filename)[1] or ".mp4"
    extracted_wav = _extract_audio_from_video_bytes(video_bytes, suffix=ext)

    audio_to_transcribe = extracted_wav if extracted_wav else video_bytes
    audio_name = "extracted.wav" if extracted_wav else filename

    transcript = await _whisper_transcribe_bytes(
        audio_bytes=audio_to_transcribe,
        filename=audio_name,
        language=source_lang,
    )

    if not transcript or _is_likely_hallucination_or_noise(transcript, len(audio_to_transcribe)):
        return JSONResponse({
            "transcript": "",
            "translated_text": "",
            "warning": "No clear speech detected in video audio track.",
        })

    cleaned_transcript = await _faithful_polish_transcript(transcript, source_lang=source_lang)
    translated_text = await _translate_text_strict(
        cleaned_transcript,
        target_lang=target_lang,
        source_lang=source_lang,
    )

    return JSONResponse({
        "transcript": cleaned_transcript,
        "translated_text": translated_text,
        "target_lang": target_lang,
    })


@app.post("/rooms/create")
async def create_room(payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    body = payload or {}
    code = str(body.get("room_code") or uuid.uuid4().hex[:6]).upper()
    ROOMS.setdefault(code, {})
    return {"room_code": code, "status": "created"}


@app.websocket("/ws/{room_code}")
async def websocket_room(websocket: WebSocket, room_code: str) -> None:
    await websocket.accept()
    code = room_code.upper()
    ROOMS.setdefault(code, {})
    peer_id = uuid.uuid4().hex[:8]
    ROOMS[code][peer_id] = websocket

    try:
        while True:
            raw_data = await websocket.receive_text()
            try:
                msg = json.loads(raw_data)
            except Exception:
                msg = {"type": "chat", "text": raw_data}

            msg["sender_id"] = peer_id

            # If message requests server-side translation before broadcasting
            if msg.get("type") == "translate-msg" and msg.get("text"):
                t_lang = str(msg.get("target_lang") or "en")
                s_lang = str(msg.get("source_lang") or "auto")
                try:
                    translated = await _translate_text_strict(str(msg["text"]), target_lang=t_lang, source_lang=s_lang)
                    msg["translated_text"] = translated
                except Exception as exc:
                    msg["translation_error"] = str(exc)

            dead_peers: List[str] = []
            for pid, conn in ROOMS.get(code, {}).items():
                if pid == peer_id:
                    continue
                try:
                    await conn.send_text(json.dumps(msg))
                except Exception:
                    dead_peers.append(pid)

            for dp in dead_peers:
                ROOMS.get(code, {}).pop(dp, None)

    except WebSocketDisconnect:
        pass
    finally:
        ROOMS.get(code, {}).pop(peer_id, None)
        if not ROOMS.get(code):
            ROOMS.pop(code, None)
