import os
import tempfile
from typing import Optional
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
import httpx
import edge_tts

app = FastAPI(title="Chat-Core Direct Translator")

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


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "groq_keys_count": len(get_keys("GROQ_API_KEYS")),
        "openrouter_keys_count": len(get_keys("OPENROUTER_API_KEYS")),
        "languages": list(SUPPORTED_LANGS.keys()),
    }


async def groq_transcribe(file_bytes: bytes, filename: str, content_type: str, lang: Optional[str] = None) -> str:
    keys = get_keys("GROQ_API_KEYS")
    if not keys:
        raise HTTPException(status_code=500, detail="GROQ_API_KEYS غير مضبوطة")

    last_err = "فشل التفريغ الصوتي"
    for key in keys:
        try:
            async with httpx.AsyncClient(timeout=90.0) as client:
                files = {"file": (filename or "audio.webm", file_bytes, content_type or "audio/webm")}
                data = {
                    "model": "whisper-large-v3",
                    "response_format": "json",
                    "temperature": "0",
                }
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
                    return text
                last_err = f"Groq STT {resp.status_code}: {resp.text[:180]}"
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

    system_prompt = (
        f"You are a faithful, complete translator from {src_name} ({source_lang}) to {tgt_name} ({target_lang}). "
        "Translate every single word and sentence accurately without summarizing, shortening, skipping, or omitting anything. "
        "Output ONLY the complete translation."
    )

    errors = []

    for key in get_keys("GROQ_API_KEYS"):
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                resp = await client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                    json={
                        "model": "llama-3.3-70b-versatile",
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": text},
                        ],
                        "max_tokens": 4096,
                        "temperature": 0.1,
                    },
                )
                if resp.status_code == 200:
                    out = (resp.json()["choices"][0]["message"]["content"] or "").strip()
                    if out:
                        return out
                errors.append(f"Groq {resp.status_code}: {resp.text[:120]}")
        except Exception as e:
            errors.append(f"Groq err: {e}")

    for key in get_keys("OPENROUTER_API_KEYS"):
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                resp = await client.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                    json={
                        "model": "openrouter/free",
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": text},
                        ],
                        "max_tokens": 4096,
                        "temperature": 0.1,
                    },
                )
                if resp.status_code == 200:
                    out = (resp.json()["choices"][0]["message"]["content"] or "").strip()
                    if out:
                        return out
                errors.append(f"OR {resp.status_code}: {resp.text[:120]}")
        except Exception as e:
            errors.append(f"OR err: {e}")

    raise HTTPException(status_code=502, detail="فشلت الترجمة: " + (" | ".join(errors) if errors else "لا توجد مفاتيح"))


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

    transcript = await groq_transcribe(
        content,
        file.filename or "audio.webm",
        file.content_type or "audio/webm",
        source_lang,
    )
    if not transcript:
        return {"transcript": "", "translated_text": ""}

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
        communicate = edge_tts.Communicate(text=text[:4000], voice=voice)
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
