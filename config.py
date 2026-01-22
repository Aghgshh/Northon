import os

class Config:
    # احصل عليهم من my.telegram.org
    API_ID = int(os.environ.get("API_ID", 12345)) 
    API_HASH = os.environ.get("API_HASH", "ضع_هنا_الهاش")
    # كود الجلسة (سترينج)
    STRING_SESSION = os.environ.get("STRING_SESSION", None)
    # اسم البوت ورمز الأوامر
    ALIVE_NAME = os.environ.get("ALIVE_NAME", "نورثون")
    HNDLR = "." 

