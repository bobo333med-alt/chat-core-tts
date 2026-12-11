import os
import time
import asyncio
import secrets
import logging
import tempfile
import hashlib
import sqlite3
from contextlib import asynccontextmanager
from typing import List, Optional, Dict, Tuple
from pathlib import Path

import edge_tts
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, FileResponse
from pydantic import BaseModel
from openai import AsyncOpenAI

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("whatsapp-like-chat-core")

# === إعدادات قاعدة البيانات ===
DB_PATH = "chat.db"
UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

def init_db():
    """إنشاء قاعدة البيانات والجداول"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # جدول المستخدمين
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            contact TEXT PRIMARY KEY,
            id TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            lang TEXT DEFAULT 'ar',
            ringtone TEXT DEFAULT 'default',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # جدول الأصدقاء
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS friends (
            user_contact TEXT NOT NULL,
            friend_contact TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (user_contact, friend_contact),
            FOREIGN KEY (user_contact) REFERENCES users(contact),
            FOREIGN KEY (friend_contact) REFERENCES users(contact)
        )
    ''')
    
    # جدول الرسائل
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id TEXT NOT NULL,
            from_contact TEXT NOT NULL,
            text TEXT,
            file_url TEXT,
            file_type TEXT,
            from_lang TEXT DEFAULT 'ar',
            translations TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (from_contact) REFERENCES users(contact)
        )
    ''')
    
    # إنشاء فهارس
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_friends_user ON friends(user_contact)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_friends_friend ON friends(friend_contact)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_messages_chat ON messages(chat_id)')
    
    conn.commit()
    conn.close()
    logger.info("✅ Database initialized")

# تهيئة قاعدة البيانات عند بدء التشغيل
init_db()

# === إعدادات الذكاء الاصطناعي ===
GROQ_KEYS = [k.strip() for k in os.environ.get("GROQ_API_KEYS", "").split(",") if k.strip()]
GROQ_BASE = "https://api.groq.com/openai/v1"
GROQ_TEXT_MODELS = ["llama-3.1-70b-versatile", "llama-3.1-8b-instant"]
GROQ_FAST_MODEL = "llama-3.1-8b-instant"

# === إدارة المستخدمين ===
class UserManager:
    def __init__(self):
        self.lock = asyncio.Lock()

    async def register(self, contact: str, name: str, lang: str = "ar", ringtone: str = "default"):
        async with self.lock:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            try:
                user_id = secrets.token_hex(8)
                cursor.execute(
                    "INSERT OR IGNORE INTO users (contact, id, name, lang, ringtone) VALUES (?, ?, ?, ?, ?)",
                    (contact, user_id, name, lang, ringtone)
                )
                conn.commit()
                
                # جلب بيانات المستخدم
                cursor.execute("SELECT * FROM users WHERE contact = ?", (contact,))
                user = cursor.fetchone()
                if user:
                    return {
                        "contact": user[0],
                        "id": user[1],
                        "name": user[2],
                        "lang": user[3],
                        "ringtone": user[4]
                    }
                return None
            finally:
                conn.close()

    async def get_user(self, contact: str):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT * FROM users WHERE contact = ?", (contact,))
            user = cursor.fetchone()
            if user:
                return {
                    "contact": user[0],
                    "id": user[1],
                    "name": user[2],
                    "lang": user[3],
                    "ringtone": user[4]
                }
            return None
        finally:
            conn.close()

    async def send_friend_request(self, from_contact: str, to_contact: str):
        async with self.lock:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            try:
                # التحقق من وجود المستخدمين
                cursor.execute("SELECT contact FROM users WHERE contact = ?", (from_contact,))
                if not cursor.fetchone():
                    return False
                cursor.execute("SELECT contact FROM users WHERE contact = ?", (to_contact,))
                if not cursor.fetchone():
                    return False
                
                # التحقق من عدم وجود طلب سابق
                cursor.execute(
                    "SELECT status FROM friends WHERE user_contact = ? AND friend_contact = ?",
                    (from_contact, to_contact)
                )
                existing = cursor.fetchone()
                if existing:
                    return False
                
                # إضافة طلب الصداقة
                cursor.execute(
                    "INSERT INTO friends (user_contact, friend_contact, status) VALUES (?, ?, 'pending')",
                    (from_contact, to_contact)
                )
                conn.commit()
                return True
            finally:
                conn.close()

    async def accept_friend_request(self, user_contact: str, friend_contact: str):
        async with self.lock:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            try:
                # تحديث حالة الطلب إلى accepted
                cursor.execute(
                    "UPDATE friends SET status = 'accepted' WHERE user_contact = ? AND friend_contact = ?",
                    (friend_contact, user_contact)
                )
                
                # إضافة الصديق في الاتجاهين
                cursor.execute(
                    "INSERT OR IGNORE INTO friends (user_contact, friend_contact, status) VALUES (?, ?, 'accepted')",
                    (user_contact, friend_contact)
                )
                cursor.execute(
                    "INSERT OR IGNORE INTO friends (user_contact, friend_contact, status) VALUES (?, ?, 'accepted')",
                    (friend_contact, user_contact)
                )
                conn.commit()
                return cursor.rowcount > 0
            finally:
                conn.close()

    async def get_friends(self, contact: str):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        try:
            cursor.execute('''
                SELECT u.contact, u.id, u.name, u.lang, u.ringtone 
                FROM users u
                INNER JOIN friends f ON u.contact = f.friend_contact
                WHERE f.user_contact = ? AND f.status = 'accepted'
            ''', (contact,))
            friends = []
            for row in cursor.fetchall():
                friends.append({
                    "contact": row[0],
                    "id": row[1],
                    "name": row[2],
                    "lang": row[3],
                    "ringtone": row[4]
                })
            return friends
        finally:
            conn.close()

user_manager = UserManager()

# === إدارة المحادثات ===
class ChatManager:
    def __init__(self):
        self.chats = {}  # chat_id -> {"connections": {contact: websocket}}
        self.lock = asyncio.Lock()

    def get_chat_id(self, contact1: str, contact2: str):
        return "_".join(sorted([contact1, contact2]))

    async def add_connection(self, chat_id: str, contact: str, ws: WebSocket):
        async with self.lock:
            if chat_id not in self.chats:
                self.chats[chat_id] = {"connections": {}}
            self.chats[chat_id]["connections"][contact] = ws

    async def remove_connection(self, chat_id: str, contact: str):
        async with self.lock:
            if chat_id in self.chats and contact in self.chats[chat_id]["connections"]:
                del self.chats[chat_id]["connections"][contact]

    async def save_message(self, chat_id: str, from_contact: str, text: str, from_lang: str, translations: dict, file_url: str = None, file_type: str = None):
        async with self.lock:
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            try:
                import json
                cursor.execute(
                    "INSERT INTO messages (chat_id, from_contact, text, from_lang, translations, file_url, file_type) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (chat_id, from_contact, text, from_lang, json.dumps(translations), file_url, file_type)
                )
                conn.commit()
            finally:
                conn.close()

    async def get_history(self, chat_id: str, limit: int = 50):
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        try:
            import json
            cursor.execute(
                "SELECT from_contact, text, from_lang, translations, file_url, file_type, created_at FROM messages WHERE chat_id = ? ORDER BY created_at DESC LIMIT ?",
                (chat_id, limit)
            )
            messages = []
            for row in reversed(cursor.fetchall()):
                translations = json.loads(row[3]) if row[3] else {}
                messages.append({
                    "from": row[0],
                    "text": row[1],
                    "from_lang": row[2],
                    "translations": translations,
                    "file_url": row[4],
                    "file_type": row[5],
                    "time": time.mktime(time.strptime(row[6], "%Y-%m-%d %H:%M:%S")) if row[6] else time.time()
                })
            return messages
        finally:
            conn.close()

chat_manager = ChatManager()

# === نماذج البيانات ===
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

# === دوال الذكاء الاصطناعي ===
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

# === إعداد التطبيق ===
@asynccontextmanager
async def lifespan(app):
    if not GROQ_KEYS:
        logger.error("⚠️ GROQ_API_KEYS empty!")
    else:
        logger.info(f"✅ {len(GROQ_KEYS)} Groq key(s) loaded.")
    yield

app = FastAPI(title="WhatsApp-Like Chat Core", version="2.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# === نقاط النهاية ===

@app.get("/health")
async def health(): 
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM users")
    user_count = cursor.fetchone()[0]
    conn.close()
    return {"ok": True, "users": user_count}

@app.post("/users/register")
async def register_user(req: UserRegisterRequest):
    user = await user_manager.register(req.contact, req.name, req.lang, req.ringtone)
    if user:
        return {"status": "success", "user": user}
    raise HTTPException(400, detail="فشل التسجيل")

@app.post("/friends/request")
async def send_request(req: FriendRequestModel):
    success = await user_manager.send_friend_request(req.from_contact, req.to_contact)
    if success: 
        return {"status": "success", "message": "تم إرسال طلب الصداقة"}
    raise HTTPException(400, detail="فشل في إرسال الطلب (تأكد من وجود المستخدم أو عدم وجود طلب سابق)")

@app.post("/friends/accept")
async def accept_request(req: FriendRequestModel):
    success = await user_manager.accept_friend_request(req.to_contact, req.from_contact)
    if success: 
        return {"status": "success", "message": "تم قبول طلب الصداقة"}
    raise HTTPException(400, detail="فشل في قبول الطلب")

@app.get("/friends/list/{contact}")
async def get_friends_list(contact: str):
    friends = await user_manager.get_friends(contact)
    return {"friends": friends}

@app.post("/upload")
async def upload_file(file: UploadFile = File(...), chat_id: str = Form(...)):
    contents = await file.read()
    file_ext = os.path.splitext(file.filename)[1]
    safe_filename = f"{secrets.token_hex(8)}{file_ext}"
    file_path = UPLOAD_DIR / safe_filename
    
    with open(file_path, "wb") as f:
        f.write(contents)
    
    return {
        "status": "success",
        "file_url": f"/media/{safe_filename}",
        "file_type": file.content_type,
        "chat_id": chat_id
    }

@app.get("/media/{filename}")
async def get_media(filename: str):
    file_path = UPLOAD_DIR / filename
    if file_path.exists():
        return FileResponse(file_path)
    raise HTTPException(404, detail="File not found")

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

# === WebSocket ===
@app.websocket("/ws/{chat_id}")
async def ws_endpoint(websocket: WebSocket, chat_id: str):
    await websocket.accept()
    my_contact = None
    joined = False
    
    try:
        first = await asyncio.wait_for(websocket.receive_json(), timeout=10.0)
        if first.get("type") != "auth":
            await websocket.close(code=1008, reason="Auth required")
            return
        
        my_contact = first.get("contact")
        user = await user_manager.get_user(my_contact)
        if not user:
            await websocket.close(code=1008, reason="Invalid user")
            return

        await chat_manager.add_connection(chat_id, my_contact, websocket)
        joined = True
        
        # إرسال السجل القديم
        history = await chat_manager.get_history(chat_id)
        await websocket.send_json({"type": "history", "data": history})

        while True:
            msg = await websocket.receive_json()
            if msg.get("type") == "message":
                text = (msg.get("text") or "").strip()[:2000]
                from_lang = msg.get("lang", "ar")
                file_url = msg.get("file_url")
                file_type = msg.get("file_type")
                
                if not text and not file_url: continue

                connections = chat_manager.chats.get(chat_id, {}).get("connections", {})
                other_contacts = [c for c in connections.keys() if c != my_contact]
                
                translations = {}
                for other_contact in other_contacts:
                    other_user = await user_manager.get_user(other_contact)
                    other_lang = other_user["lang"] if other_user else "ar"
                    translated_text = await translate_text(text, from_lang, other_lang) if text else ""
                    translations[other_lang] = translated_text
                    
                    target_ws = connections.get(other_contact)
                    if target_ws:
                        try:
                            await target_ws.send_json({
                                "type": "new_message",
                                "from": my_contact,
                                "original": text,
                                "translated": translated_text,
                                "target_lang": other_lang,
                                "file_url": file_url,
                                "file_type": file_type,
                                "time": time.time()
                            })
                        except Exception:
                            pass

                # حفظ الرسالة في قاعدة البيانات
                await chat_manager.save_message(chat_id, my_contact, text, from_lang, translations, file_url, file_type)
                
                await websocket.send_json({"type": "message_sent", "time": time.time()})

    except (WebSocketDisconnect, asyncio.TimeoutError):
        pass
    finally:
        if joined and my_contact:
            await chat_manager.remove_connection(chat_id, my_contact)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
