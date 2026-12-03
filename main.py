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

TEXT_FALLBACKS = [
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
    "qwen/qwen3-32b",
    "gemma2-9b-it",
]

VISION_FALLBACKS = [
    "qwen/qwen3.8-27b",
    "meta-llama/llama-4-scout-17b-16e-instruct",
    "meta-llama/llama-4-maverick-17b-128e-instruct",
]

_cached_available_ids: list[str] | None = None

def get_available_models(force_refresh: bool = False) -> list[str]:
    global _cached_available_ids
    if _cached_available_ids is not None and not force_refresh:
        return _cached_available_ids
    try:
        resp = client.models.list()
        ids = [m.id for m in (resp.data or []) if getattr(m, "id", None)]
        if ids:
            _cached_available_ids = ids
            return ids
    except Exception:
        pass
    return _cached_available_ids or []

def get_text_model_chain() -> list[str]:
    avail = get_available_models()
    ordered = []
    for m in TEXT_FALLBACKS:
        if not avail or m in avail:
            ordered.append(m)
    if avail:
        for m in avail:
            low = m.lower()
            if (
                m not in ordered
                and "whisper" not in low
                and "guard" not in low
                and "playai" not in low
                and "tts" not in low
            ):
                ordered.append(m)
    return ordered or TEXT_FALLBACKS

def get_vision_model_chain() -> list[str]:
    avail = get_available_models()
    ordered = []
    for m in VISION_FALLBACKS:
        if not avail or m in avail:
            ordered.append(m)
    return ordered

def strip_images_from_messages(messages: List[dict]) -> List[dict]:
    cleaned = []
    for m in messages:
        role = m.get("role", "user")
        content = m.get("content", "")
        if isinstance(content, list):
            parts = []
            for item in content:
                if isinstance(item, dict) and item.get("type") == "text" and item.get("text"):
                    parts.append(item["text"])
            cleaned.append({
                "role": role,
                "content": "\n".join(parts) if parts else "تم إرفاق صورة، أجب بناءً على السياق المتاح."
            })
        else:
            cleaned.append({"role": role, "content": str(content)})
    return cleaned

def run_chat_with_fallback(messages: List[dict], is_vision: bool = False, temperature: float = 0.3, max_tokens: int = 900, json_mode: bool = False) -> str:
    last_err = None

    if is_vision:
        for v_model in get_vision_model_chain():
            try:
                kwargs = {
                    "model": v_model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                }
                if json_mode:
                    kwargs["response_format"] = {"type": "json_object"}
                comp = client.chat.completions.create(**kwargs)
                txt = (comp.choices[0].message.content or "").strip()
                if txt:
                    return txt
            except Exception as e:
                last_err = e
                get_available_models(force_refresh=True)

    text_msgs = strip_images_from_messages(messages) if is_vision else messages
    for t_model in get_text_model_chain():
        try:
            kwargs = {
                "model": t_model,
                "messages": text_msgs,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
            if json_mode:
                kwargs["response_format"] = {"type": "json_object"}
            comp = client.chat.completions.create(**kwargs)
            txt = (comp.choices[0].message.content or "").strip()
            if txt:
                return txt
        except Exception as e:
            last_err = e
            get_available_models(force_refresh=True)

    raise RuntimeError(str(last_err) if last_err else "تعذر الحصول على رد من نماذج Groq")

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
        content = run_chat_with_fallback(
            messages=[
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": user_prompt},
            ],
            is_vision=False,
            temperature=0.2,
            max_tokens=600,
            json_mode=True,
        )
        parsed = json.loads(content)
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

        reply = run_chat_with_fallback(
            messages=msgs,
            is_vision=payload.is_vision,
            temperature=0.3,
            max_tokens=900,
            json_mode=False,
        )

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
