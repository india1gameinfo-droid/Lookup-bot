import requests
import json
import time

# ==============================
# CONFIGURATION
# ==============================

BOT_TOKEN = "9101331233:AAE8Lz79vmlOluhEsueBUHbvWpdjAkD5iWI"
EXTERNAL_API_URL = ""
REQUIRED_CHANNEL = "https://t.me/cybercodestudio"
SUPPORT_USERNAME = "@officialprince2007"

BASE_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"

users = {}
user_states = {}

# ==============================
# TELEGRAM API
# ==============================

def telegram(method, data=None):
    response = requests.post(
        f"{BASE_URL}/{method}",
        json=data or {},
        timeout=40
    )
    response.raise_for_status()
    result = response.json()

    if not result.get("ok"):
        raise RuntimeError(
            result.get("description", "API error")
        )

    return result.get("result")


def send(chat_id, text, keyboard=None):
    data = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML"
    }

    if keyboard:
        data["reply_markup"] = keyboard

    return telegram("sendMessage", data)


def escape(text):
    return str(text).replace(
        "&", "&amp;"
    ).replace(
        "<", "&lt;"
    ).replace(
        ">", "&gt;"
    )


# ==============================
# KEYBOARD
# ==============================

def main_keyboard():
    return {
        "keyboard": [
            ["📱 Phone Lookup", "🆔 My Telegram ID"],
            ["🎁 Daily Reward", "👤 Account"],
            ["💎 Premium", "📞 Support"]
        ],
        "resize_keyboard": True
    }


# ==============================
# CHANNEL VERIFICATION
# ==============================

def is_joined(user_id):
    if not REQUIRED_CHANNEL:
        return True

    try:
        member = telegram(
            "getChatMember",
            {
                "chat_id": REQUIRED_CHANNEL,
                "user_id": user_id
            }
        )

        return (
            member["status"] in [
                "member",
                "administrator",
                "creator"
            ]
            or member.get("is_member", False)
        )

    except Exception:
        return False


def join_message(chat_id):
    keyboard = {
        "inline_keyboard": [
            [{
                "text": "📢 Join Channel",
                "url": "https://t.me/" +
                       REQUIRED_CHANNEL.lstrip("@")
            }],
            [{
                "text": "✅ Verify Membership",
                "callback_data": "verify_join"
            }]
        ]
    }

    send(
        chat_id,
        "<b>🔐 Membership Required</b>\n\n"
        "Join our official channel to continue.",
        keyboard
    )


# ==============================
# USER ACCOUNT
# ==============================

def get_user(user_id):
    if user_id not in users:
        users[user_id] = {
            "credits": 10,
            "premium": "FREE",
            "last_reward": 0
        }

    return users[user_id]


def welcome(chat_id, user):
    account = get_user(user["id"])
    name = escape(user.get("first_name", "User"))

    message = (
        f"<b>🎉 WELCOME, {name}!</b>\n"
        "Welcome to CYBERCODE OSINT\n"
        "━━━━━━━━━━━━━━━━\n\n"
        f"💰 <b>CREDITS:</b> {account['credits']}\n"
        "🎁 <b>DAILY:</b> +2\n"
        f"💎 <b>PREMIUM:</b> {account['premium']}\n"
        "🛡️ <b>MODE:</b> EDUCATIONAL\n\n"
        "━━━━━━━━━━━━━━━━\n"
        "👑 <b>CYBERCODE STUDIO</b>"
    )

    send(chat_id, message, main_keyboard())


# ==============================
# DEMO PHONE LOOKUP
# ==============================

def phone_lookup(number):
    # Synthetic data only.
    return {
        "status": "success",
        "mode": "demo",
        "number": "******" + number[-4:],
        "length": len(number),
        "format_valid": True,
        "country_context": "India",
        "owner_information": "Not collected"
    }


# ==============================
# MESSAGE HANDLER
# ==============================

def handle_message(message):
    chat_id = message["chat"]["id"]
    user = message["from"]
    user_id = user["id"]
    text = message.get("text", "").strip()

    if not is_joined(user_id):
        join_message(chat_id)
        return

    account = get_user(user_id)

    if text == "/start":
        user_states.pop(user_id, None)
        welcome(chat_id, user)

    elif text == "📱 Phone Lookup":
        user_states[user_id] = "phone"

        send(
            chat_id,
            "📞 Send 10 digit mobile number:"
        )

    elif text == "🆔 My Telegram ID":
        send(
            chat_id,
            f"<b>🆔 Your Telegram ID:</b>\n"
            f"<code>{user_id}</code>"
        )

    elif text == "👤 Account":
        welcome(chat_id, user)

    elif text == "🎁 Daily Reward":
        now = time.time()

        if now - account["last_reward"] >= 86400:
            account["credits"] += 2
            account["last_reward"] = now

            send(
                chat_id,
                "🎉 Reward claimed!\n"
                "💰 +2 credits added."
            )
        else:
            send(
                chat_id,
                "⏳ Daily reward already claimed."
            )

    elif text == "💎 Premium":
        send(
            chat_id,
            "<b>💎 Premium Membership</b>\n\n"
            "Coming soon."
        )

    elif text == "📞 Support":
        support = SUPPORT_USERNAME or "Not configured"

        send(
            chat_id,
            f"📞 Support: {escape(support)}"
        )

    elif user_states.get(user_id) == "phone":

        if (
            len(text) != 10
            or not text.isascii()
            or not text.isdigit()
        ):
            send(
                chat_id,
                "❌ Invalid mobile number.\n"
                "Please enter exactly 10 digits."
            )
            return

        if account["credits"] < 1:
            send(chat_id, "❌ Insufficient credits.")
            return

        result = phone_lookup(text)

        formatted = escape(
            json.dumps(
                result,
                indent=2,
                ensure_ascii=False
            )
        )

        account["credits"] -= 1
        user_states.pop(user_id, None)

        send(
            chat_id,
            "✅ <b>Lookup Result</b>\n\n"
            f"<pre>{formatted}</pre>",
            main_keyboard()
        )

    else:
        send(
            chat_id,
            "Please select an option from the menu.",
            main_keyboard()
        )


# ==============================
# CALLBACK HANDLER
# ==============================

def handle_callback(callback):
    telegram(
        "answerCallbackQuery",
        {"callback_query_id": callback["id"]}
    )

    if callback.get("data") == "verify_join":
        user = callback["from"]
        chat_id = callback["message"]["chat"]["id"]

        if is_joined(user["id"]):
            welcome(chat_id, user)
        else:
            send(
                chat_id,
                "❌ Please join the channel first."
            )


# ==============================
# LONG POLLING
# ==============================

def run_bot():
    if not BOT_TOKEN:
        print("ERROR: Configure BOT_TOKEN first.")
        return

    offset = 0

    print("CYBERCODE OSINT BOT STARTED")

    while True:
        try:
            updates = telegram(
                "getUpdates",
                {
                    "offset": offset,
                    "timeout": 30,
                    "allowed_updates": [
                        "message",
                        "callback_query"
                    ]
                }
            )

            for update in updates:
                offset = update["update_id"] + 1

                try:
                    if "message" in update:
                        handle_message(update["message"])

                    elif "callback_query" in update:
                        handle_callback(
                            update["callback_query"]
                        )

                except Exception as error:
                    print("Handler error:", error)

        except Exception as error:
            print("Polling error:", error)
            time.sleep(5)


if __name__ == "__main__":
    run_bot()
