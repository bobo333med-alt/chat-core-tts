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
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, JSONResponse
from pydantic import BaseModel
from openai import AsyncOpenAI

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("whatsapp-like-chat-core")

# --- إعدادات الذكاء الاصطناعي ---
GROQ_KEYS = [k.strip() for k in os.environ.get("GROQ_API_KEYS", "").split(",") if k.strip()]
GROQ_BASE = "https://api.groq.com/openai/v1"
GROQ_TEXT_MODELS = ["llama-3.1-70b-versatile", "llama-3.1-8b-instant"] # نماذج مستقرة ومجانية عبر Groq
GROQ_FAST_MODEL = "llama-3.1-8b-instant"

# --- إدارة المستخدمين والأصدقاء (في الذاكرة كنموذج أولي) ---
class UserManager:
    def __init__(self):
        self.users = {}  # contact (phone/email) -> {id, name, lang, ringtone, friends: [], requests: []}
        self.lock = asyncio.Lock()

    async def register(self, contact: str, name: str, lang: str = "ar", ringtone: str = "default"):
        async with self.lock:
            if contact not in self.users:
                self.users[contact] = {
                    "id": secrets.token_hex(8),
                    "name": name,
                    "lang": lang,
                    "ringtone": ringtone,
                    "friends": [],
                    "requests": []
                }
            return self.users[contact]

    async def send_friend_request(self, from_contact: str, to_contact: str):
        async with self.lock:
            if to_contact in self.users and from_contact in self.users:
                if from_contact not in self.users[to_contact]["requests"] and \
                   from_contact not in self.users[to_contact]["friends"]:
                    self.users[to_contact]["requests"].append(from_contact)
                    return True
            return False

    async def accept_friend_request(self, user_contact: str, friend_contact: str):
        async with self.lock:
            if user_contact in self.users and friend_contact in self.users:
                if friend_contact in self.users[user_contact]["requests"]:
                    self.users[user_contact]["requests"].remove(friend_contact)
                    if friend_contact not in self.users[user_contact]["friends"]:
                        self.users[user_contact]["friends"].append(friend_contact)
                    if user_contact not in self.users[friend_contact]["friends"]:
                        self.users[friend_contact]["friends"].append(user_contact)
                    return True
            return False

    async def get_friends(self, contact: str):
        async with self.lock:
            if contact not in self.users: return []
            return [self.users[f] for f in self.users[contact]["friends"] if f in self.users]

user_manager = UserManager()

# --- إدارة المحادثات الفردية (1-on-1) ---
class ChatManager:
    def __init__(self):
        self.chats = {}  # chat_id -> {"history": [], "connections": {contact: websocket}}
        self.lock = asyncio.Lock()

    def get_chat_id(self, contact1: str, contact2: str):
        return "_".join(sorted([contact1, contact2]))

    async def add_connection(self, chat_id: str, contact: str, ws: WebSocket):
        async with self.lock:
            if chat_id not in self.chats:
                self.chats[chat_id] = {"history": [], "connections": {}}
            self.chats[chat_id]["connections"][contact] = ws

    async def remove_connection(self, chat_id: str, contact: str):
        async with self.lock:
            if chat_id in self.chats and contact in self.chats[chat_id]["connections"]:
                del self.chats[chat_id]["connections"][contact]

    async def add_history(self, chat_id: str, entry: dict):
        async with self.lock:
            if chat_id not in self.chats:
                self.chats[chat_id] = {"history": [], "connections": {}}
            self.chats[chat_id]["history"].append(entry)
            self.chats[chat_id]["history"] = self.chats[chat_id]["history"][-50:] # الاحتفاظ بآخر 50 رسالة

chat_manager = ChatManager()

# --- نماذج البيانات (Pydantic) ---
class UserRegisterRequest(BaseModel):
    contact: str
    name: str
    lang: str = "ar"
    ringtone: str = "default"

class FriendRequestModel(BaseModel):
    from_contact: str
    to_contact: str

class ChatMessageModel(BaseModel):
    chat_id: str
    from_contact: str
    text: str
    from_lang: str

class TTSRequest(BaseModel):
    text: str
    lang: str = "ar"
    voice: str = "woman"

# --- دوال المساعدة للذكاء الاصطناعي ---
_groq_idx = {"i": 0}
def next_groq_key():
    if not GROQ_KEYS: raise HTTPException(503, detail="لا يوجد مفتاح Groq.")
    k = GROQ_KEYS[_groq_idx["i"] % len(GROQ_KEYS)]
    _groq_idx["i"] += 1
    return k

async def call_groq(messages, models, temperature=0.7, max_tokens=2000, timeout=30.0):
    last_err = "no model tried"
    for model in models:
        key = next_groq_key()
        client = AsyncOpenAI(base_url=GROQ_BASE, api_key=key, timeout=timeout)
        try:
            r = await client.chat.completions.create(model=model, messages=messages, temperature=temperature, max_tokens=max_tokens)
            return r.choices[0].message.content
        except Exception as e:
            last_err = str(e)
            if "rate_limit" in last_err or "429" in last_err: await asyncio.sleep(0.8)
            continue
    raise HTTPException(502, f"خطأ Groq: {last_err[:200]}")

LANG_NAMES = {"ar": "Arabic", "fr": "French", "en": "English", "de": "German", "tr": "Turkish", "it": "Italian", "zh": "Chinese", "ru": "Russian", "es": "Spanish", "pt": "Portuguese"}
_trans_cache: Dict[str, Tuple[str, float]] = {}

async def translate_text(text: str, src_lang: str, tgt_lang: str) -> str:
    if not text or not text.strip() or src_lang == tgt_lang: return text
    k = f"{src_lang}:{tgt_lang}:{hashlib.sha1(text.encode('utf-8')).hexdigest()}"
    item = _trans_cache.get(k)
    if item and time.time() - item[1] < 3600: return item[0]
    try:
        result = await call_groq(
            messages=[
                {"role": "system", "content": f"Translate from {LANG_NAMES.get(src_lang, src_lang)} to {LANG_NAMES.get(tgt_lang, tgt_lang)}. Output ONLY the translation."},
                {"role": "user", "content": text},
            ],
            models=[GROQ_FAST_MODEL], temperature=0.0, max_tokens=800, timeout=20.0
        )
        out = (result or "").strip().strip('"').strip("'")
        if out:
            _trans_cache[k] = (out, time.time())
            return out
        return text
    except Exception:
        return text

# --- إعداد التطبيق ---
@asynccontextmanager
async def lifespan(app):
    if not GROQ_KEYS:
        logger.error("⚠️ GROQ_API_KEYS empty!")
    else:
        logger.info(f"✅ {len(GROQ_KEYS)} Groq key(s) loaded.")
    yield

app = FastAPI(title="WhatsApp-Like Chat Core", version="2.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# --- نقاط النهاية (Endpoints) ---

@app.get("/health")
async def health(): return {"ok": True, "users": len(user_manager.users)}

@app.post("/users/register")
async def register_user(req: UserRegisterRequest):
    user = await user_manager.register(req.contact, req.name, req.lang, req.ringtone)
    return {"status": "success", "user": user}

@app.post("/friends/request")
async def send_request(req: FriendRequestModel):
    success = await user_manager.send_friend_request(req.from_contact, req.to_contact)
    if success: return {"status": "success", "message": "تم إرسال طلب الصداقة"}
    raise HTTPException(400, detail="فشل في إرسال الطلب (تأكد من وجود المستخدم)")

@app.post("/friends/accept")
async def accept_request(req: FriendRequestModel):
    success = await user_manager.accept_friend_request(req.to_contact, req.from_contact)
    if success: return {"status": "success", "message": "تم قبول طلب الصداقة"}
    raise HTTPException(400, detail="فشل في قبول الطلب")

@app.get("/friends/list/{contact}")
async def get_friends_list(contact: str):
    friends = await user_manager.get_friends(contact)
    return {"friends": friends}

@app.post("/upload")
async def upload_file(file: UploadFile = File(...), chat_id: str = Form(...)):
    # حفظ الملف مؤقتاً (في الإنتاج، استخدم S3 أو خادم ملفات مخصص)
    contents = await file.read()
    file_ext = os.path.splitext(file.filename)[1]
    safe_filename = f"{secrets.token_hex(8)}{file_ext}"
    
    # هنا يمكنك إضافة منطق حفظ الملف في مجلد آمن
    # with open(f"uploads/{safe_filename}", "wb") as f:
    #     f.write(contents)
    
    return {
        "status": "success",
        "file_url": f"/media/{safe_filename}", # رابط وهمي للعرض
        "file_type": file.content_type,
        "chat_id": chat_id
    }

@app.post("/tts")
async def tts_endpoint(req: TTSRequest):
    text = (req.text or "").strip()
    if not text: raise HTTPException(400, detail="text فارغ")
    
    TTS_VOICES = {
        "ar": {"man": "ar-SA-HamedNeural", "woman": "ar-SA-ZariyahNeural"},
        "en": {"man": "en-US-GuyNeural", "woman": "en-US-JennyNeural"},
        "fr": {"man": "fr-FR-HenriNeural", "woman": "fr-FR-DeniseNeural"},
    }
    voices = TTS_VOICES.get(req.lang, TTS_VOICES["ar"])
    voice_name = voices.get(req.voice, voices["woman"])
    
    try:
        communicate = edge_tts.Communicate(text, voice_name)
        buf = bytearray()
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio": buf.extend(chunk["data"])
        return Response(content=bytes(buf), media_type="audio/mpeg")
    except Exception as e: 
        raise HTTPException(503, detail=f"TTS Error: {e}")

# --- WebSocket للمحادثات الفورية مع الترجمة ---
@app.websocket("/ws/{chat_id}")
async def ws_endpoint(websocket: WebSocket, chat_id: str):
    await websocket.accept()
    my_contact = None
    joined = False
    
    try:
        # 1. المصادقة الأولية
        first = await asyncio.wait_for(websocket.receive_json(), timeout=10.0)
        if first.get("type") != "auth":
            await websocket.close(code=1008, reason="Auth required")
            return
        
        my_contact = first.get("contact")
        if not my_contact or my_contact not in user_manager.users:
            await websocket.close(code=1008, reason="Invalid user")
            return

        # 2. التحقق من أن المحادثة صحيحة (المستخدم طرف فيها)
        # (في التطبيق الفعلي، نتحقق أن chat_id يتطابق مع get_chat_id(my_contact, friend_contact))
        
        await chat_manager.add_connection(chat_id, my_contact, websocket)
        joined = True
        
        # إرسال السجل القديم
        history = chat_manager.chats.get(chat_id, {}).get("history", [])
        await websocket.send_json({"type": "history", "data": history})

        # 3. حلقة استقبال الرسائل
        while True:
            msg = await websocket.receive_json()
            if msg.get("type") == "message":
                text = (msg.get("text") or "").strip()[:2000]
                from_lang = msg.get("lang", "ar")
                if not text: continue

                # الحصول على جهات الاتصال الأخرى في هذه المحادثة
                connections = chat_manager.chats.get(chat_id, {}).get("connections", {})
                other_contacts = [c for c in connections.keys() if c != my_contact]
                
                # حفظ الرسالة الأصلية
                entry = {"from": my_contact, "text": text, "from_lang": from_lang, "time": time.time(), "translations": {}}
                
                # الترجمة لكل مشارك آخر حسب لغته
                for other_contact in other_contacts:
                    other_lang = user_manager.users.get(other_contact, {}).get("lang", "ar")
                    translated_text = await translate_text(text, from_lang, other_lang)
                    entry["translations"][other_lang] = translated_text
                    
                    # إرسال الرسالة المترجمة للطرف الآخر
                    target_ws = connections.get(other_contact)
                    if target_ws:
                        try:
                            await target_ws.send_json({
                                "type": "new_message",
                                "from": my_contact,
                                "original": text,
                                "translated": translated_text,
                                "target_lang": other_lang,
                                "time": entry["time"]
                            })
                        except Exception:
                            pass

                # حفظ في السجل
                await chat_manager.add_history(chat_id, entry)
                
                # تأكيد المرسل
                await websocket.send_json({"type": "message_sent", "time": entry["time"]})

    except (WebSocketDisconnect, asyncio.TimeoutError):
        pass
    finally:
        if joined and my_contact:
            await chat_manager.remove_connection(chat_id, my_contact)
