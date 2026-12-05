import os
import base64
import io
import json
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from groq import Groq
import edge_tts

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # في الإنتاج، ضع رابط GitHub Pages الخاص بك
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# قراءة مفتاح Groq من بيئة Render
groq_keys = os.environ.get("GROQ_API_KEYS", "").split(",")
groq_client = Groq(api_key=groq_keys[0] if groq_keys else "")

# أصوات Edge-TTS
VOICE_MAP = {
    "ar": "ar-SA-HamedNeural",
    "en": "en-US-JennyNeural",
    "fr": "fr-FR-DeniseNeural",
}

async def process_audio(base64_audio: str, source_lang: str, target_lang: str):
    try:
        # 1. تحويل الصوت من Base64
        audio_data = base64.b64decode(base64_audio)
        audio_file = ("chunk.webm", audio_data, "audio/webm")
        
        # 2. تحويل الصوت إلى نص (Whisper via Groq)
        transcription = groq_client.audio.transcriptions.create(
            file=audio_file,
            model="whisper-large-v3-turbo", # أسرع نموذج
            response_format="text",
            language=source_lang if source_lang != "auto" else None
        )
        
        text = transcription.strip()
        # فلتر لمنع الهلوسة
        if not text or len(text) < 2:
            return None, None, None
        
        # 3. ترجمة النص (LLM via Groq)
        prompt = f"Translate the following text from {source_lang} to {target_lang}. Reply ONLY with the translation, no explanations:\n\n{text}"
        chat = groq_client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model="llama-3.1-8b-instant", # أو gpt-oss-20b إن كان متاحاً لك
            temperature=0.1,
        )
        translated_text = chat.choices[0].message.content.strip()
        
        # 4. تحويل النص المترجم إلى صوت (Edge-TTS)
        voice = VOICE_MAP.get(target_lang, "en-US-JennyNeural")
        tts = edge_tts.Communicate(translated_text, voice)
        
        audio_buffer = io.BytesIO()
        async for chunk in tts.stream():
            if chunk["type"] == "audio":
                audio_buffer.write(chunk["data"])
                
        audio_base64_out = base64.b64encode(audio_buffer.getvalue()).decode('utf-8')
        
        return text, translated_text, audio_base64_out

    except Exception as e:
        print(f"Error processing audio: {e}")
        return None, None, None

@app.websocket("/ws/translate-stream")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    print("🔗 عميل متصل للترجمة المباشرة")
    
    try:
        while True:
            data = await websocket.receive_text()
            payload = json.loads(data)
            
            b64_audio = payload.get("audio")
            src = payload.get("source_lang", "ar")
            tgt = payload.get("target_lang", "en")
            
            if not b64_audio:
                continue
                
            text, translation, audio_out = await process_audio(b64_audio, src, tgt)
            
            if text and translation:
                await websocket.send_json({
                    "text": text,
                    "translation": translation,
                    "audio_base64": audio_out
                })
                
    except WebSocketDisconnect:
        print("❌ عميل قطع الاتصال")
    except Exception as e:
        print(f"WebSocket Error: {e}")

@app.get("/health")
def health():
    return {"status": "ok"}
