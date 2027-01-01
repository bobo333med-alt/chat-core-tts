import os
import time
import asyncio
import secrets
import logging
import tempfile
import hashlib
from contextlib import asynccontextmanager
from typing import List, Optional, Dict, Tuple

import edge_tts
import httpx
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel
from openai import AsyncOpenAI
from livekit import api

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("chat-core")

LIVEKIT_URL = os.environ.get("LIVEKIT_URL", "wss://chat-core-ozzy0gzk.livekit.cloud")
LIVEKIT_API_KEY = os.environ.get("LIVEKIT_API_KEY", "")
LIVEKIT_API_SECRET = os.environ.get("LIVEKIT_API_SECRET", "")

_OPENROUTER_ENV = os.environ.get("OPENROUTER_API_KEYS", "").strip() or os.environ.get("OPENROUTER_API_KEY", "").strip()
OPENROUTER_API_KEYS = [k.strip() for k in _OPENROUTER_ENV.split(",") if k.strip()]
OPENROUTER_BASE = "https://openrouter.ai/api/v1"
OPENROUTER_CHAT_MODELS = ["openai/gpt-oss-120b", "qwen/qwen-2.5-72b-instruct"]

_GROQ_ENV = os.environ.get("GROQ_API_KEYS", "").strip() or os.environ.get("GROQ_API_KEY", "").strip()
GROQ_KEYS = [k.strip() for k in _GROQ_ENV.split(",") if k.strip()]
GROQ_BASE = "https://api.groq.com/openai/v1"
GROQ_WHISPER_MODEL = "whisper-large-v3"

SMART_TRANSLATION_API_URL = os.environ.get(
    "SMART_TRANSLATION_API_URL", "https://smart-translation-api.onrender.com"
).strip().rstrip("/")
SMART_TRANSLATION_API_KEY = os.environ.get("SMART_TRANSLATION_API_KEY", "").strip()
# الأسماء الصحيحة الحالية (llama القديمة أُوقفت في 2026)
GROQ_CHAT_MODELS = ["openai/gpt-oss-20b", "openai/gpt-oss-120b"]

class RoomManager:
    def __init__(self):
        self.rooms = {}
        self.lock = asyncio.Lock()

    def _new_code(self):
        alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
        return "".join(secrets.choice(alphabet) for _ in range(6))

    async def create_room(self):
        async with self.lock:
            code = self._new_code()
            while code in self.rooms:
                code = self._new_code()
            self.rooms[code] = {"created_at": time.time(), "users": {}, "history": []}
            return code

    async def join(self, code, ws, name, lang):
        async with self.lock:
            if code not in self.rooms:
                self.rooms[code] = {"created_at": time.time(), "users": {}, "history": []}
            if len(self.rooms[code]["users"]) >= 50:
                return False
            self.rooms[code]["users"][ws] = {"name": name, "lang": lang}
            return True

    async def update_user_lang(self, code, ws, new_lang):
        async with self.lock:
            if code in self.rooms and ws in self.rooms[code]["users"]:
                self.rooms[code]["users"][ws]["lang"] = new_lang

    async def leave(self, code, ws):
        async with self.lock:
            if code in self.rooms and ws in self.rooms[code]["users"]:
                del self.rooms[code]["users"][ws]
                if not self.rooms[code]["users"]:
                    del self.rooms[code]

    async def get_ws_users(self, code):
        async with self.lock:
            if code not in self.rooms:
                return {}
            return dict(self.rooms[code]["users"])

    async def get_users_list(self, code):
        async with self.lock:
            if code not in self.rooms:
                return []
            return [{"name": u["name"], "lang": u["lang"]} for u in self.rooms[code]["users"].values()]

    async def get_history(self, code):
        async with self.lock:
            if code not in self.rooms:
                return []
            return list(self.rooms[code]["history"])

    async def add_history(self, code, entry):
        async with self.lock:
            if code in self.rooms:
                self.rooms[code]["history"].append(entry)
                self.rooms[code]["history"] = self.rooms[code]["history"][-20:]

    async def broadcast(self, code, message, exclude=None):
        users = await self.get_ws_users(code)
        for ws in users:
            if ws == exclude:
                continue
            try:
                await ws.send_json(message)
            except Exception:
                pass

room_manager = RoomManager()

@asynccontextmanager
async def lifespan(app):
    if not LIVEKIT_API_KEY or not LIVEKIT_API_SECRET:
        logger.error("⚠️ LiveKit keys missing!")
    if not OPENROUTER_API_KEYS:
        logger.warning("⚠️ OPENROUTER_API_KEYS empty! Will use Groq only.")
    else:
        logger.info(f"✅ {len(OPENROUTER_API_KEYS)} OpenRouter key(s) loaded.")
    if not GROQ_KEYS:
        logger.error("⚠️ GROQ_API_KEYS empty! Primary Whisper provider unavailable.")
    else:
        logger.info(f"✅ {len(GROQ_KEYS)} Groq key(s) loaded.")
    if os.environ.get("DEEPGRAM_API_KEY", "").strip():
        logger.info("✅ Deepgram quota fallback configured.")
    else:
        logger.warning("⚠️ DEEPGRAM_API_KEY missing; no STT quota fallback.")
    if SMART_TRANSLATION_API_KEY:
        logger.info("✅ Smart Translation API configured.")
    else:
        logger.warning("⚠️ SMART_TRANSLATION_API_KEY missing; translation will use existing providers.")
    yield

app = FastAPI(title="Chat-Core API", version="21.6", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

_sessions: Dict[str, dict] = {}
SESSION_MAX_MSGS = 16
_api_key_idx = {"i": 0}

def append_session(sid, user_text, reply):
    if not sid: return
    entry = _sessions.get(sid, {"msgs": []})
    entry["msgs"].append({"role": "user", "content": (user_text or "")[:1000]})
    entry["msgs"].append({"role": "assistant", "content": (reply or "")[:2000]})
    entry["msgs"] = entry["msgs"][-SESSION_MAX_MSGS:]
    _sessions[sid] = entry

def get_session(sid, last_n=6):
    if not sid: return []
    entry = _sessions.get(sid)
    if not entry: return []
    return entry["msgs"][-last_n:]

class ChatRequest(BaseModel):
    messages: List[dict]
    is_vision: bool = False
    is_translation: bool = False
    session_id: Optional[str] = None

class MeetingTokenRequest(BaseModel):
    room_name: str
    participant_name: str

class TTSRequest(BaseModel):
    text: str
    lang: str = "ar"
    voice: str = "woman"
    session_id: Optional[str] = None

def get_next_key(keys_list):
    if not keys_list: raise HTTPException(503, detail="No API keys available.")
    k = keys_list[_api_key_idx["i"] % len(keys_list)]
    _api_key_idx["i"] += 1
    return k

async def call_llm(messages, temperature=0.7, max_tokens=2000, timeout=30.0):
    errors = []

    # 1. OpenRouter أولاً
    if OPENROUTER_API_KEYS:
        for model in OPENROUTER_CHAT_MODELS:
            key = get_next_key(OPENROUTER_API_KEYS)
            client = AsyncOpenAI(
                base_url=OPENROUTER_BASE,
                api_key=key,
                timeout=timeout,
                default_headers={
                    "HTTP-Referer": "https://chat-core-tts.onrender.com",
                    "X-Title": "Chat-Core"
                }
            )
            try:
                r = await client.chat.completions.create(model=model, messages=messages, temperature=temperature, max_tokens=max_tokens)
                return r.choices[0].message.content
            except Exception as e:
                errors.append(f"OpenRouter[{model}]: {e}")
                if "429" in str(e) or "rate_limit" in str(e): await asyncio.sleep(0.8)
                continue

    # 2. Fallback Groq (أسماء صحيحة حالية)
    if GROQ_KEYS:
        for model in GROQ_CHAT_MODELS:
            key = get_next_key(GROQ_KEYS)
            client = AsyncOpenAI(base_url=GROQ_BASE, api_key=key, timeout=timeout)
            try:
                r = await client.chat.completions.create(model=model, messages=messages, temperature=temperature, max_tokens=max_tokens)
                return r.choices[0].message.content
            except Exception as e:
                errors.append(f"Groq[{model}]: {e}")
                if "429" in str(e) or "rate_limit" in str(e): await asyncio.sleep(0.8)
                continue

    raise HTTPException(503, detail="LLM Error: " + " | ".join(errors))

async def smart_chat(messages, is_vision, temperature, max_tokens):
    if is_vision:
        errors = []
        for key in OPENROUTER_API_KEYS:
            client = AsyncOpenAI(base_url=OPENROUTER_BASE, api_key=key, timeout=60.0)
            try:
                response = await client.chat.completions.create(model="google/gemini-2.5-flash", messages=messages, temperature=0.1, max_tokens=max_tokens)
                return response.choices[0].message.content or ""
            except Exception as error:
                errors.append("OpenRouter: " + str(error)[:180])
        for key in GROQ_KEYS:
            client = AsyncOpenAI(base_url=GROQ_BASE, api_key=key, timeout=60.0)
            try:
                response = await client.chat.completions.create(model="qwen/qwen3.8-27b", messages=messages, temperature=0.1, max_tokens=max_tokens)
                return response.choices[0].message.content or ""
            except Exception as error:
                errors.append("Groq Vision: " + str(error)[:180])
        if not OPENROUTER_API_KEYS and not GROQ_KEYS:
            raise HTTPException(503, detail="لا يوجد مفتاح متاح لخدمة تحليل الصور على الخادم.")
        raise HTTPException(503, detail="تعذر تحليل الصورة عبر خدمات الرؤية: " + " | ".join(errors))
    return await call_llm(messages, temperature, max_tokens)

LANG_NAMES = {"ar": "Arabic", "fr": "French", "en": "English", "de": "German", "tr": "Turkish", "it": "Italian", "zh": "Chinese", "ru": "Russian", "es": "Spanish", "pt": "Portuguese", "nl": "Dutch", "no": "Norwegian"}

_trans_cache: Dict[str, Tuple[str, float]] = {}
CACHE_TTL = 3600

def _cache_key(text: str, src: str, tgt: str) -> str:
    return f"{src}:{tgt}:{hashlib.sha1(text.encode('utf-8')).hexdigest()}"

async def _smart_translation_request(text: str, src_lang: str, tgt_lang: str) -> Optional[str]:
    """Use the separately hosted Smart Translation API when its client key is configured."""
    if not SMART_TRANSLATION_API_KEY:
        return None
    endpoint = f"{SMART_TRANSLATION_API_URL}/v1/translate/text"
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(25.0, connect=8.0)) as client:
            response = await client.post(
                endpoint,
                json={
                    "text": text,
                    "source_lang": src_lang,
                    "target_lang": tgt_lang,
                    "with_audio": False,
                },
                headers={"X-API-Key": SMART_TRANSLATION_API_KEY},
            )
        if response.status_code >= 400:
            # Do not log response headers or credentials. Fall back to existing providers.
            logger.warning("Smart Translation API returned HTTP %s; using existing translation fallback", response.status_code)
            return None
        payload = response.json()
        translated = (payload.get("translated_text") or "").strip()
        if translated:
            return translated
        logger.warning("Smart Translation API returned an empty translation; using existing translation fallback")
        return None
    except (httpx.HTTPError, ValueError) as error:
        logger.warning("Smart Translation API request failed (%s); using existing translation fallback", type(error).__name__)
        return None


async def translate_text(text: str, src_lang: str, tgt_lang: str) -> str:
    if not text or not text.strip() or src_lang == tgt_lang: return text
    k = _cache_key(text, src_lang, tgt_lang)
    item = _trans_cache.get(k)
    if item and time.time() - item[1] < CACHE_TTL: return item[0]

    # Smart Translation API is preferred when configured; existing LLM providers remain fallback.
    smart_result = await _smart_translation_request(text, src_lang, tgt_lang)
    if smart_result:
        _trans_cache[k] = (smart_result, time.time())
        return smart_result

    try:
        result = await call_llm(
            messages=[
                {"role": "system", "content": f"Translate from {LANG_NAMES.get(src_lang, src_lang)} to {LANG_NAMES.get(tgt_lang, tgt_lang)}. Output ONLY the translation."},
                {"role": "user", "content": text},
            ],
            temperature=0.0, max_tokens=800, timeout=20.0
        )
        out = (result or "").strip().strip('"').strip("'")
        if out:
            _trans_cache[k] = (out, time.time())
            return out
        return text
    except Exception:
        return text

HALLUCINATION_BLACKLIST = [
    "كلمات شائعة", "شائعة تشير", "تخيلها", "ترمزية", "شائعة بالعربية",
    "الموضوعات في الوصف", "اشتركوا في القناة", "شكراً لكم", "شكرا لكم",
    "Thank you for watching", "Subscribe to", "Amara.org", "ترجمة"
]

def _is_groq_daily_quota_error(error: Exception) -> bool:
    """Only switch providers when Groq explicitly reports a daily quota/RPD exhaustion."""
    status = getattr(error, "status_code", None)
    if status is None:
        status = getattr(getattr(error, "response", None), "status_code", None)
    if status != 429:
        return False
    message = str(error).lower()
    daily_markers = ("requests per day", "request per day", "rpd", "daily limit", "daily quota", "quota exceeded", "used 100")
    return any(marker in message for marker in daily_markers)


def _audio_content_type(temp_path: str) -> str:
    ext = os.path.splitext(temp_path)[1].lower()
    return {
        ".wav": "audio/wav",
        ".mp3": "audio/mpeg",
        ".mpeg": "audio/mpeg",
        ".mp4": "audio/mp4",
        ".m4a": "audio/mp4",
        ".webm": "audio/webm",
        ".ogg": "audio/ogg",
        ".oga": "audio/ogg",
        ".flac": "audio/flac",
        ".aac": "audio/aac",
    }.get(ext, "application/octet-stream")


async def _run_deepgram_verbose(temp_path: str, language: str) -> dict:
    deepgram_key = os.environ.get("DEEPGRAM_API_KEY", "").strip()
    if not deepgram_key:
        raise HTTPException(
            status_code=503,
            detail="انتهت الحصة اليومية لـ Groq، ومفتاح Deepgram غير مضبوط على الخادم."
        )

    params = {
        "model": "nova-3",
        "language": "multi",
        "smart_format": "true",
        "punctuate": "true",
    }
    # Hint the multilingual model with the selected source language when available.
    if language:
        params["language_hint"] = language

    with open(temp_path, "rb") as audio_file:
        audio_data = audio_file.read()

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(90.0, connect=15.0)) as client:
            response = await client.post(
                "https://api.deepgram.com/v1/listen",
                params=params,
                content=audio_data,
                headers={
                    "Authorization": f"Token {deepgram_key}",
                    "Content-Type": _audio_content_type(temp_path),
                },
            )
        if response.status_code >= 400:
            # Never include request headers or credentials in logs/errors.
            logger.warning("Deepgram transcription failed with HTTP %s", response.status_code)
            raise HTTPException(
                status_code=503,
                detail=f"تعذر التعرف على الصوت عبر Deepgram (HTTP {response.status_code})."
            )
        payload = response.json()
        channel = payload.get("results", {}).get("channels", [{}])[0]
        alternative = channel.get("alternatives", [{}])[0]
        transcript = (alternative.get("transcript") or "").strip()
        languages = alternative.get("languages") or []
        detected = (
            (languages[0] if languages else None)
            or channel.get("detected_language")
            or language
            or "ar"
        )
        return {
            "text": transcript,
            "language": detected,
            "no_speech_prob": 0.0,
            "provider": "deepgram",
        }
    except HTTPException:
        raise
    except httpx.TimeoutException:
        logger.warning("Deepgram transcription timed out")
        raise HTTPException(status_code=504, detail="انتهت مهلة التعرف على الصوت عبر Deepgram.")
    except httpx.HTTPError:
        logger.exception("Deepgram network request failed")
        raise HTTPException(status_code=503, detail="تعذر الاتصال بخدمة Deepgram.")


async def _run_whisper_verbose(temp_path: str, language: str) -> dict:
    if not GROQ_KEYS:
        # Groq remains the primary provider; Deepgram is only a quota fallback.
        raise HTTPException(status_code=503, detail="Groq keys required for primary audio transcription.")
    key = get_next_key(GROQ_KEYS)
    client = AsyncOpenAI(base_url=GROQ_BASE, api_key=key, timeout=120.0)
    try:
        with open(temp_path, "rb") as af:
            kwargs = {"model": GROQ_WHISPER_MODEL, "file": af, "temperature": 0.0, "response_format": "verbose_json"}
            if language and language in LANG_NAMES:
                kwargs["language"] = language
            resp = await client.audio.transcriptions.create(**kwargs)
        result = resp.model_dump() if hasattr(resp, "model_dump") else dict(resp)
        result["provider"] = "groq"
        return result
    except Exception as error:
        if not _is_groq_daily_quota_error(error):
            raise
        if not os.environ.get("DEEPGRAM_API_KEY", "").strip():
            logger.warning("Groq daily transcription quota exhausted; Deepgram fallback is not configured")
            raise HTTPException(
                status_code=503,
                detail="انتهت الحصة اليومية لـ Groq. خدمة Deepgram الاحتياطية غير مفعّلة."
            )
        logger.warning("Groq daily transcription quota exhausted; switching this request to Deepgram")
        return await _run_deepgram_verbose(temp_path, language)

def _should_reject(result: dict, duration_ms: int) -> Tuple[bool, str]:
    text = (result.get("text") or "").strip()
    if not text or len(text) < 2: return True, "empty"
    if duration_ms and duration_ms < 400: return True, "too_short"
    for bad_word in HALLUCINATION_BLACKLIST:
        if bad_word in text: return True, "hallucination"
    no_speech = float(result.get("no_speech_prob") or 0.0)
    if no_speech > 0.6: return True, "no_speech"
    return False, "ok"

TTS_VOICES = {
    "ar": {"man": "ar-SA-HamedNeural", "woman": "ar-SA-ZariyahNeural", "girl": "ar-EG-SalmaNeural", "child": "ar-EG-SalmaNeural"},
    "fr": {"man": "fr-FR-HenriNeural", "woman": "fr-FR-DeniseNeural", "girl": "fr-FR-EloiseNeural", "child": "fr-FR-EloiseNeural"},
    "en": {"man": "en-US-GuyNeural", "woman": "en-US-JennyNeural", "girl": "en-US-AriaNeural", "child": "en-US-AnaNeural"},
    "de": {"man": "de-DE-ConradNeural", "woman": "de-DE-KatjaNeural", "girl": "de-DE-AmelieNeural", "child": "de-DE-AmelieNeural"},
    "tr": {"man": "tr-TR-AhmetNeural", "woman": "tr-TR-EmelNeural", "girl": "tr-TR-EmelNeural", "child": "tr-TR-EmelNeural"},
    "it": {"man": "it-IT-DiegoNeural", "woman": "it-IT-ElsaNeural", "girl": "it-IT-IsabellaNeural", "child": "it-IT-IsabellaNeural"},
    "zh": {"man": "zh-CN-YunxiNeural", "woman": "zh-CN-XiaoxiaoNeural", "girl": "zh-CN-XiaoyiNeural", "child": "zh-CN-XiaoyiNeural"},
    "ru": {"man": "ru-RU-DmitryNeural", "woman": "ru-RU-SvetlanaNeural", "girl": "ru-RU-DariyaNeural", "child": "ru-RU-DariyaNeural"},
    "es": {"man": "es-ES-AlvaroNeural", "woman": "es-ES-ElviraNeural", "girl": "es-ES-LuciaNeural", "child": "es-ES-LuciaNeural"},
    "pt": {"man": "pt-PT-DuarteNeural", "woman": "pt-PT-RaquelNeural", "girl": "pt-PT-RaquelNeural", "child": "pt-PT-RaquelNeural"},
    "nl": {"man": "nl-NL-MaartenNeural", "woman": "nl-NL-ColetteNeural", "girl": "nl-NL-ColetteNeural", "child": "nl-NL-ColetteNeural"},
    "no": {"man": "nb-NO-FinnNeural", "woman": "nb-NO-PernilleNeural", "girl": "nb-NO-PernilleNeural", "child": "nb-NO-PernilleNeural"},
}

def _pick_voice(lang: str, voice: str) -> Tuple[str, str, str]:
    table = TTS_VOICES.get((lang or "ar").lower()) or TTS_VOICES["en"]
    name = table.get((voice or "woman").lower()) or table["woman"]
    return name, "+0%", "+0Hz"

async def synthesize_tts(text: str, lang: str, voice: str) -> bytes:
    name, rate, pitch = _pick_voice(lang, voice)
    buf = bytearray()
    communicate = edge_tts.Communicate(text, name, rate=rate, pitch=pitch)
    async for chunk in communicate.stream():
        if chunk.get("type") == "audio": buf.extend(chunk["data"])
    return bytes(buf)

@app.get("/health")
async def health():
    return {
        "ok": True,
        "openrouter_keys": len(OPENROUTER_API_KEYS),
        "groq_keys": len(GROQ_KEYS),
        "deepgram_fallback_configured": bool(os.environ.get("DEEPGRAM_API_KEY", "").strip()),
        "smart_translation_configured": bool(SMART_TRANSLATION_API_KEY),
    }

@app.post("/rooms/create")
async def create_room_endpoint():
    return {"code": await room_manager.create_room()}

@app.post("/get-token")
async def get_token_endpoint(req: MeetingTokenRequest):
    if not LIVEKIT_API_KEY: raise HTTPException(500, detail="LiveKit keys missing")
    uid = f"{req.participant_name}#{secrets.token_hex(3)}"
    token = api.AccessToken(LIVEKIT_API_KEY, LIVEKIT_API_SECRET).with_identity(uid).with_name(req.participant_name).with_grants(api.VideoGrants(room_join=True, room=req.room_name, can_publish=True, can_subscribe=True))
    return {"token": token.to_jwt(), "url": LIVEKIT_URL}

@app.post("/chat")
async def chat_endpoint(req: ChatRequest):
    if not req.messages: raise HTTPException(400, detail="messages فارغة")
    messages = req.messages
    if req.session_id and not req.is_translation:
        ctx = get_session(req.session_id)
        if ctx and messages[0].get("role") == "system": messages = [messages[0]] + ctx + messages[1:]
    reply = await smart_chat(messages, req.is_vision, 0.0 if req.is_translation else 0.7, 800 if req.is_translation else 2000)
    if req.session_id and not req.is_translation:
        last_user = next((m.get("content") for m in reversed(messages) if m.get("role") == "user"), "")
        append_session(req.session_id, last_user if isinstance(last_user, str) else "[media]", reply)
    return {"reply": reply}

@app.post("/tts")
async def tts_endpoint(req: TTSRequest):
    text = (req.text or "").strip()
    if not text: raise HTTPException(400, detail="text فارغ")
    try:
        audio = await synthesize_tts(text[:4000], req.lang, req.voice)
        return Response(content=audio, media_type="audio/mpeg", headers={"Cache-Control": "public, max-age=3600"})
    except Exception as e: raise HTTPException(503, detail=f"TTS Error: {e}")

@app.post("/transcribe")
async def transcribe_endpoint(file: UploadFile = File(...), target_lang: str = Form("ar"), language: str = Form(""), duration_ms: int = Form(0)):
    contents = await file.read()
    if len(contents) < 256: return {"original": "", "translated": "", "reason": "too_small"}
    suffix = os.path.splitext(file.filename or "")[1] or ".webm"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        temp_path = tmp.name; tmp.write(contents)
    try:
        result = await _run_whisper_verbose(temp_path, language)
        reject, reason = _should_reject(result, duration_ms)
        if reject: return {"original": "", "translated": "", "reason": reason}
        original = (result.get("text") or "").strip()
        detected = (result.get("language") or language or "ar").strip().lower()
        language_aliases = {
            "arabic": "ar", "english": "en", "french": "fr", "german": "de",
            "turkish": "tr", "italian": "it", "chinese": "zh", "russian": "ru",
            "spanish": "es", "portuguese": "pt", "dutch": "nl", "norwegian": "no",
            "japanese": "ja", "korean": "ko", "hindi": "hi", "indonesian": "id",
            "ukrainian": "uk", "polish": "pl", "swedish": "sv", "danish": "da",
            "finnish": "fi", "greek": "el", "hebrew": "he", "persian": "fa",
            "urdu": "ur", "vietnamese": "vi", "thai": "th", "malay": "ms"
        }
        source_lang = language_aliases.get(detected, detected)
        translated = original
        if target_lang and target_lang != source_lang:
            translated = await translate_text(original, source_lang, target_lang)
        return {"original": original, "translated": translated, "source_lang": source_lang, "reason": "ok"}
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Unexpected transcription failure")
        raise HTTPException(503, detail="حدث خطأ أثناء تحويل الصوت إلى نص.")
    finally:
        if os.path.exists(temp_path): os.remove(temp_path)

@app.post("/extract-file")
async def extract_file_endpoint(file: UploadFile = File(...), target_lang: str = Form("ar"), source_lang: str = Form("")):
    contents = await file.read()
    if not contents: raise HTTPException(400, detail="الملف فارغ.")
    if len(contents) > 8 * 1024 * 1024: raise HTTPException(413, detail="الحد الأقصى لحجم الملف 8 ميغابايت.")
    filename = os.path.basename(file.filename or "document").lower()
    temp_path = None
    try:
        if filename.endswith((".txt", ".md", ".csv")):
            extracted = contents.decode("utf-8-sig", errors="replace")
        elif filename.endswith(".pdf"):
            from pypdf import PdfReader
            with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
                tmp.write(contents); temp_path = tmp.name
            extracted = "\n".join(page.extract_text() or "" for page in PdfReader(temp_path).pages)
        elif filename.endswith(".docx"):
            from docx import Document
            with tempfile.NamedTemporaryFile(delete=False, suffix=".docx") as tmp:
                tmp.write(contents); temp_path = tmp.name
            extracted = "\n".join(paragraph.text for paragraph in Document(temp_path).paragraphs)
        else:
            raise HTTPException(415, detail="الصيغ المدعومة: TXT وMD وCSV وPDF وDOCX.")
        extracted = extracted.strip()[:24000]
        if not extracted: raise HTTPException(422, detail="لم أتمكن من استخراج نص من الملف.")
        return {"filename": filename, "text": extracted, "characters": len(extracted)}
    except HTTPException:
        raise
    except Exception as error:
        logger.exception("Document extraction failed")
        raise HTTPException(422, detail="تعذر قراءة الملف. تأكد أنه ملف سليم وغير محمي بكلمة مرور.") from error
    finally:
        if temp_path and os.path.exists(temp_path): os.remove(temp_path)

@app.websocket("/ws/{room_code}")
async def ws_endpoint(websocket: WebSocket, room_code: str):
    room_code = room_code.upper().strip()
    await websocket.accept()
    joined, my_name, my_lang = False, "User", "ar"
    try:
        first = await asyncio.wait_for(websocket.receive_json(), timeout=10.0)
        if first.get("type") != "join": await websocket.close(); return
        my_name = (first.get("name") or "User")[:30]
        my_lang = first.get("lang", "ar")
        if not await room_manager.join(room_code, websocket, my_name, my_lang):
            await websocket.send_json({"type": "error", "message": "Room full"}); await websocket.close(); return
        joined = True
        await websocket.send_json({"type": "joined", "users": await room_manager.get_users_list(room_code), "history": await room_manager.get_history(room_code)})
        await room_manager.broadcast(room_code, {"type": "user_joined", "name": my_name}, exclude=websocket)
        while True:
            msg = await websocket.receive_json()
            mtype = msg.get("type")
            if mtype == "ping": await websocket.send_json({"type": "pong"})
            elif mtype == "change_lang":
                my_lang = msg.get("lang", "ar"); await room_manager.update_user_lang(room_code, websocket, my_lang)
            elif mtype in ["rtc-offer", "rtc-answer", "rtc-ice"]: await room_manager.broadcast(room_code, msg, exclude=websocket)
            elif mtype == "chat_media":
                media_data = msg.get("data") or ""
                media_type = msg.get("media_type") or "file"
                if media_type not in {"image", "video", "audio", "file"}:
                    await websocket.send_json({"type": "error", "message": "نوع الملف غير مدعوم"})
                    continue
                if not isinstance(media_data, str) or len(media_data) > 6 * 1024 * 1024 or not media_data.startswith("data:"):
                    await websocket.send_json({"type": "error", "message": "المرفق كبير جداً أو بصيغة غير صالحة"})
                    continue
                await room_manager.broadcast(room_code, {"type": "chat_media", "media_type": media_type, "file_name": os.path.basename(str(msg.get("file_name") or "attachment"))[:100], "data": media_data, "from_name": my_name, "from_lang": my_lang}, exclude=websocket)
            elif mtype == "message":
                text = (msg.get("text") or "").strip()[:2000]
                if not text: continue
                ws_users = await room_manager.get_ws_users(room_code)
                target_langs = set(u["lang"] for u in ws_users.values()) - {my_lang}
                translations: Dict[str, str] = {my_lang: text}
                for tgt in target_langs:
                    translations[tgt] = await translate_text(text, my_lang, tgt)
                await room_manager.add_history(room_code, {"from": my_name, "original": text, "from_lang": my_lang, "translations": translations})
                for ws, u in ws_users.items():
                    try: await ws.send_json({"type": "translated", "from_name": my_name, "from_lang": my_lang, "original": text, "translated": translations.get(u["lang"], text), "target_lang": u["lang"], "is_mine": (ws == websocket)})
                    except Exception: pass
    except (WebSocketDisconnect, asyncio.TimeoutError): pass
    finally:
        if joined:
            await room_manager.leave(room_code, websocket)
            await room_manager.broadcast(room_code, {"type": "user_left", "name": my_name})
