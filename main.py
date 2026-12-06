import os
import json
import uuid
from typing import Dict, List
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel
from groq import Groq
import edge_tts

app = FastAPI(title="Chat-Core API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
groq_client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

CHAT_MODEL = os.getenv("CHAT_MODEL", "openai/gpt-oss-20b")
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "whisper-large-v3")

# حالة الغرف في الذاكرة (مناسب لـ1:1 فقط؛ لو احتجت تعدد عمليات استخدم Redis)
rooms: Dict[str, Dict] = {}


# ---------- Health ----------
@app.get("/health")
def health():
    return {"status": "ok", "groq": bool(groq_client)}


# ---------- Rooms (1:1) ----------
@app.post("/rooms/create")
def create_room():
    code = uuid.uuid4().hex[:6].upper()
    rooms[code] = {"members": []}
    return {"code": code}


@app.websocket("/ws/room/{code}")
async def room_ws(ws: WebSocket, code: str):
    await ws.accept()
    room = rooms.setdefault(code, {"members": []})
    if len(room["members"]) >= 2:
        await ws.send_text(json.dumps({"type": "error", "message": "Room full"}))
        await ws.close()
        return

    is_first = len(room["members"]) == 0
    room["members"].append(ws)

    if not is_first:
        for peer in room["members"]:
            if peer is not ws:
                try:
                    await peer.send_text(json.dumps({"type": "peer_joined"}))
                except Exception:
                    pass

    try:
        while True:
            data = await ws.receive_text()
            for peer in room["members"]:
                if peer is not ws:
                    try:
                        await peer.send_text(data)
                    except Exception:
                        pass
    except WebSocketDisconnect:
        pass
    finally:
        if ws in room["members"]:
            room["members"].remove(ws)
        for peer in room["members"]:
            try:
                await peer.send_text(json.dumps({"type": "peer_left"}))
            except Exception:
                pass
        if not room["members"]:
            rooms.pop(code, None)


# ---------- Chat / Translate ----------
class ChatRequest(BaseModel):
    messages: List[dict]
    is_vision: bool = False
    is_translation: bool = False
    session_id: str = ""


@app.post("/chat")
def chat(req: ChatRequest):
    if not groq_client:
        raise HTTPException(500, "GROQ_API_KEY missing")
    try:
        completion = groq_client.chat.completions.create(
            model=CHAT_MODEL,
            messages=req.messages,
            temperature=0.2 if req.is_translation else 0.5,
            max_tokens=1024,
        )
        return {"reply": (completion.choices[0].message.content or "").strip()}
    except Exception as e:
        raise HTTPException(500, f"chat error: {e}")


@app.post("/transcribe")
async def transcribe(
    file: UploadFile = File(...),
    target_lang: str = Form("en"),
    language: str = Form(""),
    duration_ms: str = Form("0"),
):
    if not groq_client:
        raise HTTPException(500, "GROQ_API_KEY missing")

    try:
        dur = int(duration_ms)
    except ValueError:
        dur = 0
    # فلتر صارم: 800ms حد أدنى
    if dur and dur < 800:
        return {"original": "", "translated": ""}

    audio_bytes = await file.read()
    if len(audio_bytes) < 2000:
        return {"original": "", "translated": ""}

    try:
        kwargs = dict(
            model=WHISPER_MODEL,
            file=(file.filename or "audio.webm", audio_bytes, file.content_type or "audio/webm"),
            response_format="json",
            temperature=0.0,
        )
        if language:
            kwargs["language"] = language
        transcription = groq_client.audio.transcriptions.create(**kwargs)
        original = (transcription.text or "").strip()
    except Exception as e:
        raise HTTPException(500, f"transcribe error: {e}")

    # فلتر هلوسة: نصوص قصيرة جداً أو كلمات مخترعة
    if not original or len(original) < 2:
        return {"original": "", "translated": ""}

    translated = original
    if target_lang and target_lang != language:
        try:
            completion = groq_client.chat.completions.create(
                model=CHAT_MODEL,
                messages=[
                    {"role": "system", "content": f"Translate the user's text to {target_lang}. Output ONLY the translation."},
                    {"role": "user", "content": original},
                ],
                temperature=0.1,
                max_tokens=512,
            )
            translated = (completion.choices[0].message.content or original).strip()
        except Exception:
            translated = original

    return {"original": original, "translated": translated}


# ---------- TTS ----------
class TTSRequest(BaseModel):
    text: str
    lang: str = "en"
    voice: str = "woman"


VOICE_MAP = {
    "ar": {"woman": "ar-SA-ZariyahNeural", "man": "ar-SA-HamedNeural", "girl": "ar-SA-ZariyahNeural", "child": "ar-SA-ZariyahNeural"},
    "en": {"woman": "en-US-AriaNeural", "man": "en-US-GuyNeural", "girl": "en-US-JennyNeural", "child": "en-US-AnaNeural"},
    "fr": {"woman": "fr-FR-DeniseNeural", "man": "fr-FR-HenriNeural", "girl": "fr-FR-EloiseNeural", "child": "fr-FR-EloiseNeural"},
    "de": {"woman": "de-DE-KatjaNeural", "man": "de-DE-ConradNeural", "girl": "de-DE-AmelieNeural", "child": "de-DE-AmelieNeural"},
    "tr": {"woman": "tr-TR-EmelNeural", "man": "tr-TR-AhmetNeural", "girl": "tr-TR-EmelNeural", "child": "tr-TR-EmelNeural"},
    "it": {"woman": "it-IT-ElsaNeural", "man": "it-IT-DiegoNeural", "girl": "it-IT-IsabellaNeural", "child": "it-IT-IsabellaNeural"},
    "zh": {"woman": "zh-CN-XiaoxiaoNeural", "man": "zh-CN-YunxiNeural", "girl": "zh-CN-XiaoyiNeural", "child": "zh-CN-XiaoyiNeural"},
    "ru": {"woman": "ru-RU-SvetlanaNeural", "man": "ru-RU-DmitryNeural", "girl": "ru-RU-DariyaNeural", "child": "ru-RU-DariyaNeural"},
    "es": {"woman": "es-ES-ElviraNeural", "man": "es-ES-AlvaroNeural", "girl": "es-ES-AbrilNeural", "child": "es-ES-AbrilNeural"},
    "pt": {"woman": "pt-PT-FernandaNeural", "man": "pt-PT-DuarteNeural", "girl": "pt-PT-RaquelNeural", "child": "pt-PT-RaquelNeural"},
    "nl": {"woman": "nl-NL-FennaNeural", "man": "nl-NL-MaartenNeural", "girl": "nl-NL-ColetteNeural", "child": "nl-NL-ColetteNeural"},
    "no": {"woman": "nb-NO-PernilleNeural", "man": "nb-NO-FinnNeural", "girl": "nb-NO-IselinNeural", "child": "nb-NO-IselinNeural"},
}


@app.post("/tts")
async def tts(req: TTSRequest):
    lang = req.lang if req.lang in VOICE_MAP else "en"
    voice_name = VOICE_MAP[lang].get(req.voice, VOICE_MAP[lang]["woman"])
    text = (req.text or "").strip()
    if not text:
        raise HTTPException(400, "empty text")
    out = bytearray()
    try:
        communicate = edge_tts.Communicate(text, voice_name)
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                out.extend(chunk["data"])
    except Exception as e:
        raise HTTPException(500, f"tts error: {e}")
    return Response(content=bytes(out), media_type="audio/mpeg")
