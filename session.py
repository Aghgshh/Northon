from telethon.sync import TelegramClient
from telethon.sessions import StringSession

print("--- مستخرج جلسة سورس نورثون ---")
API_ID = input("أدخل API ID: ")
API_HASH = input("أدخل API HASH: ")

with TelegramClient(StringSession(), API_ID, API_HASH) as client:
    session_string = client.session.save()
    client.send_message("me", f"**هذا هو كود الجلسة الخاص بك (سورس نورثون):**\n\n`{session_string}`")
    print("\n✅ تم بنجاح! تم إرسال كود الجلسة إلى 'الرسائل المحفوظة' في حسابك على تلجرام.")
