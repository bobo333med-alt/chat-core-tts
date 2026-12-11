import os
import json
import asyncio
import tempfile
from typing import Dict, Set, Any, Optional
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
import httpx
import edge_tts

app = FastAPI(title="Chat-Core TTS & Messenger Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SUPPORTED_LANGS = {
    "ar": "Arabic",
    "fr": "French",
    "en": "English",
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

VOICE_MAP = {
    "ar": "ar-TN-HediNeural",
    "fr": "fr-FR-DeniseNeural",
    "en": "en-US-JennyNeural",
    "de": "de-DE-KatjaNeural",
    "tr": "tr-TR-EmelNeural",
    "it": "it-IT-ElsaNeural",
    "zh": "zh-CN-XiaoxiaoNeural",
    "ru": "ru-RU-SvetlanaNeural",
    "es": "es-ES-ElviraNeural",
    "pt": "pt-BR-FranciscaNeural",
    "nl": "nl-NL-ColetteNeural",
    "no": "nb-NO-PernilleNeural",
}


def get_keys(env_name: str):
    raw = os.getenv(env_name, "")
    return [k.strip() for k in raw.split(",") if k.strip()]


# rooms[room_code] -> set of WebSocket connections
rooms: Dict[str, Set[WebSocket]] = {}
# ws_meta[ws] -> {"name": ..., "contact": ..., "lang": ..., "room": ...}
ws_meta: Dict[WebSocket, Dict[str, Any]] = {}


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "groq_keys_count": len(get_keys("GROQ_API_KEYS")),
        "openrouter_keys_count": len(get_keys("OPENROUTER_API_KEYS")),
        "oxen_key_set": bool(os.getenv("OXEN_API_KEY", "").strip()),
        "supported_languages": list(SUPPORTED_LANGS.keys()),
    }


async def groq_transcribe(file_bytes: bytes, filename: str, content_type: str, lang: Optional[str] = None) -> str:
    keys = get_keys("GROQ_API_KEYS")
    if not keys:
        raise HTTPException(status_code=500, detail="GROQ_API_KEYS غير مضبوطة في السيرفر")

    last_err = "فشل التفريغ الصوتي"
    for key in keys:
        try:
            async with httpx.AsyncClient(timeout=45.0) as client:
                files = {"file": (filename or "audio.webm", file_bytes, content_type or "audio/webm")}
                data = {"model": "whisper-large-v3"}
                if lang and lang in SUPPORTED_LANGS:
                    data["language"] = lang
                resp = await client.post(
                    "https://api.groq.com/openai/v1/audio/transcriptions",
                    headers={"Authorization": f"Bearer {key}"},
                    data=data,
                    files=files,
                )
                if resp.status_code == 200:
                    text = (resp.json().get("text") or "").strip()
                    if text:
                        return text
                last_err = f"Groq STT {resp.status_code}: {resp.text[:200]}"
        except Exception as e:
            last_err = str(e)
    raise HTTPException(status_code=502, detail=last_err)


async def llm_translate(text: str, source_lang: str, target_lang: str) -> str:
    text = (text or "").strip()
    if not text:
        return ""
    if source_lang == target_lang:
        return text

    src_name = SUPPORTED_LANGS.get(source_lang, source_lang)
    tgt_name = SUPPORTED_LANGS.get(target_lang, target_lang)
    prompt = (
        f"Translate the following text from {src_name} ({source_lang}) to {tgt_name} ({target_lang}). "
        f"Return ONLY the translated text without notes or quotes.\n\nText:\n{text}"
    )

    groq_keys = get_keys("GROQ_API_KEYS")
    for key in groq_keys:
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                    json={
                        "model": "llama-3.3-70b-versatile",
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.2,
                    },
                )
                if resp.status_code == 200:
                    out = (resp.json()["choices"][0]["message"]["content"] or "").strip()
                    if out:
                        return out
        except Exception:
            pass

    or_keys = get_keys("OPENROUTER_API_KEYS")
    for key in or_keys:
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                    json={
                        "model": "meta-llama/llama-3.3-70b-instruct:free",
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.2,
                    },
                )
                if resp.status_code == 200:
                    out = (resp.json()["choices"][0]["message"]["content"] or "").strip()
                    if out:
                        return out
        except Exception:
            pass

    return text


@app.post("/transcribe")
async def transcribe_endpoint(
    file: UploadFile = File(...),
    source_lang: str = Form("ar"),
    target_lang: str = Form("fr"),
    translate: bool = Form(True),
):
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="الملف الصوتي فارغ")

    transcript = await groq_transcribe(content, file.filename or "audio.webm", file.content_type or "audio/webm", source_lang)
    translated = await llm_translate(transcript, source_lang, target_lang) if translate else transcript
    return {"transcript": transcript, "translated_text": translated}


@app.post("/chat")
async def chat_endpoint(payload: dict):
    text = (payload.get("text") or "").strip()
    source_lang = payload.get("source_lang") or "ar"
    target_lang = payload.get("target_lang") or "fr"
    if not text:
        return {"reply": "", "translated_text": ""}

    translated = await llm_translate(text, source_lang, target_lang)
    return {"reply": translated, "translated_text": translated}


@app.post("/tts")
async def tts_endpoint(payload: dict):
    text = (payload.get("text") or "").strip()
    lang = payload.get("lang") or "ar"
    if not text:
        raise HTTPException(status_code=400, detail="النص فارغ")

    voice = VOICE_MAP.get(lang, "ar-TN-HediNeural")
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
        tmp_path = tmp.name

    try:
        communicate = edge_tts.Communicate(text=text[:1000], voice=voice)
        await communicate.save(tmp_path)
        with open(tmp_path, "rb") as f:
            audio_bytes = f.read()
        return Response(content=audio_bytes, media_type="audio/mpeg")
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass


async def broadcast_to_room(room_code: str, message: dict, exclude_ws: Optional[WebSocket] = None):
    peers = list(rooms.get(room_code, set()))
    dead = []
    raw = json.dumps(message, ensure_ascii=False)
    for client_ws in peers:
        if client_ws is exclude_ws:
            continue
        try:
            await client_ws.send_text(raw)
        except Exception:
            dead.append(client_ws)
    for d in dead:
        rooms.get(room_code, set()).discard(d)
        ws_meta.pop(d, None)


@app.websocket("/ws/{room_code}")
async def websocket_endpoint(websocket: WebSocket, room_code: str):
    await websocket.accept()
    room_code = (room_code or "DEFAULT").strip().upper()
    rooms.setdefault(room_code, set()).add(websocket)
    ws_meta[websocket] = {"name": "مستخدم", "contact": "", "lang": "ar", "room": room_code}

    await broadcast_to_room(
        room_code,
        {"type": "presence", "room": room_code, "count": len(rooms.get(room_code, set()))},
    )

    try:
        while True:
            data_text = await websocket.receive_text()
            msg = json.loads(data_text)
            mtype = msg.get("type")

            if mtype == "profile":
                ws_meta[websocket]["name"] = (msg.get("name") or "مستخدم").strip()
                ws_meta[websocket]["contact"] = (msg.get("contact") or "").strip().lower()
                ws_meta[websocket]["lang"] = (msg.get("lang") or "ar").strip()
                await broadcast_to_room(
                    room_code,
                    {
                        "type": "peer_profile",
                        "from_name": ws_meta[websocket]["name"],
                        "from_contact": ws_meta[websocket]["contact"],
                        "from_lang": ws_meta[websocket]["lang"],
                        "count": len(rooms.get(room_code, set())),
                    },
                    exclude_ws=websocket,
                )

            elif mtype in {
                "friend_request",
                "friend_response",
                "chat_msg",
                "call_request",
                "call_response",
                "call_hangup",
                "webrtc_offer",
                "webrtc_answer",
                "webrtc_ice",
            }:
                msg["room"] = room_code
                if not msg.get("from_name"):
                    msg["from_name"] = ws_meta[websocket]["name"]
                if not msg.get("from_contact"):
                    msg["from_contact"] = ws_meta[websocket]["contact"]
                await broadcast_to_room(room_code, msg, exclude_ws=websocket)

    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        rooms.get(room_code, set()).discard(websocket)
        ws_meta.pop(websocket, None)
        await broadcast_to_room(
            room_code,
            {"type": "presence", "room": room_code, "count": len(rooms.get(room_code, set()))},
        )
