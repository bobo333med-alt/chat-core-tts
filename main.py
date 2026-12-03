import os
import json
from fastapi import FastAPI, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from groq import Groq

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ضع مفتاح Groq هنا أو في متغيرات البيئة GROQ_API_KEY
client = Groq(api_key=os.environ.get("GROQ_API_KEY", "YOUR_GROQ_API_KEY"))

# تلميح يساعد Whisper على التقاط اللهجة التونسية والعربية المختلطة بالفرنسية
DIALECT_PROMPT = (
    "محادثة باللهجة التونسية والعربية العامية مع كلمات فرنسية مثل: "
    "شنوة، باهي، يعطيك الصحة، مريقل، برشا، توا، علاش، كيفاش، d'accord، ça va، problème، تطبيق."
)

def fix_context_with_llama(raw_text: str, context_messages: list, target_lang: str = "same") -> str:
    if not raw_text or len(raw_text.strip()) < 2:
        return ""

    history_str = "\n".join([f"- {msg}" for msg in context_messages[-3:]]) if context_messages else "لا يوجد سياق سابق"

    system_prompt = (
        "أنت مساعد ذكي متخصص في فهم اللهجات العربية (خاصة التونسية والمغاربية) وتصحيح أخطاء التفريغ الصوتي حسب السياق.\n"
        "المهمة:\n"
        "1. اقرأ سياق المحادثة السابقة لفهم الموضوع.\n"
        "2. صحح الكلمات الممسوخة أو الخاطئة في النص الجديد الناتجة عن النطق العامي أو خلط الفرنسية.\n"
        "3. إذا كانت لغة الهدف 'same' أعد كتابة الجملة مصححة وواضحة بنفس اللغة/اللهجة. وإذا طُلب لغة ترجمة معينة ترجم المعنى الحقيقي بدقة.\n"
        "4. أرجع النص النهائي فقط بدون أي مقدمات أو شروحات."
    )

    user_prompt = (
        f"سياق آخر رسائل المحادثة:\n{history_str}\n\n"
        f"النص الخام الملتقط:\n{raw_text}\n\n"
        f"لغة الإخراج المطلوبة: {target_lang}"
    )

    completion = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        temperature=0.2,
        max_tokens=300
    )
    return completion.choices[0].message.content.strip()

@app.post("/transcribe")
async def transcribe_audio(
    file: UploadFile = File(...),
    context: str = Form("[]"),
    target_lang: str = Form("same")
):
    audio_bytes = await file.read()
    
    # تجاهل الملفات الصغيرة جداً (صمت أو نقرة خاطئة)
    if len(audio_bytes) < 3000:
        return {"text": "", "raw": ""}

    try:
        context_list = json.loads(context)
    except Exception:
        context_list = []

    # 1. التفريغ الصوتي السريع مع تلميح اللهجة
    transcription = client.audio.transcriptions.create(
        file=(file.filename or "audio.webm", audio_bytes),
        model="whisper-large-v3-turbo",
        prompt=DIALECT_PROMPT,
        response_format="json",
        temperature=0.0
    )
    raw_text = transcription.text.strip()

    # فلترة هلوسات Whisper الشائعة عند الصمت
    hallucinations = ["اشتركوا في القناة", "ترجمة نانسي", "شكراً للمشاهدة", "Subtitles by"]
    if any(h in raw_text for h in hallucinations):
        return {"text": "", "raw": raw_text}

    # 2. التصحيح السياقي عبر Llama 3.3
    corrected_text = fix_context_with_llama(raw_text, context_list, target_lang)

    return {"text": corrected_text, "raw": raw_text}

class TextRequest(BaseModel):
    text: str
    context: list = []
    target_lang: str = "same"

@app.post("/correct-text")
async def correct_text(req: TextRequest):
    corrected = fix_context_with_llama(req.text, req.context, req.target_lang)
    return {"text": corrected}
