


import os, asyncio, datetime, pytz
from telethon import TelegramClient, events, Button, functions
import google.generativeai as genai
import yt_dlp

# --- نظام طلب البيانات (مثل تنصيب جمثون) ---
def get_input(prompt):
    print(f"\n>> {prompt}")
    return input("ادخل القيمة: ")

print("🛡️ سورس نورثون المطور - بنظام جمثون العربي 🛡️")
API_ID = get_input("API_ID")
API_HASH = get_input("API_HASH")
PHONE = get_input("رقم الهاتف (+964...)")
BOT_TOKEN = get_input("توكن البوت (للأزرار الشفافة)")
GEMINI_KEY = get_input("مفتاح Gemini (للذكاء الاصطناعي)")

client = TelegramClient('session_name', int(API_ID), API_HASH)
genai.configure(api_key=GEMINI_KEY)
model = genai.GenerativeModel('gemini-pro')

# متغيرات الصور
img_alive = "https://telegra.ph/file/0c1737f5978189851726a.jpg"

# 1. ميزة الاسم الوقتي (موجودة في جمثون)
async def time_name():
    while True:
        try:
            tz = pytz.timezone('Asia/Baghdad')
            time_now = datetime.datetime.now(tz).strftime("%I:%M")
            await client(functions.account.UpdateProfileRequest(first_name=f"نورثون | {time_now}"))
        except: pass
        await asyncio.sleep(60)

# 2. أمر "الاوامر" (بنمط الأزرار الشفافة)
@client.on(events.NewMessage(pattern=r"\.الاوامر", outgoing=True))
async def help_cmd(event):
    await event.delete()
    help_text = "**📋 قائمة أوامر سورس نورثون العربي:**\n\n• `.فحص` : لفحص تشغيل السورس\n• `.اسأل` : للتحدث مع الذكاء الاصطناعي\n• `.حمل` : لتحميل فيديوهات من اليوتيوب\n• `.الصورة` : لتغيير صورة السورس بالرد"
    buttons = [[Button.url("قناة السورس", "https://t.me/NorthonSource")], [Button.inline("تسلية 🎮", data="fun"), Button.inline("حماية 🛡️", data="shield")]]
    await client.send_file(event.chat_id, img_alive, caption=help_text, buttons=buttons)

# 3. أمر "فحص" (Alive)
@client.on(events.NewMessage(pattern=r"\.فحص", outgoing=True))
async def alive(event):
    await event.edit("**✅ السورس يعمل بنجاح (نظام جمثون المطور)**")

# 4. ميزة الذكاء الاصطناعي (Gemini)
@client.on(events.NewMessage(pattern=r"\.اسأل (.*)", outgoing=True))
async def ai_ask(event):
    query = event.pattern_match.group(1)
    await event.edit("`جاري التفكير... 🧠`")
    try:
        res = model.generate_content(query)
        await event.edit(f"**🤖 ذكاء نورثون:**\n\n{res.text}")
    except Exception as e: await event.edit(f"**⚠️ خطأ:** `{e}`")

# 5. ميزة التحميل (Downloader)
@client.on(events.NewMessage(pattern=r"\.حمل (.*)", outgoing=True))
async def downloader(event):
    link = event.pattern_match.group(1)
    await event.edit("`جاري التحميل من اليوتيوب... 📥`")
    try:
        with yt_dlp.YoutubeDL({'format':'best','outtmpl':'video.mp4','quiet':True}) as ydl:
            ydl.download([link])
        await client.send_file(event.chat_id, 'video.mp4', caption="**تم التحميل بواسطة نورثون ✅**")
        os.remove('video.mp4')
        await event.delete()
    except Exception as e: await event.edit(f"**❌ فشل التحميل:** `{e}`")

# --- بدء التشغيل ---
async def start_all():
    await client.start(phone=PHONE)
    await client.sign_in(bot_token=BOT_TOKEN)
    client.loop.create_task(time_name())
    print("\n🚀 تم تنصيب السورس بنجاح! اذهب لتلجرام واكتب .الاوامر")
    await client.run_until_disconnected()

if __name__ == '__main__':
    asyncio.get_event_loop().run_until_complete(start_all())
