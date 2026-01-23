import os, sys, asyncio
from telethon import TelegramClient, events, Button
import google.generativeai as genai
import yt_dlp

# --- نظام طلب البيانات يدوياً ---
def get_input(prompt):
    print(f"\n>> {prompt}")
    return input("ادخل القيمة هنا واضغط Enter: ")

print("="*40)
print("🛡️ نظام سورس نورثون المطور 🛡️")
print("="*40)

API_ID = get_input("الرجاء إدخال API_ID")
API_HASH = get_input("الرجاء إدخال API_HASH")
PHONE = get_input("الرجاء إدخال رقم هاتفك (+964...)")
BOT_TOKEN = get_input("ادخل توكن البوت (من @BotFather)")
GEMINI_KEY = get_input("الرجاء إدخال مفتاح Gemini")

client = TelegramClient('northon_session', int(API_ID), API_HASH)
genai.configure(api_key=GEMINI_KEY)
model = genai.GenerativeModel('gemini-pro')

# متغيرات الصور المستقلة (روابط افتراضية)
img_alive = "https://telegra.ph/file/0c1737f5978189851726a.jpg"
img_help = "https://telegra.ph/file/0c1737f5978189851726a.jpg"

# 1. أمر الفحص (صورة مستقلة)
@client.on(events.NewMessage(pattern=r"\.فحص", outgoing=True))
async def alive(event):
    await event.delete()
    buttons = [[Button.inline("فتح قائمة الأوامر 📋", data="show_help")]]
    await client.send_file(event.chat_id, img_alive, caption="**✅ سورس نورثون يعمل بنجاح**", buttons=buttons)

# 2. أمر الأوامر (صورة مستقلة)
@client.on(events.NewMessage(pattern=r"\.الاوامر", outgoing=True))
async def help_cmd(event):
    await event.delete()
    caption = "**📋 قائمة أوامر سورس نورثون:**\n\n- `.اسأل`: للذكاء الاصطناعي\n- `.حمل`: لتحميل الفيديوهات\n- `.فحص`: للتأكد من التشغيل"
    await client.send_file(event.chat_id, img_help, caption=caption)

# 3. التحكم بالصور بالرد
@client.on(events.NewMessage(pattern=r"\.(صورة الفحص|صورة الاوامر)", outgoing=True))
async def change_imgs(event):
    global img_alive, img_help
    cmd = event.pattern_match.group(1)
    
    if event.is_reply:
        reply = await event.get_reply_message()
        if reply.photo:
            path = await reply.download_media()
            if "الفحص" in cmd:
                img_alive = path
                await event.edit("**✅ تم تحديث صورة الفحص بنجاح!**")
            else:
                img_help = path
                await event.edit("**✅ تم تحديث صورة الأوامر بنجاح!**")
        else:
            await event.edit("**⚠️ يرجى الرد على صورة!**")
    else:
        await event.edit("**⚠️ رد على الصورة المرادة واكتب الأمر!**")

# ميزات الذكاء الاصطناعي والتحميل
@client.on(events.NewMessage(pattern=r"\.اسأل (.*)", outgoing=True))
async def ai_ask(event):
    query = event.pattern_match.group(1)
    try:
        response = model.generate_content(query)
        await event.edit(f"**🤖 ذكاء نورثون:**\n\n{response.text}")
    except Exception as e: await event.edit(f"**⚠️ خطأ:** `{e}`")

@client.on(events.NewMessage(pattern=r"\.حمل (.*)", outgoing=True))
async def downloader(event):
    link = event.pattern_match.group(1)
    await event.edit("`جاري التحميل... 📥`")
    try:
        with yt_dlp.YoutubeDL({'format':'best','outtmpl':'video.mp4','quiet':True}) as ydl:
            ydl.download([link])
        await client.send_file(event.chat_id, 'video.mp4', caption="**تم التحميل ✅**")
        os.remove('video.mp4')
        await event.delete()
    except Exception as e: await event.edit(f"**❌ فشل:** `{e}`")

async def start_bot():
    await client.start(phone=PHONE)
    await client.sign_in(bot_token=BOT_TOKEN)
    print("\n✅ تم التشغيل! الأوامر جاهزة.")
    await client.run_until_disconnected()

if __name__ == '__main__':
    asyncio.get_event_loop().run_until_complete(start_bot())


