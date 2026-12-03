import os
import io
import re
import json
import random
import string
from typing import List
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

client = Groq(api_key=os.environ.get("GROQ_API_KEY", "").strip())

DEFAULT_TEXT_MODEL = "llama-3.3-70b-versatile"
DEFAULT_VISION_MODEL = "qwen/qwen3.8-27b"

_cached_models: tuple[str, str] | None = None

def get_active_groq_models() -> tuple[str, str]:
    global _cached_models
    if _cached_models is not None:
        return _cached_models
    try:
        models_resp = client.models.list()
        available_ids = [m.id for m in (models_resp.data or []) if getattr(m, "id", None)]
        if not available_ids:
            return DEFAULT_TEXT_MODEL, DEFAULT_VISION_MODEL

        text_candidates = [
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
            "qwen/qwen3-32b",
            "gemma2-9b-it",
            "deepseek-r1-distill-llama-70b",
        ]
        chosen_text = next((m for m in text_candidates if m in available_ids), None)
        if not chosen_text:
            chosen_text = next(
                (
                    m for m in available_ids
                    if "whisper" not in m.lower()
                    and "guard" not in m.lower()
                    and "playai" not in m.lower()
                ),
                DEFAULT_TEXT_MODEL
            )

        vision_candidates = [
            "qwen/qwen3.8-27b",
            "meta-llama/llama-4-scout-17b-16e-instruct",
            "meta-llama/llama-4-maverick-17b-128e-instruct",
        ]
        chosen_vision = next((m for m in vision_candidates if m in available_ids), chosen_text)

        _cached_models = (chosen_text, chosen_vision)
        return _cached_models
    except Exception:
        return DEFAULT_TEXT_MODEL, DEFAULT_VISION_MODEL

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
    "عسلامة، شنوة، باهي، يعطيك الصحة، مريقل، برشا، توا، علاش، كيفاش، فما، شكون، مسا الخير، لاباس، d'accord، ça va."
)

session_histories: dict[str, list[str]] = {}
rooms: dict[str, list[dict]] = {}

def get_session_context(session_id: str) -> str:
    hist = session_histories.get(session_id, [])
    if not hist:
        return "لا يوجد سياق سابق."
    return "\n".join(f"- {h}" for h in hist[-5:])

def save_session_context(session_id: str, text: str):
    if not session_id or not text:
        return
    hist = session_histories.setdefault(session_id, [])
    hist.append(text.strip())
    if len(hist) > 10:
        del hist[0]

def looks_like_noise_for_lang(text: str, source_lang: str) -> bool:
    t = (text or "").strip()
    if len(t) < 2:
        return True
    if source_lang == "ar":
        has_arabic = bool(re.search(r"[\u0600-\u06FF]", t))
        has_nordic_glitch = bool(re.search(r"[æøåÆØÅðþÐÞ]", t))
        if has_nordic_glitch and not has_arabic:
            return True
    return False

def contextual_fix_and_translate(raw_text: str, source_lang: str, target_lang: str, session_id: str = "default", translate: bool = True) -> tuple[str, str]:
    if not raw_text or len(raw_text.strip()) < 1:
        return "", ""

    text_model, _ = get_active_groq_models()
    ctx_str = get_session_context(session_id)
    src_name = LANG_NAMES.get(source_lang, source_lang)
    tgt_name = LANG_NAMES.get(target_lang, target_lang)

    sys_prompt = (
        "أنت خبير لغوي وترجمة فورية متخصص في اللهجات العربية (التونسية، المغاربية، المشرقية، المصرية) وتداخلها مع الفرنسية والإنجليزية.\n"
        "مهمتك:\n"
        "1. اقرأ سياق المحادثة السابقة لفهم المعنى المقصود.\n"
        "2. صحح النص الخام الملتقط من الصوت أو الكتابة (أصلح الأخطاء الصوتية أو الإملائية الناتجة عن اللهجة العامية مثل 'مسا الخير' أو الكلمات الدارجة).\n"
        f"3. إذا كان المطلوب الترجمة (translate={translate} و {source_lang} != {target_lang})، ترجم المعنى الحقيقي بوضوح وطلاقة إلى {tgt_name} (لا تترك النص كما هو بل ترجمه فعلاً إلى {tgt_name}).\n"
        "أرجع JSON فقط بهذا الشكل:\n"
        '{"corrected": "النص المصحح", "translated": "الترجمة الكاملة إلى لغة الهدف"}'
    )

    user_prompt = (
        f"سياق المحادثة:\n{ctx_str}\n\n"
        f"لغة المصدر: {src_name} ({source_lang})\n"
        f"لغة الهدف: {tgt_name} ({target_lang})\n"
        f"النص الخام: {raw_text}"
    )

    try:
        comp = client.chat.completions.create(
            model=text_model,
            messages=[
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.2,
            max_tokens=600,
            response_format={"type": "json_object"}
        )
        parsed = json.loads(comp.choices[0].message.content)
        corrected = (parsed.get("corrected") or raw_text).strip()
        translated = (parsed.get("translated") or "").strip()
        if not translate or source_lang == target_lang:
            translated = corrected
        elif not translated:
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
        text_model, vision_model = get_active_groq_models()
        msgs = list(payload.messages)
        ctx = get_session_context(payload.session_id)

        if msgs and msgs[0].get("role") == "system":
            if isinstance(msgs[0].get("content"), str):
                msgs[0]["content"] += (
                    f"\n\nContext rules:\n"
                    f"- Understand Arabic dialects (Tunisian/Maghrebi/MSA) mixed with French/English using conversation history.\n"
                    f"- Always provide a genuine translation into the requested target language.\n"
                    f"- Recent context:\n{ctx}"
                )

        if payload.is_vision:
            try:
                completion = client.chat.completions.create(
                    model=vision_model,
                    messages=msgs,
                    temperature=0.3,
                    max_tokens=1000
                )
            except Exception:
                fallback_msgs = []
                for m in msgs:
                    c = m.get("content")
                    if isinstance(c, list):
                        text_parts = [item.get("text", "") for item in c if isinstance(item, dict) and item.get("type") == "text"]
                        fallback_msgs.append({"role": m.get("role"), "content": "\n".join(text_parts) or "Image attached."})
                    else:
                        fallback_msgs.append(m)
                completion = client.chat.completions.create(
                    model=text_model,
                    messages=fallback_msgs,
                    temperature=0.3,
                    max_tokens=800
                )
        else:
            completion = client.chat.completions.create(
                model=text_model,
                messages=msgs,
                temperature=0.3,
                max_tokens=900
            )

        reply = (completion.choices[0].message.content or "").strip()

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

        if looks_like_noise_for_lang(raw_text, language):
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
