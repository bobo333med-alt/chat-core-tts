import os
import io
import json
import random
import string
from typing import List, Optional, Any
from fastapi import FastAPI, UploadFile, File, Form, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from groq import Groq
import edge_tts

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

client = Groq(api_key=os.environ.get("GROQ_API_KEY", ""))

LANG_NAMES = {
    "ar": "Arabic", "fr": "French", "en": "English", "de": "German",
    "tr": "Turkish", "it": "Italian", "zh": "Chinese", "ru": "Russian",
    "es": "Spanish", "pt": "Portuguese", "nl": "Dutch", "no": "Norwegian"
}

EDGE_VOICES = {
    ("ar", "man"): "ar-TN-HediNeural",
    ("ar", "woman"): "ar-TN-ReemNeural",
    ("ar", "girl"): "ar-EG-SalmaNeural",
    ("ar", "child"): "ar-EG-SalmaNeural",
    ("fr", "man"): "fr-FR-HenriNeural",
    ("fr", "woman"): "fr-FR-DeniseNeural",
    ("fr", "girl"): "fr-FR-EloiseNeural",
    ("fr", "child"): "fr-FR-EloiseNeural",
    ("en", "man"): "en-US-GuyNeural",
    ("en", "woman"): "en-US-JennyNeural",
    ("en", "girl"): "en-US-AnaNeural",
    ("en", "child"): "en-US-AnaNeural",
}

DEFAULT_VOICES = {
    "ar": "ar-TN-ReemNeural", "fr": "fr-FR-DeniseNeural", "en": "en-US-JennyNeural",
    "de": "de-DE-KatjaNeural", "tr": "tr-TR-EmelNeural", "it": "it-IT-ElsaNeural",
    "zh": "zh-CN-XiaoxiaoNeural", "ru": "ru-RU-SvetlanaNeural", "es": "es-ES-ElviraNeural",
    "pt": "pt-PT-RaquelNeural", "nl": "nl-NL-ColetteNeural", "no": "nb-NO-PernilleNeural"
}

DIALECT_HINT = (
    "محادثة باللهجة التونسية والعربية العامية مع كلمات فرنسية: "
    "عسلامة، شنوة، باهي، يعطيك الصحة، مريقل، برشا، توا، علاش، كيفاش، فما، شكون، d'accord، ça va، problème."
)

# تخزين سياق آخر الرسائل لكل جلسة
session_histories: dict[str, list[str]] = {}
rooms: dict[str, list[dict]] = {}

def get_session_context(session_id: str) -> str:
    hist = session_histories.get(session_id, [])
    if not hist:
        return "لا يوجد سياق سابق."
    return "\n".join(f"- {h}" for h in hist[-4:])

def save_session_context(session_id: str, text: str):
    if not session_id or not text:
        return
    hist = session_histories.setdefault(session_id, [])
    hist.append(text.strip())
    if len(hist) > 8:
        del hist[0]

def contextual_fix_and_translate(raw_text: str, source_lang: str, target_lang: str, session_id: str = "default", translate: bool = True) -> tuple[str, str]:
    if not raw_text or len(raw_text.strip()) < 1:
        return "", ""

    ctx_str = get_session_context(session_id)
    src_name = LANG_NAMES.get(source_lang, source_lang)
    tgt_name = LANG_NAMES.get(target_lang, target_lang)

    sys_prompt = (
        "أنت خبير لغوي متخصص في فهم اللهجات العربية (خاصة التونسية والمغاربية والمشرقية) وتداخلها مع الفرنسية والإنجليزية.\n"
        "مهمتك:\n"
        "1. اقرأ سياق المحادثة السابقة لفهم الموضوع.\n"
        "2. صحح النص الخام الملتقط من الصوت أو الكتابة السريعة (أصلح الكلمات الممسوخة أو الأخطاء الإملائية الناتجة عن النطق العامي) مع الحفاظ على المعنى الحقيقي.\n"
        f"3. إذا كان المطلوب الترجمة (translate={translate} و {source_lang} != {target_lang})، ترجم المعنى الحقيقي بطلاقة وطبيعية إلى {tgt_name}.\n"
        "أرجع النتيجة بصيغة JSON فقط بهذا الشكل الدقيق دون أي نص إضافي:\n"
        '{"corrected": "النص المصحح بنفس لغة المتحدث", "translated": "النص المترجم للغة الهدف"}'
    )

    user_prompt = (
        f"سياق آخر رسائل المحادثة:\n{ctx_str}\n\n"
        f"لغة المتحدث: {src_name} ({source_lang})\n"
        f"لغة الهدف: {tgt_name} ({target_lang})\n"
        f"النص الخام: {raw_text}"
    )

    try:
        comp = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.2,
            max_tokens=500,
            response_format={"type": "json_object"}
        )
        parsed = json.loads(comp.choices[0].message.content)
        corrected = (parsed.get("corrected") or raw_text).strip()
        translated = (parsed.get("translated") or "").strip()
        if not translate or source_lang == target_lang:
            translated = corrected
        save_session_context(session_id, corrected)
        return corrected, translated
    except Exception:
        save_session_context(session_id, raw_text)
        return raw_text, raw_text

@app.api_route("/health", methods=["GET", "HEAD"])
async def health():
    return {"status": "ok"}

class ChatPayload(BaseModel):
    messages: List[dict]
    is_vision: bool = False
    is_translation: bool = True
    session_id: str = "default"

@app.post("/chat")
async def chat_endpoint(payload: ChatPayload):
    if not client.api_key:
        raise HTTPException(status_code=500, detail="GROQ_API_KEY غير مضبوط في Render")

    try:
        msgs = list(payload.messages)
        ctx = get_session_context(payload.session_id)

        # حقن السياق وفهم اللهجات في رسالة النظام
        if msgs and msgs[0].get("role") == "system":
            msgs[0]["content"] += (
                f"\n\nImportant context rules:\n"
                f"- Understand Tunisian and Arabic dialects mixed with French/English accurately based on conversation context.\n"
                f"- Fix any speech-to-text typos or dialectal spelling variations naturally.\n"
                f"- Recent conversation context:\n{ctx}"
            )

        model_name = "meta-llama/llama-4-scout-17b-16e-instruct" if payload.is_vision else "llama-3.3-70b-versatile"

        completion = client.chat.completions.create(
            model=model_name,
            messages=msgs,
            temperature=0.3,
            max_tokens=900
        )
        reply = (completion.choices[0].message.content or "").strip()

        # حفظ آخر رسالة نصية في سياق الجلسة
        last_user = msgs[-1].get("content") if msgs else ""
        if isinstance(last_user, str):
            save_session_context(payload.session_id, last_user)
        if reply:
            save_session_context(payload.session_id, reply.split("|||")[-1].strip())

        return {"reply": reply}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/transcribe")
async def transcribe_endpoint(
    file: UploadFile = File(...),
    target_lang: str = Form("fr"),
    language: str = Form("ar"),
    duration_ms: str = Form("1000"),
    session_id: str = Form("default")
):
    if not client.api_key:
        raise HTTPException(status_code=500, detail="GROQ_API_KEY غير مضبوط")

    audio_bytes = await file.read()
    if len(audio_bytes) < 1500:
        return {"original": "", "translated": ""}

    try:
        whisper_lang = language if language in LANG_NAMES else None
        kwargs = {
            "file": (file.filename or "audio.webm", audio_bytes),
            "model": "whisper-large-v3-turbo",
            "prompt": DIALECT_HINT,
            "response_format": "json",
            "temperature": 0.0
        }
        if whisper_lang:
            kwargs["language"] = whisper_lang

        tr = client.audio.transcriptions.create(**kwargs)
        raw_text = (tr.text or "").strip()

        hallucinations = ["اشتركوا في القناة", "ترجمة نانسي", "شكراً للمشاهدة", "Subtitles by", "Amara.org"]
        if not raw_text or any(h.lower() in raw_text.lower() for h in hallucinations):
            return {"original": "", "translated": ""}

        corrected, translated = contextual_fix_and_translate(
            raw_text=raw_text,
            source_lang=language,
            target_lang=target_lang,
            session_id=session_id,
            translate=True
        )
        return {"original": corrected, "translated": translated, "raw": raw_text}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class TTSPayload(BaseModel):
    text: str
    lang: str = "ar"
    voice: str = "woman"
    session_id: str = "default"

@app.post("/tts")
async def tts_endpoint(payload: TTSPayload):
    text = (payload.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Empty text")

    lang = (payload.lang or "ar").split("-")[0].lower()
    voice_name = EDGE_VOICES.get((lang, payload.voice)) or DEFAULT_VOICES.get(lang, "en-US-JennyNeural")

    try:
        communicate = edge_tts.Communicate(text, voice_name)
        mp3_fp = io.BytesIO()
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                mp3_fp.write(chunk["data"])
        mp3_fp.seek(0)
        return StreamingResponse(mp3_fp, media_type="audio/mpeg")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/rooms/create")
async def create_room():
    code = "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
    rooms[code] = []
    return {"code": code}

@app.websocket("/ws/{room_code}")
async def websocket_room(websocket: WebSocket, room_code: str):
    code = room_code.upper()
    await websocket.accept()
    user_info = {"ws": websocket, "name": "User", "lang": "ar"}
    rooms.setdefault(code, []).append(user_info)

    try:
        while True:
            raw = await websocket.receive_text()
            data = json.loads(raw)
            msg_type = data.get("type")

            if msg_type == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))
            elif msg_type == "join":
                user_info["name"] = data.get("name", "User")
                user_info["lang"] = data.get("lang", "ar")
                users_list = [{"name": u["name"], "lang": u["lang"]} for u in rooms.get(code, [])]
                await websocket.send_text(json.dumps({"type": "joined", "users": users_list}))
                for u in rooms.get(code, []):
                    if u["ws"] != websocket:
                        await u["ws"].send_text(json.dumps({"type": "user_joined", "name": user_info["name"]}))
            elif msg_type == "change_lang":
                user_info["lang"] = data.get("lang", "ar")
            elif msg_type == "message":
                text = (data.get("text") or "").strip()
                do_translate = bool(data.get("translate", True))
                for u in rooms.get(code, []):
                    if u["ws"] == websocket:
                        continue
                    target_l = u["lang"]
                    if do_translate and target_l != user_info["lang"]:
                        corrected, translated = contextual_fix_and_translate(text, user_info["lang"], target_l, session_id=code, translate=True)
                    else:
                        corrected, translated = text, text
                    await u["ws"].send_text(json.dumps({
                        "type": "translated",
                        "is_mine": False,
                        "original": corrected,
                        "translated": translated,
                        "from_lang": user_info["lang"],
                        "target_lang": target_l
                    }))
            elif msg_type in ("chat_media", "rtc-offer", "rtc-answer", "rtc-ice"):
                data["from_lang"] = user_info["lang"]
                for u in rooms.get(code, []):
                    if u["ws"] != websocket:
                        await u["ws"].send_text(json.dumps(data))
    except WebSocketDisconnect:
        pass
    finally:
        if code in rooms and user_info in rooms[code]:
            rooms[code].remove(user_info)
            for u in rooms.get(code, []):
                try:
                    await u["ws"].send_text(json.dumps({"type": "user_left"}))
                except Exception:
                    pass
