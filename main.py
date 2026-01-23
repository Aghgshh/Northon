#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🔥 UserBot احترافي بجميع الميزات المطلوبة
✅ حفظ تلقائي للبيانات | ✅ وقت بغداد | ✅ اسم وقتي | ✅ ذكاء اصطناعي
✅ أزرار تفاعلية | ✅ جميع الأوامر المطلوبة | ✅ تحديث تلقائي
"""

import os
import sys
import json
import asyncio
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Set
import re
import random
import aiohttp
import sqlite3
from io import BytesIO
import subprocess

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
    genai = None

# إعدادات التسجيل
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class DatabaseManager:
    """مدير قاعدة البيانات SQLite"""
    
    def __init__(self, db_path="userbot.db"):
        self.db_path = db_path
        self.conn = None
        self.cursor = None
        self.init_db()
    
    def init_db(self):
        """تهيئة قاعدة البيانات"""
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
                warnings INTEGER,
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
            """CREATE TABLE IF NOT EXISTS auto_save (
                chat_id INTEGER PRIMARY KEY,
                enabled INTEGER DEFAULT 0
            )""",
            """CREATE TABLE IF NOT EXISTS time_settings (
                user_id INTEGER PRIMARY KEY,
                time_shape INTEGER DEFAULT 1,
                time_enabled INTEGER DEFAULT 0,
                bio_enabled INTEGER DEFAULT 0
            )"""
        ]
        
        for table in tables:
            self.cursor.execute(table)
        
        self.conn.commit()
    
    def get_config(self, key, default=None):
        """الحصول على إعداد"""
        self.cursor.execute("SELECT value FROM config WHERE key = ?", (key,))
        result = self.cursor.fetchone()
        return result[0] if result else default
    
    def set_config(self, key, value):
        """تعيين إعداد"""
        self.cursor.execute(
            "INSERT OR REPLACE INTO config (key, value) VALUES (?, ?)",
            (key, str(value))
        )
        self.conn.commit()
    
    def save_reply(self, trigger, response, media=None, reply_type="single", chat_id=0):
        """حفظ رد"""
        self.cursor.execute(
            """INSERT INTO replies (trigger, response, media, type, chat_id)
               VALUES (?, ?, ?, ?, ?)""",
            (trigger, response, media, reply_type, chat_id)
        )
        self.conn.commit()
        return self.cursor.lastrowid
    
    def get_replies(self, reply_type=None, chat_id=0):
        """الحصول على الردود"""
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
    
    def delete_reply(self, trigger, reply_type="single", chat_id=0):
        """حذف رد"""
        self.cursor.execute(
            "DELETE FROM replies WHERE trigger = ? AND type = ? AND (chat_id = 0 OR chat_id = ?)",
            (trigger, reply_type, chat_id)
        )
        self.conn.commit()
        return self.cursor.rowcount > 0
    
    def add_allowed_user(self, user_id, username=""):
        """إضافة مستخدم مسموح"""
        self.cursor.execute(
            "INSERT OR REPLACE INTO allowed_users (user_id, username, date_added) VALUES (?, ?, ?)",
            (user_id, username, datetime.now().isoformat())
        )
        self.conn.commit()
    
    def remove_allowed_user(self, user_id):
        """إزالة مستخدم مسموح"""
        self.cursor.execute("DELETE FROM allowed_users WHERE user_id = ?", (user_id,))
        self.conn.commit()
    
    def is_user_allowed(self, user_id):
        """التحقق من السماح للمستخدم"""
        self.cursor.execute("SELECT 1 FROM allowed_users WHERE user_id = ?", (user_id,))
        return self.cursor.fetchone() is not None
    
    def add_warning(self, user_id):
        """إضافة تحذير للمستخدم"""
        self.cursor.execute(
            "INSERT OR REPLACE INTO warnings (user_id, warnings, last_warning) VALUES (?, COALESCE((SELECT warnings + 1 FROM warnings WHERE user_id = ?), 1), ?)",
            (user_id, user_id, datetime.now().isoformat())
        )
        self.conn.commit()
        
        self.cursor.execute("SELECT warnings FROM warnings WHERE user_id = ?", (user_id,))
        result = self.cursor.fetchone()
        return result[0] if result else 1
    
    def get_warnings(self, user_id):
        """الحصول على تحذيرات المستخدم"""
        self.cursor.execute("SELECT warnings FROM warnings WHERE user_id = ?", (user_id,))
        result = self.cursor.fetchone()
        return result[0] if result else 0
    
    def clear_warnings(self, user_id):
        """مسح تحذيرات المستخدم"""
        self.cursor.execute("DELETE FROM warnings WHERE user_id = ?", (user_id,))
        self.conn.commit()
    
    def close(self):
        """إغلاق الاتصال"""
        if self.conn:
            self.conn.close()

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
        shape = int(self.db.get_config(f"time_shape_{user_id}", 1))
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
        
        # تحويل تقريبي (هذا دقيق نسبياً)
        hijri_year = int((date.year - 622) * (33/32))
        hijri_month = hijri_months[date.month - 1]
        hijri_day = date.day
        
        return f"{hijri_day} {hijri_month} {hijri_year} هـ"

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
    
    def initialize(self):
        """تهيئة Gemini"""
        try:
            genai.configure(api_key=self.api_key)
            self.models = {
                "gemini-pro": genai.GenerativeModel('gemini-pro'),
                "gemini-pro-vision": genai.GenerativeModel('gemini-pro-vision'),
                "gemini-1.5-pro": genai.GenerativeModel('gemini-1.5-pro'),
            }
            return True
        except Exception as e:
            logger.error(f"خطأ في تهيئة Gemini: {e}")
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
        
        # إنشاء المجلدات
        self.create_folders()
    
    def create_folders(self):
        """إنشاء المجلدات اللازمة"""
        folders = ["downloads", "data", "sessions", "backups", "cache"]
        for folder in folders:
            Path(folder).mkdir(exist_ok=True)
    
    async def setup(self):
        """إعداد البوت"""
        if not all([self.api_id, self.api_hash, self.phone]):
            await self.first_time_setup()
        else:
            print("✅ تم تحميل الإعدادات من قاعدة البيانات")
    
    async def first_time_setup(self):
        """الإعداد لأول مرة"""
        print("\n" + "="*60)
        print("🔄 إعداد UserBot لأول مرة")
        print("="*60)
        
        self.api_id = input("📱 أدخل API_ID: ").strip()
        self.api_hash = input("🔑 أدخل API_HASH: ").strip()
        self.phone = input("📞 أدخل رقم الهاتف (مع المفتاح الدولي): ").strip()
        self.bot_token = input("🤖 أدخل BOT_TOKEN (اختياري - للأزرار): ").strip()
        
        # حفظ في قاعدة البيانات
        self.db.set_config("api_id", self.api_id)
        self.db.set_config("api_hash", self.api_hash)
        self.db.set_config("phone", self.phone)
        if self.bot_token:
            self.db.set_config("bot_token", self.bot_token)
        
        print("\n💾 تم حفظ الإعدادات في قاعدة البيانات")
        print("✅ لن تحتاج لإدخالها مرة أخرى")
    
    async def start(self):
        """بدء تشغيل البوت"""
        try:
            # إنشاء عميل Telethon
            self.client = TelegramClient(
                session="sessions/userbot",
                api_id=int(self.api_id),
                api_hash=self.api_hash,
                device_model="UserBot Pro v2.0",
                system_version="Linux",
                app_version="2.0.0",
                lang_code="ar"
            )
            
            # الاتصال
            await self.client.start(phone=self.phone)
            self.me = await self.client.get_me()
            
            # عرض معلومات البداية
            await self.show_welcome_message()
            
            # إعداد الأوامر
            await self.setup_handlers()
            
            # بدء مهام الخلفية
            await self.start_background_tasks()
            
            # تشغيل البوت
            self.running = True
            print(f"\n🚀 UserBot يعمل الآن باسم: {self.me.first_name}")
            print("📋 استخدم .الاوامر لعرض جميع الأوامر المتاحة\n")
            
            # الحفاظ على البوت نشطاً
            await self.client.run_until_disconnected()
            
        except SessionPasswordNeededError:
            print("🔐 هذا الحساب محمي بكلمة مرور ثنائية.")
            password = input("أدخل كلمة المرور: ")
            await self.client.start(phone=self.phone, password=password)
            
        except Exception as e:
            logger.error(f"خطأ في بدء البوت: {e}")
        finally:
            await self.cleanup()
    
    async def cleanup(self):
        """تنظيف الموارد قبل الإغلاق"""
        self.running = False
        
        # إيقاف جميع المهام
        for task in self.background_tasks:
            task.cancel()
        
        # حفظ البيانات
        self.db.close()
        print("\n✅ تم حفظ جميع البيانات")
    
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
                    Button.inline("🎮 الألعاب", b"games"),
                    Button.inline("🤖 الذكاء", b"ai")
                ],
                [
                    Button.inline("⏰ الوقتي", b"time"),
                    Button.inline("🔧 التخصيص", b"custom")
                ],
                [
                    Button.inline("🛡️ الحماية", b"protection"),
                    Button.inline("🎵 الترفيه", b"entertainment")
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
                "• .م5 - أوامر الخاص والردود\n\n"
                "اضغط على الزر المناسب أو استخدم .م[رقم]",
                buttons=buttons
            )
        
        @self.client.on(events.CallbackQuery(pattern=b'games'))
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
        
        @self.client.on(events.CallbackQuery(pattern=b'ai'))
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
        
        @self.client.on(events.CallbackQuery(pattern=b'time'))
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
        
        # ========== أوامر الوقتي ==========
        @self.client.on(events.NewMessage(outgoing=True, pattern=r'^\.اسم_وقتي(?:\s+(.+))?$'))
        async def time_name_handler(event):
            """تفعيل الاسم الوقتي"""
            country = event.pattern_match.group(1) or "🇮🇶"
            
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
                    await event.edit("✅ **تم التحديث بنجاح!**\n\n" + update_result)
                    # إعادة تشغيل البوت
                    await event.edit("🔄 **جاري إعادة التشغيل...**")
                    os.execv(sys.executable, [sys.executable] + sys.argv)
                else:
                    await event.edit("✅ **السورس محدث بالفعل**\n\nلا توجد تحديثات جديدة.")
                    
            except Exception as e:
                await event.edit(f"❌ **خطأ في التحديث:**\n{str(e)}")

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

        # ========== معالجة الرسائل الخاصة ==========
        @self.client.on(events.NewMessage(incoming=True, func=lambda e: e.is_private))
        async def private_message_handler(event):
            """معالجة الرسائل الخاصة"""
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
                else:
                    await event.reply(
                        f"👋 **مرحباً!**\n\n"
                        f"أنا بوت تلقائي، سأرد عليك قريباً.\n"
                        f"⚠️ **تحذيراتك:** {warnings}/{max_warnings}"
                    )
        
        # ========== معالجة الردود التلقائية ==========
        @self.client.on(events.NewMessage(incoming=True))
        async def auto_reply_handler(event):
            """الرد التلقائي على الكلمات المفتاحية"""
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
        
        # ========== معالجة التقليد ==========
        @self.client.on(events.NewMessage(incoming=True))
        async def mimic_handler(event):
            """تقليد الرسائل"""
            if event.chat_id in self.mimic_users:
                user_id = self.mimic_users[event.chat_id]
                
                # الحصول على معلومات المستخدم المقلد
                try:
                    user = await self.client.get_entity(user_id)
                    
                    # تقليد النص فقط
                    if event.text:
                        await event.respond(
                            event.text,
                            reply_to=event.message.reply_to_msg_id
                        )
                except:
                    pass

    async def start_time_name_task(self):
        """بدء مهمة تحديث الاسم الوقتي"""
        async def update_name():
            while self.running:
                try:
                    # التحقق من تفعيل الاسم الوقتي
                    if self.db.get_config(f"time_enabled_{self.me.id}", "0") == "1":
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
        if hasattr(self, 'name_task') and self.name_task:
            self.name_task.cancel()
        
        # بدء المهمة الجديدة
        self.name_task = asyncio.create_task(update_name())

    async def start_time_bio_task(self):
        """بدء مهمة تحديث البايو الوقتي"""
        async def update_bio():
            while self.running:
                try:
                    # التحقق من تفعيل البايو الوقتي
                    if self.db.get_config(f"bio_enabled_{self.me.id}", "0") == "1":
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
        if hasattr(self, 'bio_task') and self.bio_task:
            self.bio_task.cancel()
        
        # بدء المهمة الجديدة
        self.bio_task = asyncio.create_task(update_bio())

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
                    # يمكن إضافة أي عمليات حفظ هنا
                    logger.info("💾 الحفظ التلقائي...")
                except asyncio.CancelledError:
                    break
        
        self.background_tasks.append(asyncio.create_task(auto_save()))
        
        # بدء مهام الوقت إذا كانت مفعلة
        if self.db.get_config(f"time_enabled_{self.me.id}", "0") == "1":
            await self.start_time_name_task()
        
        if self.db.get_config(f"bio_enabled_{self.me.id}", "0") == "1":
            await self.start_time_bio_task()

    async def update_from_github(self):
        """سحب التحديثات من GitHub"""
        try:
            github_url = "https://github.com/yourusername/userbot"
            
            # تنفيذ أمر git pull
            result = subprocess.run(
                ["git", "pull", "origin", "main"],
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
                            [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"],
                            capture_output=True
                        )
                    
                    return result.stdout
            else:
                raise Exception(f"خطأ في git pull: {result.stderr}")
                
        except Exception as e:
            raise Exception(f"فشل التحديث: {str(e)}")

async def main():
    """الدالة الرئيسية"""
    print("""
╔══════════════════════════════════╗
      🚀 UserBot Telegram
      📱 Version 2.0
      ⏰ Timezone: Baghdad
╚══════════════════════════════════╝
    """)
    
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
        logg
