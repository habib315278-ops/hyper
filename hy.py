import asyncio
import requests
import re
import time
from datetime import datetime
from bs4 import BeautifulSoup
from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode

# ========= CONFIG ==========
BOT_TOKEN = "8302155971:AAEys-DzRBpD5svKAJsRB5A_vZGsTSXBO7U"
CHAT_ID = -1002276593827
ADMIN_ID = 6600296495

# Login & endpoints
BASE_URL = "http://93.190.143.35/ints/agent"
LOGIN_PAGE = f"{BASE_URL}/"                
LOGIN_POST = "http://93.190.143.35/ints/signin"  
USERNAME = "Shamim31528"
PASSWORD = "Shamim31527"

CHECK_INTERVAL = 5
TEST_MODE = True

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/139.0.0.0 Mobile Safari/537.36",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "X-Requested-With": "XMLHttpRequest",
    "Referer": BASE_URL + "/"
}

bot = Bot(token=BOT_TOKEN)
session = requests.Session()


# ===== Login function =====
def login():
    try:
        res = session.get(LOGIN_PAGE, headers=HEADERS, timeout=12)
        soup = BeautifulSoup(res.text, "html.parser")

        # hidden token
        token_input = soup.find("input", {"name": "crlf"})
        token = token_input["value"] if token_input else ""

        # captcha solve
        page_text = soup.get_text()
        m = re.search(r"What\s+is\s+(\d+)\s*([+\-*/])\s*(\d+)", page_text)
        captcha_answer = ""
        if m:
            a, op, b = int(m.group(1)), m.group(2), int(m.group(3))
            if op == "+": captcha_answer = str(a+b)
            elif op == "-": captcha_answer = str(a-b)
            elif op == "*": captcha_answer = str(a*b)
            elif op == "/": captcha_answer = str(a//b)

        payload = {
            "username": USERNAME,
            "password": PASSWORD,
            "crlf": token,
            "capt": captcha_answer
        }

        post_res = session.post(LOGIN_POST, data=payload, headers=HEADERS, timeout=12)

        # success heuristics
        if "logout" in post_res.text.lower() or "welcome" in post_res.text.lower():
            print("✅ Login successful")
            return True
        # test sms endpoint
        sms_test = session.get(get_sms_url(), headers=HEADERS, timeout=12)
        if sms_test.status_code == 200 and "aaData" in sms_test.text:
            print("✅ Login successful (SMS endpoint accessible)")
            return True

        print("❌ Login failed")
        return False

    except Exception as e:
        print("❌ Login error:", e)
        return False


# ===== Helper functions =====
def clean_otp(text):
    digits = re.findall(r"\d", str(text))
    return ''.join(digits)[:6] if len(digits) > 6 else ''.join(digits)


def get_sms_url():
    today = datetime.now().strftime("%Y-%m-%d")
    return (
        f"http://93.190.143.35/ints/agent/res/data_smscdr.php?"
        f"fdate1={today}%2000:00:00&fdate2={today}%2023:59:59&frange=&fclient=&fnum=&fcli="
        f"&fgdate=&fgmonth=&fgrange=&fgclient=&fgnumber=&fgcli=&fg=0&sEcho=1&iColumns=9&sColumns=%2C%2C%2C%2C%2C%2C%2C%2C"
        f"&iDisplayStart=0&iDisplayLength=25&mDataProp_0=0&sSearch_0=&bRegex_0=false&bSearchable_0=true&bSortable_0=true"
        f"&mDataProp_1=1&sSearch_1=&bRegex_1=false&bSearchable_1=true&bSortable_1=true"
        f"&mDataProp_2=2&sSearch_2=&bRegex_2=false&bSearchable_2=true&bSortable_2=true"
        f"&mDataProp_3=3&sSearch_3=&bRegex_3=false&bSearchable_3=true&bSortable_3=true"
        f"&mDataProp_4=4&sSearch_4=&bRegex_4=false&bSearchable_4=true&bSortable_4=true"
        f"&mDataProp_5=5&sSearch_5=&bRegex_5=false&bSearchable_5=true&bSortable_5=true"
        f"&mDataProp_6=6&sSearch_6=&bRegex_6=false&bSearchable_6=true&bSortable_6=true"
        f"&mDataProp_7=7&sSearch_7=&bRegex_7=false&bSearchable_7=true&bSortable_7=true"
        f"&mDataProp_8=8&sSearch_8=&bRegex_8=false&bSearchable_8=true&bSortable_8=false"
        f"&sSearch=&bRegex=false&iSortCol_0=0&sSortDir_0=desc&iSortingCols=1&_={int(time.time()*1000)}"
    )


def fetch_sms():
    try:
        r = session.get(get_sms_url(), headers=HEADERS, timeout=12)
        if r.status_code in (401, 403) or "login" in r.text.lower():
            print("⚠ Session expired, re-login...")
            if login():
                return fetch_sms()
            return []

        # debug preview
        # print("---- SMS RESPONSE PREVIEW ----")
        # print(r.text[:1000])
        # print("-----------------------------")

        data = r.json()
        messages = []
        for row in data.get("aaData", []):
            if len(row) < 6: continue
            messages.append({
                "time": row[0],
                "number": row[2],
                "country": "Iran",
                "service": row[3],
                "otp": clean_otp(row[5]),
                "message": row[5]
            })
        return messages
    except Exception as e:
        print("❌ Error fetching SMS:", e)
        return []


# ===== Telegram sender =====
async def send_otp_to_telegram(otp_data):
    text = f"💥 <b>New OTP Detected</b> 💥\n\n"
    text += f"🕰️ <b>Time:</b> {otp_data['time']}\n"
    text += f"🔑 <b>OTP:</b> <code>{otp_data['otp']}</code>\n"
    text += f"📞 <b>Number:</b> <code>{otp_data['number']}</code>\n"
    text += f"🌍 <b>Country:</b> {otp_data['country']}\n"
    text += f"📱 <b>Service:</b> {otp_data['service']}\n"
    text += f"❤️ <b>Full Message:</b>\n<pre>{otp_data['message']}</pre>"

    keyboard = [
        [InlineKeyboardButton("📞 𝙽𝚄𝙼𝙱𝙴𝚁 𝙲𝙷𝙰𝙽𝙽𝙴𝙻 📞", url="https://t.me/allinonamethod")],
        [InlineKeyboardButton("📞 𝐖𝐡𝐚𝐭𝐬𝐚𝐩𝐩 𝐒𝐄𝐋𝐋 𝐁𝐨𝐭 📞", url="https://t.me/wsotp200bot?start=u6600296495")],
        [InlineKeyboardButton("📩 𝐈𝐏 𝐁𝐔𝐘 𝐂𝐎𝐍𝐓𝐀𝐂𝐓 𝐀𝐃𝐌𝐈𝐍 📩", url=f"https://t.me/STAR854")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    try:
        await bot.send_message(chat_id=CHAT_ID, text=text, reply_markup=reply_markup, parse_mode=ParseMode.HTML)
        print(f"✅ Forwarded OTP {otp_data['otp']} to Telegram")
    except Exception as e:
        print("❌ Error sending Telegram:", e)


# ===== Main loop =====
async def main_loop():
    print("🟢 Smart OTP Forward Bot Started")

    if not login():
        print("❌ Initial login failed. Exiting.")
        return

    old_otps = set()

    if TEST_MODE:
        test_otp = {
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "number": "989964900008",
            "country": "Iran",
            "service": "TestService",
            "otp": "123456",
            "message": "Your OTP for login is 123456"
        }
        await send_otp_to_telegram(test_otp)
        old_otps.add(f"{test_otp['number']}_{test_otp['otp']}")
        print("✅ Test OTP sent")

    while True:
        messages = fetch_sms()
        print(f"Fetched {len(messages)} messages")
        for otp_data in messages:
            key = f"{otp_data['number']}_{otp_data['otp']}"
            if key not in old_otps:
                await send_otp_to_telegram(otp_data)
                old_otps.add(key)
        await asyncio.sleep(CHECK_INTERVAL)


if __name__ == "__main__":
    asyncio.run(main_loop())