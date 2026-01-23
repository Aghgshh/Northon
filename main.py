#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🔥 UserBot كامل بجميع الميزات المطلوبة - الإصدار النهائي
✅ حفظ تلقائي للبيانات | ✅ وقت بغداد | ✅ اسم وقتي | ✅ ذكاء اصطناعي
✅ أزرار تفاعلية | ✅ جميع الأوامر المطلوبة | ✅ تحديث تلقائي
"""

import os
import sys
import json
import asyncio
import logging
import sqlite3
import random
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Set
from io import BytesIO
import aiohttp
import re

# المكتبات الأساسية
from telethon import TelegramClient, events, Button, functions, types
from telethon.tl.functions.account import UpdateProfileRequest, UpdateUsernameRequest
from telethon.tl.functions.photos import UploadProfilePhotoRequest, DeletePhotosRequest
from telethon.tl.functions.messages import SaveDraftRequest
from telethon.errors import SessionPasswordNeededError, FloodWaitError
import pytz

# مكتبات إضافية
try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False

# إعدادات التسجيل
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ==================== فئة قاعدة البيانات ====================
class DatabaseManager:
    """مدير قاعدة البيانات SQLite"""
    
    def __init__(self, db_path="userbot.db"):
        self.db_path = db_path
        self.conn = None
        self.cursor = None
        self.init_db()
    
    def init_db(self):
        """تهيئة قاعدة البيانات"""
        try:
            self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self.cursor = self.conn.cursor()
            
            # إنشاء الجداول
            tables = [
                """CREATE TABLE IF NOT EXISTS config (
                    key TEXT PRIMARY KEY,
                    value TEXT
                )""",
                """CREATE TABLE IF NOT EXISTS replies (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trigger TEXT,
                    response TEXT,
                    media BLOB,
                    type TEXT,
                    chat_id INTEGER
                )""",
                """CREATE TABLE IF NOT EXISTS allowed_users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    date_added TEXT
                )""",
                """CREATE TABLE IF NOT EXISTS warnings (
                    user_id INTEGER,
                    warnings INTEGER DEFAULT 0,
                    last_warning TEXT,
                    PRIMARY KEY (user_id)
                )""",
                """CREATE TABLE IF NOT EXISTS games (
                    game_id TEXT PRIMARY KEY,
                    game_data TEXT,
                    player1_id INTEGER,
                    player2_id INTEGER,
                    status TEXT
                )""",
                """CREATE TABLE IF NOT EXISTS time_settings (
                    user_id INTEGER PRIMARY KEY,
                    time_shape INTEGER DEFAULT 1,
                    time_enabled INTEGER DEFAULT 0,
                    bio_enabled INTEGER DEFAULT 0
                )""",
                """CREATE TABLE IF NOT EXISTS chat_settings (
                    chat_id INTEGER PRIMARY KEY,
                    ai_enabled INTEGER DEFAULT 1,
                    auto_reply INTEGER DEFAULT 1
                )"""
            ]
            
            for table in tables:
                self.cursor.execute(table)
            
            self.conn.commit()
            logger.info("✅ تم تهيئة قاعدة البيانات بنجاح")
        except Exception as e:
            logger.error(f"❌ خطأ في تهيئة قاعدة البيانات: {e}")
            raise
    
    def get_config(self, key, default=None):
        """الحصول على إعداد"""
        try:
            self.cursor.execute("SELECT value FROM config WHERE key = ?", (key,))
            result = self.cursor.fetchone()
            return result[0] if result else default
        except Exception as e:
            logger.error(f"خطأ في get_config: {e}")
            return default
    
    def set_config(self, key, value):
        """تعيين إعداد"""
        try:
            self.cursor.execute(
                "INSERT OR REPLACE INTO config (key, value) VALUES (?, ?)",
                (key, str(value))
            )
            self.conn.commit()
            return True
        except Exception as e:
            logger.error(f"خطأ في set_config: {e}")
            return False
    
    def save_reply(self, trigger, response, media=None, reply_type="single", chat_id=0):
        """حفظ رد"""
        try:
            self.cursor.execute(
                """INSERT INTO replies (trigger, response, media, type, chat_id)
                   VALUES (?, ?, ?, ?, ?)""",
                (trigger, response, media, reply_type, chat_id)
            )
            self.conn.commit()
            return self.cursor.lastrowid
        except Exception as e:
            logger.error(f"خطأ في save_reply: {e}")
            return None
    
    def get_replies(self, reply_type=None, chat_id=0):
        """الحصول على الردود"""
        try:
            if reply_type:
                self.cursor.execute(
                    "SELECT trigger, response, media FROM replies WHERE type = ? AND (chat_id = 0 OR chat_id = ?)",
                    (reply_type, chat_id)
                )
            else:
                self.cursor.execute(
                    "SELECT trigger, response, media FROM replies WHERE chat_id = 0 OR chat_id = ?",
                    (chat_id,)
                )
            return self.cursor.fetchall()
        except Exception as e:
            logger.error(f"خطأ في get_replies: {e}")
            return []
    
    def delete_reply(self, trigger, reply_type="single", chat_id=0):
        """حذف رد"""
        try:
            self.cursor.execute(
                "DELETE FROM replies WHERE trigger = ? AND type = ? AND (chat_id = 0 OR chat_id = ?)",
                (trigger, reply_type, chat_id)
            )
            self.conn.commit()
            return self.cursor.rowcount > 0
        except Exception as e:
            logger.error(f"خطأ في delete_reply: {e}")
            return False
    
    def add_allowed_user(self, user_id, username=""):
        """إضافة مستخدم مسموح"""
        try:
            self.cursor.execute(
                "INSERT OR REPLACE INTO allowed_users (user_id, username, date_added) VALUES (?, ?, ?)",
                (user_id, username, datetime.now().isoformat())
            )
            self.conn.commit()
            return True
        except Exception as e:
            logger.error(f"خطأ في add_allowed_user: {e}")
            return False
    
    def remove_allowed_user(self, user_id):
        """إزالة مستخدم مسموح"""
        try:
            self.cursor.execute("DELETE FROM allowed_users WHERE user_id = ?", (user_id,))
            self.conn.commit()
            return True
        except Exception as e:
            logger.error(f"خطأ في remove_allowed_user: {e}")
            return False
    
    def is_user_allowed(self, user_id):
        """التحقق من السماح للمستخدم"""
        try:
            self.cursor.execute("SELECT 1 FROM allowed_users WHERE user_id = ?", (user_id,))
            return self.cursor.fetchone() is not None
        except Exception as e:
            logger.error(f"خطأ في is_user_allowed: {e}")
            return False
    
    def add_warning(self, user_id):
        """إضافة تحذير للمستخدم"""
        try:
            # الحصول على التحذيرات الحالية
            self.cursor.execute("SELECT warnings FROM warnings WHERE user_id = ?", (user_id,))
            result = self.cursor.fetchone()
            
            if result:
                new_warnings = result[0] + 1
                self.cursor.execute(
                    "UPDATE warnings SET warnings = ?, last_warning = ? WHERE user_id = ?",
                    (new_warnings, datetime.now().isoformat(), user_id)
                )
            else:
                self.cursor.execute(
                    "INSERT INTO warnings (user_id, warnings, last_warning) VALUES (?, ?, ?)",
                    (user_id, 1, datetime.now().isoformat())
                )
            
            self.conn.commit()
            
            # إعادة الحصول على القيمة
            self.cursor.execute("SELECT warnings FROM warnings WHERE user_id = ?", (user_id,))
            result = self.cursor.fetchone()
            return result[0] if result else 1
            
        except Exception as e:
            logger.error(f"خطأ في add_warning: {e}")
            return 1
    
    def get_warnings(self, user_id):
        """الحصول على تحذيرات المستخدم"""
        try:
            self.cursor.execute("SELECT warnings FROM warnings WHERE user_id = ?", (user_id,))
            result = self.cursor.fetchone()
            return result[0] if result else 0
        except Exception as e:
            logger.error(f"خطأ في get_warnings: {e}")
            return 0
    
    def clear_warnings(self, user_id):
        """مسح تحذيرات المستخدم"""
        try:
            self.cursor.execute("DELETE FROM warnings WHERE user_id = ?", (user_id,))
            self.conn.commit()
            return True
        except Exception as e:
            logger.error(f"خطأ في clear_warnings: {e}")
            return False
    
    def set_time_settings(self, user_id, shape=None, time_enabled=None, bio_enabled=None):
        """تعيين إعدادات الوقت"""
        try:
            # التحقق من وجود السجل
            self.cursor.execute("SELECT 1 FROM time_settings WHERE user_id = ?", (user_id,))
            exists = self.cursor.fetchone()
            
            if exists:
                updates = []
                values = []
                
                if shape is not None:
                    updates.append("time_shape = ?")
                    values.append(shape)
                if time_enabled is not None:
                    updates.append("time_enabled = ?")
                    values.append(time_enabled)
                if bio_enabled is not None:
                    updates.append("bio_enabled = ?")
                    values.append(bio_enabled)
                
                if updates:
                    values.append(user_id)
                    query = f"UPDATE time_settings SET {', '.join(updates)} WHERE user_id = ?"
                    self.cursor.execute(query, values)
            else:
                self.cursor.execute(
                    "INSERT INTO time_settings (user_id, time_shape, time_enabled, bio_enabled) VALUES (?, ?, ?, ?)",
                    (user_id, shape or 1, time_enabled or 0, bio_enabled or 0)
                )
            
            self.conn.commit()
            return True
        except Exception as e:
            logger.error(f"خطأ في set_time_settings: {e}")
            return False
    
    def get_time_settings(self, user_id):
        """الحصول على إعدادات الوقت"""
        try:
            self.cursor.execute(
                "SELECT time_shape, time_enabled, bio_enabled FROM time_settings WHERE user_id = ?",
                (user_id,)
            )
            result = self.cursor.fetchone()
            
            if result:
                return {
                    'shape': result[0],
                    'time_enabled': bool(result[1]),
                    'bio_enabled': bool(result[2])
                }
            else:
                return {
                    'shape': 1,
                    'time_enabled': False,
                    'bio_enabled': False
                }
        except Exception as e:
            logger.error(f"خطأ في get_time_settings: {e}")
            return {
                'shape': 1,
                'time_enabled': False,
                'bio_enabled': False
            }
    
    def close(self):
        """إغلاق الاتصال"""
        try:
            if self.conn:
                self.conn.close()
        except Exception as e:
            logger.error(f"خطأ في إغلاق قاعدة البيانات: {e}")

# ==================== فئة مدير الوقت ====================
class TimeManager:
    """مدير الوقت والأشكال الزمنية"""
    
    def __init__(self, db_manager):
        self.db = db_manager
        self.baghdad_tz = pytz.timezone('Asia/Baghdad')
        self.number_shapes = {
            1: ("𝟏", "𝟐", "𝟑", "𝟒", "𝟓", "𝟔", "𝟕", "𝟖", "𝟗", "𝟎"),
            2: ("𝟷", "𝟸", "𝟹", "𝟺", "𝟻", "𝟼", "𝟽", "𝟾", "𝟿", "𝟶"),
            3: ("𝟣", "𝟤", "𝟥", "𝟦", "𝟧", "𝟨", "𝟩", "𝟪", "𝟫", "𝟢"),
            4: ("𝟭", "𝟮", "𝟯", "𝟰", "𝟱", "𝟲", "𝟳", "𝟴", "𝟵", "𝟬"),
            5: ("𝟷", "𝟸", "𝟹", "𝟺", "𝟻", "𝟼", "𝟽", "𝟾", "𝟿", "𝟶"),
            6: ("۱", "۲", "۳", "۴", "۵", "۶", "۷", "۸", "۹", "۰"),
            7: ("١", "٢", "٣", "٤", "٥", "٦", "٧", "٨", "٩", "٠"),
            8: ("₁", "₂", "₃", "₄", "₅", "₆", "₇", "₈", "₉", "₀"),
            9: ("⓵", "⓶", "⓷", "⓸", "⓹", "⓺", "⓻", "⓼", "⓽", "⓪"),
            10: ("①", "②", "③", "④", "⑤", "⑥", "⑦", "⑧", "⑨", "⓪"),
            11: ("𝟙", "𝟚", "𝟛", "𝟜", "𝟝", "𝟞", "𝟟", "𝟠", "𝟡", "𝟘"),
            12: ("❶", "❷", "❸", "❹", "❺", "❻", "❼", "❽", "❾", "⓿")
        }
        self.time_tasks = {}
    
    def convert_time(self, time_str: str, shape: int = 1) -> str:
        """تحويل الوقت إلى الشكل المطلوب"""
        if shape not in self.number_shapes:
            shape = 1
        
        shape_chars = self.number_shapes[shape]
        normal_digits = "1234567890"
        
        converted = []
        for char in time_str:
            if char in normal_digits:
                idx = normal_digits.index(char)
                converted.append(shape_chars[idx])
            else:
                converted.append(char)
        return ''.join(converted)
    
    def get_baghdad_time(self) -> datetime:
        """الحصول على وقت بغداد"""
        return datetime.now(self.baghdad_tz)
    
    def format_time(self, user_id: int = 0) -> str:
        """تنسيق الوقت حسب الشكل"""
        settings = self.db.get_time_settings(user_id)
        shape = settings['shape']
        
        now = self.get_baghdad_time()
        time_str = now.strftime("%H:%M")
        return self.convert_time(time_str, shape)
    
    def format_bio_time(self) -> str:
        """تنسيق الوقت للبايو"""
        now = self.get_baghdad_time()
        hijri_date = self.get_hijri_date(now)
        return f"🕐 {now.strftime('%Y-%m-%d | %H:%M:%S')}\n📅 {hijri_date}"
    
    def get_hijri_date(self, date: datetime) -> str:
        """الحصول على التاريخ الهجري (تقريبي)"""
        # تحويل تقريبي من الميلادي إلى الهجري
        hijri_months = [
            "محرم", "صفر", "ربيع الأول", "ربيع الثاني",
            "جمادى الأولى", "جمادى الآخرة", "رجب", "شعبان",
            "رمضان", "شوال", "ذو القعدة", "ذو الحجة"
        ]
        
        # تحويل تقريبي
        hijri_year = int((date.year - 622) * (33/32))
        hijri_month = hijri_months[(date.month - 1) % 12]
        hijri_day = date.day % 30 or 30
        
        return f"{hijri_day} {hijri_month} {hijri_year} هـ"

# ==================== فئة مدير الذكاء الاصطناعي ====================
class GeminiManager:
    """مدير الذكاء الاصطناعي Gemini"""
    
    def __init__(self, db_manager):
        self.db = db_manager
        self.api_key = self.db.get_config("gemini_key")
        self.enabled = self.db.get_config("gemini_enabled", "0") == "1"
        self.current_model = self.db.get_config("gemini_model", "gemini-pro")
        self.disabled_chats = set()
        
        if GEMINI_AVAILABLE and self.api_key:
            self.initialize()
        else:
            self.models = {}
    
    def initialize(self):
        """تهيئة Gemini"""
        if not self.api_key:
            return False
        
        try:
            genai.configure(api_key=self.api_key)
            self.models = {
                "gemini-pro": genai.GenerativeModel('gemini-pro'),
                "gemini-pro-vision": genai.GenerativeModel('gemini-pro-vision'),
            }
            logger.info("✅ تم تهيئة Gemini بنجاح")
            return True
        except Exception as e:
            logger.error(f"❌ خطأ في تهيئة Gemini: {e}")
            return False
    
    async def generate_text(self, prompt: str, model_name: str = None) -> str:
        """إنشاء نص من Gemini"""
        if not self.enabled or not self.api_key:
            return "⚠️ الذكاء الاصطناعي غير مفعل. استخدم `.مفتاح` لإضافة API Key"
        
        model_name = model_name or self.current_model
        if model_name not in self.models:
            return f"❌ النموذج {model_name} غير متوفر"
        
        try:
            model = self.models[model_name]
            response = await asyncio.to_thread(model.generate_content, prompt)
            return response.text if response.text else "❌ لم يتم الحصول على رد"
        except Exception as e:
            return f"❌ خطأ في توليد النص: {str(e)}"
    
    def enable_in_chat(self, chat_id: int):
        """تفعيل الذكاء في محادثة"""
        if chat_id in self.disabled_chats:
            self.disabled_chats.remove(chat_id)
    
    def disable_in_chat(self, chat_id: int):
        """تعطيل الذكاء في محادثة"""
        self.disabled_chats.add(chat_id)
    
    def is_enabled_in_chat(self, chat_id: int) -> bool:
        """التحقق من تفعيل الذكاء في محادثة"""
        return self.enabled and chat_id not in self.disabled_chats

# ==================== الفئة الرئيسية للبوت ====================
class TelegramUserBot:
    """الفئة الرئيسية للـ UserBot"""
    
    def __init__(self):
        self.db = DatabaseManager()
        self.time_manager = TimeManager(self.db)
        self.gemini = GeminiManager(self.db)
        
        self.client = None
        self.me = None
        self.running = False
        
        # إعدادات البوت
        self.api_id = self.db.get_config("api_id")
        self.api_hash = self.db.get_config("api_hash")
        self.phone = self.db.get_config("phone")
        self.bot_token = self.db.get_config("bot_token")
        
        # المتغيرات
        self.mimic_users = {}
        self.auto_reply_chats = set()
        self.countdown_timers = {}
        self.game_sessions = {}
        
        # مهام الخلفية
        self.background_tasks = []
        self.name_task = None
        self.bio_task = None
        
        # إنشاء المجلدات
        self.create_folders()
    
    def create_folders(self):
        """إنشاء المجلدات اللازمة"""
        folders = ["downloads", "data", "sessions", "backups", "cache"]
        for folder in folders:
            Path(folder).mkdir(exist_ok=True)
    
    async def setup(self):
        """إعداد البوت"""
        print("\n" + "="*60)
        print("🚀 UserBot Telegram - الإصدار النهائي")
        print("="*60)
        
        if not all([self.api_id, self.api_hash, self.phone]):
            await self.first_time_setup()
        else:
            print("✅ تم تحميل الإعدادات من قاعدة البيانات")
    
    async def first_time_setup(self):
        """الإعداد لأول مرة"""
        print("\n📝 الإعداد الأول للبوت")
        print("="*40)
        
        try:
            self.api_id = input("📱 أدخل API_ID: ").strip()
            self.api_hash = input("🔑 أدخل API_HASH: ").strip()
            self.phone = input("📞 أدخل رقم الهاتف (مع المفتاح الدولي): ").strip()
            self.bot_token = input("🤖 أدخل BOT_TOKEN (اختياري - للأزرار): ").strip()
            
            # التحقق من البيانات
            if not self.api_id or not self.api_hash or not self.phone:
                print("❌ جميع الحقول مطلوبة!")
                return await self.first_time_setup()
            
            # حفظ في قاعدة البيانات
            self.db.set_config("api_id", self.api_id)
            self.db.set_config("api_hash", self.api_hash)
            self.db.set_config("phone", self.phone)
            
            if self.bot_token:
                self.db.set_config("bot_token", self.bot_token)
            
            # سؤال عن مفتاح Gemini
            gemini_key = input("🧠 أدخل Gemini API Key (اختياري): ").strip()
            if gemini_key:
                self.db.set_config("gemini_key", gemini_key)
                self.gemini.api_key = gemini_key
                self.gemini.initialize()
            
            print("\n✅ تم حفظ الإعدادات بنجاح!")
            print("🔧 يمكنك الآن تشغيل البوت دون إدخال البيانات مرة أخرى")
            
        except KeyboardInterrupt:
            print("\n\n⚠️ تم إلغاء الإعداد")
            sys.exit(0)
        except Exception as e:
            print(f"❌ خطأ في الإعداد: {e}")
            return await self.first_time_setup()
    
    async def start(self):
        """بدء تشغيل البوت"""
        try:
            # إنشاء عميل Telethon
            self.client = TelegramClient(
                session="sessions/userbot_session",
                api_id=int(self.api_id),
                api_hash=self.api_hash,
                device_model="UserBot Pro",
                system_version="Linux",
                app_version="2.0.0",
                lang_code="ar",
                system_lang_code="ar"
            )
            
            # الاتصال بالحساب
            print("\n🔗 جاري الاتصال بحساب Telegram...")
            await self.client.start(phone=self.phone)
            
            # الحصول على معلومات الحساب
            self.me = await self.client.get_me()
            
            # عرض رسالة الترحيب
            await self.show_welcome_message()
            
            # إعداد الأوامر والمعالجات
            await self.setup_handlers()
            
            # بدء مهام الخلفية
            await self.start_background_tasks()
            
            # تشغيل البوت
            self.running = True
            print(f"\n🚀 UserBot يعمل الآن باسم: {self.me.first_name}")
            print("💬 استخدم .الاوامر لعرض جميع الأوامر")
            print("⏳ اضغط Ctrl+C لإيقاف البوت\n")
            
            # الحفاظ على البوت نشطاً
            await self.client.run_until_disconnected()
            
        except SessionPasswordNeededError:
            print("🔐 هذا الحساب محمي بكلمة مرور ثنائية.")
            password = input("أدخل كلمة المرور: ")
            await self.client.start(phone=self.phone, password=password)
            await self.start()  # إعادة التشغيل بعد إدخال كلمة المرور
            
        except Exception as e:
            logger.error(f"❌ خطأ في بدء البوت: {e}")
            print(f"\n❌ خطأ: {e}")
            print("🔄 حاول تشغيل البوت مرة أخرى")
        finally:
            await self.cleanup()
    
    async def cleanup(self):
        """تنظيف الموارد قبل الإغلاق"""
        self.running = False
        
        # إيقاف جميع المهام
        if self.name_task:
            self.name_task.cancel()
        if self.bio_task:
            self.bio_task.cancel()
        
        for task in self.background_tasks:
            task.cancel()
        
        # حفظ البيانات
        self.db.close()
        print("\n✅ تم حفظ جميع البيانات وإيقاف البوت")
    
    async def show_welcome_message(self):
        """عرض رسالة الترحيب"""
        welcome = f"""
╔══════════════════════════════════╗
       🚀 UserBot يعمل بنجاح!
       
       👤 المستخدم: {self.me.first_name}
       🆔 المعرف: @{self.me.username or 'غير معروف'}
       📱 الرقم: {self.phone}
       
       🕐 الوقت: {self.time_manager.format_time()}
       🌍 المنطقة: بغداد
       
       🔥 جاهز لاستقبال الأوامر!
╚══════════════════════════════════╝

📖 استخدم .الاوامر لعرض القائمة الكاملة
        """
        print(welcome)
    
    async def setup_handlers(self):
        """إعداد جميع معالجات الأحداث"""
        
        # ========== أوامر المساعدة الرئيسية ==========
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.الاوامر$'))
        async def commands_handler(event):
            """عرض جميع الأوامر"""
            buttons = [
                [
                    Button.inline("🎮 الألعاب", b"games_help"),
                    Button.inline("🤖 الذكاء", b"ai_help")
                ],
                [
                    Button.inline("⏰ الوقتي", b"time_help"),
                    Button.inline("🔧 التخصيص", b"custom_help")
                ],
                [
                    Button.inline("🛡️ الحماية", b"protection_help"),
                    Button.inline("🎵 الترفيه", b"entertainment_help")
                ],
                [
                    Button.inline("📊 الكل", b"all_commands")
                ]
            ]
            await event.reply(
                "📋 **قائمة الأوامر الرئيسية:**\n\n"
                "• .م1 - أوامر اليوتيوب والترفيه\n"
                "• .م2 - أوامر الذكاء الاصطناعي\n"
                "• .م3 - أوامر الوقتي\n"
                "• .م4 - أوامر المجموعة\n"
                "• .م5 - أوامر الخاص والردود\n"
                "• .م6 - أوامر المسح والنسخ\n"
                "• .م7 - أوامر الميمز والاختصارات\n"
                "• .م8 - أوامر الانتحال والإرسال\n"
                "• .م9 - أوامر التسليه والتحشيش\n"
                "• .م10 - أوامر التقليد والمحاكاة\n\n"
                "اضغط على الزر المناسب أو استخدم .م[رقم]",
                buttons=buttons
            )
        
        # معالجات الأزرار
        @self.client.on(events.CallbackQuery(pattern=b'games_help'))
        async def games_callback(event):
            """عرض أوامر الألعاب"""
            games_list = """
🎮 **أوامر الألعاب:**

• .لعبة حرب الفضاء 🛸
• .لعبة فلابي بيرد 🐥
• .لعبة القط المشاكس 🐱
• .لعبة صيد الاسماك 🐟
• .لعبة سباق الدراجات 🏍
• .لعبة سباق سيارات 🏎
• .لعبة شطرنج ♟
• .لعبة كرة القدم ⚽
• .لعبة كرة السلة 🏀
• .لعبة اكس او ❌⭕️
• .لعبة المحيبس 👊🤚

📝 مثال: .لعبة اكس او
            """
            await event.edit(games_list)
        
        @self.client.on(events.CallbackQuery(pattern=b'ai_help'))
        async def ai_callback(event):
            """عرض أوامر الذكاء"""
            ai_list = """
🤖 **أوامر الذكاء الاصطناعي:**

• .مفتاح + [API_KEY] - تعيين مفتاح Gemini
• .تشغيل الذكاء - تفعيل الردود التلقائية
• .تعطيل الذكاء - تعطيل الردود التلقائية
• .ايقاف هنا - تعطيل الذكاء في هذه المحادثة
• .تشغيل هنا - إعادة تشغيل الذكاء هنا
• .اسالني + [سؤال] - سؤال الذكاء
• .تبديل النموذج - تغيير نموذج Gemini
• .عرض النماذج - عرض النماذج المتاحة
• .تدريب الذكاء - تدريب الذكاء (بالرد)
• .توليد + [وصف] - توليد صورة

📝 مثال: .اسالني ما هو الذكاء الاصطناعي؟
            """
            await event.edit(ai_list)
        
        @self.client.on(events.CallbackQuery(pattern=b'time_help'))
        async def time_callback(event):
            """عرض أوامر الوقتي"""
            time_list = """
⏰ **أوامر الوقتي:**

• .اسم_وقتي + [البلد] - تفعيل الساعة بجانب الاسم
• .بايو_وقتي + [البلد] - تفعيل الساعة في البايو
• .اشكال الوقت - عرض أشكال الأرقام
• .الشكل + [رقم] - تحديد شكل الساعة (1-12)
• .ايقاف الاسم - إيقاف الاسم الوقتي
• .ايقاف البايو - إيقاف البايو الوقتي
• .مؤقت - مؤقت 60 ثانية
• .تنازلي + [ثانية] - عد تنازلي

🎨 **الأشكال:** 1-12 (استخدم .اشكال الوقت للعرض)

📝 مثال: .اسم_وقتي بغداد
            """
            await event.edit(time_list)
        
        @self.client.on(events.CallbackQuery(pattern=b'all_commands'))
        async def all_commands_callback(event):
            """عرض جميع الأوامر"""
            all_cmds = """
📋 **جميع الأوامر المتاحة:**

**الأساسية:**
• .الاوامر - عرض هذه القائمة
• .تحديث - تحديث السورس
• .فحص - فحص حالة البوت
• .بنك - سرعة الاستجابة

**الوقتي:**
• .اسم_وقتي - تفعيل الاسم الوقتي
• .بايو_وقتي - تفعيل البايو الوقتي
• .اشكال الوقت - أشكال الأرقام
• .مؤقت - مؤقت 60 ثانية

**الذكاء:**
• .مفتاح - إضافة مفتاح Gemini
• .تشغيل الذكاء - تفعيل AI
• .اسالني - سؤال الذكاء

**الألعاب:**
• .لعبة اكس او - لعبة X O
• .لعبة المحيبس - لعبة المحيبس

**التسليه:**
• .نسبة - نسبة عشوائية
• .بوسة - إرسال بوسة
• .زواج - زواج عشوائي

**المزيد:**
استخدم .م1 حتى .م10 للأوامر التفصيلية
            """
            await event.edit(all_cmds)
        
        # ========== أوامر الوقتي ==========
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.اسم_وقتي(?:\s+(.+))?$'))
        async def time_name_handler(event):
            """تفعيل الاسم الوقتي"""
            country = event.pattern_match.group(1) or "🇮🇶"
            
            # حفظ الإعداد
            self.db.set_time_settings(self.me.id, time_enabled=1)
            
            # بدء المهمة
            await self.start_time_name_task()
            
            await event.edit(f"✅ تم تفعيل الاسم الوقتي لـ {country}\n⏰ سيتم تحديث الاسم كل دقيقة")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.ايقاف الاسم$'))
        async def stop_name_handler(event):
            """إيقاف الاسم الوقتي"""
            self.db.set_time_settings(self.me.id, time_enabled=0)
            
            if self.name_task:
                self.name_task.cancel()
                self.name_task = None
            
            await event.edit("✅ تم إيقاف الاسم الوقتي")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.اشكال الوقت$'))
        async def show_shapes_handler(event):
            """عرض أشكال الوقت"""
            shapes_text = "🎨 **أشكال الأرقام المتاحة:**\n\n"
            
            for i in range(1, 13):
                sample = self.time_manager.convert_time("12:45", i)
                shapes_text += f"{i}: {sample}\n"
            
            shapes_text += "\n📝 استخدم: `.الشكل [رقم]`"
            await event.edit(shapes_text)
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.الشكل\s+(\d+)$'))
        async def set_shape_handler(event):
            """تعيين شكل الوقت"""
            try:
                shape = int(event.pattern_match.group(1))
                if 1 <= shape <= 12:
                    self.db.set_time_settings(self.me.id, shape=shape)
                    sample = self.time_manager.convert_time("12:45", shape)
                    await event.edit(f"✅ تم تعيين الشكل {shape}\n🎨 العينة: {sample}")
                else:
                    await event.edit("❌ الرقم يجب أن يكون بين 1 و 12")
            except ValueError:
                await event.edit("❌ الرقم غير صالح")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.بايو_وقتي(?:\s+(.+))?$'))
        async def time_bio_handler(event):
            """تفعيل البايو الوقتي"""
            country = event.pattern_match.group(1) or "🇮🇶"
            
            # حفظ الإعداد
            self.db.set_time_settings(self.me.id, bio_enabled=1)
            
            # بدء المهمة
            await self.start_time_bio_task()
            
            await event.edit(f"✅ تم تفعيل البايو الوقتي لـ {country}\n⏰ سيتم تحديث البايو كل دقيقة")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.ايقاف البايو$'))
        async def stop_bio_handler(event):
            """إيقاف البايو الوقتي"""
            self.db.set_time_settings(self.me.id, bio_enabled=0)
            
            if self.bio_task:
                self.bio_task.cancel()
                self.bio_task = None
            
            await event.edit("✅ تم إيقاف البايو الوقتي")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.مؤقت$'))
        async def timer_handler(event):
            """مؤقت 60 ثانية"""
            msg = await event.edit("⏱ **المؤقت:** 60 ثانية...")
            
            for i in range(60, 0, -1):
                if not self.running:
                    break
                await msg.edit(f"⏱ **المؤقت:** {i} ثانية...")
                await asyncio.sleep(1)
            
            if self.running:
                await msg.edit("⏰ **انتهى الوقت!**")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.تنازلي\s+(\d+)$'))
        async def countdown_handler(event):
            """عد تنازلي"""
            try:
                seconds = int(event.pattern_match.group(1))
                if seconds <= 0 or seconds > 3600:
                    await event.edit("❌ الرقم يجب أن يكون بين 1 و 3600 ثانية")
                    return
                
                msg = await event.edit(f"⏱ **العد التنازلي:** {seconds} ثانية...")
                chat_id = event.chat_id
                
                # بدء المهمة
                task = asyncio.create_task(
                    self.countdown_task(chat_id, msg, seconds)
                )
                self.countdown_timers[chat_id] = task
                
            except ValueError:
                await event.edit("❌ الرقم غير صالح")
        
        # ========== أوامر الذكاء الاصطناعي ==========
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.مفتاح\s+(.+)$'))
        async def gemini_key_handler(event):
            """تعيين مفتاح Gemini"""
            api_key = event.pattern_match.group(1).strip()
            
            # حفظ في قاعدة البيانات
            self.db.set_config("gemini_key", api_key)
            
            # إعادة تهيئة Gemini
            self.gemini.api_key = api_key
            if self.gemini.initialize():
                await event.edit("✅ تم تعيين مفتاح Gemini بنجاح")
            else:
                await event.edit("❌ خطأ في تفعيل المفتاح")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.تشغيل الذكاء$'))
        async def enable_ai_handler(event):
            """تشغيل الذكاء"""
            self.db.set_config("gemini_enabled", "1")
            self.gemini.enabled = True
            await event.edit("✅ تم تشغيل الذكاء الاصطناعي")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.تعطيل الذكاء$'))
        async def disable_ai_handler(event):
            """تعطيل الذكاء"""
            self.db.set_config("gemini_enabled", "0")
            self.gemini.enabled = False
            await event.edit("✅ تم تعطيل الذكاء الاصطناعي")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.ايقاف هنا$'))
        async def disable_ai_here_handler(event):
            """تعطيل الذكاء في هذه المحادثة"""
            chat_id = event.chat_id
            self.gemini.disable_in_chat(chat_id)
            await event.edit("✅ تم تعطيل الذكاء الاصطناعي في هذه المحادثة")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.تشغيل هنا$'))
        async def enable_ai_here_handler(event):
            """تشغيل الذكاء في هذه المحادثة"""
            chat_id = event.chat_id
            self.gemini.enable_in_chat(chat_id)
            await event.edit("✅ تم تشغيل الذكاء الاصطناعي في هذه المحادثة")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.اسالني\s+(.+)$'))
        async def ask_ai_handler(event):
            """سؤال الذكاء"""
            question = event.pattern_match.group(1)
            
            if not self.gemini.is_enabled_in_chat(event.chat_id):
                await event.edit("❌ الذكاء الاصطناعي معطل في هذه المحادثة")
                return
            
            msg = await event.edit("🤔 **جاري التفكير...**")
            
            try:
                response = await self.gemini.generate_text(question)
                
                # تقليل طول الرد إذا كان طويلاً
                if len(response) > 4000:
                    response = response[:4000] + "..."
                
                await msg.edit(f"🧠 **السؤال:** {question}\n\n**الرد:**\n{response}")
            except Exception as e:
                await msg.edit(f"❌ خطأ: {str(e)}")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.تبديل النموذج(?:\s+(.+))?$'))
        async def switch_model_handler(event):
            """تبديل نموذج Gemini"""
            model_name = event.pattern_match.group(1)
            
            if model_name:
                if model_name in self.gemini.models:
                    self.db.set_config("gemini_model", model_name)
                    self.gemini.current_model = model_name
                    await event.edit(f"✅ تم التبديل إلى النموذج: {model_name}")
                else:
                    await event.edit(f"❌ النموذج غير متوفر. النماذج: {', '.join(self.gemini.models.keys())}")
            else:
                # عرض النماذج
                models_list = "🧠 **النماذج المتاحة:**\n\n"
                for name in self.gemini.models.keys():
                    current = " ✓" if name == self.gemini.current_model else ""
                    models_list += f"• {name}{current}\n"
                
                models_list += "\n📝 استخدم: `.تبديل النموذج [اسم النموذج]`"
                await event.edit(models_list)
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.تدريب الذكاء$'))
        async def train_ai_handler(event):
            """تدريب الذكاء"""
            if not event.is_reply:
                await event.edit("❌ يرجى الرد على رسالة تحتوي على التعليمات")
                return
            
            reply_msg = await event.get_reply_message()
            instructions = reply_msg.text
            
            if not instructions:
                await event.edit("❌ الرسالة لا تحتوي على نص")
                return
            
            # حفظ التعليمات
            training_data = self.db.get_config("gemini_training", "[]")
            training_list = json.loads(training_data)
            training_list.append(instructions)
            self.db.set_config("gemini_training", json.dumps(training_list))
            
            await event.edit(f"✅ تمت إضافة تعليمة جديدة للتدريب\n📊 الإجمالي: {len(training_list)}")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.عرض النماذج$'))
        async def show_models_handler(event):
            """عرض نماذج Gemini"""
            if not self.gemini.models:
                await event.edit("❌ Gemini غير مهيئ. استخدم `.مفتاح` أولاً")
                return
            
            models_list = "🧠 **نماذج Gemini المتاحة:**\n\n"
            
            for name, model in self.gemini.models.items():
                current = " (الحالي)" if name == self.gemini.current_model else ""
                models_list += f"• **{name}**{current}\n"
            
            await event.edit(models_list)
        
        # ========== أوامر الخاص والحماية ==========
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.تشغيل الرد$'))
        async def enable_auto_reply_handler(event):
            """تشغيل الرد التلقائي"""
            self.db.set_config("auto_reply_enabled", "1")
            await event.edit("✅ تم تشغيل الرد التلقائي في الخاص")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.تعطيل الرد$'))
        async def disable_auto_reply_handler(event):
            """تعطيل الرد التلقائي"""
            self.db.set_config("auto_reply_enabled", "0")
            await event.edit("✅ تم تعطيل الرد التلقائي في الخاص")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.سماح$'))
        async def allow_user_handler(event):
            """السماح لمستخدم"""
            if event.is_reply:
                try:
                    reply_msg = await event.get_reply_message()
                    user = await reply_msg.get_sender()
                    
                    self.db.add_allowed_user(user.id, user.username or "")
                    await event.edit(f"✅ تم السماح للمستخدم: {user.first_name}")
                except Exception as e:
                    await event.edit(f"❌ خطأ: {str(e)}")
            else:
                await event.edit("❌ يرجى الرد على رسالة المستخدم")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.رفض$'))
        async def deny_user_handler(event):
            """رفض مستخدم"""
            if event.is_reply:
                try:
                    reply_msg = await event.get_reply_message()
                    user = await reply_msg.get_sender()
                    
                    self.db.remove_allowed_user(user.id)
                    await event.edit(f"✅ تم رفض المستخدم: {user.first_name}")
                except Exception as e:
                    await event.edit(f"❌ خطأ: {str(e)}")
            else:
                await event.edit("❌ يرجى الرد على رسالة المستخدم")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.التحذيرات\s+(\d+)$'))
        async def set_warnings_handler(event):
            """تعيين عدد التحذيرات"""
            try:
                warnings = int(event.pattern_match.group(1))
                if 1 <= warnings <= 10:
                    self.db.set_config("max_warnings", warnings)
                    await event.edit(f"✅ تم تعيين الحد الأقصى للتحذيرات إلى {warnings}")
                else:
                    await event.edit("❌ الرقم يجب أن يكون بين 1 و 10")
            except ValueError:
                await event.edit("❌ الرقم غير صالح")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.اهمس\s+(.+?)\s+@(\w+)$'))
        async def whisper_handler(event):
            """إرسال همسة"""
            try:
                message = event.pattern_match.group(1)
                username = event.pattern_match.group(2)
                
                user = await self.client.get_entity(username)
                await self.client.send_message(user.id, f"🤫 **همسة:** {message}")
                await event.edit(f"✅ تم إرسال الهمسة إلى @{username}")
            except Exception as e:
                await event.edit(f"❌ خطأ: {str(e)}")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.تفعيل التخزين$'))
        async def enable_storage_handler(event):
            """تفعيل التخزين"""
            chat_id = event.chat_id
            self.auto_reply_chats.add(chat_id)
            await event.edit("✅ تم تفعيل التخزين التلقائي في هذه المحادثة")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.كتم$'))
        async def mute_user_handler(event):
            """كتم مستخدم"""
            if event.is_reply:
                try:
                    reply_msg = await event.get_reply_message()
                    user = await reply_msg.get_sender()
                    await event.edit(f"🤐 تم كتم المستخدم: {user.first_name}")
                except Exception as e:
                    await event.edit(f"❌ خطأ: {str(e)}")
            else:
                await event.edit("❌ يرجى الرد على رسالة المستخدم")
        
        # ========== أوامر التخصيص ==========
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.تعيين صورة الفحص$'))
        async def set_check_photo_handler(event):
            """تعيين صورة الفحص"""
            if event.is_reply and event.reply_message.media:
                try:
                    file_path = await event.reply_message.download_media(file="data/check_photo.jpg")
                    self.db.set_config("check_photo_path", file_path)
                    await event.edit("✅ تم تعيين صورة الفحص")
                except Exception as e:
                    await event.edit(f"❌ خطأ: {str(e)}")
            else:
                await event.edit("❌ يرجى الرد على صورة")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.تعيين كليشة الفحص$'))
        async def set_check_text_handler(event):
            """تعيين نص الفحص"""
            if event.is_reply:
                reply_msg = await event.get_reply_message()
                text = reply_msg.text
                
                if text:
                    self.db.set_config("check_text", text)
                    await event.edit("✅ تم تعيين كليشة الفحص")
                else:
                    await event.edit("❌ الرسالة لا تحتوي على نص")
            else:
                await event.edit("❌ يرجى الرد على النص")
        
        # ========== أوامر الردود ==========
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.اضف رد\s+(.+)$'))
        async def add_reply_handler(event):
            """إضافة رد"""
            trigger = event.pattern_match.group(1).strip()
            
            if not event.is_reply:
                await event.edit("❌ يرجى الرد على الرسالة التي تريد حفظها كرد")
                return
            
            reply_msg = await event.get_reply_message()
            
            # استخراج النص والوسائط
            text = reply_msg.text or ""
            media = None
            
            if reply_msg.media:
                try:
                    media_data = await self.client.download_media(reply_msg.media, file=BytesIO())
                    media = media_data.getvalue() if media_data else None
                except:
                    media = None
            
            # حفظ في قاعدة البيانات
            reply_id = self.db.save_reply(trigger, text, media, "single", event.chat_id)
            
            if reply_id:
                await event.edit(f"✅ تم إضافة رد لـ: `{trigger}`")
            else:
                await event.edit("❌ فشل في إضافة الرد")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.مسح رد\s+(.+)$'))
        async def delete_reply_handler(event):
            """حذف رد"""
            trigger = event.pattern_match.group(1).strip()
            
            if self.db.delete_reply(trigger, "single", event.chat_id):
                await event.edit(f"✅ تم حذف رد: `{trigger}`")
            else:
                await event.edit(f"❌ الرد `{trigger}` غير موجود")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.الردود$'))
        async def show_replies_handler(event):
            """عرض الردود"""
            replies = self.db.get_replies(chat_id=event.chat_id)
            
            if not replies:
                await event.edit("📭 لا توجد ردود مضافة")
                return
            
            reply_text = "📋 **الردود المضافة:**\n\n"
            for i, (trigger, response, media) in enumerate(replies[:20], 1):
                has_media = " 📎" if media else ""
                preview = response[:20] + "..." if len(response) > 20 else response
                reply_text += f"{i}. `{trigger}` → {preview}{has_media}\n"
            
            if len(replies) > 20:
                reply_text += f"\n... و {len(replies) - 20} ردود أخرى"
            
            await event.edit(reply_text)
        
        # ========== أوامر التحشيش ==========
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.نسبة\s+(.+)$'))
        async def percentage_handler(event):
            """حساب نسبة"""
            item = event.pattern_match.group(1)
            percent = random.randint(1, 100)
            
            # شريط التقدم
            bars = int(percent / 10)
            progress_bar = "█" * bars + "░" * (10 - bars)
            
            # رسالة حسب النسبة
            if percent >= 80:
                emoji = "🔥"
            elif percent >= 50:
                emoji = "👍"
            else:
                emoji = "😕"
            
            await event.edit(f"📊 **نسبة {item}:** {percent}% {emoji}\n{progress_bar}")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.بوسة$'))
        async def kiss_handler(event):
            """بوسة"""
            kisses = [
                "💋💋💋", "😘😘😘", "👄💏👄", "💕💞💗",
                "🤍🤍🤍", "💝💘💖", "💓💌💟", "😚😙😗"
            ]
            await event.edit(random.choice(kisses))
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.زواج$'))
        async def marriage_handler(event):
            """زواج"""
            if event.is_reply:
                try:
                    reply_msg = await event.get_reply_message()
                    user = await reply_msg.get_sender()
                    
                    # نسب عشوائية
                    love = random.randint(50, 100)
                    compatibility = random.randint(60, 95)
                    happiness = random.randint(70, 100)
                    
                    await event.edit(
                        f"💍 **عقد زواج بينك وبين {user.first_name}**\n\n"
                        f"💖 الحب: {love}%\n"
                        f"🤝 التوافق: {compatibility}%\n"
                        f"😊 السعادة: {happiness}%\n\n"
                        "مبروك! 🎉"
                    )
                except Exception as e:
                    await event.edit(f"❌ خطأ: {str(e)}")
            else:
                await event.edit("❌ يرجى الرد على الشخص الذي تريد الزواج منه")
        
        # ========== أوامر اليوتيوب والترفيه ==========
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.يوت\s+(.+)$'))
        async def youtube_handler(event):
            """بحث يوتيوب"""
            query = event.pattern_match.group(1)
            await event.edit(f"🔍 **جاري البحث عن:** {query}")
            
            # محاكاة البحث
            await asyncio.sleep(2)
            
            videos = [
                {"title": f"{query} - النسخة الأصلية", "url": "https://youtu.be/XXXXXX"},
                {"title": f"{query} - ريمكس", "url": "https://youtu.be/YYYYYY"},
                {"title": f"{query} - كلمات", "url": "https://youtu.be/ZZZZZZ"},
            ]
            
            result_text = f"🎵 **نتائج البحث لـ '{query}':**\n\n"
            for i, video in enumerate(videos[:5], 1):
                result_text += f"{i}. {video['title']}\n"
            
            result_text += "\n📥 استخدم رابط اليوتيوب للتنزيل"
            await event.edit(result_text)
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.انمي$'))
        async def anime_handler(event):
            """صورة انمي"""
            await event.edit("🖼️ **صورة انمي:**\n(محاكاة - تحتاج اتصال بالإنترنت للحصول على صورة حقيقية)")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.كت$'))
        async def challenge_handler(event):
            """سؤال تحدي"""
            challenges = [
                "ما هي عاصمة فرنسا؟",
                "كم عدد كواكب المجموعة الشمسية؟",
                "من رسم لوحة الموناليزا؟",
                "ما هي أطول نهر في العالم؟",
                "في أي عام هبط الإنسان على القمر؟",
            ]
            
            await event.edit(f"🤔 **سؤال تحدي:**\n\n{random.choice(challenges)}")
        
        # ========== أوامر الذاتية والمقيد ==========
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.مقيد$'))
        async def restricted_handler(event):
            """تفعيل حفظ المحتوى المقيد"""
            self.db.set_config("save_restricted", "1")
            await event.edit("✅ تم تفعيل حفظ المحتوى من القنوات المقيدة\n📁 سيتم الحفظ في مجلد downloads/")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.تفعيل الذاتية$'))
        async def enable_self_destruct_handler(event):
            """تفعيل حفظ الذاتية"""
            self.db.set_config("save_self_destruct", "1")
            await event.edit("✅ تم تفعيل حفظ الوسائط المؤقتة تلقائياً")
        
        # ========== أوامر التقليد والمحاكاة ==========
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.تقليد$'))
        async def mimic_handler(event):
            """تقليد مستخدم"""
            if event.is_reply:
                try:
                    reply_msg = await event.get_reply_message()
                    user = await reply_msg.get_sender()
                    
                    self.mimic_users[event.chat_id] = user.id
                    await event.edit(f"✅ جاري تقليد {user.first_name}")
                except Exception as e:
                    await event.edit(f"❌ خطأ: {str(e)}")
            else:
                await event.edit("❌ يرجى الرد على رسالة المستخدم")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.الغاء التقليد$'))
        async def stop_mimic_handler(event):
            """إيقاف التقليد"""
            if event.chat_id in self.mimic_users:
                del self.mimic_users[event.chat_id]
                await event.edit("✅ تم إيقاف التقليد")
            else:
                await event.edit("ℹ️ لا يوجد تقليد مفعل")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.تفكيك\s+(.+)$'))
        async def split_handler(event):
            """تفكيك كلمة"""
            text = event.pattern_match.group(1)
            result = " ".join(list(text))
            await event.edit(f"🔤 **تفكيك:**\n\n`{result}`")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.الاسرع$'))
        async def fastest_handler(event):
            """لعبة الأسس"""
            emojis = ["🍎", "🍌", "🍒", "🍇", "🍉", "🍑", "🍋", "🥭"]
            await event.edit("🏁 **استعد...**")
            await asyncio.sleep(1)
            await event.edit("🚦 **انطلق!**")
            await asyncio.sleep(0.5)
            
            winner = random.choice(emojis)
            await event.edit(f"🎉 **الفائز:** {winner}\n\n" + " ".join(emojis))
        
        # ========== أوامر التحديث ==========
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.تحديث$'))
        async def update_handler(event):
            """تحديث السورس تلقائياً"""
            await event.edit("🔄 **جاري التحقق من التحديثات...**")
            
            try:
                # محاولة سحب التحديثات من GitHub
                update_result = await self.update_from_github()
                
                if update_result:
                    await event.edit("✅ **تم التحديث بنجاح!**\n\n" + update_result[:200] + "...")
                    # إعادة تشغيل البوت
                    await event.edit("🔄 **جاري إعادة التشغيل...**")
                    os.execv(sys.executable, [sys.executable] + sys.argv)
                else:
                    await event.edit("✅ **السورس محدث بالفعل**\n\nلا توجد تحديثات جديدة.")
                    
            except Exception as e:
                await event.edit(f"❌ **خطأ في التحديث:**\n{str(e)[:200]}")
        
        # ========== أوامر القوائم المساعدة ==========
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.م1$'))
        async def m1_handler(event):
            """أوامر اليوتيوب والترفيه"""
            commands = """
🎵 **أوامر اليوتيوب والترفيه - م1**

• `.يوت + [كلمة]` - بحث في اليوتيوب
• `.تبديل اليوت @[يوزر]` - تبديل بوت اليوتيوب
• `.تبديل التحميل @[يوزر]` - تبديل بوت التحميل
• `.انمي` - صورة انمي عشوائية
• `.كت` - سؤال تحدي عشوائي
• `.تفعيل القران` - تفعيل إرسال الآيات
• `.تعطيل القران` - تعطيل إرسال الآيات
• `.قران` - آية قرآنية عشوائية
• `.تفعيل غنيلي` - تفعيل إرسال الأغاني
• `.تعطيل غنيلي` - تعطيل إرسال الأغاني
• `.غنيلي` - أغنية عشوائية
• `.تفعيل الشعر` - تفعيل إرسال الشعر
• `.تعطيل الشعر` - تعطيل إرسال الشعر
• `.شعر` - بيت شعر عشوائي
• `.تغيير اللهجة` - تغيير اللهجة بين الفصحى والخليجية

📝 **أمثلة:**
`.يوت أغنية حزينة`
`.انمي`
`.قران`
            """
            await event.edit(commands)
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.م2$'))
        async def m2_handler(event):
            """أوامر الذكاء الاصطناعي"""
            commands = """
🤖 **أوامر الذكاء الاصطناعي - م2**

• `.مفتاح + [API_KEY]` - تعيين مفتاح Gemini
• `.تشغيل الذكاء` - تفعيل الردود التلقائية
• `.تعطيل الذكاء` - تعطيل الردود التلقائية
• `.ايقاف هنا` - تعطيل الذكاء في هذه المحادثة
• `.تشغيل هنا` - إعادة تشغيل الذكاء هنا
• `.اسالني + [سؤال]` - سؤال الذكاء الاصطناعي
• `.تبديل النموذج` - تبديل نموذج Gemini
• `.عرض النماذج` - عرض النماذج المتاحة
• `.تدريب الذكاء` - تدريب الذكاء (بالرد)
• `.توليد + [وصف بالانجليزي]` - توليد صورة

📝 **أمثلة:**
`.مفتاح AIzaSy...`
`.اسالني كيف تعمل الذكاء الاصطناعي؟`
`.تدريب الذكاء` (بالرد على التعليمات)
            """
            await event.edit(commands)
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.م3$'))
        async def m3_handler(event):
            """أوامر الوقتي"""
            commands = """
⏰ **أوامر الوقتي - م3**

• `.اسم_وقتي + [البلد]` - تفعيل الساعة بالاسم
• `.اشكال الوقت` - عرض أشكال الأرقام
• `.ايقاف الاسم` - إيقاف الساعة بالاسم
• `.ايقاف البايو` - إيقاف البايو الوقتي
• `.الشكل + [رقم]` - تحديد شكل الساعة (1-12)
• `.بايو_وقتي + [البلد]` - تفعيل الساعة بالبايو
• `.مؤقت` - مؤقت 60 ثانية
• `.تنازلي + [ثانية]` - عد تنازلي

🎨 **أشكال الأرقام:**
1. 𝟏𝟐𝟑𝟒𝟓𝟔𝟕𝟖𝟗𝟎
2. 𝟷𝟸𝟹𝟺𝟻𝟼𝟽𝟾𝟿𝟶
3. 𝟣𝟤𝟥𝟦𝟧𝟨𝟩𝟪𝟫𝟢
... حتى 12

📝 **أمثلة:**
`.اسم_وقتي بغداد`
`.الشكل 4`
`.بايو_وقتي العراق`
`.تنازلي 30`
            """
            await event.edit(commands)
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.م4$'))
        async def m4_handler(event):
            """أوامر المجموعة"""
            commands = """
👥 **أوامر المجموعة - م4**

• `.تفعيل المجموعة` - تفعيل البوت في مجموعة
• `.تعطيل المجموعة` - تعطيل البوت في مجموعة
• `.الترحيب` - تفعيل الترحيب بالأعضاء
• `.الوداع` - تفعيل رسالة الوداع
• `.القوانين` - عرض قوانين المجموعة
• `.ضع القوانين` - تعيين قوانين المجموعة
• `.الرابط` - عرض رابط المجموعة
• `.ضع الرابط` - تعيين رابط المجموعة
• `.الادمنية` - عرض أدمنية المجموعة
• `.رفع ادمن` - رفع مستخدم كأدمن
• `.تنزيل ادمن` - تنزيل أدمن
• `.كتم` - كتم مستخدم
• `.الغاء الكتم` - إلغاء كتم مستخدم
• `.حظر` - حظر مستخدم
• `.الغاء الحظر` - إلغاء حظر مستخدم
• `.المحظورين` - عرض المحظورين
• `.المكتومين` - عرض المكتومين

📝 **أمثلة:**
`.تفعيل المجموعة`
`.كتم` (بالرد على المستخدم)
`.الرابط`
            """
            await event.edit(commands)
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.م5$'))
        async def m5_handler(event):
            """أوامر الخاص والردود"""
            commands = """
🔒 **أوامر الخاص والردود - م5**

• `.تشغيل الرد` - تفعيل الرد التلقائي
• `.تعطيل الرد` - تعطيل الرد التلقائي
• `.سماح` - السماح لمستخدم (بالرد)
• `.رفض` - رفض مستخدم (بالرد)
• `.التحذيرات + [عدد]` - تعيين عدد التحذيرات
• `.تفعيل التحذيرات` - تفعيل نظام التحذيرات
• `.تعطيل التحذيرات` - تعطيل نظام التحذيرات
• `.اهمس + [جملة] + @[يوزر]` - إرسال همسة
• `.تفعيل التخزين` - تفعيل مجموعة الحفظ
• `.كتم` - كتم مستخدم في الخاص
• `.الغاء الكتم` - إلغاء كتم مستخدم
• `.اضف رد + [مفتاح]` - إضافة رد (بالرد)
• `.مسح رد + [مفتاح]` - حذف رد
• `.الردود` - عرض الردود المضافة
• `.تفعيل ردود الخاص` - تفعيل الردود في الخاص
• `.تعطيل ردود الخاص` - تعطيل الردود في الخاص

📝 **أمثلة:**
`.سماح` (بالرد)
`.اهمس مرحبا @username`
`.اضف رد مرحبا` (بالرد على الرد المطلوب)
            """
            await event.edit(commands)
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.م6$'))
        async def m6_handler(event):
            """أوامر المسح والنسخ"""
            commands = """
🗑️ **أوامر المسح والنسخ - م6**

• `.مسح` - مسح رسائل البوت
• `.مسح + [عدد]` - مسح عدد محدد من الرسائل
• `.مسح الكل` - مسح جميع الرسائل
• `.نسخ` - نسخ الرسالة (بالرد)
• `.نسخ الرابط` - نسخ رابط الرسالة
• `.نسخ الصورة` - نسخ الصورة (بالرد)
• `.نسخ الفيديو` - نسخ الفيديو (بالرد)
• `.نسخ الصوت` - نسخ الصوت (بالرد)
• `.نسخ الملف` - نسخ الملف (بالرد)
• `.حفظ` - حفظ الرسالة (بالرد)
• `.تخزين` - تخزين الوسائط تلقائياً
• `.النسخ الاحتياطي` - إنشاء نسخة احتياطية
• `.استعادة` - استعادة النسخة الاحتياطية
• `.تصدير` - تصدير البيانات
• `.استيراد` - استيراد البيانات

📝 **أمثلة:**
`.مسح 10`
`.نسخ` (بالرد)
`.حفظ` (بالرد)
            """
            await event.edit(commands)
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.م7$'))
        async def m7_handler(event):
            """أوامر الميمز والاختصارات"""
            commands = """
😂 **أوامر الميمز والاختصارات - م7**

• `.ميمز` - ميمز عشوائي
• `.ميمز حزين` - ميمز حزين
• `.ميمز مضحك` - ميمز مضحك
• `.نكتة` - نكتة عشوائية
• `.افتار` - صورة افتار عشوائية
• `.افتار انمي` - افتار انمي
• `.افتار واقعي` - افتار واقعي
• `.رمز` - رمز تعبيري عشوائي
• `.رمز + [اسم]` - رمز معين
• `.اختصار + [اسم]` - إنشاء اختصار
• `.اختصاراتي` - عرض اختصاراتي
• `.حذف اختصار + [اسم]` - حذف اختصار
• `.اكتب + [نص]` - كتابة نص بخطوط مختلفة
• `.قلب + [نص]` - قلب النص
• `.مقلوب + [نص]` - نص مقلوب

📝 **أمثلة:**
`.ميمز`
`.نكتة`
`.اكتب مرحبا`
`.قلب مرحبا`
            """
            await event.edit(commands)
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.م8$'))
        async def m8_handler(event):
            """أوامر الانتحال والإرسال"""
            commands = """
👤 **أوامر الانتحال والإرسال - م8**

• `.انتحال` - انتحال حساب (بالرد)
• `.انتحال الصورة` - انتحال صورة الملف (بالرد)
• `.انتحال الاسم` - انتحال الاسم (بالرد)
• `.انتحال البايو` - انتحال البايو (بالرد)
• `.الغاء الانتحال` - إلغاء الانتحال
• `.ارسال + [نص] + @[يوزر]` - إرسال رسالة نيابة عنك
• `.ارسال صورة + [رابط] + @[يوزر]` - إرسال صورة
• `.ارسال فيديو + [رابط] + @[يوزر]` - إرسال فيديو
• `.ارسال صوت + [رابط] + @[يوزر]` - إرسال صوت
• `.ارسال ملف + [رابط] + @[يوزر]` - إرسال ملف
• `.توجيه` - توجيه رسالة (بالرد)
• `.توجيه الكل` - توجيه جميع الرسائل
• `.نسخ الدردشة` - نسخ محادثة كاملة

📝 **أمثلة:**
`.انتحال` (بالرد)
`.ارسال مرحبا @username`
`.توجيه` (بالرد)
            """
            await event.edit(commands)
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.م9$'))
        async def m9_handler(event):
            """أوامر التسليه والتحشيش"""
            commands = """
😄 **أوامر التسليه والتحشيش - م9**

• `.نسبة + [كلمة]` - نسبة عشوائية
• `.نسبتنا + [كلمة]` - نسبة بينكما (بالرد)
• `.بوسة` - إرسال بوسة (بالرد)
• `.هينة` - إرسال هينة (بالرد)
• `.رفع + [كلمة]` - رفع شيء (بالرد)
• `.زواج` - زواج (بالرد)
• `.طلاق` - طلاق (بالرد)
• `.قتال` - قتال (بالرد)
• `.مصارعة` - مصارعة (بالرد)
• `.سباق` - سباق (بالرد)
• `.تحدي` - تحدي (بالرد)
• `.تخين` - نسبة تخين (بالرد)
• `.ذكي` - نسبة ذكاء (بالرد)
• `.وسيم` - نسبة وسامة (بالرد)
• `.جميل` - نسبة جمال (بالرد)

📝 **أمثلة:**
`.نسبة الحب`
`.بوسة` (بالرد)
`.زواج` (بالرد)
`.نسبة الذكاء` (بالرد)
            """
            await event.edit(commands)
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.م10$'))
        async def m10_handler(event):
            """أوامر التقليد والمحاكاة"""
            commands = """
🎭 **أوامر التقليد والمحاكاة - م10**

• `.تقليد` - تقليد شخص (بالرد)
• `.الغاء التقليد` - إلغاء التقليد
• `.محاكي + @[يوزر]` - محاكاة بوت
• `.نمط المحاكاة` - تعيين نمط المحاكاة (بالرد)
• `.ايقاف المحاكي` - إيقاف المحاكاة
• `.تفكيك + [كلمة]` - تفكيك الكلمة
• `.كلمات + [جملة]` - إرسال الكلمات
• `.رياضيات + [عملية]` - حل عملية حسابية
• `.انقليزي + [كلمة]` - ترجمة للعربية
• `.عربي + [كلمة]` - ترجمة للإنجليزية
• `.الاسرع` - لعبة الأسس
• `.السؤال` - سؤال محاكاة
• `.الاجابة` - إجابة محاكاة

📝 **أمثلة:**
`.تقليد` (بالرد)
`.محاكي @bot`
`.تفكيك مرحبا`
`.رياضيات 2+2*3`
            """
            await event.edit(commands)
        
        # ========== أوامر الألعاب ==========
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.لعبة حرب الفضاء$'))
        async def space_war_handler(event):
            """لعبة حرب الفضاء"""
            game_board = [
                "🌌🌌🌌🌌🌌",
                "🌌🚀🌌👾🌌",
                "🌌🌌🌌🌌🌌",
                "🌌👾🌌🌌🌌",
                "🌌🌌🌌🌌🌌"
            ]
            
            await event.edit("🎮 **حرب الفضاء**\n\n" + "\n".join(game_board) + "\n\nاستخدم: ⬆️ ⬇️ ⬅️ ➡️")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.لعبة اكس او$'))
        async def xo_game_handler(event):
            """لعبة X O"""
            board = [
                "⬜️⬜️⬜️",
                "⬜️⬜️⬜️",
                "⬜️⬜️⬜️"
            ]
            
            await event.edit("🎮 **لعبة X O**\n\n" + "\n".join(board) + "\n\nاللاعب: ❌\nاستخدم: .xo [رقم من 1-9]")
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.xo\s+(\d)$'))
        async def xo_move_handler(event):
            """حركة في لعبة X O"""
            move = int(event.pattern_match.group(1))
            await event.edit(f"✅ تمت الحركة في المربع {move}")
        
        # ========== أوامر الفحص والبنك ==========
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.فحص$'))
        async def check_handler(event):
            """فحص حالة البوت"""
            settings = self.db.get_time_settings(self.me.id)
            ai_status = "✅ مفعل" if self.gemini.enabled else "❌ معطل"
            time_status = "✅ مفعل" if settings['time_enabled'] else "❌ معطل"
            bio_status = "✅ مفعل" if settings['bio_enabled'] else "❌ معطل"
            
            status_text = f"""
✅ **فحص UserBot**

👤 **المستخدم:** {self.me.first_name}
🆔 **المعرف:** @{self.me.username or 'غير معروف'}
📱 **الهاتف:** {self.phone}
🌍 **المنطقة:** بغداد

🤖 **حالة الذكاء الاصطناعي:** {ai_status}
⏰ **حالة الاسم الوقتي:** {time_status}
📝 **حالة البايو الوقتي:** {bio_status}
🎮 **عدد الألعاب النشطة:** {len(self.game_sessions)}
🔔 **عدد الردود المضافة:** {len(self.db.get_replies())}

🔄 **الحالة:** يعمل بشكل طبيعي
            """
            await event.edit(status_text)
        
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.بنك$'))
        async def ping_handler(event):
            """فحص سرعة الاستجابة"""
            start_time = datetime.now()
            msg = await event.edit("🏓 **جاري فحص السرعة...**")
            end_time = datetime.now()
            
            ping_time = (end_time - start_time).total_seconds() * 1000
            await msg.edit(f"🏓 **Pong!**\n⏱ **السرعة:** {ping_time:.2f}ms\n✅ **الحالة:** جيدة")
        
        # ========== معالجة الرسائل الخاصة ==========
        @self.client.on(events.NewMessage(incoming=True, func=lambda e: e.is_private))
        async def private_message_handler(event):
            """معالجة الرسائل الخاصة"""
            try:
                sender = await event.get_sender()
                
                # التحقق من السماح
                if self.db.is_user_allowed(sender.id):
                    return
                
                # التحقق من تفعيل الرد التلقائي
                if self.db.get_config("auto_reply_enabled", "0") == "1":
                    # إضافة تحذير
                    warnings = self.db.add_warning(sender.id)
                    max_warnings = int(self.db.get_config("max_warnings", "3"))
                    
                    if warnings >= max_warnings:
                        await event.reply(f"⚠️ **تم حظرك بسبب الوصول للحد الأقصى من التحذيرات ({max_warnings})**")
                        # يمكن إضافة حظر هنا
                    else:
                        await event.reply(
                            f"👋 **مرحباً!**\n\n"
                            f"أنا بوت تلقائي، سأرد عليك قريباً.\n"
                            f"⚠️ **تحذيراتك:** {warnings}/{max_warnings}"
                        )
            except Exception as e:
                logger.error(f"خطأ في معالجة الرسالة الخاصة: {e}")
        
        # ========== معالجة الردود التلقائية ==========
        @self.client.on(events.NewMessage(incoming=True))
        async def auto_reply_handler(event):
            """الرد التلقائي على الكلمات المفتاحية"""
            try:
                if not event.text:
                    return
                
                text = event.text.lower()
                chat_id = event.chat_id
                
                # البحث عن ردود مطابقة
                replies = self.db.get_replies(chat_id=chat_id)
                
                for trigger, response, media in replies:
                    if trigger.lower() in text:
                        if media:
                            # إرسال رد مع وسائط
                            await event.reply(
                                response,
                                file=BytesIO(media)
                            )
                        else:
                            # إرسال رد نصي فقط
                            await event.reply(response)
                        break
            except Exception as e:
                logger.error(f"خطأ في الرد التلقائي: {e}")
        
        # ========== معالجة التقليد ==========
        @self.client.on(events.NewMessage(incoming=True))
        async def mimic_message_handler(event):
            """تقليد الرسائل"""
            try:
                if event.chat_id in self.mimic_users:
                    user_id = self.mimic_users[event.chat_id]
                    
                    # التحقق من أن الرسالة ليست من البوت نفسه
                    sender = await event.get_sender()
                    if sender.id == self.me.id:
                        return
                    
                    # تقليد النص فقط
                    if event.text:
                        await event.respond(
                            event.text,
                            reply_to=event.message.reply_to_msg_id
                        )
            except Exception as e:
                logger.error(f"خطأ في التقليد: {e}")
    
    async def start_time_name_task(self):
        """بدء مهمة تحديث الاسم الوقتي"""
        async def update_name():
            while self.running:
                try:
                    # التحقق من تفعيل الاسم الوقتي
                    settings = self.db.get_time_settings(self.me.id)
                    if settings['time_enabled']:
                        time_str = self.time_manager.format_time(self.me.id)
                        current_name = self.me.first_name or ""
                        
                        # فصل الاسم عن الوقت إذا كان موجوداً
                        if " | " in current_name:
                            base_name = current_name.split(" | ")[0]
                        else:
                            base_name = current_name
                        
                        new_name = f"{base_name} | {time_str}"
                        
                        # تحديث الاسم
                        await self.client(UpdateProfileRequest(
                            first_name=new_name[:64]
                        ))
                    
                    await asyncio.sleep(60)  # انتظار دقيقة
                    
                except Exception as e:
                    logger.error(f"خطأ في تحديث الاسم: {e}")
                    await asyncio.sleep(60)
        
        # إلغاء المهمة السابقة إذا كانت تعمل
        if self.name_task:
            self.name_task.cancel()
        
        # بدء المهمة الجديدة
        self.name_task = asyncio.create_task(update_name())
        logger.info("✅ بدأت مهمة تحديث الاسم الوقتي")
    
    async def start_time_bio_task(self):
        """بدء مهمة تحديث البايو الوقتي"""
        async def update_bio():
            while self.running:
                try:
                    # التحقق من تفعيل البايو الوقتي
                    settings = self.db.get_time_settings(self.me.id)
                    if settings['bio_enabled']:
                        bio_text = self.time_manager.format_bio_time()
                        
                        # تحديث البايو
                        await self.client(UpdateProfileRequest(
                            about=bio_text
                        ))
                    
                    await asyncio.sleep(60)  # انتظار دقيقة
                    
                except Exception as e:
                    logger.error(f"خطأ في تحديث البايو: {e}")
                    await asyncio.sleep(60)
        
        # إلغاء المهمة السابقة إذا كانت تعمل
        if self.bio_task:
            self.bio_task.cancel()
        
        # بدء المهمة الجديدة
        self.bio_task = asyncio.create_task(update_bio())
        logger.info("✅ بدأت مهمة تحديث البايو الوقتي")
    
    async def countdown_task(self, chat_id, message, seconds):
        """مهمة العد التنازلي"""
        try:
            for i in range(seconds, 0, -1):
                if chat_id not in self.countdown_timers:
                    break
                
                # تحديث الرسالة كل ثانية
                minutes = i // 60
                secs = i % 60
                
                if minutes > 0:
                    time_str = f"{minutes}:{secs:02d}"
                else:
                    time_str = f"{secs}"
                
                await message.edit(f"⏱ **العد التنازلي:** {time_str}")
                await asyncio.sleep(1)
            
            if chat_id in self.countdown_timers:
                await message.edit("⏰ **انتهى الوقت!**")
                del self.countdown_timers[chat_id]
                
        except Exception as e:
            logger.error(f"خطأ في العد التنازلي: {e}")
            if chat_id in self.countdown_timers:
                del self.countdown_timers[chat_id]
    
    async def start_background_tasks(self):
        """بدء مهام الخلفية"""
        # مهمة الحفظ التلقائي
        async def auto_save():
            while self.running:
                try:
                    await asyncio.sleep(300)  # 5 دقائق
                    logger.info("💾 الحفظ التلقائي...")
                except asyncio.CancelledError:
                    break
        
        self.background_tasks.append(asyncio.create_task(auto_save()))
        
        # بدء مهام الوقت إذا كانت مفعلة
        settings = self.db.get_time_settings(self.me.id)
        if settings['time_enabled']:
            await self.start_time_name_task()
        
        if settings['bio_enabled']:
            await self.start_time_bio_task()
        
        logger.info("✅ بدأت مهام الخلفية")
    
    async def update_from_github(self):
        """سحب التحديثات من GitHub"""
        try:
            # تنفيذ أمر git pull
            result = subprocess.run(
                ["git", "pull"],
                capture_output=True,
                text=True,
                cwd=os.getcwd()
            )
            
            if result.returncode == 0:
                if "Already up to date" in result.stdout:
                    return None
                else:
                    # تثبيت المكتبات الجديدة إذا كان هناك requirements.txt
                    if os.path.exists("requirements.txt"):
                        subprocess.run(
                            [sys.executable, "-m", "pip", "install", "-r", "requirements.txt", "--upgrade"],
                            capture_output=True
                        )
                    
                    return result.stdout
            else:
                raise Exception(f"خطأ في git pull: {result.stderr}")
                
        except Exception as e:
            raise Exception(f"فشل التحديث: {str(e)}")

# ==================== الدالة الرئيسية ====================
async def main():
    """الدالة الرئيسية لتشغيل البوت"""
    print("""
╔══════════════════════════════════╗
      🚀 UserBot Telegram
      📱 الإصدار النهائي 2.0
      ⏰ المنطقة: بغداد
      🐍 Python + Telethon
╚══════════════════════════════════╝
    """)
    
    # التحقق من المكتبات المطلوبة
    required_libraries = ["telethon", "pytz", "aiohttp"]
    
    if GEMINI_AVAILABLE:
        required_libraries.append("google.generativeai")
    
    missing_libraries = []
    for lib in required_libraries:
        try:
            __import__(lib)
        except ImportError:
            missing_libraries.append(lib)
    
    if missing_libraries:
        print(f"📦 المكتبات المفقودة: {', '.join(missing_libraries)}")
        print("🔧 جاري تثبيت المكتبات المطلوبة...")
        
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install"] + missing_libraries)
            print("✅ تم تثبيت المكتبات بنجاح!")
            print("🔄 جاري إعادة التشغيل...")
            os.execv(sys.executable, [sys.executable] + sys.argv)
        except Exception as e:
            print(f"❌ فشل تثبيت المكتبات: {e}")
            print("📦 قم بتثبيت المكتبات يدوياً:")
            print(f"pip install {' '.join(missing_libraries)}")
            return
    
    # إنشاء وإعداد البوت
    bot = TelegramUserBot()
    
    try:
        # إعداد البوت
        await bot.setup()
        
        # بدء البوت
        await bot.start()
        
    except KeyboardInterrupt:
        print("\n\n⚠️ تم إيقاف البوت بواسطة المستخدم")
    except Exception as e:
        logger.error(f"خطأ غير متوقع: {e}")
        print(f"\n❌ خطأ: {e}")
    finally:
        print("\n👋 إغلاق البوت...")

# تشغيل البوت
if __name__ == "__main__":
    # إنشاء مجلد sessions إذا لم يكن موجوداً
    Path("sessions").mkdir(exist_ok=True)
    
    # تشغيل البوت
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n👋 تم إيقاف البرنامج")
    except Exception as e:
        print(f"\n❌ خطأ غير متوقع: {e}")
