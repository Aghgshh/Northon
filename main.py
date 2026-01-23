import os, asyncio, time, datetime, pytz, random
from telethon import TelegramClient, events
from config import Config
import google.generativeai as genai
import yt_dlp
from googletrans import Translator

# إعداد العميل والذكاء الاصطناعي
client = TelegramClient(Config.STRING_SESSION, Config.API_ID, Config.API_HASH)
# ملاحظة: تأكد من إضافة GEMINI_KEY في ملف config أو متغيرات البيئة
genai.configure(api_key=getattr(Config, "GEMINI_KEY", "AIza...ضع_مفتاحك_هنا"))
model = genai.GenerativeModel('gemini-pro')

print("--- سورس نورثون المطور بدأ بالعمل ---")

# 1. أمر الذكاء الاصطناعي (جيمناي)
@client.on(events.NewMessage(pattern=f"\\{Config.HNDLR}اسأل (.*)", outgoing=True))
async def ai_ask(event):
    query = event.pattern_match.group(1)
    await event.edit("`جاري التفكير... 🤔`")
    try:
        response = model.generate_content(query)
        await event.edit(f"**نورثون AI يوجيب:**\n\n{response.text}")
    except: await event.edit("**خطأ: تأكد من وضع مفتاح API Key صحيح.**")

# 2. تحميل من يوتيوب وتيك توك (فيديو)
@client.on(events.NewMessage(pattern=f"\\{Config.HNDLR}حمل (.*)", outgoing=True))
async def downloader(event):
    link = event.pattern_match.group(1)
    await event.edit("`جاري التحميل... قد يستغرق دقيقة 📥`")
    opts = {'format': 'best', 'outtmpl': 'vid.mp4', 'quiet': True}
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([link])
        await client.send_file(event.chat_id, 'vid.mp4', caption="**تم التحميل بواسطة نورثون ✅**")
        os.remove('vid.mp4')
        await event.delete()
    except Exception as e: await event.edit(f"**فشل:** {str(e)}")

# 3. أمر الأغاني (تحميل صوت من يوتيوب)
@client.on(events.NewMessage(pattern=f"\\{Config.HNDLR}اغنية (.*)", outgoing=True))
async def song_dl(event):
    search = event.pattern_match.group(1)
    await event.edit(f"`جاري البحث وتحميل {search}... 🎵`")
    opts = {'format': 'bestaudio', 'outtmpl': 'song.mp3', 'default_search': 'ytsearch1', 'quiet': True}
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([search])
        await client.send_file(event.chat_id, 'song.mp3', voice_note=True)
        os.remove('song.mp3')
        await event.delete()
    except Exception as e: await event.edit(f"**خطأ:** {str(e)}")

# 4. الأوامر الأساسية (فحص، اسم وقتي)
@client.on(events.NewMessage(pattern=f"\\{Config.HNDLR}فحص", outgoing=True))
async def alive(event):
    await event.edit("**سورس نورثون المطور يعمل بنجاح ✅**")

@client.on(events.NewMessage(pattern=f"\\{Config.HNDLR}الاسم الوقتي", outgoing=True))
async def tname(event):
    await event.edit("**تم تفعيل ساعة العراق في اسمك 🇮🇶**")
    while True:
        tz = pytz.timezone('Asia/Baghdad')
        t = datetime.datetime.now(tz).strftime("%I:%M")
        try:
            from telethon.tl.functions.account import UpdateProfileRequest
            await client(UpdateProfileRequest(first_name=f"{Config.ALIVE_NAME} | {t}"))
        except: break
        await asyncio.sleep(60)

client.start()
client.run_until_disconnected()

