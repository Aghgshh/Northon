from telethon import TelegramClient, events
from config import Config
import asyncio
import time

client = TelegramClient(Config.STRING_SESSION, Config.API_ID, Config.API_HASH)

@client.on(events.NewMessage(pattern=f"\\{Config.HNDLR}فحص", outgoing=True))
async def alive(event):
    start = time.time()
    await event.edit("`يتم الفحص...`")
    end = time.time()
    ms = round((end - start) * 1000, 3)
    await event.edit(f"**سورس نورثون يعمل بنجاح ✅**\n\n**السرعة:** `{ms}ms`\n**المطور:** @YourID\n**الاسم:** {Config.ALIVE_NAME}")

@client.on(events.NewMessage(pattern=f"\\{Config.HNDLR}طرد", outgoing=True))
async def kick(event):
    reply = await event.get_reply_message()
    if reply:
        await client.kick_participant(event.chat_id, reply.sender_id)
        await event.edit("**تم طرد المستخدم بنجاح!**")
    else:
        await event.edit("**يرجى الرد على الشخص المراد طرده!**")

@client.on(events.NewMessage(pattern=f"\\{Config.HNDLR}تكرار (\\d+) (.+)", outgoing=True))
async def spam(event):
    count = int(event.pattern_match.group(1))
    text = event.pattern_match.group(2)
    await event.delete()
    for _ in range(count):
        await client.send_message(event.chat_id, text)
        await asyncio.sleep(0.3)

@client.on(events.NewMessage(pattern=f"\\{Config.HNDLR}ذاتية", outgoing=True))
async def self_destruct(event):
    await event.edit("**سيتم تدمير هذه الرسالة بعد 5 ثوانٍ...**")
    await asyncio.sleep(5)
    await event.delete()

print("Northon Source Started...")
client.start()
client.run_until_disconnected()
