import os
import json
import uuid
import time
import asyncio
import logging
import tempfile
import subprocess
from typing import List, Optional, Dict, Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, JSONResponse
from pydantic import BaseModel
import httpx
import edge_tts

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("chat-core")

app = FastAPI(title="Chat-Core API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==========================================
# Keys & Models Configuration
# ==========================================
def _parse_keys_env(var_name: str) -> List[str]:
    raw = os.getenv(var_name, "") or ""
    parts = [k.strip() for k in raw.replace("\n", ",").split(",")]
    return [k for k in parts if k]

GROQ_API_KEYS: List[str] = _parse_keys_env("GROQ_API_KEYS")
OPENROUTER_API_KEYS: List[str] = _parse_keys_env("OPENROUTER_API_KEYS")
OXEN_API_KEY: str = (os.getenv("OXEN_API_KEY", "") or "").strip()

_groq_key_idx = 0
_or_key_idx = 0

def next_groq_key() -> Optional[str]:
    global _groq_key_idx
    if not GROQ_API_KEYS:
        return None
    k = GROQ_API_KEYS[_groq_key_idx % len(GROQ_API_KEYS)]
    _groq_key_idx += 1
    return k

def next_or_key() -> Optional[str]:
    global _or_key_idx
    if not OPENROUTER_API_KEYS:
        return None
    k = OPENROUTER_API_KEYS[_or_key_idx % len(OPENROUTER_API_KEYS)]
    _or_key_idx += 1
    return k

GROQ_TEXT_MODELS = [
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
]

GROQ_WHISPER_MODELS = [
    "whisper-large-v3-turbo",
    "whisper-large-v3",
]

OPENROUTER_MODELS = [
    "meta-llama/llama-3.3-70b-instruct:free",
    "meta-llama/llama-3.1-8b-instruct:free",
]

# ==========================================
# Message Normalization Helper
# ==========================================
def normalize_chat_messages(messages: list) -> list:
    normalized = []
    for msg in messages or []:
        if not isinstance(msg, dict):
            continue
        role = str(msg.get("role") or "user")
        content = msg.get("content", "")
        if isinstance(content, list):
            parts = []
            for item in content:
                if isinstance(item, dict):
                    if item.get("text"):
                        parts.append(str(item["text"]))
                    elif item.get("type") == "image_url":
                        parts.append("[صورة مرفقة]")
                elif item is not None:
                    parts.append(str(item))
            text_content = "\n".join(p for p in parts if p).strip() or "[محتوى وسائط]"
        elif content is None:
            text_content = ""
        else:
            text_content = str(content)
        normalized.append({"role": role, "content": text_content})
    return normalized

# ==========================================
# Request Models
# ==========================================
class ChatRequest(BaseModel):
    messages: List[Dict[str, Any]]
    is_vision: Optional[bool] = False
    is_translation: Optional[bool] = False
    session_id: Optional[str] = None

class TTSRequest(BaseModel):
    text: str
    lang: Optional[str] = "ar"
    voice: Optional[str] = "woman"
    session_id: Optional[str] = None

# ==========================================
# LLM Callers (Groq -> OpenRouter Fallback)
# ==========================================
async def call_groq_chat(messages: List[Dict[str, Any]], temperature: float = 0.3) -> str:
    if not GROQ_API_KEYS:
        raise RuntimeError("No GROQ_API_KEYS configured")

    clean_msgs = normalize_chat_messages(messages)
    last_err = None

    for model in GROQ_TEXT_MODELS:
        for _ in range(len(GROQ_API_KEYS)):
            key = next_groq_key()
            if not key:
                break
            try:
                async with httpx.AsyncClient(timeout=45.0) as client:
                    resp = await client.post(
                        "https://api.groq.com/openai/v1/chat/completions",
                        headers={
                            "Authorization": f"Bearer {key}",
                            "Content-Type": "application/json",
                        },
                        json={
                            "model": model,
                            "messages": clean_msgs,
                            "temperature": temperature,
                        },
                    )
                if resp.status_code == 200:
                    data = resp.json()
                    content = (
                        data.get("choices", [{}])[0]
                        .get("message", {})
                        .get("content", "")
                    )
                    if content and str(content).strip():
                        return str(content).strip()
                else:
                    last_err = f"Groq ({model}) HTTP {resp.status_code}: {resp.text[:250]}"
                    logger.warning(last_err)
            except Exception as exc:
                last_err = f"Groq ({model}) error: {exc}"
                logger.warning(last_err)

    raise RuntimeError(last_err or "Groq chat failed")

async def call_openrouter_chat(messages: List[Dict[str, Any]], temperature: float = 0.3) -> str:
    if not OPENROUTER_API_KEYS:
        raise RuntimeError("No OPENROUTER_API_KEYS configured")

    clean_msgs = normalize_chat_messages(messages)
    last_err = None

    for model in OPENROUTER_MODELS:
        for _ in range(len(OPENROUTER_API_KEYS)):
            key = next_or_key()
            if not key:
                break
            try:
                async with httpx.AsyncClient(timeout=45.0) as client:
                    resp = await client.post(
                        "https://openrouter.ai/api/v1/chat/completions",
                        headers={
                            "Authorization": f"Bearer {key}",
                            "Content-Type": "application/json",
                        },
                        json={
                            "model": model,
                            "messages": clean_msgs,
                            "temperature": temperature,
                        },
                    )
                if resp.status_code == 200:
                    data = resp.json()
                    content = (
                        data.get("choices", [{}])[0]
                        .get("message", {})
                        .get("content", "")
                    )
                    if content and str(content).strip():
                        return str(content).strip()
                else:
                    last_err = f"OpenRouter ({model}) HTTP {resp.status_code}: {resp.text[:250]}"
                    logger.warning(last_err)
            except Exception as exc:
                last_err = f"OpenRouter ({model}) error: {exc}"
                logger.warning(last_err)

    raise RuntimeError(last_err or "OpenRouter chat failed")

async def generate_reply(messages: List[Dict[str, Any]], temperature: float = 0.3) -> str:
    errors = []
    if GROQ_API_KEYS:
        try:
            return await call_groq_chat(messages, temperature=temperature)
        except Exception as e:
            errors.append(str(e))
    if OPENROUTER_API_KEYS:
        try:
            return await call_openrouter_chat(messages, temperature=temperature)
        except Exception as e:
            errors.append(str(e))
    raise HTTPException(status_code=502, detail=" | ".join(errors) or "All LLM providers failed")

# ==========================================
# Audio Transcription & Translation Helper
# ==========================================
def _convert_media_to_wav(input_path: str, output_path: str) -> bool:
    try:
        cmd = [
            "ffmpeg", "-y", "-i", input_path,
            "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
            output_path
        ]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
        return proc.returncode == 0 and os.path.exists(output_path) and os.path.getsize(output_path) > 0
    except Exception as e:
        logger.warning(f"ffmpeg conversion failed: {e}")
        return False

async def _transcribe_file_groq(file_path: str, filename: str, language: Optional[str] = None) -> str:
    if not GROQ_API_KEYS:
        raise RuntimeError("No GROQ_API_KEYS configured for Whisper")

    last_err = None
    for model in GROQ_WHISPER_MODELS:
        for _ in range(len(GROQ_API_KEYS)):
            key = next_groq_key()
            if not key:
                break
            try:
                with open(file_path, "rb") as f:
                    files = {"file": (filename, f, "application/octet-stream")}
                    data: Dict[str, Any] = {
                        "model": model,
                        "response_format": "json",
                    }
                    if language and language.strip() and language.lower() != "auto":
                        data["language"] = language.strip()[:2].lower()

                    async with httpx.AsyncClient(timeout=60.0) as client:
                        resp = await client.post(
                            "https://api.groq.com/openai/v1/audio/transcriptions",
                            headers={"Authorization": f"Bearer {key}"},
                            files=files,
                            data=data,
                        )
                if resp.status_code == 200:
                    text = (resp.json().get("text") or "").strip()
                    return text
                else:
                    last_err = f"Whisper ({model}) HTTP {resp.status_code}: {resp.text[:200]}"
                    logger.warning(last_err)
            except Exception as exc:
                last_err = f"Whisper ({model}) error: {exc}"
                logger.warning(last_err)

    raise RuntimeError(last_err or "Transcription failed")

LANG_NAMES = {
    "ar": "Arabic",
    "en": "English",
    "fr": "French",
    "de": "German",
    "tr": "Turkish",
    "it": "Italian",
    "zh": "Chinese",
    "ru": "Russian",
    "es": "Spanish",
    "pt": "Portuguese",
    "nl": "Dutch",
    "no": "Norwegian",
}

async def translate_text_if_needed(text: str, source_lang: str, target_lang: str) -> str:
    clean_text = (text or "").strip()
    if not clean_text:
        return ""
    src = (source_lang or "").strip().lower()[:2]
    dst = (target_lang or "").strip().lower()[:2]
    if not dst or src == dst:
        return clean_text

    src_name = LANG_NAMES.get(src, src or "auto-detected language")
    dst_name = LANG_NAMES.get(dst, dst)

    msgs = [
        {
            "role": "system",
            "content": (
                f"You are a fast, exact translator. Translate the user's text from {src_name} "
                f"into {dst_name}. Return ONLY the translated text without quotes, notes, or explanations."
            ),
        },
        {"role": "user", "content": clean_text},
    ]
    return await generate_reply(msgs, temperature=0.2)

# ==========================================
# Edge TTS Voice Mapping
# ==========================================
VOICE_MAP: Dict[str, Dict[str, str]] = {
    "ar": {
        "man": "ar-SA-HamedNeural",
        "woman": "ar-SA-ZariyahNeural",
        "girl": "ar-EG-SalmaNeural",
        "child": "ar-EG-SalmaNeural",
    },
    "en": {
        "man": "en-US-GuyNeural",
        "woman": "en-US-JennyNeural",
        "girl": "en-US-AnaNeural",
        "child": "en-US-AnaNeural",
    },
    "fr": {
        "man": "fr-FR-HenriNeural",
        "woman": "fr-FR-DeniseNeural",
        "girl": "fr-FR-EloiseNeural",
        "child": "fr-FR-EloiseNeural",
    },
    "de": {
        "man": "de-DE-ConradNeural",
        "woman": "de-DE-KatjaNeural",
        "girl": "de-DE-AmalaNeural",
        "child": "de-DE-AmalaNeural",
    },
    "tr": {
        "man": "tr-TR-AhmetNeural",
        "woman": "tr-TR-EmelNeural",
        "girl": "tr-TR-EmelNeural",
        "child": "tr-TR-EmelNeural",
    },
    "it": {
        "man": "it-IT-DiegoNeural",
        "woman": "it-IT-ElsaNeural",
        "girl": "it-IT-IsabellaNeural",
        "child": "it-IT-IsabellaNeural",
    },
    "zh": {
        "man": "zh-CN-YunxiNeural",
        "woman": "zh-CN-XiaoxiaoNeural",
        "girl": "zh-CN-XiaoyiNeural",
        "child": "zh-CN-XiaoyiNeural",
    },
    "ru": {
        "man": "ru-RU-DmitryNeural",
        "woman": "ru-RU-SvetlanaNeural",
        "girl": "ru-RU-SvetlanaNeural",
        "child": "ru-RU-SvetlanaNeural",
    },
    "es": {
        "man": "es-ES-AlvaroNeural",
        "woman": "es-ES-ElviraNeural",
        "girl": "es-ES-ElviraNeural",
        "child": "es-ES-ElviraNeural",
    },
    "pt": {
        "man": "pt-PT-DuarteNeural",
        "woman": "pt-PT-RaquelNeural",
        "girl": "pt-PT-RaquelNeural",
        "child": "pt-PT-RaquelNeural",
    },
    "nl": {
        "man": "nl-NL-MaartenNeural",
        "woman": "nl-NL-ColetteNeural",
        "girl": "nl-NL-FennaNeural",
        "child": "nl-NL-FennaNeural",
    },
    "no": {
        "man": "nb-NO-FinnNeural",
        "woman": "nb-NO-PernilleNeural",
        "girl": "nb-NO-PernilleNeural",
        "child": "nb-NO-PernilleNeural",
    },
}

def pick_edge_voice(lang: Optional[str], gender: Optional[str]) -> str:
    l = (lang or "ar").strip().lower()[:2]
    g = (gender or "woman").strip().lower()
    if g not in ("man", "woman", "girl", "child"):
        g = "woman"
    lang_voices = VOICE_MAP.get(l, VOICE_MAP["en"])
    return lang_voices.get(g, lang_voices["woman"])

# ==========================================
# Rooms & WebSocket State (Remote Mode)
# ==========================================
class RoomManager:
    def __init__(self):
        self.rooms: Dict[str, Dict[str, Any]] = {}

    def create_room(self) -> str:
        for _ in range(10):
            code = uuid.uuid4().hex[:6].upper()
            if code not in self.rooms:
                self.rooms[code] = {
                    "clients": {},
                    "history": [],
                    "created_at": time.time(),
                }
                return code
        code = uuid.uuid4().hex[:6].upper()
        self.rooms[code] = {"clients": {}, "history": [], "created_at": time.time()}
        return code

    def ensure_room(self, code: str) -> Dict[str, Any]:
        c = code.upper()
        if c not in self.rooms:
            self.rooms[c] = {"clients": {}, "history": [], "created_at": time.time()}
        return self.rooms[c]

    def cleanup_if_empty(self, code: str):
        c = code.upper()
        room = self.rooms.get(c)
        if room and len(room["clients"]) == 0:
            del self.rooms[c]

room_manager = RoomManager()

# ==========================================
# HTTP Endpoints
# ==========================================
@app.get("/health")
async def health():
    return {
        "status": "ok",
        "groq_keys": len(GROQ_API_KEYS),
        "openrouter_keys": len(OPENROUTER_API_KEYS),
        "oxen_key_set": bool(OXEN_API_KEY),
    }

@app.post("/rooms/create")
async def create_room():
    code = room_manager.create_room()
    return {"code": code}

@app.post("/chat")
async def chat_endpoint(req: ChatRequest):
    if not req.messages:
        raise HTTPException(status_code=400, detail="messages cannot be empty")
    normalized = normalize_chat_messages(req.messages)
    reply = await generate_reply(normalized, temperature=0.2 if req.is_translation else 0.5)
    return {"reply": reply}

@app.post("/tts")
async def tts_endpoint(req: TTSRequest):
    text = (req.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="text is required")

    voice_name = pick_edge_voice(req.lang, req.voice)
    rate = "+15%" if (req.voice or "").lower() == "child" else "+0%"
    pitch = "+12Hz" if (req.voice or "").lower() in ("girl", "child") else "+0Hz"

    try:
        communicate = edge_tts.Communicate(text=text[:4000], voice=voice_name, rate=rate, pitch=pitch)
        audio_chunks = []
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_chunks.append(chunk["data"])
        audio_bytes = b"".join(audio_chunks)
        if not audio_bytes:
            raise RuntimeError("Empty audio generated")
        return Response(content=audio_bytes, media_type="audio/mpeg")
    except Exception as exc:
        logger.warning(f"TTS error ({voice_name}): {exc}")
        raise HTTPException(status_code=500, detail=f"TTS failed: {exc}")

@app.post("/transcribe")
async def transcribe_endpoint(
    file: UploadFile = File(...),
    target_lang: str = Form("en"),
    language: str = Form("auto"),
    duration_ms: str = Form("0"),
):
    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Empty audio/video file")

    suffix = os.path.splitext(file.filename or "input.webm")[1] or ".webm"
    tmp_in = None
    tmp_wav = None

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as f_in:
            f_in.write(raw_bytes)
            tmp_in = f_in.name

        audio_path_to_send = tmp_in
        send_name = file.filename or f"audio{suffix}"

        with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as f_wav: 
            tmp_wav = f_wav.name

        if _convert_media_to_wav(tmp_in, tmp_wav):
            audio_path_to_send = tmp_wav
            send_name = "audio.wav"

        original_text = await _transcribe_file_groq(
            audio_path_to_send,
            send_name,
            language=language if language and language != "auto" else None,
        )

        translated_text = original_text
        if original_text and target_lang:
            translated_text = await translate_text_if_needed(
                original_text,
                source_lang=language,
                target_lang=target_lang,
            )

        return JSONResponse({
            "original": original_text,
            "translated": translated_text,
        })
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning(f"Transcribe error: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))
    finally:
        for p in (tmp_in, tmp_wav):
            if p and os.path.exists(p):
                try:
                    os.remove(p)
                except Exception:
                    pass

# ==========================================
# WebSocket Endpoint (Remote Mode)
# ==========================================
@app.websocket("/ws/{room_code}")
async def websocket_endpoint(websocket: WebSocket, room_code: str):
    await websocket.accept()
    code = (room_code or "").upper()
    room = room_manager.ensure_room(code)
    client_id = uuid.uuid4().hex[:8]

    room["clients"][client_id] = {
        "ws": websocket,
        "name": "User",
        "lang": "ar",
    }

    async def broadcast(payload: dict, exclude_id: Optional[str] = None):
        dead = []
        raw = json.dumps(payload, ensure_ascii=False)
        for cid, info in list(room["clients"].items()):
            if exclude_id and cid == exclude_id:
                continue
            try:
                await info["ws"].send_text(raw)
            except Exception:
                dead.append(cid)
        for cid in dead:
            room["clients"].pop(cid, None)

    try:
        while True:
            raw_msg = await websocket.receive_text()
            data = json.loads(raw_msg)
            msg_type = data.get("type")

            if msg_type == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))

            elif msg_type == "join":
                name = (data.get("name") or "User").strip()[:30]
                lang = (data.get("lang") or "ar").strip().lower()
                room["clients"][client_id]["name"] = name
                room["clients"][client_id]["lang"] = lang

                users_list = [
                    {"id": cid, "name": info["name"], "lang": info["lang"]}
                    for cid, info in room["clients"].items()
                ]
                await websocket.send_text(json.dumps({
                    "type": "joined",
                    "users": users_list,
                    "history": room["history"][-20:],
                }, ensure_ascii=False))

                await broadcast({
                    "type": "user_joined",
                    "name": name,
                    "lang": lang,
                }, exclude_id=client_id)

            elif msg_type == "change_lang":
                new_lang = (data.get("lang") or "ar").strip().lower()
                room["clients"][client_id]["lang"] = new_lang

            elif msg_type == "message":
                text = (data.get("text") or "").strip()
                should_translate = bool(data.get("translate", True))
                if not text:
                    continue

                sender = room["clients"].get(client_id, {"name": "User", "lang": "ar"})
                sender_name = sender["name"]
                sender_lang = sender["lang"]

                for cid, info in list(room["clients"].items()):
                    if cid == client_id:
                        continue
                    target_lang = info["lang"]
                    out_text = text
                    if should_translate:
                        try:
                            out_text = await translate_text_if_needed(text, sender_lang, target_lang)
                        except Exception:
                            out_text = text

                    payload = {
                        "type": "translated",
                        "from_name": sender_name,
                        "from_lang": sender_lang,
                        "target_lang": target_lang,
                        "original": text,
                        "translated": out_text,
                        "no_tts": not should_translate,
                        "is_mine": False,
                    }
                    try:
                        await info["ws"].send_text(json.dumps(payload, ensure_ascii=False))
                    except Exception:
                        pass

                room["history"].append({
                    "from": sender_name,
                    "from_lang": sender_lang,
                    "original": text,
                    "translated": text,
                })
                if len(room["history"]) > 100:
                    room["history"] = room["history"][-100:]

            elif msg_type == "chat_media":
                sender = room["clients"].get(client_id, {"name": "User", "lang": "ar"})
                await broadcast({
                    "type": "chat_media",
                    "from_name": sender["name"],
                    "from_lang": sender["lang"],
                    "media_type": data.get("media_type", "image"),
                    "data": data.get("data"),
                }, exclude_id=client_id)

            elif msg_type in ("rtc-offer", "rtc-answer", "rtc-ice"):
                forward_payload = {"type": msg_type}
                if "offer" in data:
                    forward_payload["offer"] = data["offer"]
                if "answer" in data:
                    forward_payload["answer"] = data["answer"]
                if "candidate" in data:
                    forward_payload["candidate"] = data["candidate"]
                await broadcast(forward_payload, exclude_id=client_id)

    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.warning(f"WS error in room {code}: {exc}")
    finally:
        left_client = room["clients"].pop(client_id, None)
        if left_client:
            await broadcast({
                "type": "user_left",
                "name": left_client.get("name", "User"),
            })
        room_manager.cleanup_if_empty(code)
