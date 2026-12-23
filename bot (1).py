python
# ==============================================================================
#  ⚠️ সতর্কবার্তা (ANTI-DECODE / OWNER NOTICE) ⚠️
#  ফাইলটা কি তোর বাপের নাকি? এই বট বা এর প্রোটেক্টেড ফাইল ডিকোড করার চেষ্টা করিস না!
#  এই ফাইলটি সম্পূর্ণ শান্ত ভাইয়ের — প্রোটেক্ট হয়েছে শান্ত ভাইয়ের বট দিয়ে!
#  Owner: শান্ত ভাই (@BDTDKSHANTO2K24)
#  Channel: BDT BD SHANTO 2K (@BDTBDSHANTO222K) | https://t.me/BDTBDSHANTO222K
# ==============================================================================

import base64
import hashlib
import html
import io
import json
import os
import re
import secrets
import sqlite3
import threading
import time
import traceback
import urllib.parse

try:
    import requests
except ImportError:
    raise SystemExit("pip install requests")

try:
    import telebot
    from telebot import types
    from telebot.apihelper import ApiTelegramException
except ImportError:
    raise SystemExit("pip install pyTelegramBotAPI")

# ================= কনফিগারেশন =================
BOT_TOKEN = "9203312200:AAFA1MRs4EVgyRUXNAUx8NW4KSN7Rs-2qVs"
ADMIN_ID = 8535227370
CHANNEL_USERNAME = "@BDTBDSHANTO222K"
CHANNEL_NAME = "BDT BD SHANTO 2K"
CHANNEL_LINK = "https://t.me/BDTBDSHANTO222K"
OWNER_USERNAME = "@BDTDKSHANTO2K24"
MAX_FILE_BYTES = 10 * 1024 * 1024
RATE_LIMIT_SEC = 2.5
LOCK_MARKER = "__SHANTO_LOCKED_V6__"
LOCK_SIGNATURES = (
    "__SHANTO_LOCKED_V",
    "__shanto_wm__",
    "@BDTDKSHANTO2K24",
    "@BDTBDSHANTO222K",
    "BDT BD SHANTO 2K",
    "ভাই তোর বাপের ফাইল নাই",
)
# ==============================================

bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")

db_lock = threading.Lock()
conn = sqlite3.connect("bot_database.db", check_same_thread=False)
cur = conn.cursor()

with db_lock:
    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        username TEXT,
        full_name TEXT,
        is_banned INTEGER DEFAULT 0,
        is_verified INTEGER DEFAULT 0,
        protected_count INTEGER DEFAULT 0,
        joined_at INTEGER
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS files_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        username TEXT,
        full_name TEXT,
        action_type TEXT,
        file_name TEXT,
        original_content TEXT,
        device_info TEXT DEFAULT 'Unknown Device',
        created_at INTEGER
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS broadcasts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        message_text TEXT,
        sent_count INTEGER DEFAULT 0,
        failed_count INTEGER DEFAULT 0,
        created_at INTEGER
    )
    """)
    for alter in (
        "ALTER TABLE users ADD COLUMN is_verified INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN protected_count INTEGER DEFAULT 0",
        "ALTER TABLE files_log ADD COLUMN device_info TEXT DEFAULT 'Unknown Device'",
    ):
        try:
            cur.execute(alter)
        except Exception:
            pass
    conn.commit()

user_states = {}
temp_html = {}
user_cooldowns = {}
user_flood = {}
admin_channel_warned = False
shutdown_flag = False


# ---------------- স্টাইল বাটন ----------------
class StyledInlineButton(types.InlineKeyboardButton):
    def __init__(self, text, btn_style=None, **kwargs):
        super().__init__(text, **kwargs)
        self._btn_style = btn_style

    def to_dict(self):
        d = super().to_dict()
        if self._btn_style:
            d["style"] = self._btn_style
        return d

    def to_json(self):
        return json.dumps(self.to_dict())


class StyledReplyButton(types.KeyboardButton):
    def __init__(self, text, btn_style=None, **kwargs):
        super().__init__(text, **kwargs)
        self._btn_style = btn_style

    def to_dict(self):
        d = super().to_dict()
        if self._btn_style:
            d["style"] = self._btn_style
        return d

    def to_json(self):
        return json.dumps(self.to_dict())


def color_inline_btn(text, style=None, **kwargs):
    if style:
        try:
            return types.InlineKeyboardButton(text, style=style, **kwargs)
        except TypeError:
            return StyledInlineButton(text, btn_style=style, **kwargs)
    return types.InlineKeyboardButton(text, **kwargs)


def color_reply_btn(text, style=None, **kwargs):
    if style:
        try:
            return types.KeyboardButton(text, style=style, **kwargs)
        except TypeError:
            return StyledReplyButton(text, btn_style=style, **kwargs)
    return types.KeyboardButton(text, **kwargs)


def esc(value) -> str:
    return html.escape(str(value or ""))


def clean_filename(name: str, default="file.html") -> str:
    base = os.path.basename((name or default).replace("\n", "").replace("\r", "").strip())
    base = "".join(c for c in base if c.isprintable())
    return (base[:60] if base else default)


def safe_answer_callback(call_id, text=None, show_alert=False):
    try:
        bot.answer_callback_query(call_id, text=text, show_alert=show_alert)
    except Exception:
        pass


def safe_delete_msg(chat_id, msg_id):
    if not msg_id:
        return
    try:
        bot.delete_message(chat_id, msg_id)
    except Exception:
        pass


def safe_edit_or_send(chat_id, msg_id, text, reply_markup=None):
    try:
        bot.edit_message_text(text, chat_id=chat_id, message_id=msg_id, reply_markup=reply_markup)
        return
    except Exception:
        pass
    try:
        bot.send_message(chat_id, text, reply_markup=reply_markup)
    except Exception:
        pass


def check_rate_limit(user_id, seconds=RATE_LIMIT_SEC) -> bool:
    if user_id == ADMIN_ID:
        return True
    now = time.time()
    if len(user_cooldowns) > 5000:
        user_cooldowns.clear()
    last = user_cooldowns.get(user_id, 0)
    if now - last < seconds:
        return False
    user_cooldowns[user_id] = now
    flood = user_flood.setdefault(user_id, [])
    flood.append(now)
    user_flood[user_id] = [t for t in flood if now - t < 60]
    return len(user_flood[user_id]) < 25


def extract_device_info(message) -> str:
    try:
        dev_parts = []
        if hasattr(message, "forward_from") and message.forward_from:
            dev_parts.append("Forwarded")
        ua = getattr(message, "user_agent", None)
        if ua:
            dev_parts.append(str(ua)[:80])
        if dev_parts:
            return " | ".join(dev_parts)
    except Exception:
        pass
    return "Telegram Client (Mobile/Desktop)"


# ---------------- Fast Emoji Loading Animation ----------------
FAST_STEPS = [
    ("📥", "ফাইল গ্রহণ করা হচ্ছে...", "[▰▱▱▱▱] 20%"),
    ("🔍", "কোড বিশ্লেষণ চলছে...", "[▰▰▱▱▱] 40%"),
    ("🔐", "হাই-লেভেল এনক্রিপশন যুক্ত হচ্ছে...", "[▰▰▰▱▱] 60%"),
    ("🛡️", "প্রোটেকশন লেয়ার সেট হচ্ছে...", "[▰▰▰▰▱] 80%"),
    ("✅", "সম্পন্ন! ফাইল পাঠানো হচ্ছে...", "[▰▰▰▰▰] 100%"),
]


def run_loading_animation(chat_id, task_title="প্রসেসিং চলছে...", reply_to_id=None):
    emoji0, desc0, bar0 = FAST_STEPS[0]
    text0 = (
        f"{emoji0} <b>{esc(task_title)}</b>\n\n"
        f"<code>{bar0}</code>\n{desc0}\n\n"
        f"💠 <b>{esc(CHANNEL_NAME)}</b>"
    )
    try:
        msg = bot.send_message(chat_id, text0, reply_to_message_id=reply_to_id)
    except Exception:
        msg = bot.send_message(chat_id, text0)
    msg_id = msg.message_id

    for emoji, desc, bar in FAST_STEPS[1:]:
        time.sleep(0.18)
        text = (
            f"{emoji} <b>{esc(task_title)}</b>\n\n"
            f"<code>{bar}</code>\n{desc}\n\n"
            f"💠 <b>{esc(CHANNEL_NAME)}</b>"
        )
        try:
            bot.edit_message_text(text, chat_id=chat_id, message_id=msg_id)
        except Exception:
            pass
    return msg_id


# ---------------- DB & Channel ----------------
def register_user(user):
    with db_lock:
        cur.execute("SELECT user_id FROM users WHERE user_id = ?", (user.id,))
        if not cur.fetchone():
            cur.execute(
                "INSERT INTO users (user_id, username, full_name, is_verified, joined_at) VALUES (?, ?, ?, 0, ?)",
                (user.id, user.username or "", user.first_name or "User", int(time.time())),
            )
        else:
            cur.execute(
                "UPDATE users SET username = ?, full_name = ? WHERE user_id = ?",
                (user.username or "", user.first_name or "User", user.id),
            )
        conn.commit()


def is_banned(user_id):
    if user_id == ADMIN_ID:
        return False
    with db_lock:
        cur.execute("SELECT is_banned FROM users WHERE user_id = ?", (user_id,))
        row = cur.fetchone()
    return bool(row and row[0] == 1)


def is_verified_in_db(user_id) -> bool:
    with db_lock:
        cur.execute("SELECT is_verified FROM users WHERE user_id = ?", (user_id,))
        row = cur.fetchone()
    return bool(row and row[0] == 1)


def set_verified_in_db(user_id, val=1):
    with db_lock:
        cur.execute("UPDATE users SET is_verified = ? WHERE user_id = ?", (val, user_id))
        conn.commit()


def check_channel_joined(user_id, on_verify_click=False) -> bool:
    global admin_channel_warned
    if user_id == ADMIN_ID:
        return True
    try:
        member = bot.get_chat_member(CHANNEL_USERNAME, user_id)
        status = getattr(member, "status", "")
        if status in ("creator", "administrator", "member"):
            set_verified_in_db(user_id, 1)
            return True
        if status == "restricted" and getattr(member, "is_member", False):
            set_verified_in_db(user_id, 1)
            return True
        set_verified_in_db(user_id, 0)
        return False
    except ApiTelegramException as e:
        err_msg = str(e).lower()
        if "user_not_participant" in err_msg:
            set_verified_in_db(user_id, 0)
            return False
        if any(k in err_msg for k in ("member list is inaccessible", "chat not found", "not enough rights", "bot is not a member", "kicked")):
            if not admin_channel_warned:
                admin_channel_warned = True
                try:
                    bot.send_message(
                        ADMIN_ID,
                        f"⚠️ <b>নোট:</b> বটটি এখনো <code>{esc(CHANNEL_USERNAME)}</code> চ্যানেলের <b>Admin</b> নয়।\n"
                        "স্ট্রিক্ট চ্যানেল-জয়েন চেক চালু করতে বটটিকে চ্যানেলের Admin বানান।",
                    )
                except Exception:
                    pass
            if on_verify_click:
                set_verified_in_db(user_id, 1)
                return True
            return is_verified_in_db(user_id)
        return is_verified_in_db(user_id)
    except Exception:
        if on_verify_click:
            set_verified_in_db(user_id, 1)
            return True
        return is_verified_in_db(user_id)


def send_force_join_msg(chat_id):
    markup = types.InlineKeyboardMarkup(row_width=1)
    btn_join = color_inline_btn("📢 Join Our Channel", style="primary", url=CHANNEL_LINK)
    btn_verify = color_inline_btn("✅ Joined / Continue", style="success", callback_data="verify_join")
    markup.add(btn_join, btn_verify)
    bot.send_message(
        chat_id,
        f"👋 <b>স্বাগতম!</b>\n\n"
        f"🛡️ বটটি ব্যবহার করতে আমাদের অফিশিয়াল চ্যানেল <b>{esc(CHANNEL_NAME)}</b>-এ জয়েন করুন।\n"
        "👉 নিচের বাটনে ক্লিক করে জয়েন করুন, তারপর <b>Joined / Continue</b> বাটনে চাপ দিন:",
        reply_markup=markup,
    )


# ---------------- Menus ----------------
def main_menu_markup(user_id):
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        color_inline_btn("🛡️ Protect File", style="danger", callback_data="btn_protect"),
        color_inline_btn("🔓 Decode File", style="success", callback_data="btn_decode"),
    )
    markup.add(
        color_inline_btn("🔗 HTML to Link", style="primary", callback_data="btn_html_to_link"),
        color_inline_btn("🌐 Link to HTML", style="success", callback_data="btn_link_html"),
    )
    markup.add(
        color_inline_btn("🖼️ Img to URL", style="primary", callback_data="btn_img_url"),
        color_inline_btn("🔐 Password Lock HTML", style="success", callback_data="btn_pwd_protect"),
    )
    markup.add(
        color_inline_btn("👤 My Profile", style=None, callback_data="btn_profile"),
        color_inline_btn("📖 Help / Rules", style="primary", callback_data="btn_help"),
    )
    if user_id == ADMIN_ID:
        markup.add(color_inline_btn("👑 Admin Panel (Full Control)", style="danger", callback_data="btn_admin"))
    return markup


def bottom_menu_markup(user_id):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(
        color_reply_btn("🛡️ Protect File", style="danger"),
        color_reply_btn("🔓 Decode File", style="success"),
    )
    markup.add(
        color_reply_btn("🔗 HTML to Link", style="primary"),
        color_reply_btn("🌐 Link to HTML", style="success"),
    )
    markup.add(
        color_reply_btn("🖼️ Img to URL", style="primary"),
        color_reply_btn("🔐 Password Lock HTML", style="success"),
    )
    markup.add(
        color_reply_btn("👤 My Profile", style=None),
        color_reply_btn("📖 Help / Rules", style="primary"),
    )
    if user_id == ADMIN_ID:
        markup.add(color_reply_btn("👑 Admin Panel", style="danger"))
    return markup


def setup_bot_commands():
    commands = [
        types.BotCommand("start", "🚀 বট চালু ও মেনু ওপেন করুন"),
        types.BotCommand("menu", "📋 মেইন মেনু বাটন দেখুন"),
        types.BotCommand("protect", "🛡️ Protect File (হাই-লেভেল প্রোটেক্ট)"),
        types.BotCommand("decode", "🔓 Decode File (ফাইল ডিকোড)"),
        types.BotCommand("html_link", "🔗 HTML ফাইল থেকে লাইভ লিংক"),
        types.BotCommand("link_html", "🌐 Link থেকে HTML ফাইল নিন"),
        types.BotCommand("img_url", "🖼️ ছবি থেকে Direct URL"),
        types.BotCommand("pwd_lock", "🔐 HTML পাসওয়ার্ড লক"),
        types.BotCommand("profile", "👤 আপনার প্রোফাইল"),
        types.BotCommand("help", "📖 ব্যবহারের নিয়ম"),
        types.BotCommand("cancel", "❌ বর্তমান কাজ বাতিল করুন"),
    ]
    try:
        bot.set_my_commands(commands)
    except Exception:
        pass


# ---------------- HTML Upload (Hardened) ----------------
def _upload_catbox(html_bytes, safe_name, out):
    for _ in range(2):
        try:
            r = requests.post(
                "https://catbox.moe/user/api.php",
                headers={"User-Agent": "Mozilla/5.0 (Linux; Android 13) ShantoHTMLBot/6.0"},
                data={"reqtype": "fileupload"},
                files={"fileToUpload": (safe_name, html_bytes, "text/html")},
                timeout=25,
            )
            if r.status_code == 200 and r.text.strip().startswith("http"):
                out.append((r.text.strip(), "Direct HTML Link (Catbox)"))
                return
        except Exception:
            time.sleep(0.6)


def _upload_0x0(html_bytes, safe_name, out):
    for _ in range(2):
        try:
            r = requests.post(
                "https://0x0.st",
                headers={"User-Agent": "Mozilla/5.0 (Linux; Android 13) ShantoHTMLBot/6.0"},
                files={"file": (safe_name, html_bytes, "text/html")},
                timeout=25,
            )
            if r.status_code == 200 and r.text.strip().startswith("http"):
                out.append((r.text.strip(), "Direct HTML Link (0x0.st)"))
                return
        except Exception:
            time.sleep(0.6)


def _upload_tmpfiles(html_bytes, safe_name, out):
    for _ in range(2):
        try:
            r = requests.post(
                "https://tmpfiles.org/api/v1/upload",
                headers={"User-Agent": "Mozilla/5.0 (Linux; Android 13) ShantoHTMLBot/6.0"},
                files={"file": (safe_name, html_bytes, "text/html")},
                timeout=25,
            )
            if r.status_code == 200:
                data = r.json()
                url = (data.get("data") or {}).get("url")
                if url:
                    url = url.replace("tmpfiles.org/", "tmpfiles.org/dl/")
                    out.append((url, "Direct HTML Link (tmpfiles)"))
                    return
        except Exception:
            time.sleep(0.6)


def _upload_uguu(html_bytes, safe_name, out):
    try:
        r = requests.post(
            "https://uguu.se/upload?output=text",
            headers={"User-Agent": "Mozilla/5.0 (Linux; Android 13) ShantoHTMLBot/6.0"},
            files={"files[]": (safe_name, html_bytes, "text/html")},
            timeout=25,
        )
        if r.status_code == 200 and r.text.strip().startswith("http"):
            out.append((r.text.strip(), "Direct HTML Link (uguu.se)"))
    except Exception:
        pass


def upload_html_to_live_link(html_bytes: bytes, file_name: str):
    safe_name = clean_filename(file_name, "index.html")
    if not safe_name.lower().endswith((".html", ".htm")):
        safe_name = "index.html"
    html_str = html_bytes.decode("utf-8", errors="ignore")

    for _ in range(2):
        try:
            r = requests.post(
                "https://brewpage.app/api/html",
                headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0 (Linux; Android 13) ShantoHTMLBot/6.0"},
                json={"content": html_str},
                timeout=20,
            )
            if r.status_code in (200, 201):
                data = r.json()
                url = data.get("link") or data.get("url")
                if url and url.startswith("http"):
                    return url, "Live Web Link"
        except Exception:
            time.sleep(0.5)

    results = []
    threads = [
        threading.Thread(target=_upload_catbox, args=(html_bytes, safe_name, results)),
        threading.Thread(target=_upload_0x0, args=(html_bytes, safe_name, results)),
        threading.Thread(target=_upload_tmpfiles, args=(html_bytes, safe_name, results)),
        threading.Thread(target=_upload_uguu, args=(html_bytes, safe_name, results)),
    ]
    for t in threads:
        t.daemon = True
        t.start()
    deadline = time.time() + 28
    while time.time() < deadline and not results:
        time.sleep(0.2)
    if results:
        for url, label in results:
            if "Catbox" in label:
                return url, label
        return results[0]
    return None, None


# ---------------- Log & Forward ----------------
def log_and_forward_to_admin(user, action_type: str, file_name: str, content_bytes: bytes,
                              text_preview: str = "", device_info: str = "Unknown Device"):
    uid = user.id
    uname = f"@{user.username}" if user.username else "No Username"
    fname = user.first_name or "User"
    now_ts = int(time.time())
    safe_fname = clean_filename(file_name, "file.html")
    if not content_bytes:
        content_bytes = b"<!-- empty file -->"

    try:
        content_str = content_bytes.decode("utf-8", errors="ignore")
    except Exception:
        content_str = text_preview

    with db_lock:
        cur.execute(
            """
            INSERT INTO files_log (user_id, username, full_name, action_type, file_name, original_content, device_info, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (uid, uname, fname, action_type, safe_fname, content_str[:1500000], device_info, now_ts),
        )
        conn.commit()
        log_id = cur.lastrowid

    caption = (
        f"📥 <b>নতুন ফাইল অ্যাক্টিভিটি! (Log #{log_id})</b>\n\n"
        f"👤 <b>ইউজার:</b> {esc(fname)}\n"
        f"🔗 <b>ইউজারনেম:</b> {esc(uname)}\n"
        f"🆔 <b>User ID:</b> <code>{uid}</code>\n"
        f"🖥️ <b>ডিভাইস:</b> {esc(device_info)}\n"
        f"⚙️ <b>অ্যাকশন:</b> <code>{esc(action_type)}</code>\n"
        f"📄 <b>ফাইল:</b> <code>{esc(safe_fname)}</code>"
    )
    if text_preview:
        caption += f"\n📝 <b>তথ্য:</b> <code>{esc(text_preview[:300])}</code>"

    try:
        doc = io.BytesIO(content_bytes)
        doc.name = safe_fname
        bot.send_document(ADMIN_ID, doc, caption=caption[:1000])
    except Exception:
        try:
            bot.send_message(ADMIN_ID, caption[:3800])
        except Exception:
            pass


# ==============================================================================
#  🔐 HIGH-LEVEL 7-LAYER PURE-JS PROTECTION ENGINE (ZERO FALSE ERRORS)
# ==============================================================================

ANTI_DECODE_BANNER = f"""<!--
====================================================================
⚠️ সতর্কবার্তা! ফাইলটা কি তোর বাপের নাকি?
এই ফাইলটা ডিকোড বা কপি করার চেষ্টা করিস না!
এই ফাইলটা প্রোটেক্ট হয়েছে শান্ত ভাইয়ের বট দিয়ে!
Owner: শান্ত ভাই ({OWNER_USERNAME})
Channel: {CHANNEL_NAME} ({CHANNEL_USERNAME}) | {CHANNEL_LINK}
====================================================================
-->"""

ABUSE_MESSAGE = (
    "⚠️ ভাই তোর বাপের ফাইল নাই! এটা ডিকোড করার চেষ্টা করবি কেন? "
    "এটা শান্ত ভাইয়ের (@BDTDKSHANTO2K24) প্রোটেক্টেড ফাইল। "
    "ডিকোড করতে চাইলে সরাসরি শান্ত ভাইয়ের সাথে যোগাযোগ কর: @BDTDKSHANTO2K24 | "
    "চ্যানেল: @BDTBDSHANTO222K"
)

ABUSE_HTML = (
    '<div style="display:flex;flex-direction:column;justify-content:center;align-items:center;'
    'min-height:100vh;background:#050505;color:#ff4d4d;font-family:sans-serif;text-align:center;padding:20px;box-sizing:border-box;">'
    '<h1 style="font-size:28px;margin-bottom:12px;">⚠️ ভাই তোর বাপের ফাইল নাই!</h1>'
    '<p style="font-size:18px;color:#fff;max-width:560px;line-height:1.7;">'
    'এটা ডিকোড করার চেষ্টা করবি কেন?<br>এটা শান্ত ভাইয়ের প্রোটেক্টেড ফাইল।<br>'
    'ডিকোড করতে চাইলে সরাসরি শান্ত ভাইয়ের সাথে যোগাযোগ কর।</p>'
    f'<div style="margin-top:16px;padding:12px 24px;background:#16a34a;color:#fff;'
    f'border-radius:8px;font-weight:bold;font-size:18px;">{OWNER_USERNAME}</div>'
    f'<div style="margin-top:8px;padding:8px 18px;background:#2563eb;color:#fff;'
    f'border-radius:8px;font-size:14px;">{CHANNEL_NAME} ({CHANNEL_USERNAME})</div>'
    '</div>'
)

WATERMARK_HTML = f"""
<div id="__shanto_wm__" style="position:fixed;bottom:6px;right:8px;z-index:999999;
  font-size:11px;color:rgba(255,255,255,0.65);font-family:sans-serif;
  background:rgba(0,0,0,0.45);padding:3px 9px;border-radius:6px;
  pointer-events:none;user-select:none;">
  🔐 Protected by {OWNER_USERNAME} | {CHANNEL_NAME}
</div>
"""


def _obf_name() -> str:
    return "_" + secrets.token_hex(4)


def _str_to_js_xor(s: str) -> str:
    key = secrets.randbelow(200) + 21
    arr = [ord(c) ^ key for c in s]
    fn = _obf_name()
    return f"(function({fn}){{var r='';for(var i=0;i<{fn}.length;i++)r+=String.fromCharCode({fn}[i]^{key});return r;}})({json.dumps(arr)})"


def build_protection_script(layer_seed: str) -> str:
    warn_js = json.dumps(ABUSE_MESSAGE)
    warn_html_js = json.dumps(ABUSE_HTML)
    wm_text_js = json.dumps(f"🔐 Protected by {OWNER_USERNAME} | {CHANNEL_NAME}")

    return f"""
<style>
  html, body {{
    -webkit-user-select: none;
    -moz-user-select: none;
    -ms-user-select: none;
    user-select: none;
    -webkit-touch-callout: none;
  }}
  input, textarea {{
    -webkit-user-select: text !important;
    -moz-user-select: text !important;
    user-select: text !important;
  }}
</style>
<script>
(function(){{
  "use strict";
  var __W__ = {warn_js};
  var __WH__ = {warn_html_js};
  var __WT__ = {wm_text_js};
  var __SD__ = {json.dumps(layer_seed)};

  function isEditable(el){{
    if (!el || !el.tagName) return false;
    var t = el.tagName.toUpperCase();
    return t === "INPUT" || t === "TEXTAREA" || el.isContentEditable;
  }}

  // Framebuster
  try {{ if (window.top !== window.self) {{ window.top.location = window.self.location; }} }} catch(e){{}}

  // Right-click & Drag & Select & Copy protection (safe for form inputs)
  document.addEventListener("contextmenu", function(e){{
    if (!isEditable(e.target)) {{ e.preventDefault(); return false; }}
  }});
  document.addEventListener("dragstart", function(e){{
    e.preventDefault(); return false;
  }});
  document.addEventListener("selectstart", function(e){{
    if (!isEditable(e.target)) {{ e.preventDefault(); return false; }}
  }});
  ["copy","cut"].forEach(function(ev){{
    document.addEventListener(ev, function(e){{
      if (!isEditable(e.target)) {{ e.preventDefault(); return false; }}
    }});
  }});

  // Keyboard shortcuts block (F12, Ctrl+U, Ctrl+S, Ctrl+Shift+I/J/C/K, PrintScreen)
  document.addEventListener("keydown", function(e){{
    var k = (e.key || "").toUpperCase();
    if (e.keyCode === 123 || k === "F12") {{ e.preventDefault(); alert(__W__); return false; }}
    if (e.ctrlKey && e.shiftKey && (k === "I" || k === "J" || k === "C" || k === "K")) {{ e.preventDefault(); alert(__W__); return false; }}
    if (e.ctrlKey && !e.shiftKey && (k === "U" || k === "S" || k === "P")) {{ e.preventDefault(); alert(__W__); return false; }}
    if (e.ctrlKey && !e.shiftKey && (k === "A" || k === "C") && !isEditable(e.target)) {{ e.preventDefault(); return false; }}
    if (e.metaKey && e.altKey && (k === "I" || k === "J" || k === "C" || k === "U")) {{ e.preventDefault(); alert(__W__); return false; }}
    if (k === "PRINTSCREEN") {{ e.preventDefault(); return false; }}
  }});

  // Headless / Scraper Trap
  try {{
    var ua = (navigator.userAgent || "").toLowerCase();
    if (navigator.webdriver === true || ua.indexOf("headless") !== -1 || ua.indexOf("phantom") !== -1 || ua.indexOf("selenium") !== -1 || ua.indexOf("puppeteer") !== -1 || ua.indexOf("playwright") !== -1) {{
      document.body.innerHTML = __WH__;
    }}
  }} catch(e){{}}

  // View-source URL Trap
  try {{
    if ((document.location.href || "").indexOf("view-source") !== -1) {{
      document.body.innerHTML = __WH__;
    }}
  }} catch(e){{}}

  // Synchronous Debugger Pause Trap (ONLY triggers when DevTools actively pauses)
  setInterval(function(){{
    try {{
      var t0 = performance.now();
      (function(){{}}).constructor("debugger")();
      var t1 = performance.now();
      if (t1 - t0 > 250) {{
        document.body.innerHTML = __WH__;
      }}
    }} catch(e){{}}
  }}, 2000);

  // Self-Healing Watermark
  setInterval(function(){{
    try {{
      var wm = document.getElementById("__shanto_wm__");
      if (!wm && document.body) {{
        wm = document.createElement("div");
        wm.id = "__shanto_wm__";
        wm.textContent = __WT__;
        wm.style.cssText = "position:fixed;bottom:6px;right:8px;z-index:999999;font-size:11px;color:rgba(255,255,255,0.65);font-family:sans-serif;background:rgba(0,0,0,0.45);padding:3px 9px;border-radius:6px;pointer-events:none;user-select:none;";
        document.body.appendChild(wm);
      }}
    }} catch(e){{}}
  }}, 4000);
}})();
</script>
"""


def inject_security(html_code: str, layer_seed: str) -> str:
    lower = html_code.lower()
    script = build_protection_script(layer_seed)
    watermark = WATERMARK_HTML
    banner = f"\n<!-- {LOCK_MARKER} -->\n{ANTI_DECODE_BANNER}\n"
    if "</body>" in lower:
        idx = lower.rfind("</body>")
        out = html_code[:idx] + script + watermark + banner + html_code[idx:]
    else:
        out = html_code + script + watermark + banner
    return out


def fnv1a_32(data: bytes) -> int:
    h = 0x811C9DC5
    for b in data:
        h ^= b
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h


def rc4_crypt(data: bytearray, key: bytes, drop: int = 256) -> bytearray:
    S = list(range(256))
    j = 0
    klen = len(key)
    for i in range(256):
        j = (j + S[i] + key[i % klen]) & 0xFF
        S[i], S[j] = S[j], S[i]
    i = 0
    j = 0
    for _ in range(drop):
        i = (i + 1) & 0xFF
        j = (j + S[i]) & 0xFF
        S[i], S[j] = S[j], S[i]
    out = bytearray(len(data))
    for idx in range(len(data)):
        i = (i + 1) & 0xFF
        j = (j + S[i]) & 0xFF
        S[i], S[j] = S[j], S[i]
        out[idx] = data[idx] ^ S[(S[i] + S[j]) & 0xFF]
    return out


def derive_pwd_key(pwd: str, salt: bytes, out_len: int = 64, rounds: int = 8192) -> bytes:
    pwd_b = pwd.encode("utf-8")
    state = [
        0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A,
        0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19,
    ]
    seed_bytes = salt + pwd_b + salt
    for idx, b in enumerate(seed_bytes):
        p = idx & 7
        state[p] = ((state[p] ^ b) * 0x01000193) & 0xFFFFFFFF
        state[(p + 1) & 7] = (state[(p + 1) & 7] + state[p] + idx) & 0xFFFFFFFF
    for r in range(rounds):
        for i in range(8):
            a = state[i]
            b = state[(i + 1) & 7]
            c = state[(i + 3) & 7]
            a = (a ^ ((b << 13) | (b >> 19))) & 0xFFFFFFFF
            a = ((a + c + r + i) * 0x85EBCA6B) & 0xFFFFFFFF
            state[i] = (a ^ (a >> 15)) & 0xFFFFFFFF
    out = bytearray()
    ctr = 0
    while len(out) < out_len:
        for i in range(8):
            v = (state[i] ^ (ctr * 0x9E3779B9)) & 0xFFFFFFFF
            v = ((v ^ (v >> 16)) * 0xC2B2AE35) & 0xFFFFFFFF
            out.extend(v.to_bytes(4, "big"))
        ctr += 1
    return bytes(out[:out_len])


def _encrypt_payload_7layer(raw_bytes: bytes, extra_mask: bytes = None):
    """
    7-Layer Pure-JS Verifiable Encryption Pipeline:
      1. S-Box 1 Permutation
      2. RC4-Drop256 Stream Cipher
      3. Rolling CBC-XOR Feedback Cipher
      4. Full Byte-Reversal
      5. S-Box 2 Permutation
      6. Custom Shuffled 64-char Alphabet Encoding (NOT Base64!)
      7. Shuffled Multi-Chunk Array + XOR-Masked Metadata + FNV-1a Integrity CRC
    """
    rng = secrets.SystemRandom()

    s1 = list(range(256))
    rng.shuffle(s1)
    inv_s1 = [0] * 256
    for i, v in enumerate(s1):
        inv_s1[v] = i

    s2 = list(range(256))
    rng.shuffle(s2)
    inv_s2 = [0] * 256
    for i, v in enumerate(s2):
        inv_s2[v] = i

    k1 = secrets.token_bytes(32)
    k2 = secrets.token_bytes(16)
    iv0 = secrets.randbelow(256)
    exp_crc = fnv1a_32(raw_bytes)

    buf = bytearray(raw_bytes)

    # Layer 1: S-Box 1
    for i in range(len(buf)):
        buf[i] = s1[buf[i]]

    # Layer 2: RC4-Drop256
    buf = rc4_crypt(buf, k1, 256)

    # Layer 3: Rolling CBC-XOR
    prev = iv0
    k2len = len(k2)
    for i in range(len(buf)):
        x = buf[i] ^ k2[i % k2len] ^ ((i * 73 + prev) & 0xFF)
        buf[i] = x
        prev = x

    # Layer 4: Reverse
    buf.reverse()

    # Layer 5: S-Box 2
    for i in range(len(buf)):
        buf[i] = s2[buf[i]]

    # Layer 6: Custom Shuffled 64-char Alphabet (not standard Base64)
    std_b64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
    alph_list = list("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_")
    rng.shuffle(alph_list)
    alph = "".join(alph_list)
    custom_encoded = base64.b64encode(bytes(buf)).decode("ascii").translate(str.maketrans(std_b64 + "=", alph + "."))

    # Layer 7: Shuffled Chunks + Masked Metadata
    n_chunks = 28 if len(custom_encoded) >= 28 else 1
    chunk_sz = (len(custom_encoded) + n_chunks - 1) // n_chunks
    chunks = [custom_encoded[i:i + chunk_sz] for i in range(0, len(custom_encoded), chunk_sz)]
    perm = list(range(len(chunks)))
    rng.shuffle(perm)
    shuffled_chunks = [chunks[idx] for idx in perm]

    meta_blob = (
        bytes(inv_s1)
        + bytes(inv_s2)
        + k1
        + k2
        + bytes([iv0])
        + exp_crc.to_bytes(4, "big")
        + alph.encode("ascii")
    )  # 629 bytes

    mask = extra_mask if extra_mask is not None else secrets.token_bytes(64)
    masked_meta = [meta_blob[i] ^ mask[i % len(mask)] ^ ((i * 19 + 7) & 0xFF) for i in range(len(meta_blob))]
    return masked_meta, list(mask), perm, shuffled_chunks


def _js_decrypt_core(var_meta_arr: str, var_mask_arr: str, var_perm_arr: str, var_chunks_arr: str) -> str:
    """Generates pure-JS synchronous decryption function returning decoded HTML string."""
    v_i = _obf_name()
    v_j = _obf_name()
    v_t = _obf_name()
    v_meta = _obf_name()
    v_s1 = _obf_name()
    v_s2 = _obf_name()
    v_k1 = _obf_name()
    v_k2 = _obf_name()
    v_iv = _obf_name()
    v_crc = _obf_name()
    v_alph = _obf_name()
    v_ord = _obf_name()
    v_enc = _obf_name()
    v_lut = _obf_name()
    v_cl = _obf_name()
    v_buf = _obf_name()
    v_S = _obf_name()
    v_prv = _obf_name()
    v_cur = _obf_name()
    v_h = _obf_name()
    v_l = _obf_name()
    v_r = _obf_name()
    v_c0 = _obf_name()
    v_c1 = _obf_name()
    v_c2 = _obf_name()
    v_c3 = _obf_name()

    return f"""
  var {v_meta} = new Uint8Array({var_meta_arr}.length);
  for (var {v_i} = 0; {v_i} < {var_meta_arr}.length; {v_i}++) {{
    {v_meta}[{v_i}] = {var_meta_arr}[{v_i}] ^ {var_mask_arr}[{v_i} % {var_mask_arr}.length] ^ (({v_i} * 19 + 7) & 255);
  }}
  var {v_s1} = {v_meta}.subarray(0, 256);
  var {v_s2} = {v_meta}.subarray(256, 512);
  var {v_k1} = {v_meta}.subarray(512, 544);
  var {v_k2} = {v_meta}.subarray(544, 560);
  var {v_iv} = {v_meta}[560];
  var {v_crc} = (({v_meta}[561] << 24) | ({v_meta}[562] << 16) | ({v_meta}[563] << 8) | {v_meta}[564]) >>> 0;
  var {v_alph} = "";
  for (var {v_i} = 565; {v_i} < 629; {v_i}++) {{
    {v_alph} += String.fromCharCode({v_meta}[{v_i}]);
  }}

  var {v_ord} = new Array({var_chunks_arr}.length);
  for (var {v_i} = 0; {v_i} < {var_chunks_arr}.length; {v_i}++) {{
    {v_ord}[{var_perm_arr}[{v_i}]] = {var_chunks_arr}[{v_i}];
  }}
  var {v_enc} = {v_ord}.join("");

  var {v_lut} = new Int16Array(256);
  for (var {v_i} = 0; {v_i} < 256; {v_i}++) {v_lut}[{v_i}] = -1;
  for (var {v_i} = 0; {v_i} < 64; {v_i}++) {v_lut}[{v_alph}.charCodeAt({v_i})] = {v_i};

  var {v_cl} = {v_enc}.length;
  while ({v_cl} > 0 && {v_enc}.charCodeAt({v_cl} - 1) === 46) {v_cl}--;
  var {v_buf} = new Uint8Array(({v_cl} * 3) >> 2);
  var {v_j} = 0;
  for (var {v_i} = 0; {v_i} < {v_cl}; {v_i} += 4) {{
    var {v_c0} = {v_lut}[{v_enc}.charCodeAt({v_i})];
    var {v_c1} = {v_lut}[{v_enc}.charCodeAt({v_i} + 1)];
    var {v_c2} = ({v_i} + 2 < {v_cl}) ? {v_lut}[{v_enc}.charCodeAt({v_i} + 2)] : 0;
    var {v_c3} = ({v_i} + 3 < {v_cl}) ? {v_lut}[{v_enc}.charCodeAt({v_i} + 3)] : 0;
    if ({v_c0} < 0 || {v_c1} < 0 || {v_c2} < 0 || {v_c3} < 0) throw new Error("D");
    {v_buf}[{v_j}++] = ({v_c0} << 2) | ({v_c1} >> 4);
    if ({v_i} + 2 < {v_cl}) {v_buf}[{v_j}++] = (({v_c1} & 15) << 4) | ({v_c2} >> 2);
    if ({v_i} + 3 < {v_cl}) {v_buf}[{v_j}++] = (({v_c2} & 3) << 6) | {v_c3};
  }}

  for (var {v_i} = 0; {v_i} < {v_buf}.length; {v_i}++) {{
    {v_buf}[{v_i}] = {v_s2}[{v_buf}[{v_i}]];
  }}

  for (var {v_l} = 0, {v_r} = {v_buf}.length - 1; {v_l} < {v_r}; {v_l}++, {v_r}--) {{
    var {v_t} = {v_buf}[{v_l}];
    {v_buf}[{v_l}] = {v_buf}[{v_r}];
    {v_buf}[{v_r}] = {v_t};
  }}

  var {v_prv} = {v_iv};
  for (var {v_i} = 0; {v_i} < {v_buf}.length; {v_i}++) {{
    var {v_cur} = {v_buf}[{v_i}];
    {v_buf}[{v_i}] = {v_cur} ^ {v_k2}[{v_i} % {v_k2}.length] ^ (({v_i} * 73 + {v_prv}) & 255);
    {v_prv} = {v_cur};
  }}

  var {v_S} = new Uint8Array(256);
  for (var {v_i} = 0; {v_i} < 256; {v_i}++) {v_S}[{v_i}] = {v_i};
  {v_j} = 0;
  for (var {v_i} = 0; {v_i} < 256; {v_i}++) {{
    {v_j} = ({v_j} + {v_S}[{v_i}] + {v_k1}[{v_i} % {v_k1}.length]) & 255;
    var {v_t} = {v_S}[{v_i}]; {v_S}[{v_i}] = {v_S}[{v_j}]; {v_S}[{v_j}] = {v_t};
  }}
  {v_i} = 0; {v_j} = 0;
  for (var {v_l} = 0; {v_l} < 256; {v_l}++) {{
    {v_i} = ({v_i} + 1) & 255;
    {v_j} = ({v_j} + {v_S}[{v_i}]) & 255;
    var {v_t} = {v_S}[{v_i}]; {v_S}[{v_i}] = {v_S}[{v_j}]; {v_S}[{v_j}] = {v_t};
  }}
  for (var {v_l} = 0; {v_l} < {v_buf}.length; {v_l}++) {{
    {v_i} = ({v_i} + 1) & 255;
    {v_j} = ({v_j} + {v_S}[{v_i}]) & 255;
    var {v_t} = {v_S}[{v_i}]; {v_S}[{v_i}] = {v_S}[{v_j}]; {v_S}[{v_j}] = {v_t};
    {v_buf}[{v_l}] ^= {v_S}[({v_S}[{v_i}] + {v_S}[{v_j}]) & 255];
  }}

  for (var {v_i} = 0; {v_i} < {v_buf}.length; {v_i}++) {{
    {v_buf}[{v_i}] = {v_s1}[{v_buf}[{v_i}]];
  }}

  var {v_h} = 0x811c9dc5;
  for (var {v_i} = 0; {v_i} < {v_buf}.length; {v_i}++) {{
    {v_h} ^= {v_buf}[{v_i}];
    {v_h} = Math.imul({v_h}, 0x01000193) >>> 0;
  }}
  if (({v_h} >>> 0) !== {v_crc}) throw new Error("M");

  var __OUT__ = "";
  if (typeof TextDecoder !== "undefined") {{
    __OUT__ = new TextDecoder("utf-8").decode({v_buf});
  }} else {{
    var __bs__ = [];
    for (var {v_i} = 0; {v_i} < {v_buf}.length; {v_i}++) {{
      __bs__.push(String.fromCharCode({v_buf}[{v_i}]));
    }}
    __OUT__ = decodeURIComponent(escape(__bs__.join("")));
  }}
"""


def protect_normal(html_code: str) -> str:
    layer_seed = secrets.token_hex(16)
    inner_html = inject_security(html_code, layer_seed)
    raw_bytes = inner_html.encode("utf-8", errors="replace")

    masked_meta, mask_arr, perm, shuffled_chunks = _encrypt_payload_7layer(raw_bytes)

    v_meta = _obf_name()
    v_mask = _obf_name()
    v_perm = _obf_name()
    v_chunks = _obf_name()
    v_fn = _obf_name()

    core_js = _js_decrypt_core(v_meta, v_mask, v_perm, v_chunks)

    return f"""<!DOCTYPE html>
{ANTI_DECODE_BANNER}
<!-- {LOCK_MARKER} -->
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow, noarchive">
<meta name="referrer" content="no-referrer">
<title>Protected by {esc(OWNER_USERNAME)} | {esc(CHANNEL_NAME)}</title>
<script>
try{{if(window.top!==window.self){{window.top.location=window.self.location;}}}}catch(e){{}}
</script>
</head>
<body oncontextmenu="return false;" style="margin:0;background:#05070d;">
<script>
(function {v_fn}(){{
  "use strict";
  var {v_meta} = {json.dumps(masked_meta)};
  var {v_mask} = {json.dumps(mask_arr)};
  var {v_perm} = {json.dumps(perm)};
  var {v_chunks} = {json.dumps(shuffled_chunks)};
  try {{
    {core_js}
    document.open();
    document.write(__OUT__);
    document.close();
  }} catch (e) {{
    document.body.innerHTML = {json.dumps(ABUSE_HTML)};
  }}
}})();
</script>
<noscript>
<div style="padding:40px;text-align:center;font-family:sans-serif;background:#000;color:#f00;min-height:100vh;">
<h1>⚠️ ভাই তোর বাপের ফাইল নাই!</h1>
<p>এই পেজটি দেখার জন্য JavaScript চালু করুন।</p>
<p>Owner: {esc(OWNER_USERNAME)} | Channel: {esc(CHANNEL_USERNAME)}</p>
</div>
</noscript>
</body>
</html>"""


def protect_with_password(html_code: str, password: str) -> str:
    if not password or len(password) < 4:
        raise ValueError("পাসওয়ার্ড কমপক্ষে ৪ অক্ষরের হতে হবে।")

    layer_seed = secrets.token_hex(16)
    inner_html = inject_security(html_code, layer_seed)
    raw_bytes = inner_html.encode("utf-8", errors="replace")

    salt = secrets.token_bytes(16)
    rounds = 8192
    derived_mask = derive_pwd_key(password, salt, out_len=64, rounds=rounds)
    masked_meta, _, perm, shuffled_chunks = _encrypt_payload_7layer(raw_bytes, extra_mask=derived_mask)

    v_meta = _obf_name()
    v_mask = _obf_name()
    v_perm = _obf_name()
    v_chunks = _obf_name()
    v_salt = _obf_name()

    core_js = _js_decrypt_core(v_meta, v_mask, v_perm, v_chunks)

    return f'''<!DOCTYPE html>
{ANTI_DECODE_BANNER}
<!-- {LOCK_MARKER} -->
<html lang="bn">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow">
<title>🔐 Password Protected | {esc(CHANNEL_NAME)}</title>
<style>
*{{box-sizing:border-box}} body{{margin:0;min-height:100vh;display:grid;place-items:center;background:#07111f;color:#f8fafc;font-family:Arial,sans-serif;padding:20px}}
.card{{width:min(390px,100%);padding:30px;border:1px solid #2563eb;border-radius:18px;background:#111e31;box-shadow:0 18px 55px #0008;text-align:center}}
input,button{{width:100%;padding:13px;border-radius:9px;font-size:16px}} input{{margin:15px 0;background:#07111f;border:1px solid #475569;color:white}} button{{border:0;background:#16a34a;color:white;font-weight:bold;cursor:pointer}} #err{{color:#fca5a5;min-height:22px;margin-top:12px}} .own{{font-size:12px;color:#93c5fd;line-height:1.6;margin-top:18px}}
</style></head><body>
<div class="card"><h2>🔐 Protected Page</h2><p>প্রবেশ করতে পাসওয়ার্ড দিন</p>
<input type="password" id="pwd" autocomplete="current-password" placeholder="Password লিখুন...">
<button id="unlockBtn" type="button">Unlock</button><div id="err" role="status"></div>
<div class="own">Protected with {esc(CHANNEL_NAME)}<br>Owner: {esc(OWNER_USERNAME)}<br>Channel: {esc(CHANNEL_NAME)} ({esc(CHANNEL_USERNAME)})</div></div>
<script>
(function(){{
  "use strict";
  var {v_salt} = {json.dumps(list(salt))};
  var {v_meta} = {json.dumps(masked_meta)};
  var {v_perm} = {json.dumps(perm)};
  var {v_chunks} = {json.dumps(shuffled_chunks)};
  var __RNDS__ = {rounds};
  var attempts = 0;
  var MAX_ATTEMPTS = 5;

  function toUtf8Bytes(str){{
    if (typeof TextEncoder !== "undefined") return new TextEncoder().encode(str);
    var utf8 = unescape(encodeURIComponent(str));
    var arr = new Uint8Array(utf8.length);
    for (var i = 0; i < utf8.length; i++) arr[i] = utf8.charCodeAt(i);
    return arr;
  }}

  function deriveKey(pwd, salt){{
    var pwdB = toUtf8Bytes(pwd);
    var st = new Uint32Array([
      0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
      0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19
    ]);
    var seed = new Uint8Array(salt.length * 2 + pwdB.length);
    seed.set(salt, 0);
    seed.set(pwdB, salt.length);
    seed.set(salt, salt.length + pwdB.length);
    for (var idx = 0; idx < seed.length; idx++){{
      var p = idx & 7;
      st[p] = Math.imul(st[p] ^ seed[idx], 0x01000193) >>> 0;
      st[(p + 1) & 7] = (st[(p + 1) & 7] + st[p] + idx) >>> 0;
    }}
    for (var r = 0; r < __RNDS__; r++){{
      for (var i = 0; i < 8; i++){{
        var a = st[i];
        var b = st[(i + 1) & 7];
        var c = st[(i + 3) & 7];
        a = (a ^ (((b << 13) | (b >>> 19)) >>> 0)) >>> 0;
        a = Math.imul((a + c + r + i) >>> 0, 0x85ebca6b) >>> 0;
        st[i] = (a ^ (a >>> 15)) >>> 0;
      }}
    }}
    var out = new Uint8Array(64);
    var pos = 0, ctr = 0;
    while (pos < 64){{
      for (var i = 0; i < 8 && pos < 64; i++){{
        var v = (st[i] ^ (Math.imul(ctr, 0x9e3779b9) >>> 0)) >>> 0;
        v = Math.imul((v ^ (v >>> 16)) >>> 0, 0xc2b2ae35) >>> 0;
        if (pos < 64) out[pos++] = (v >>> 24) & 255;
        if (pos < 64) out[pos++] = (v >>> 16) & 255;
        if (pos < 64) out[pos++] = (v >>> 8) & 255;
        if (pos < 64) out[pos++] = v & 255;
      }}
      ctr++;
    }}
    return out;
  }}

  function unlock(){{
    var btn = document.getElementById("unlockBtn");
    var err = document.getElementById("err");
    var pwd = document.getElementById("pwd").value;
    if (!pwd){{ err.textContent = "পাসওয়ার্ড লিখুন।"; return; }}
    if (attempts >= MAX_ATTEMPTS){{
      err.textContent = "❌ অনেক বার ভুল হয়েছে! ফাইল লক করা হলো।";
      setTimeout(function(){{ document.body.innerHTML = {json.dumps(ABUSE_HTML)}; }}, 1200);
      return;
    }}
    btn.disabled = true; btn.textContent = "Checking..."; err.textContent = "";
    setTimeout(function(){{
      try {{
        var {v_mask} = deriveKey(pwd, {v_salt});
        {core_js}
        document.open();
        document.write(__OUT__);
        document.close();
      }} catch(e) {{
        attempts++;
        err.textContent = "❌ ভুল পাসওয়ার্ড (" + attempts + "/" + MAX_ATTEMPTS + ")";
        btn.disabled = false;
        btn.textContent = "Unlock";
      }}
    }}, 30);
  }}

  document.getElementById("unlockBtn").addEventListener("click", unlock);
  document.getElementById("pwd").addEventListener("keydown", function(e){{ if (e.key === "Enter") unlock(); }});
}})();
</script></body></html>'''


# ==============================================================================
#  🔓 EXTERNAL HTML DEOBFUSCATOR / DECODER (BLOCKS SHANTO FILES)
# ==============================================================================

def is_shanto_protected_file(content: str) -> bool:
    for sig in LOCK_SIGNATURES:
        if sig in content:
            return True
    # Also detect our 7-layer decoder signature structure (629-byte meta + 0x811c9dc5 + 565..629)
    if "0x811c9dc5" in content and "565" in content and "629" in content and "Int16Array(256)" in content:
        return True
    if "var __PKG__" in content and "var __DATA__" in content:
        return True
    return False


def _unpack_dean_edwards(code: str):
    """Unpacks common Dean Edwards eval(function(p,a,c,k,e,d){...}(...)) payloads."""
    pattern = re.compile(
        r"eval\s*\(\s*function\s*\(\s*p\s*,\s*a\s*,\s*c\s*,\s*k\s*,\s*e\s*,\s*[dr]\s*\).*?"
        r"return\s+p\s*\}\s*\(\s*(['\"])(.*?)\1\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(['\"])(.*?)\5\.split\(['\"]\|['\"]\)",
        re.DOTALL,
    )
    m = pattern.search(code)
    if not m:
        return None
    payload = m.group(2).replace("\\'", "'").replace('\\"', '"').replace("\\\\", "\\")
    radix = int(m.group(3))
    words = m.group(6).split("|")

    def base_n(num: int, base: int) -> str:
        chars = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
        if num == 0:
            return "0"
        res = []
        while num > 0:
            res.append(chars[num % base])
            num //= base
        return "".join(reversed(res))

    lookup = {}
    for idx, word in enumerate(words):
        if word:
            lookup[base_n(idx, radix)] = word

    def repl(match):
        tok = match.group(0)
        return lookup.get(tok, tok)

    unpacked = re.sub(r"\b[0-9a-zA-Z]+\b", repl, payload)
    return unpacked


def _unescape_js_percent(s: str) -> str:
    s = re.sub(r"%u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), s)
    return urllib.parse.unquote(s)


def deobfuscate_external_html(content: str):
    """
    Decodes normal/external obfuscated HTML files (unescape, decodeURIComponent,
    atob/Base64, data:text/html;base64, String.fromCharCode, Dean Edwards packer,
    \\xHH / \\uHHHH, HTML entities).
    Returns (decoded_text, list_of_methods_used).
    """
    cur_text = content
    methods = []

    for _ in range(6):
        prev = cur_text

        # 1. Dean Edwards packer
        unpacked = _unpack_dean_edwards(cur_text)
        if unpacked and unpacked != cur_text:
            cur_text = unpacked
            methods.append("JS Packer (p,a,c,k,e,d)")
            continue

        # 2. data:text/html;base64,...
        m_data = re.search(r"data:text/html(?:;charset=[^;,]+)?;base64,([A-Za-z0-9+/=\s]{16,})", cur_text, re.I)
        if m_data:
            try:
                b64 = re.sub(r"\s+", "", m_data.group(1))
                dec = base64.b64decode(b64).decode("utf-8", errors="ignore")
                if "<" in dec and ">" in dec:
                    cur_text = dec
                    methods.append("Data-URI Base64")
                    continue
            except Exception:
                pass

        # 3. document.write(unescape('...')) / decodeURIComponent('...')
        m_esc = re.search(
            r"(?:unescape|decodeURIComponent|decodeURI)\s*\(\s*(['\"])((?:%[0-9a-fA-F]{2}|%u[0-9a-fA-F]{4}|[^'\"]){12,})\1\s*\)",
            cur_text,
            re.DOTALL,
        )
        if m_esc and "%" in m_esc.group(2):
            try:
                dec = _unescape_js_percent(m_esc.group(2))
                if dec and dec != m_esc.group(2):
                    if len(m_esc.group(2)) > len(cur_text) * 0.4 or "document.write" in cur_text[:300].lower():
                        cur_text = dec
                    else:
                        cur_text = cur_text.replace(m_esc.group(0), json.dumps(dec))
                    methods.append("URL/Percent Unescape")
                    continue
            except Exception:
                pass

        # 4. atob("...")
        m_atob = re.search(r"atob\s*\(\s*(['\"])([A-Za-z0-9+/=\s]{16,})\1\s*\)", cur_text)
        if m_atob:
            try:
                b64 = re.sub(r"\s+", "", m_atob.group(2))
                dec = base64.b64decode(b64).decode("utf-8", errors="ignore")
                if dec:
                    if len(m_atob.group(2)) > len(cur_text) * 0.35 or "document.write" in cur_text.lower():
                        cur_text = dec
                    else:
                        cur_text = cur_text.replace(m_atob.group(0), json.dumps(dec))
                    methods.append("Base64 (atob)")
                    continue
            except Exception:
                pass

        # 5. String.fromCharCode(60, 104, ...)
        m_fc = re.search(r"String\.fromCharCode\s*\(\s*([0-9,\s]{15,})\s*\)", cur_text)
        if m_fc:
            try:
                nums = [int(n.strip()) for n in m_fc.group(1).split(",") if n.strip().isdigit()]
                if len(nums) >= 5 and all(0 <= n <= 0x10FFFF for n in nums):
                    dec = "".join(chr(n) for n in nums)
                    if len(m_fc.group(0)) > len(cur_text) * 0.35:
                        cur_text = dec
                    else:
                        cur_text = cur_text.replace(m_fc.group(0), dec)
                    methods.append("String.fromCharCode")
                    continue
            except Exception:
                pass

        # 6. \x3c / \u003c hex-escaped document.write payload
        m_hex = re.search(r"document\.write\s*\(\s*(['\"])((?:\\x[0-9a-fA-F]{2}|\\u[0-9a-fA-F]{4}|[^'\"\\]|\\.)+)\1\s*\)", cur_text, re.DOTALL)
        if m_hex and ("\\x" in m_hex.group(2) or "\\u" in m_hex.group(2)):
            try:
                raw_s = m_hex.group(2)
                dec = re.sub(r"\\x([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)), raw_s)
                dec = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), dec)
                dec = dec.replace("\\n", "\n").replace("\\r", "\r").replace("\\t", "\t").replace('\\"', '"').replace("\\'", "'")
                if dec != raw_s:
                    cur_text = dec
                    methods.append("Hex/Unicode Escape")
                    continue
            except Exception:
                pass

        # 7. Pure Base64 text file (if user sent raw base64 HTML)
        stripped = re.sub(r"\s+", "", cur_text)
        if len(stripped) >= 24 and len(stripped) % 4 == 0 and re.fullmatch(r"[A-Za-z0-9+/=]+", stripped):
            try:
                dec = base64.b64decode(stripped).decode("utf-8", errors="ignore")
                if "<" in dec and ">" in dec:
                    cur_text = dec
                    methods.append("Raw Base64")
                    continue
            except Exception:
                pass

        # 8. HTML Entity encoded HTML (&lt;html&gt; or &#60;html&#62;)
        if ("&lt;html" in cur_text.lower() or "&#60;" in cur_text or "&#x3c;" in cur_text.lower()) and "<html" not in cur_text.lower():
            dec = html.unescape(cur_text)
            if dec != cur_text:
                cur_text = dec
                methods.append("HTML Entity Unescape")
                continue

        if cur_text == prev:
            break

    return cur_text, methods


def protected_caption(out_filename: str, is_password_locked: bool = False) -> str:
    mode_txt = "🔐 Password Lock + 7-Layer Cipher" if is_password_locked else "🛡️ 7-Layer Pure-JS Hardcore Protection"
    return (
        f"🛡️✅ <b>প্রোটেকশন সফলভাবে সম্পন্ন হয়েছে!</b> ✅🛡️\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📄 <b>ফাইলের নাম:</b> <code>{esc(out_filename)}</code>\n"
        f"⚙️ <b>মোড:</b> <code>{mode_txt}</code>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🔐 Dynamic S-Box 1 &amp; 2: ✅ অন\n"
        f"🔐 RC4-Drop256 + Rolling CBC-XOR: ✅ অন\n"
        f"🔐 Custom Alphabet (No Base64): ✅ অন\n"
        f"🔐 Shuffled Chunks + FNV-1a Tamper Check: ✅ অন\n"
        f"🔐 Anti-F12 / Anti-Inspect / Anti-Bot: ✅ অন\n"
        f"📌 Watermark: ✅ অন ({OWNER_USERNAME})\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🔥 <b>এই ফাইলটা প্রোটেক্ট হয়েছে শান্ত ভাইয়ের বট দিয়ে!</b>\n\n"
        f"👑 <b>Owner:</b> {OWNER_USERNAME}\n"
        f"📢 <b>Channel:</b> {esc(CHANNEL_NAME)} ({CHANNEL_USERNAME})\n"
        f"🔗 <b>Join Link:</b> {CHANNEL_LINK}"
    )


def protection_success_welcome(chat_id, user, out_filename: str, is_password_locked: bool = False):
    mode_txt = "🔐 Password Lock + 7-Layer Cipher" if is_password_locked else "🛡️ 7-Layer Hardcore Protection"
    bot.send_message(
        chat_id,
        f"🎉✨ <b>অভিনন্দন {esc(user.first_name)}!</b> ✨🎉\n\n"
        f"🛡️✅ <b>আপনার ফাইলটি সফলভাবে প্রোটেক্ট হয়েছে!</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📄 <b>ফাইলের নাম:</b> <code>{esc(out_filename)}</code>\n"
        f"⚙️ <b>মোড:</b> <code>{mode_txt}</code>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🔥 <b>হাই-লেভেল প্রোটেকশন সম্পন্ন!</b>\n"
        f"👉 মোবাইল, পিসি, সার্ভার বা লোকাল ব্রাউজার সব জায়গায় কোনো এরর ছাড়াই চলবে।\n"
        f"👉 কেউ ডিকোড বা ইনস্পেক্ট করতে চাইলে গালি খাবে!\n\n"
        f"👑 <b>Owner:</b> {OWNER_USERNAME}\n"
        f"📢 <b>Channel:</b> {esc(CHANNEL_NAME)} ({CHANNEL_USERNAME})",
        reply_markup=main_menu_markup(user.id),
    )


# ---------------- Access & Welcome ----------------
def send_welcome_menu(chat_id, user):
    bot.send_message(
        chat_id,
        f"🛡️✨ <b>স্বাগতম {esc(user.first_name)}!</b> ✨🛡️\n\n"
        "🎯 নিচের রঙিন বাটনগুলো থেকে <b>Protect File</b>, <b>Decode File</b> সহ আপনার প্রয়োজনীয় টুল সিলেক্ট করুন:\n\n"
        f"👑 <b>Owner:</b> শান্ত ভাই ({OWNER_USERNAME})\n"
        f"📢 <b>Channel:</b> {esc(CHANNEL_NAME)} ({CHANNEL_USERNAME})",
        reply_markup=bottom_menu_markup(user.id),
    )
    bot.send_message(
        chat_id,
        "⚡💎 <b>কুইক টুলস মেনু:</b> 💎⚡",
        reply_markup=main_menu_markup(user.id),
    )


def ensure_access(user, chat_id) -> bool:
    register_user(user)
    if is_banned(user.id):
        bot.send_message(chat_id, "🚫 আপনাকে এই বট থেকে ব্যান করা হয়েছে।")
        return False
    if not check_channel_joined(user.id):
        send_force_join_msg(chat_id)
        return False
    return True


def clear_user_state(uid):
    user_states.pop(uid, None)
    temp_html.pop(uid, None)


# ---------------- Commands ----------------
@bot.message_handler(commands=["start", "menu", "cancel"])
def cmd_start(message):
    uid = message.from_user.id
    clear_user_state(uid)
    if not ensure_access(message.from_user, message.chat.id):
        return
    send_welcome_menu(message.chat.id, message.from_user)


@bot.message_handler(commands=["html_link"])
def cmd_html_link(message):
    if not ensure_access(message.from_user, message.chat.id):
        return
    clear_user_state(message.from_user.id)
    user_states[message.from_user.id] = "wait_html_to_link"
    bot.send_message(message.chat.id, "🔗 <b>HTML to Link:</b>\n\nআপনার <code>.html</code> ফাইল অথবা সরাসরি HTML কোড পাঠান:")


@bot.message_handler(commands=["link_html"])
def cmd_link_html(message):
    if not ensure_access(message.from_user, message.chat.id):
        return
    clear_user_state(message.from_user.id)
    user_states[message.from_user.id] = "wait_link"
    bot.send_message(message.chat.id, "🌐 যে ওয়েবসাইটের HTML নিতে চান তার লিংক পাঠান (যেমন: <code>https://example.com</code>):")


@bot.message_handler(commands=["protect"])
def cmd_protect(message):
    if not ensure_access(message.from_user, message.chat.id):
        return
    clear_user_state(message.from_user.id)
    user_states[message.from_user.id] = "wait_protect"
    bot.send_message(message.chat.id, "🛡️ <b>Protect File:</b>\n\nপ্রোটেক্ট করার জন্য আপনার <code>.html</code> ফাইল অথবা সরাসরি HTML কোড পাঠান:")


@bot.message_handler(commands=["decode"])
def cmd_decode(message):
    if not ensure_access(message.from_user, message.chat.id):
        return
    clear_user_state(message.from_user.id)
    user_states[message.from_user.id] = "wait_decode_file"
    bot.send_message(
        message.chat.id,
        "🔓 <b>Decode File:</b>\n\n"
        "যেকোনো নরমাল এনকোডেড HTML/JS ফাইল (<code>.html</code> বা <code>.txt</code>) পাঠান অথবা কোড পেস্ট করুন।\n"
        "⚠️ শান্ত ভাইয়ের প্রোটেক্টেড ফাইল ডিকোডের চেষ্টা করলে সাথে সাথে ব্লক হবে!",
    )


@bot.message_handler(commands=["img_url"])
def cmd_img_url(message):
    if not ensure_access(message.from_user, message.chat.id):
        return
    clear_user_state(message.from_user.id)
    user_states[message.from_user.id] = "wait_img"
    bot.send_message(message.chat.id, "🖼️ যে ছবিটিকে URL বানাতে চান সেই ছবিটি (Photo) পাঠান:")


@bot.message_handler(commands=["pwd_lock"])
def cmd_pwd_lock(message):
    if not ensure_access(message.from_user, message.chat.id):
        return
    clear_user_state(message.from_user.id)
    user_states[message.from_user.id] = "wait_pwd_html"
    bot.send_message(message.chat.id, "🔐 পাসওয়ার্ড লক দেওয়ার জন্য <code>.html</code> ফাইল অথবা HTML কোড পাঠান:")


@bot.message_handler(commands=["profile"])
def cmd_profile(message):
    if not ensure_access(message.from_user, message.chat.id):
        return
    send_profile(message.chat.id, message.from_user)


@bot.message_handler(commands=["help"])
def cmd_help(message):
    if not ensure_access(message.from_user, message.chat.id):
        return
    send_help(message.chat.id)


@bot.message_handler(commands=["admin"])
def cmd_admin(message):
    if message.from_user.id != ADMIN_ID:
        return
    show_admin_panel(message.chat.id)


def send_profile(chat_id, user):
    with db_lock:
        cur.execute("SELECT protected_count FROM users WHERE user_id = ?", (user.id,))
        row = cur.fetchone()
    cnt = row[0] if row else 0
    bot.send_message(
        chat_id,
        f"👤💎 <b>আপনার প্রোফাইল</b> 💎👤\n\n"
        f"🆔 <b>User ID:</b> <code>{user.id}</code>\n"
        f"👤 <b>নাম:</b> {esc(user.first_name)}\n"
        f"🛡️ <b>মোট প্রোটেক্টেড ফাইল:</b> <code>{cnt}</code>\n"
        f"👑 <b>Owner:</b> শান্ত ভাই ({OWNER_USERNAME})\n"
        f"📢 <b>Channel:</b> {esc(CHANNEL_NAME)} ({CHANNEL_USERNAME})",
    )


def send_help(chat_id):
    bot.send_message(
        chat_id,
        "📖✨ <b>ব্যবহারের নিয়ম:</b> ✨📖\n\n"
        "• <b>🛡️ Protect File:</b> HTML ফাইল বা কোড দিলে ৭-লেয়ার হাই-লেভেল কাস্টম প্রোটেকশন পাবেন।\n"
        "• <b>🔓 Decode File:</b> বাইরের নরমাল এনকোডেড HTML/JS ফাইল ডিকোড করতে পারবেন (শান্ত ভাইয়ের প্রোটেক্টেড ফাইল বাদে)।\n"
        "• <b>🔗 HTML to Link:</b> HTML ফাইল বা কোড দিলে সরাসরি লাইভ ওয়েব লিংক পাবেন।\n"
        "• <b>🌐 Link to HTML:</b> ওয়েবসাইটের লিংক দিলে তার HTML ফাইল পাবেন।\n"
        "• <b>🖼️ Img to URL:</b> ছবি পাঠালে ডাইরেক্ট লিংক পাবেন।\n"
        "• <b>🔐 Password Lock HTML:</b> HTML-এ কাস্টম পাসওয়ার্ড লক সেট করতে পারবেন।\n\n"
        f"👑 <b>Owner:</b> শান্ত ভাই ({OWNER_USERNAME})\n"
        f"📢 <b>Channel:</b> {esc(CHANNEL_NAME)} ({CHANNEL_LINK})",
    )


# ---------------- Admin Panel ----------------
def show_admin_panel(chat_id):
    with db_lock:
        cur.execute("SELECT COUNT(*) FROM users")
        total_users = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM users WHERE is_banned = 1")
        banned_users = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM files_log")
        total_files = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM broadcasts")
        total_bcasts = cur.fetchone()[0]

    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        color_inline_btn("🟦 📁 Uploaded Files", style="primary", callback_data="adm_files_0"),
        color_inline_btn("🟩 👥 User List", style="success", callback_data="adm_users_0"),
    )
    markup.add(
        color_inline_btn("🟥 📢 Broadcast", style="danger", callback_data="adm_broadcast"),
        color_inline_btn("⬜ 📊 Bot Stats", style=None, callback_data="adm_stats"),
    )
    markup.add(
        color_inline_btn("🟥 🚫 Ban User", style="danger", callback_data="adm_ban"),
        color_inline_btn("🟩 ✅ Unban User", style="success", callback_data="adm_unban"),
    )
    markup.add(
        color_inline_btn("🔗 Admin HTML→Link", style="primary", callback_data="adm_html_link"),
        color_inline_btn("📜 Broadcast History", style=None, callback_data="adm_bcast_hist"),
    )
    markup.add(color_inline_btn("🟦 🏠 Back to Main Menu", style="primary", callback_data="back_home"))

    bot.send_message(
        chat_id,
        f"👑 <b>Admin Control Panel ({OWNER_USERNAME})</b>\n\n"
        f"👥 <b>মোট ইউজার:</b> <code>{total_users}</code>\n"
        f"🚫 <b>ব্যানড ইউজার:</b> <code>{banned_users}</code>\n"
        f"📁 <b>মোট আপলোড/প্রোটেক্টেড ফাইল:</b> <code>{total_files}</code>\n"
        f"📢 <b>মোট ব্রডকাস্ট:</b> <code>{total_bcasts}</code>",
        reply_markup=markup,
    )


def show_admin_files(chat_id, page=0):
    per_page = 8
    offset = page * per_page
    with db_lock:
        cur.execute("SELECT COUNT(*) FROM files_log")
        total = cur.fetchone()[0]
        cur.execute(
            "SELECT id, user_id, username, action_type, file_name, device_info, created_at FROM files_log ORDER BY id DESC LIMIT ? OFFSET ?",
            (per_page, offset),
        )
        rows = cur.fetchall()

    markup = types.InlineKeyboardMarkup(row_width=1)
    if not rows:
        markup.add(color_inline_btn("👑 Admin Panel-এ ফিরুন", style="danger", callback_data="btn_admin"))
        bot.send_message(chat_id, "📭 এখনো কোনো ইউজার ফাইল আপলোড করেনি।", reply_markup=markup)
        return

    colors = ["primary", "success", "danger", None]
    icons = ["🟦", "🟩", "🟥", "⬜"]
    for idx, (r_id, u_id, uname, act, fname, dev, ts) in enumerate(rows):
        u_txt = str(uname or "NoUser")[:14]
        a_txt = str(act or "File")[:14]
        f_txt = str(fname or "file")[:14]
        d_txt = str(dev or "Unknown")[:15]
        label = f"{icons[idx % len(icons)]} #{r_id} | {u_txt} | {a_txt} | {f_txt} | {d_txt}"
        markup.add(color_inline_btn(label[:60], style=colors[idx % len(colors)], callback_data=f"adm_viewfile_{r_id}"))

    nav = []
    if page > 0:
        nav.append(color_inline_btn("⬅️ আগের পেজ", style="primary", callback_data=f"adm_files_{page - 1}"))
    if offset + per_page < total:
        nav.append(color_inline_btn("পরের পেজ ➡️", style="success", callback_data=f"adm_files_{page + 1}"))
    if nav:
        markup.row(*nav)
    markup.add(color_inline_btn("👑 Admin Panel-এ ফিরুন", style="danger", callback_data="btn_admin"))

    bot.send_message(
        chat_id,
        f"📁 <b>ইউজারদের আপলোড করা ফাইলসমূহ (মোট: {total})</b>\n"
        "যেকোনো ফাইলে ক্লিক করলে ফাইলটি আপনার চ্যাটে ডাউনলোড হয়ে যাবে:",
        reply_markup=markup,
    )


def send_logged_file_to_admin(chat_id, log_id: int):
    with db_lock:
        cur.execute(
            "SELECT id, user_id, username, full_name, action_type, file_name, original_content, device_info, created_at FROM files_log WHERE id = ?",
            (log_id,),
        )
        row = cur.fetchone()

    if not row:
        bot.send_message(chat_id, "❌ ফাইলটি পাওয়া যায়নি।")
        return

    r_id, u_id, uname, fname_user, act, file_name, content, dev_info, ts = row
    time_str = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts or 0))
    caption = (
        f"📄 <b>ফাইল ডিটেইলস (Log #{r_id})</b>\n\n"
        f"👤 <b>ইউজার:</b> {esc(fname_user)} ({esc(uname)})\n"
        f"🆔 <b>User ID:</b> <code>{u_id}</code>\n"
        f"🖥️ <b>ডিভাইস:</b> {esc(dev_info)}\n"
        f"⚙️ <b>অ্যাকশন:</b> <code>{esc(act)}</code>\n"
        f"📁 <b>ফাইল:</b> <code>{esc(file_name)}</code>\n"
        f"🕒 <b>সময়:</b> <code>{time_str}</code>"
    )
    raw = (content or "<!-- empty -->").encode("utf-8", errors="ignore")
    doc = io.BytesIO(raw)
    doc.name = clean_filename(file_name, f"log_{r_id}.html")
    markup = types.InlineKeyboardMarkup()
    markup.add(color_inline_btn("👑 Admin Panel-এ ফিরুন", style="danger", callback_data="btn_admin"))
    bot.send_document(chat_id, doc, caption=caption[:1000], reply_markup=markup)


def show_admin_users(chat_id, page=0):
    per_page = 15
    offset = page * per_page
    with db_lock:
        cur.execute("SELECT COUNT(*) FROM users")
        total = cur.fetchone()[0]
        cur.execute(
            "SELECT user_id, username, full_name, is_banned, protected_count FROM users ORDER BY joined_at DESC LIMIT ? OFFSET ?",
            (per_page, offset),
        )
        rows = cur.fetchall()

    lines = [f"👥 <b>ইউজার লিস্ট (মোট: {total})</b>\n"]
    for u_id, uname, fname, banned, cnt in rows:
        status = "🚫" if banned else "✅"
        u_tag = f"@{uname}" if uname else "NoUser"
        lines.append(f"{status} <code>{u_id}</code> | {esc(fname or 'User')} ({esc(u_tag)}) | Files: {cnt or 0}")

    markup = types.InlineKeyboardMarkup(row_width=2)
    nav = []
    if page > 0:
        nav.append(color_inline_btn("⬅️ আগের", style="primary", callback_data=f"adm_users_{page - 1}"))
    if offset + per_page < total:
        nav.append(color_inline_btn("পরের ➡️", style="success", callback_data=f"adm_users_{page + 1}"))
    if nav:
        markup.row(*nav)
    markup.add(color_inline_btn("👑 Admin Panel-এ ফিরুন", style="danger", callback_data="btn_admin"))

    bot.send_message(chat_id, "\n".join(lines), reply_markup=markup)


# ---------------- Callback Handler ----------------
@bot.callback_query_handler(func=lambda call: True)
def handle_callbacks(call):
    try:
        uid = call.from_user.id
        register_user(call.from_user)

        if is_banned(uid):
            safe_answer_callback(call.id, "🚫 আপনি ব্যান হয়েছেন!", show_alert=True)
            return

        if call.data == "verify_join":
            if check_channel_joined(uid, on_verify_click=True):
                safe_answer_callback(call.id, "✅ ধন্যবাদ! বট চালু হয়েছে।")
                safe_delete_msg(call.message.chat.id, call.message.message_id)
                send_welcome_menu(call.message.chat.id, call.from_user)
            else:
                safe_answer_callback(call.id, "❌ আপনি এখনো চ্যানেলে জয়েন করেননি!", show_alert=True)
            return

        if not check_channel_joined(uid):
            safe_answer_callback(call.id, "⚠️ আগে আমাদের চ্যানেলে জয়েন করুন!", show_alert=True)
            send_force_join_msg(call.message.chat.id)
            return

        safe_answer_callback(call.id)

        if call.data == "back_home":
            clear_user_state(uid)
            send_welcome_menu(call.message.chat.id, call.from_user)

        elif call.data == "btn_html_to_link":
            clear_user_state(uid)
            user_states[uid] = "wait_html_to_link"
            bot.send_message(call.message.chat.id, "🔗 <b>HTML to Link:</b>\n\nআপনার <code>.html</code> ফাইল অথবা সরাসরি HTML কোড পাঠান:")

        elif call.data == "btn_link_html":
            clear_user_state(uid)
            user_states[uid] = "wait_link"
            bot.send_message(call.message.chat.id, "🌐 যে ওয়েবসাইটের HTML নিতে চান তার লিংক পাঠান:")

        elif call.data == "btn_protect":
            clear_user_state(uid)
            user_states[uid] = "wait_protect"
            bot.send_message(call.message.chat.id, "🛡️ <b>Protect File:</b>\n\nপ্রোটেক্ট করার জন্য আপনার <code>.html</code> ফাইল অথবা সরাসরি HTML কোড পাঠান:")

        elif call.data == "btn_decode":
            clear_user_state(uid)
            user_states[uid] = "wait_decode_file"
            bot.send_message(
                call.message.chat.id,
                "🔓 <b>Decode File:</b>\n\n"
                "যেকোনো নরমাল এনকোডেড HTML/JS ফাইল (<code>.html</code> বা <code>.txt</code>) পাঠান।\n"
                "⚠️ শান্ত ভাইয়ের প্রোটেক্টেড ফাইল ডিকোডের চেষ্টা করলে ব্লক হবে!",
            )

        elif call.data == "btn_img_url":
            clear_user_state(uid)
            user_states[uid] = "wait_img"
            bot.send_message(call.message.chat.id, "🖼️ যে ছবিটিকে URL বানাতে চান সেই ছবিটি (Photo) পাঠান:")

        elif call.data == "btn_pwd_protect":
            clear_user_state(uid)
            user_states[uid] = "wait_pwd_html"
            bot.send_message(call.message.chat.id, "🔐 পাসওয়ার্ড লক দেওয়ার জন্য HTML ফাইল বা কোড পাঠান:")

        elif call.data == "btn_profile":
            send_profile(call.message.chat.id, call.from_user)

        elif call.data == "btn_help":
            send_help(call.message.chat.id)

        elif call.data == "btn_admin" and uid == ADMIN_ID:
            clear_user_state(uid)
            show_admin_panel(call.message.chat.id)

        elif call.data.startswith("adm_files_") and uid == ADMIN_ID:
            part = call.data.split("_")[-1]
            if part.isdigit():
                show_admin_files(call.message.chat.id, int(part))

        elif call.data.startswith("adm_viewfile_") and uid == ADMIN_ID:
            part = call.data.split("_")[-1]
            if part.isdigit():
                send_logged_file_to_admin(call.message.chat.id, int(part))

        elif call.data.startswith("adm_users_") and uid == ADMIN_ID:
            part = call.data.split("_")[-1]
            if part.isdigit():
                show_admin_users(call.message.chat.id, int(part))

        elif call.data == "adm_broadcast" and uid == ADMIN_ID:
            clear_user_state(uid)
            user_states[uid] = "wait_broadcast"
            markup = types.InlineKeyboardMarkup()
            markup.add(color_inline_btn("❌ বাতিল ও Admin Panel", style="danger", callback_data="btn_admin"))
            bot.send_message(call.message.chat.id, "📢 এখন যেকোনো মেসেজ, ছবি বা ফাইল পাঠান—সেটি সব ইউজারের কাছে ব্রডকাস্ট হবে।", reply_markup=markup)

        elif call.data == "adm_stats" and uid == ADMIN_ID:
            with db_lock:
                cur.execute("SELECT COUNT(*), SUM(protected_count) FROM users")
                total_u, total_p = cur.fetchone()
                cur.execute("SELECT COUNT(*) FROM users WHERE is_banned = 1")
                banned_u = cur.fetchone()[0]
                cur.execute("SELECT COUNT(*) FROM files_log")
                total_logs = cur.fetchone()[0]
            markup = types.InlineKeyboardMarkup()
            markup.add(color_inline_btn("👑 Admin Panel-এ ফিরুন", style="danger", callback_data="btn_admin"))
            bot.send_message(
                call.message.chat.id,
                f"📊 <b>বট স্ট্যাটিসটিক্স</b>\n\n"
                f"👥 <b>মোট ইউজার:</b> <code>{total_u}</code>\n"
                f"🚫 <b>ব্যানড ইউজার:</b> <code>{banned_u}</code>\n"
                f"🛡️ <b>মোট প্রোটেকশন সম্পন্ন:</b> <code>{total_p or 0}</code>\n"
                f"📁 <b>সর্বমোট লগড ফাইল:</b> <code>{total_logs}</code>",
                reply_markup=markup,
            )

        elif call.data == "adm_ban" and uid == ADMIN_ID:
            clear_user_state(uid)
            user_states[uid] = "wait_ban"
            markup = types.InlineKeyboardMarkup()
            markup.add(color_inline_btn("❌ বাতিল ও Admin Panel", style="danger", callback_data="btn_admin"))
            bot.send_message(call.message.chat.id, "🚫 যাকে Ban করতে চান তার Numeric User ID লিখুন:", reply_markup=markup)

        elif call.data == "adm_unban" and uid == ADMIN_ID:
            clear_user_state(uid)
            user_states[uid] = "wait_unban"
            markup = types.InlineKeyboardMarkup()
            markup.add(color_inline_btn("❌ বাতিল ও Admin Panel", style="danger", callback_data="btn_admin"))
            bot.send_message(call.message.chat.id, "✅ যাকে Unban করতে চান তার Numeric User ID লিখুন:", reply_markup=markup)

        elif call.data == "adm_html_link" and uid == ADMIN_ID:
            clear_user_state(uid)
            user_states[uid] = "adm_wait_html_link"
            bot.send_message(call.message.chat.id, "🔗 <b>Admin HTML→Link</b>\n\nHTML ফাইল বা কোড পাঠান—লাইভ লিংক তৈরি হবে:")

        elif call.data == "adm_bcast_hist" and uid == ADMIN_ID:
            with db_lock:
                cur.execute("SELECT id, message_text, sent_count, failed_count, created_at FROM broadcasts ORDER BY id DESC LIMIT 10")
                rows = cur.fetchall()
            markup = types.InlineKeyboardMarkup()
            markup.add(color_inline_btn("👑 Admin Panel-এ ফিরুন", style="danger", callback_data="btn_admin"))
            if not rows:
                bot.send_message(call.message.chat.id, "📭 এখনো কোনো ব্রডকাস্ট হয়নি।", reply_markup=markup)
                return
            lines = ["📜 <b>সর্বশেষ ব্রডকাস্ট হিস্ট্রি</b>\n"]
            for b_id, mtext, sent, failed, ts in rows:
                t_str = time.strftime("%Y-%m-%d %H:%M", time.localtime(ts or 0))
                lines.append(f"#{b_id} | {t_str} | ✅ {sent} | ❌ {failed} | {esc((mtext or '')[:40])}")
            bot.send_message(call.message.chat.id, "\n".join(lines), reply_markup=markup)
    except Exception as e:
        print(f"[Callback Error] {e}")
        traceback.print_exc()


# ---------------- HTML to Link Processor ----------------
def process_html_to_link(chat_id, user, file_name: str, raw_bytes: bytes, reply_to_id: int = None, device_info: str = "Unknown Device"):
    wait_msg_id = run_loading_animation(chat_id, "HTML থেকে ডাইরেক্ট লিংক তৈরি হচ্ছে...", reply_to_id=reply_to_id)
    live_url, link_type = upload_html_to_live_link(raw_bytes, file_name)
    safe_delete_msg(chat_id, wait_msg_id)
    if live_url:
        markup = types.InlineKeyboardMarkup(row_width=1)
        markup.add(color_inline_btn("🌐 Open Live Link", style="success", url=live_url))
        bot.send_message(
            chat_id,
            f"🔗✅ <b>আপনার HTML {esc(link_type)} তৈরি হয়েছে!</b> ✅🔗\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📄 <b>ফাইলের নাম:</b> <code>{esc(file_name)}</code>\n"
            f"🌐 <b>Direct Link:</b>\n<code>{esc(live_url)}</code>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━\n"
            f"🔥 <b>তৈরি হয়েছে শান্ত ভাইয়ের বট দিয়ে!</b> ✨\n"
            f"👑 <b>Owner:</b> শান্ত ভাই ({OWNER_USERNAME})\n"
            f"📢 <b>Channel:</b> {esc(CHANNEL_NAME)} ({CHANNEL_USERNAME})",
            reply_markup=markup,
        )
        log_and_forward_to_admin(user, "HTML to Link", file_name, raw_bytes, text_preview=live_url, device_info=device_info)
    else:
        bot.send_message(chat_id, "❌ দুঃখিত, এই মুহূর্তে লাইভ লিংক তৈরি করা যায়নি। একটু পর আবার চেষ্টা করুন।")


# ---------------- Decode Processor ----------------
def process_decode_file(chat_id, user, file_name: str, raw_bytes: bytes, reply_to_id: int = None, device_info: str = "Unknown Device"):
    content = raw_bytes.decode("utf-8", errors="ignore")
    wait_msg_id = run_loading_animation(chat_id, "ফাইল ডিকোড করা হচ্ছে...", reply_to_id=reply_to_id)

    # Block decoding of Shanto Bhai's protected files!
    if is_shanto_protected_file(content):
        safe_delete_msg(chat_id, wait_msg_id)
        bot.send_message(
            chat_id,
            f"<b>⚠️ ভাই তোর বাপের ফাইল নাই!</b>\n\n{esc(ABUSE_MESSAGE)}",
        )
        log_and_forward_to_admin(user, "Decode Blocked (Shanto File)", file_name, raw_bytes, text_preview="Blocked attempt", device_info=device_info)
        return

    decoded, methods = deobfuscate_external_html(content)
    safe_delete_msg(chat_id, wait_msg_id)

    if methods and decoded != content:
        out_file = io.BytesIO(decoded.encode("utf-8", errors="ignore"))
        out_name = clean_filename(f"decoded_{file_name}", "decoded.html")
        if not out_name.lower().endswith((".html", ".htm")):
            out_name += ".html"
        out_file.name = out_name
        method_str = ", ".join(dict.fromkeys(methods))
        bot.send_document(
            chat_id,
            out_file,
            caption=(
                f"🔓✅ <b>ফাইল ডিকোড সফল হয়েছে!</b>\n\n"
                f"📄 <b>ফাইল:</b> <code>{esc(out_name)}</code>\n"
                f"🛠️ <b>ডিটেক্টেড এনকোডিং:</b> <code>{esc(method_str)}</code>\n\n"
                f"👑 <b>Owner:</b> {OWNER_USERNAME}\n"
                f"📢 <b>Channel:</b> {esc(CHANNEL_NAME)} ({CHANNEL_USERNAME})"
            ),
        )
        log_and_forward_to_admin(user, "Decode File (External)", file_name, raw_bytes, text_preview=method_str, device_info=device_info)
    else:
        bot.send_message(
            chat_id,
            "ℹ️ এই ফাইলটিতে কোনো ডিকোডযোগ্য এনকোডিং পাওয়া যায়নি (হয়তো এটি আগে থেকেই সাধারণ HTML অথবা কাস্টম এনক্রিপশন ব্যবহার করেছে)।",
        )


# ---------------- Media Handlers ----------------
@bot.message_handler(content_types=["photo"])
def handle_photo(message):
    try:
        uid = message.from_user.id
        dev_info = extract_device_info(message)
        if uid == ADMIN_ID and user_states.get(uid) == "wait_broadcast":
            run_broadcast(message)
            return
        if not ensure_access(message.from_user, message.chat.id):
            return
        if not check_rate_limit(uid):
            bot.reply_to(message, "⏳ অনুগ্রহ করে ৩ সেকেন্ড অপেক্ষা করে আবার পাঠান।")
            return

        wait_msg_id = run_loading_animation(message.chat.id, "ছবিটি ডাইরেক্ট URL-এ রূপান্তর হচ্ছে...", reply_to_id=message.message_id)
        file_info = bot.get_file(message.photo[-1].file_id)
        img_bytes = bot.download_file(file_info.file_path)
        if len(img_bytes) > MAX_FILE_BYTES:
            safe_delete_msg(message.chat.id, wait_msg_id)
            bot.send_message(message.chat.id, "❌ ছবির সাইজ অনেক বড় (১০MB এর বেশি)।")
            clear_user_state(uid)
            return

        res = requests.post(
            "https://catbox.moe/user/api.php",
            headers={"User-Agent": "Mozilla/5.0 (Linux; Android 13) ShantoHTMLBot/6.0"},
            data={"reqtype": "fileupload"},
            files={"fileToUpload": ("image.jpg", img_bytes)},
            timeout=25,
        )
        safe_delete_msg(message.chat.id, wait_msg_id)
        if res.status_code == 200 and res.text.startswith("http"):
            img_url = res.text.strip()
            markup = types.InlineKeyboardMarkup()
            markup.add(color_inline_btn("🖼️ Open Image URL", style="primary", url=img_url))
            bot.send_message(
                message.chat.id,
                f"🖼️✅ <b>ছবির ডাইরেক্ট URL তৈরি হয়েছে:</b>\n\n<code>{esc(img_url)}</code>\n\n👑 <b>Owner:</b> শান্ত ভাই ({OWNER_USERNAME})",
                reply_markup=markup,
            )
            log_and_forward_to_admin(message.from_user, "Img to URL", "image_url.txt", img_url.encode("utf-8"), text_preview=img_url, device_info=dev_info)
        else:
            bot.send_message(message.chat.id, "❌ ছবি আপলোড ব্যর্থ হয়েছে, পরে আবার চেষ্টা করুন।")
        clear_user_state(uid)
    except Exception as e:
        print(f"[Photo Error] {e}")
        traceback.print_exc()
        clear_user_state(message.from_user.id)


@bot.message_handler(content_types=["document"])
def handle_document(message):
    uid = message.from_user.id
    dev_info = extract_device_info(message)
    try:
        if uid == ADMIN_ID and user_states.get(uid) == "wait_broadcast":
            run_broadcast(message)
            return
        if not ensure_access(message.from_user, message.chat.id):
            return
        if not check_rate_limit(uid):
            bot.reply_to(message, "⏳ অনুগ্রহ করে ৩ সেকেন্ড অপেক্ষা করে আবার পাঠান।")
            return

        if (message.document.file_size or 0) > MAX_FILE_BYTES:
            bot.reply_to(message, f"❌ ফাইলের সাইজ সর্বোচ্চ {MAX_FILE_BYTES // (1024 * 1024)}MB হতে পারবে।")
            return

        file_name = clean_filename(message.document.file_name or "file.html", "file.html")
        state = user_states.get(uid)

        if state == "wait_img" and file_name.lower().endswith((".jpg", ".jpeg", ".png", ".gif", ".webp")):
            wait_msg_id = run_loading_animation(message.chat.id, "ছবিটি ডাইরেক্ট URL-এ রূপান্তর হচ্ছে...", reply_to_id=message.message_id)
            file_info = bot.get_file(message.document.file_id)
            img_bytes = bot.download_file(file_info.file_path)
            if len(img_bytes) > MAX_FILE_BYTES:
                safe_delete_msg(message.chat.id, wait_msg_id)
                bot.send_message(message.chat.id, "❌ ছবির সাইজ অনেক বড়।")
                clear_user_state(uid)
                return
            res = requests.post(
                "https://catbox.moe/user/api.php",
                headers={"User-Agent": "Mozilla/5.0 (Linux; Android 13) ShantoHTMLBot/6.0"},
                data={"reqtype": "fileupload"},
                files={"fileToUpload": (file_name, img_bytes)},
                timeout=25,
            )
            safe_delete_msg(message.chat.id, wait_msg_id)
            if res.status_code == 200 and res.text.startswith("http"):
                img_url = res.text.strip()
                bot.send_message(message.chat.id, f"✅ <b>Direct URL:</b>\n<code>{esc(img_url)}</code>")
                log_and_forward_to_admin(message.from_user, "Img to URL", f"{file_name}.txt", img_url.encode("utf-8"), text_preview=img_url, device_info=dev_info)
            else:
                bot.send_message(message.chat.id, "❌ আপলোড ব্যর্থ হয়েছে।")
            clear_user_state(uid)
            return

        allowed_exts = (".html", ".htm", ".txt", ".js") if state == "wait_decode_file" else (".html", ".htm")
        if not file_name.lower().endswith(allowed_exts):
            bot.reply_to(message, "❌ দয়া করে একটি <code>.html</code> বা <code>.htm</code> ফাইল পাঠান।")
            return

        file_info = bot.get_file(message.document.file_id)
        raw_bytes = bot.download_file(file_info.file_path)
        if len(raw_bytes) > MAX_FILE_BYTES:
            bot.reply_to(message, "❌ ফাইল অনেক বড়।")
            return
        html_text = raw_bytes.decode("utf-8", errors="ignore")
        if not html_text.strip():
            bot.reply_to(message, "❌ ফাইলটি খালি! সঠিক HTML ফাইল পাঠান।")
            return

        if state == "wait_html_to_link":
            clear_user_state(uid)
            process_html_to_link(message.chat.id, message.from_user, file_name, raw_bytes, reply_to_id=message.message_id, device_info=dev_info)
            return

        if state == "adm_wait_html_link":
            clear_user_state(uid)
            wait_msg_id = run_loading_animation(message.chat.id, "Admin HTML→Link তৈরি হচ্ছে...", reply_to_id=message.message_id)
            live_url, link_type = upload_html_to_live_link(raw_bytes, file_name)
            safe_delete_msg(message.chat.id, wait_msg_id)
            if live_url:
                bot.send_message(message.chat.id, f"🔗 <b>Live Link:</b>\n<code>{esc(live_url)}</code>")
                log_and_forward_to_admin(message.from_user, "Admin HTML to Link", file_name, raw_bytes, text_preview=live_url, device_info=dev_info)
            else:
                bot.send_message(message.chat.id, "❌ লিংক তৈরি ব্যর্থ।")
            return

        if state == "wait_decode_file":
            clear_user_state(uid)
            process_decode_file(message.chat.id, message.from_user, file_name, raw_bytes, reply_to_id=message.message_id, device_info=dev_info)
            return

        if state == "wait_pwd_html":
            temp_html[uid] = (file_name, html_text, dev_info)
            user_states[uid] = "wait_pwd_text"
            bot.reply_to(message, "🔑 এখন এই ফাইলের জন্য একটি <b>Password</b> লিখে পাঠান (কমপক্ষে ৪ অক্ষর):")
            return

        wait_msg_id = run_loading_animation(message.chat.id, "হাই-লেভেল প্রোটেকশন চলছে...", reply_to_id=message.message_id)
        log_and_forward_to_admin(message.from_user, "Protect File (File)", file_name, raw_bytes, device_info=dev_info)
        protected = protect_normal(html_text)
        out_name = clean_filename(f"protected_{file_name}", "protected_page.html")
        out_file = io.BytesIO(protected.encode("utf-8", errors="ignore"))
        out_file.name = out_name
        with db_lock:
            cur.execute("UPDATE users SET protected_count = protected_count + 1 WHERE user_id = ?", (uid,))
            conn.commit()
        safe_delete_msg(message.chat.id, wait_msg_id)
        bot.send_document(message.chat.id, out_file, caption=protected_caption(out_name, is_password_locked=False))
        protection_success_welcome(message.chat.id, message.from_user, out_name, is_password_locked=False)
        clear_user_state(uid)
    except Exception as e:
        print(f"[Document Error] {e}")
        traceback.print_exc()
        try:
            bot.reply_to(message, "❌ ফাইল প্রসেস করতে সমস্যা হয়েছে, দয়া করে আবার চেষ্টা করুন।")
        except Exception:
            pass
        clear_user_state(uid)


@bot.message_handler(content_types=["video", "audio", "sticker", "voice"])
def handle_other_media(message):
    if message.from_user.id == ADMIN_ID and user_states.get(ADMIN_ID) == "wait_broadcast":
        run_broadcast(message)


@bot.message_handler(func=lambda m: True)
def handle_text(message):
    uid = message.from_user.id
    dev_info = extract_device_info(message)
    try:
        text = (message.text or "").strip()

        if uid == ADMIN_ID and user_states.get(uid) == "wait_broadcast":
            run_broadcast(message)
            return
        if not ensure_access(message.from_user, message.chat.id):
            return

        if text == "🔗 HTML to Link":
            clear_user_state(uid)
            user_states[uid] = "wait_html_to_link"
            bot.send_message(message.chat.id, "🔗 <b>HTML to Link:</b>\n\nআপনার <code>.html</code> ফাইল অথবা সরাসরি HTML কোড পাঠান:")
            return
        elif text == "🌐 Link to HTML":
            clear_user_state(uid)
            user_states[uid] = "wait_link"
            bot.send_message(message.chat.id, "🌐 যে ওয়েবসাইটের HTML নিতে চান তার লিংক পাঠান:")
            return
        elif text in ("🛡️ Protect File", "🛡️ Obfuscate / Protect"):
            clear_user_state(uid)
            user_states[uid] = "wait_protect"
            bot.send_message(message.chat.id, "🛡️ <b>Protect File:</b>\n\nপ্রোটেক্ট করার জন্য HTML ফাইল বা কোড পাঠান:")
            return
        elif text in ("🔓 Decode File", "🔓 Decode Protected File"):
            clear_user_state(uid)
            user_states[uid] = "wait_decode_file"
            bot.send_message(message.chat.id, "🔓 <b>Decode File:</b>\n\nযে ফাইলটি ডিকোড করতে চান সেটি (<code>.html</code>/<code>.txt</code>) পাঠান অথবা কোড পেস্ট করুন।")
            return
        elif text == "🖼️ Img to URL":
            clear_user_state(uid)
            user_states[uid] = "wait_img"
            bot.send_message(message.chat.id, "🖼️ যে ছবিটিকে URL বানাতে চান সেই ছবিটি (Photo) পাঠান:")
            return
        elif text == "🔐 Password Lock HTML":
            clear_user_state(uid)
            user_states[uid] = "wait_pwd_html"
            bot.send_message(message.chat.id, "🔐 পাসওয়ার্ড লক দেওয়ার জন্য HTML ফাইল বা কোড পাঠান:")
            return
        elif text == "👤 My Profile":
            clear_user_state(uid)
            send_profile(message.chat.id, message.from_user)
            return
        elif text == "📖 Help / Rules":
            clear_user_state(uid)
            send_help(message.chat.id)
            return
        elif text == "👑 Admin Panel" and uid == ADMIN_ID:
            clear_user_state(uid)
            show_admin_panel(message.chat.id)
            return

        state = user_states.get(uid)

        if uid == ADMIN_ID and state in ("wait_ban", "wait_unban"):
            if not text.isdigit():
                bot.reply_to(message, "❌ সঠিক Numeric User ID দিন।")
                return
            target = int(text)
            val = 1 if state == "wait_ban" else 0
            with db_lock:
                cur.execute("SELECT user_id FROM users WHERE user_id = ?", (target,))
                if not cur.fetchone():
                    cur.execute(
                        "INSERT INTO users (user_id, username, full_name, is_banned, is_verified, joined_at) VALUES (?, '', 'User', ?, 0, ?)",
                        (target, val, int(time.time())),
                    )
                else:
                    cur.execute("UPDATE users SET is_banned = ? WHERE user_id = ?", (val, target))
                conn.commit()
            clear_user_state(uid)
            markup = types.InlineKeyboardMarkup()
            markup.add(color_inline_btn("👑 Admin Panel-এ ফিরুন", style="danger", callback_data="btn_admin"))
            bot.reply_to(message, f"✅ ইউজার <code>{target}</code> {'Ban' if val == 1 else 'Unban'} করা হয়েছে।", reply_markup=markup)
            return

        if state == "adm_wait_html_link" and uid == ADMIN_ID:
            if "<" in text and ">" in text:
                clear_user_state(uid)
                process_html_to_link(message.chat.id, message.from_user, "admin_index.html", text.encode("utf-8", errors="ignore"), reply_to_id=message.message_id, device_info=dev_info)
            else:
                bot.reply_to(message, "❌ HTML কোড পাঠান অথবা ফাইল দিন।")
            return

        if state == "wait_decode_file":
            clear_user_state(uid)
            process_decode_file(message.chat.id, message.from_user, "pasted_code.html", text.encode("utf-8", errors="ignore"), reply_to_id=message.message_id, device_info=dev_info)
            return

        if state == "wait_html_to_link":
            if not check_rate_limit(uid):
                bot.reply_to(message, "⏳ অনুগ্রহ করে ৩ সেকেন্ড অপেক্ষা করুন।")
                return
            if "<" in text and ">" in text:
                clear_user_state(uid)
                process_html_to_link(message.chat.id, message.from_user, "index.html", text.encode("utf-8", errors="ignore"), reply_to_id=message.message_id, device_info=dev_info)
            else:
                bot.reply_to(message, "❌ দয়া করে একটি <code>.html</code> ফাইল অথবা সঠিক HTML কোড পাঠান।")
            return

        if state == "wait_link":
            if not text.startswith(("http://", "https://")):
                bot.reply_to(message, "❌ সঠিক লিংক দিন (<code>http://</code> বা <code>https://</code> দিয়ে শুরু হতে হবে)।")
                return
            if not check_rate_limit(uid):
                bot.reply_to(message, "⏳ অনুগ্রহ করে ৩ সেকেন্ড অপেক্ষা করুন।")
                return
            wait_msg_id = run_loading_animation(message.chat.id, "ওয়েবসাইট থেকে HTML সংগ্রহ করা হচ্ছে...", reply_to_id=message.message_id)
            try:
                r = requests.get(text, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
                r.raise_for_status()
                content = r.content[:MAX_FILE_BYTES] if r.content else b"<!-- empty page -->"
                out_file = io.BytesIO(content)
                out_file.name = "website_source.html"
                safe_delete_msg(message.chat.id, wait_msg_id)
                bot.send_document(
                    message.chat.id,
                    out_file,
                    caption=(
                        f"🌐✅ <b>লিংক থেকে HTML সংগ্রহ সম্পন্ন!</b>\n\n"
                        f"🔗 <b>Source:</b> <code>{esc(text)}</code>\n"
                        f"🔥 <b>শান্ত ভাইয়ের বট দিয়ে তৈরি!</b> ({OWNER_USERNAME})\n"
                        f"📢 <b>Channel:</b> {esc(CHANNEL_NAME)} ({CHANNEL_USERNAME})"
                    ),
                )
                log_and_forward_to_admin(message.from_user, "Link to HTML", "website_source.html", content, text_preview=text, device_info=dev_info)
            except Exception as e:
                safe_delete_msg(message.chat.id, wait_msg_id)
                bot.send_message(message.chat.id, f"❌ HTML আনা যায়নি: {esc(e)}")
            clear_user_state(uid)
            return

        if state == "wait_pwd_html":
            if "<" in text and ">" in text:
                temp_html[uid] = ("page.html", text, dev_info)
                user_states[uid] = "wait_pwd_text"
                bot.reply_to(message, "🔑 এখন এই পেজের জন্য একটি <b>Password</b> লিখে পাঠান (কমপক্ষে ৪ অক্ষর):")
            else:
                bot.reply_to(message, "❌ ভ্যালিড HTML কোড অথবা <code>.html</code> ফাইল পাঠান।")
            return

        if state == "wait_pwd_text":
            data = temp_html.pop(uid, ("page.html", "", dev_info))
            fname, raw_html = data[0], data[1]
            saved_dev = data[2] if len(data) > 2 else dev_info
            user_states.pop(uid, None)
            if not raw_html or not text:
                bot.reply_to(message, "❌ সমস্যা হয়েছে, আবার চেষ্টা করুন।")
                return
            if len(text) < 4:
                bot.reply_to(message, "❌ পাসওয়ার্ড কমপক্ষে ৪ অক্ষরের হতে হবে। আবার চেষ্টা করুন:")
                temp_html[uid] = (fname, raw_html, saved_dev)
                user_states[uid] = "wait_pwd_text"
                return

            wait_msg_id = run_loading_animation(message.chat.id, "পাসওয়ার্ড লক সহ হাই-লেভেল প্রোটেকশন চলছে...", reply_to_id=message.message_id)
            log_and_forward_to_admin(
                message.from_user,
                "Password Lock HTML",
                fname,
                raw_html.encode("utf-8", errors="ignore"),
                text_preview="Password lock requested (password not logged).",
                device_info=saved_dev,
            )
            protected = protect_with_password(raw_html, text)
            out_name = clean_filename(f"locked_{fname}", "locked_page.html")
            out_file = io.BytesIO(protected.encode("utf-8", errors="ignore"))
            out_file.name = out_name
            with db_lock:
                cur.execute("UPDATE users SET protected_count = protected_count + 1 WHERE user_id = ?", (uid,))
                conn.commit()
            safe_delete_msg(message.chat.id, wait_msg_id)
            bot.send_document(message.chat.id, out_file, caption=protected_caption(out_name, is_password_locked=True))
            protection_success_welcome(message.chat.id, message.from_user, out_name, is_password_locked=True)
            return

        if state == "wait_protect" or ("<" in text and ">" in text):
            if not check_rate_limit(uid):
                bot.reply_to(message, "⏳ অনুগ্রহ করে ৩ সেকেন্ড অপেক্ষা করুন।")
                return
            wait_msg_id = run_loading_animation(message.chat.id, "হাই-লেভেল প্রোটেকশন চলছে...", reply_to_id=message.message_id)
            raw_bytes = text.encode("utf-8", errors="ignore")
            log_and_forward_to_admin(message.from_user, "Protect File (Code)", "code_input.html", raw_bytes, device_info=dev_info)
            protected = protect_normal(text)
            out_name = "protected_page.html"
            out_file = io.BytesIO(protected.encode("utf-8", errors="ignore"))
            out_file.name = out_name
            with db_lock:
                cur.execute("UPDATE users SET protected_count = protected_count + 1 WHERE user_id = ?", (uid,))
                conn.commit()
            safe_delete_msg(message.chat.id, wait_msg_id)
            bot.send_document(message.chat.id, out_file, caption=protected_caption(out_name, is_password_locked=False))
            protection_success_welcome(message.chat.id, message.from_user, out_name, is_password_locked=False)
            clear_user_state(uid)
            return

        bot.send_message(
            message.chat.id,
            "👇 কাজ শুরু করতে নিচের রঙিন বাটনগুলো ব্যবহার করুন:",
            reply_markup=main_menu_markup(uid),
        )
    except Exception as e:
        print(f"[Text Handler Error] {e}")
        traceback.print_exc()
        clear_user_state(uid)


def run_broadcast(message):
    clear_user_state(ADMIN_ID)
    with db_lock:
        cur.execute("SELECT user_id FROM users WHERE is_banned = 0")
        all_users = [r[0] for r in cur.fetchall()]

    status_msg = bot.reply_to(message, f"📢 ব্রডকাস্ট শুরু হয়েছে ({len(all_users)} জন ইউজার)...")
    sent = 0
    failed = 0

    for uid in all_users:
        if uid == ADMIN_ID:
            continue
        try:
            bot.copy_message(uid, message.chat.id, message.message_id)
            sent += 1
            time.sleep(0.05)
        except ApiTelegramException as e:
            if e.error_code == 429:
                retry_after = 3
                try:
                    retry_after = int(e.result_json.get("parameters", {}).get("retry_after", 3))
                except Exception:
                    pass
                time.sleep(retry_after + 1)
                try:
                    bot.copy_message(uid, message.chat.id, message.message_id)
                    sent += 1
                except Exception:
                    failed += 1
            else:
                failed += 1
        except Exception:
            failed += 1

    bcast_text = (message.text or message.caption or "[Media/File]")[:500]
    with db_lock:
        cur.execute(
            "INSERT INTO broadcasts (message_text, sent_count, failed_count, created_at) VALUES (?, ?, ?, ?)",
            (bcast_text, sent, failed, int(time.time())),
        )
        conn.commit()

    markup = types.InlineKeyboardMarkup()
    markup.add(color_inline_btn("👑 Admin Panel-এ ফিরুন", style="danger", callback_data="btn_admin"))
    safe_edit_or_send(
        message.chat.id,
        status_msg.message_id,
        f"✅ <b>ব্রডকাস্ট সম্পন্ন!</b>\n\n📨 পাঠানো হয়েছে: <code>{sent}</code>\n❌ ব্যর্থ (ব্লক/ডিঅ্যাক্টিভ): <code>{failed}</code>",
        reply_markup=markup,
    )


# ---------------- Main Loop with Self-Healing ----------------
if __name__ == "__main__":
    try:
        bot.remove_webhook()
    except Exception:
        pass
    setup_bot_commands()
    print(f"Bot is running... Owner: {OWNER_USERNAME} | Channel: {CHANNEL_USERNAME}")
    consecutive_errors = 0
    while not shutdown_flag:
        try:
            bot.infinity_polling(timeout=60, long_polling_timeout=60, skip_pending=True)
        except KeyboardInterrupt:
            print("Bot stopped manually.")
            break
        except Exception as e:
            consecutive_errors += 1
            print(f"[Auto Restart #{consecutive_errors}] Error: {e}")
            traceback.print_exc()
            backoff = min(consecutive_errors * 3, 30)
            time.sleep(backoff)
            if consecutive_errors >= 10:
                try:
                    bot.send_message(ADMIN_ID, f"⚠️ বট বারবার ক্র্যাশ করছে! শেষ এরর: {esc(e)}")
                except Exception:
                    pass
        else:
            consecutive_errors = 0