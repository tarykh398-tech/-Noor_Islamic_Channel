# -*- coding: utf-8 -*-
# بوت نور الإسلامي | تحديث شامل للأزرار الداخلية والقرآن والاستماع والسبحة
# متوافق مع python-telegram-bot 20+

import os
import asyncio
import json
import math
import random
import sqlite3
import logging
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.error import BadRequest
import prayer_reminders
import allah_names
import prophets_stories
import weekly_challenge
import duas
import zakat_calculator
import dhikr_cards
import group_khatma
import admin_panel
import admin_panel_extra
import full_backup

from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ContextTypes, filters, ChatMemberHandler
)

# ==================== الإعدادات الأساسية ====================
BOT_TOKEN = "9080205912:AAFtA01c5R1kd2CApj6YafH_ueDr8DsJAgk"
ADMIN_IDS = [8831078167]  # ضع رقم حسابك في تيليجرام هنا
CHANNEL_ID = "@Noor_Islamic_Channel"

# ==================== إعدادات عامة ====================
DB_FILE = "noor_bot.db"                 # نفس قاعدة البيانات القديمة دون حذفها
QUESTIONS_FILE = "questions.json"
API_TIMEOUT = 25
RECITERS_CACHE_SECONDS = 3600
PAGE_SIZE_QURAN = 20
PAGE_SIZE_RECITERS = 10
PAGE_SIZE_AUDIO_SURAHS = 10

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger("NOOR_BOT")

CITIES = {
    "القاهرة": ("Cairo", "Egypt"), "الإسكندرية": ("Alexandria", "Egypt"),
    "الجيزة": ("Giza", "Egypt"), "طنطا": ("Tanta", "Egypt"),
    "المنصورة": ("Mansoura", "Egypt"), "الزقازيق": ("Zagazig", "Egypt"),
    "أسيوط": ("Asyut", "Egypt"), "سوهاج": ("Sohag", "Egypt"),
    "الأقصر": ("Luxor", "Egypt"), "أسوان": ("Aswan", "Egypt"),
    "الإسماعيلية": ("Ismailia", "Egypt"), "بورسعيد": ("Port Said", "Egypt"),
    "شرم الشيخ": ("Sharm El Sheikh", "Egypt"),
    "مكة المكرمة": ("Makkah", "Saudi Arabia"), "المدينة المنورة": ("Medina", "Saudi Arabia"),
    "الرياض": ("Riyadh", "Saudi Arabia"), "جدة": ("Jeddah", "Saudi Arabia"),
    "الدمام": ("Dammam", "Saudi Arabia"), "دبي": ("Dubai", "United Arab Emirates"),
    "أبوظبي": ("Abu Dhabi", "United Arab Emirates"), "الشارقة": ("Sharjah", "United Arab Emirates"),
    "الكويت": ("Kuwait City", "Kuwait"), "الدوحة": ("Doha", "Qatar"),
    "المنامة": ("Manama", "Bahrain"), "مسقط": ("Muscat", "Oman"),
    "عمّان": ("Amman", "Jordan"), "القدس": ("Jerusalem", "Palestine"),
    "غزة": ("Gaza", "Palestine"), "بيروت": ("Beirut", "Lebanon"),
    "دمشق": ("Damascus", "Syria"), "بغداد": ("Baghdad", "Iraq"),
    "الرباط": ("Rabat", "Morocco"), "الدار البيضاء": ("Casablanca", "Morocco"),
    "الجزائر": ("Algiers", "Algeria"), "تونس": ("Tunis", "Tunisia"),
    "طرابلس": ("Tripoli", "Libya"), "الخرطوم": ("Khartoum", "Sudan")
}

SURAH_NAMES = [
    "الفاتحة", "البقرة", "آل عمران", "النساء", "المائدة", "الأنعام", "الأعراف", "الأنفال", "التوبة", "يونس",
    "هود", "يوسف", "الرعد", "إبراهيم", "الحجر", "النحل", "الإسراء", "الكهف", "مريم", "طه",
    "الأنبياء", "الحج", "المؤمنون", "النور", "الفرقان", "الشعراء", "النمل", "القصص", "العنكبوت", "الروم",
    "لقمان", "السجدة", "الأحزاب", "سبأ", "فاطر", "يس", "الصافات", "ص", "الزمر", "غافر",
    "فصلت", "الشورى", "الزخرف", "الدخان", "الجاثية", "الأحقاف", "محمد", "الفتح", "الحجرات", "ق",
    "الذاريات", "الطور", "النجم", "القمر", "الرحمن", "الواقعة", "الحديد", "المجادلة", "الحشر", "الممتحنة",
    "الصف", "الجمعة", "المنافقون", "التغابن", "الطلاق", "التحريم", "الملك", "القلم", "الحاقة", "المعارج",
    "نوح", "الجن", "المزمل", "المدثر", "القيامة", "الإنسان", "المرسلات", "النبأ", "النازعات", "عبس",
    "التكوير", "الانفطار", "المطففين", "الانشقاق", "البروج", "الطارق", "الأعلى", "الغاشية", "الفجر", "البلد",
    "الشمس", "الليل", "الضحى", "الشرح", "التين", "العلق", "القدر", "البينة", "الزلزلة", "العاديات",
    "القارعة", "التكاثر", "العصر", "الهمزة", "الفيل", "قريش", "الماعون", "الكوثر", "الكافرون", "النصر",
    "المسد", "الإخلاص", "الفلق", "الناس"
]

# ==================== قاعدة البيانات ====================
def db_connect():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """إنشاء الجداول الجديدة فقط مع الإبقاء على جداول وبيانات النسخة القديمة."""
    with db_connect() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY, first_name TEXT, username TEXT,
            city TEXT, points INTEGER DEFAULT 0, tasbeeh INTEGER DEFAULT 0,
            joined_at TEXT)""")
        # جدول جديد مستقل لعداد كل ذكر ولكل مستخدم.
        conn.execute("""CREATE TABLE IF NOT EXISTS dhikr_counters (
            user_id INTEGER NOT NULL,
            dhikr_key TEXT NOT NULL,
            dhikr_text TEXT NOT NULL,
            count INTEGER NOT NULL DEFAULT 0,
            goal INTEGER DEFAULT 0,
            is_custom INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (user_id, dhikr_key))""")
        # جداول الإضافات الجديدة؛ لا يتم حذف أو تعديل الجداول القديمة.
        conn.execute("""CREATE TABLE IF NOT EXISTS tasbeeh_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
            dhikr_key TEXT NOT NULL, created_at TEXT NOT NULL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS tasbeeh_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
            dhikr_key TEXT NOT NULL, completed_at TEXT NOT NULL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS user_settings (
            user_id INTEGER PRIMARY KEY, tasbeeh_reminder TEXT, morning_reminder TEXT,
            evening_reminder TEXT, azkar_reminder TEXT, enabled INTEGER NOT NULL DEFAULT 1)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS azkar_progress (
            user_id INTEGER NOT NULL, period TEXT NOT NULL, dhikr_key TEXT NOT NULL,
            dhikr_text TEXT NOT NULL, count INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY(user_id, period, dhikr_key))""")
        conn.execute("""CREATE TABLE IF NOT EXISTS daily_wird (
            user_id INTEGER PRIMARY KEY, pages INTEGER NOT NULL DEFAULT 2,
            completed_date TEXT)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS audio_user_state (
            user_id INTEGER PRIMARY KEY, reciter_id TEXT, reciter_name TEXT,
            server TEXT, last_surah INTEGER, updated_at TEXT)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS audio_favorites (
            user_id INTEGER NOT NULL, reciter_id TEXT NOT NULL, reciter_name TEXT NOT NULL,
            server TEXT NOT NULL, surahs TEXT NOT NULL, PRIMARY KEY(user_id, reciter_id))""")
        conn.execute("""CREATE TABLE IF NOT EXISTS audio_listens (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
            reciter_id TEXT, reciter_name TEXT, surah_number INTEGER NOT NULL,
            listened_at TEXT NOT NULL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS user_presence (
            user_id INTEGER PRIMARY KEY, blocked_at TEXT, status TEXT DEFAULT 'active')""")
        conn.execute("""CREATE TABLE IF NOT EXISTS daily_dhikr_subscriptions (
            user_id INTEGER PRIMARY KEY, enabled INTEGER NOT NULL DEFAULT 1)""")
        conn.commit()


def register_user(user):
    with db_connect() as conn:
        existed = conn.execute("SELECT 1 FROM users WHERE user_id=?", (user.id,)).fetchone()
        conn.execute("""INSERT INTO users (user_id, first_name, username, joined_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
            first_name=excluded.first_name, username=excluded.username""",
            (user.id, user.first_name or "", user.username or "", datetime.now().isoformat(timespec="seconds")))
        conn.commit()
    admin_panel.track_user(user)
    return not bool(existed)


def save_city(user_id, city):
    with db_connect() as conn:
        conn.execute("UPDATE users SET city=? WHERE user_id=?", (city, user_id))
        conn.commit()


def get_city(user_id):
    with db_connect() as conn:
        row = conn.execute("SELECT city FROM users WHERE user_id=?", (user_id,)).fetchone()
        return row["city"] if row else None


def add_points(user_id, points=1):
    with db_connect() as conn:
        conn.execute("UPDATE users SET points=points+? WHERE user_id=?", (points, user_id))
        conn.commit()


def get_points(user_id):
    with db_connect() as conn:
        row = conn.execute("SELECT points FROM users WHERE user_id=?", (user_id,)).fetchone()
        return row["points"] if row else 0


def leaderboard():
    with db_connect() as conn:
        return conn.execute("SELECT first_name, username, points FROM users ORDER BY points DESC, user_id ASC LIMIT 10").fetchall()


def user_count():
    with db_connect() as conn:
        return conn.execute("SELECT COUNT(*) AS total FROM users").fetchone()["total"]


def all_user_ids():
    with db_connect() as conn:
        return [r["user_id"] for r in conn.execute("SELECT user_id FROM users")]


def add_tasbeeh(user_id, amount=1):
    with db_connect() as conn:
        conn.execute("UPDATE users SET tasbeeh=tasbeeh+? WHERE user_id=?", (amount, user_id))
        conn.commit()


def reset_tasbeeh(user_id):
    with db_connect() as conn:
        conn.execute("UPDATE users SET tasbeeh=0 WHERE user_id=?", (user_id,))
        conn.commit()


def get_tasbeeh(user_id):
    with db_connect() as conn:
        row = conn.execute("SELECT tasbeeh FROM users WHERE user_id=?", (user_id,)).fetchone()
        return row["tasbeeh"] if row else 0


DEFAULT_DHIKR = [
    ("subhan", "سبحان الله"), ("hamd", "الحمد لله"), ("akbar", "الله أكبر"),
    ("tahlil", "لا إله إلا الله"), ("hawqala", "لا حول ولا قوة إلا بالله"),
    ("istighfar", "أستغفر الله"),
    ("subhan_hamd", "سبحان الله وبحمده سبحان الله العظيم"),
    ("salawat", "اللهم صل على محمد"), ("hasbuna", "حسبي الله ونعم الوكيل"),
    ("yunus", "لا إله إلا أنت سبحانك إني كنت من الظالمين")
]


def ensure_dhikr(user_id, key, text, custom=False):
    with db_connect() as conn:
        conn.execute("INSERT OR IGNORE INTO dhikr_counters (user_id, dhikr_key, dhikr_text, is_custom) VALUES (?, ?, ?, ?)",
                     (user_id, key, text, 1 if custom else 0))
        conn.commit()


def list_dhikr(user_id):
    for key, text in DEFAULT_DHIKR:
        ensure_dhikr(user_id, key, text)
    with db_connect() as conn:
        return conn.execute("SELECT * FROM dhikr_counters WHERE user_id=? ORDER BY is_custom ASC, rowid ASC", (user_id,)).fetchall()


def get_dhikr(user_id, key):
    with db_connect() as conn:
        return conn.execute("SELECT * FROM dhikr_counters WHERE user_id=? AND dhikr_key=?", (user_id, key)).fetchone()


def increment_dhikr(user_id, key):
    with db_connect() as conn:
        conn.execute("UPDATE dhikr_counters SET count=count+1 WHERE user_id=? AND dhikr_key=?", (user_id, key))
        # نحدّث أيضًا الإجمالي القديم حتى تظل إحصائية السبحة السابقة محفوظة.
        conn.execute("UPDATE users SET tasbeeh=tasbeeh+1 WHERE user_id=?", (user_id,))
        conn.commit()


def reset_dhikr(user_id, key):
    with db_connect() as conn:
        conn.execute("UPDATE dhikr_counters SET count=0 WHERE user_id=? AND dhikr_key=?", (user_id, key))
        conn.commit()


def set_dhikr_goal(user_id, key, goal):
    with db_connect() as conn:
        conn.execute("UPDATE dhikr_counters SET goal=? WHERE user_id=? AND dhikr_key=?", (goal, user_id, key))
        conn.commit()


def add_custom_dhikr(user_id, text):
    key = "custom_" + str(int(time.time() * 1000))
    ensure_dhikr(user_id, key, text[:100], True)
    return key


# ==================== أدوات مساعدة وواجهات API ====================
async def api_get(url, params=None):
    async with httpx.AsyncClient(timeout=API_TIMEOUT, follow_redirects=True) as client:
        response = await client.get(url, params=params)
        response.raise_for_status()
        return response.json()


async def edit_screen(query, text, keyboard=None):
    """تعديل رسالة الشاشة الحالية بدل إرسال رسالة جديدة كل مرة."""
    try:
        await query.edit_message_text(text, reply_markup=keyboard)
    except BadRequest as exc:
        if "Message is not modified" not in str(exc):
            raise


def back_button(target="home"):
    return InlineKeyboardButton("🔙 رجوع", callback_data=f"back:{target}")


def main_keyboard():
    rows = [
        [InlineKeyboardButton("🕌 مواقيت الصلاة", callback_data="menu:prayer"), InlineKeyboardButton("📖 القرآن الكريم", callback_data="menu:quran")],
        [InlineKeyboardButton("🎧 الاستماع", callback_data="menu:audio"), InlineKeyboardButton("📚 حديث اليوم", callback_data="menu:hadith")],
        [InlineKeyboardButton("🌙 التاريخ الهجري", callback_data="menu:hijri"), InlineKeyboardButton("🧭 القبلة", callback_data="menu:qibla")],
        [InlineKeyboardButton("📿 السبحة الإلكترونية", callback_data="menu:tasbeeh"), InlineKeyboardButton("🎮 المسابقة", callback_data="menu:quiz")],
        [InlineKeyboardButton("🏆 لوحة الشرف", callback_data="menu:leaderboard"), InlineKeyboardButton("ℹ️ حول البوت", callback_data="menu:about")],
        [InlineKeyboardButton("🌅 أذكار الصباح والمساء", callback_data="menu:azkar"), InlineKeyboardButton("📅 ورد القرآن اليومي", callback_data="menu:wird")],
        [InlineKeyboardButton("⚙️ إعداداتي", callback_data="menu:settings"), InlineKeyboardButton("📤 مشاركة إنجازي", callback_data="menu:share")],
        [InlineKeyboardButton("🌿 ذكر اليوم التلقائي", callback_data="daily_dhikr_toggle")],
        [InlineKeyboardButton("🏅 أكثر المسبّحين", callback_data="menu:tasbeeh_leaders"), InlineKeyboardButton("🔗 مشاركة البوت", callback_data="menu:invite")],
        [InlineKeyboardButton("🔔 تذكير الصلاة", callback_data="menu:prayer_reminders"), InlineKeyboardButton("🌿 أسماء الله الحسنى", callback_data="menu:allah_names")],
        [InlineKeyboardButton("📚 قصص الأنبياء", callback_data="menu:prophets"), InlineKeyboardButton("🏆 تحدي الأسبوع", callback_data="menu:weekly_challenge")],
        [InlineKeyboardButton("🤲 الدعاء المستجاب", callback_data="menu:duas"), InlineKeyboardButton("💰 زكاة المال", callback_data="menu:zakat")],
        [InlineKeyboardButton("🎴 بطاقات الأذكار", callback_data="menu:dhikr_cards"), InlineKeyboardButton("📖 ختمة جماعية", callback_data="menu:khatma")]
    ]
    return InlineKeyboardMarkup(rows)


def home_text():
    return ("✨ أهلاً بك في نور | NOOR BOT\n\n"
            "🤍 رفيقك للقرآن والذكر والمعرفة الإسلامية.\n"
            "اختر القسم الذي تريد من الأزرار بالأسفل.")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    settings = admin_panel.load_settings()
    if user.id in [int(x) for x in settings.get("blocked_users", [])]:
        return
    if settings.get("maintenance") and user.id not in ADMIN_IDS:
        await update.effective_message.reply_text("🛠 البوت واقف للصيانة مؤقتًا. حاول مرة أخرى لاحقًا.")
        return
    with db_connect() as conn:
        existed = conn.execute("SELECT 1 FROM users WHERE user_id=?", (user.id,)).fetchone()
    is_new = register_user(user)
    if is_new:
        try:
            total = user_count()
            with db_connect() as conn:
                conn.execute("INSERT OR IGNORE INTO user_presence(user_id,status) VALUES(?, 'active')", (user.id,))
                conn.commit()
            joined = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            text = ("🆕 مستخدم جديد دخل نور | NOOR BOT\n\n"
                    f"👤 الاسم: {user.full_name or user.first_name or 'بدون اسم'}\n"
                    f"🔗 اليوزر: @{user.username if user.username else 'لا يوجد'}\n"
                    f"🆔 ID: {user.id}\n🌐 اللغة: {user.language_code or 'غير محددة'}\n"
                    f"🕒 وقت الدخول: {joined}\n🔢 ترتيبه: {total}\n👥 الإجمالي: {total}")
            kb = InlineKeyboardMarkup([[InlineKeyboardButton("🚫 حظر", callback_data=f"newuser:block:{user.id}"),
                                        InlineKeyboardButton("👤 بياناته", callback_data=f"newuser:info:{user.id}")]])
            for admin_id in ADMIN_IDS:
                try: await context.bot.send_message(chat_id=admin_id, text=text, reply_markup=kb)
                except Exception: logger.exception("تعذر إرسال إشعار المستخدم الجديد")
            if total and total % 50 == 0:
                await full_backup.send_backup(context.bot, ADMIN_IDS, db_connect, f"💾 نسخة تلقائية بعد تسجيل {total} مستخدم")
        except Exception: logger.exception("فشل إجراءات تسجيل المستخدم الجديد")
    # روابط الانضمام للختمة الجماعية تُعالج قبل شاشة الترحيب.
    if context.args and context.args[0].startswith("kh_"):
        await group_khatma.join_start(update, context, context.args[0][3:])
        return
    context.user_data.clear()
    intro = "\n\n📢 مرحبًا بك! من القائمة تقدر تستخدم القرآن والاستماع والسبحة والأذكار والورد اليومي. كل اختياراتك من الأزرار داخل الرسالة." if not existed else ""
    await update.effective_message.reply_text((settings.get("welcome_text") or home_text()) + intro, reply_markup=main_keyboard())


# ==================== مواقيت الصلاة والمدن ====================
def city_keyboard():
    names = list(CITIES.keys())
    rows = [[InlineKeyboardButton(name, callback_data=f"city:{name}") for name in names[i:i+2]] for i in range(0, len(names), 2)]
    rows.append([back_button()])
    return InlineKeyboardMarkup(rows)


async def show_prayer(query, user_id):
    city = get_city(user_id)
    if not city:
        await edit_screen(query, "🕌 اختر مدينتك لعرض مواقيت الصلاة:", city_keyboard())
        return
    await send_prayer_times(query, city)


async def send_prayer_times(query, city):
    city_api, country = CITIES[city]
    try:
        data = await api_get("https://api.aladhan.com/v1/timingsByCity", {"city": city_api, "country": country, "method": 5})
        if data.get("code") != 200:
            raise ValueError("استجابة غير مكتملة")
        timings = data["data"]["timings"]
        date_text = data["data"]["date"]["readable"]
        text = (f"🕌 مواقيت الصلاة — {city}\n📅 {date_text}\n\n"
                f"الفجر: {timings.get('Fajr', '--')}\nالشروق: {timings.get('Sunrise', '--')}\n"
                f"الظهر: {timings.get('Dhuhr', '--')}\nالعصر: {timings.get('Asr', '--')}\n"
                f"المغرب: {timings.get('Maghrib', '--')}\nالعشاء: {timings.get('Isha', '--')}")
        keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("📍 تغيير المدينة", callback_data="prayer:change")], [back_button()]])
        await edit_screen(query, text, keyboard)
    except Exception as exc:
        logger.warning("تعذر جلب مواقيت الصلاة: %s", exc)
        await edit_screen(query, "تعذر جلب مواقيت الصلاة الآن. حاول مرة أخرى لاحقًا.", InlineKeyboardMarkup([[back_button()]]))


# ==================== القرآن الكريم ====================
def quran_keyboard(page=0):
    start = page * PAGE_SIZE_QURAN
    end = min(start + PAGE_SIZE_QURAN, len(SURAH_NAMES))
    rows = []
    for i in range(start, end, 2):
        row = [InlineKeyboardButton(f"{j+1}. {SURAH_NAMES[j]}", callback_data=f"surah:{j+1}") for j in range(i, min(i+2, end))]
        rows.append(row)
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton("⬅️ السابق", callback_data=f"qpage:{page-1}"))
    if end < len(SURAH_NAMES):
        nav.append(InlineKeyboardButton("التالي ➡️", callback_data=f"qpage:{page+1}"))
    if nav:
        rows.append(nav)
    rows.append([InlineKeyboardButton("🌿 آية اليوم", callback_data="daily_ayah")])
    rows.append([back_button()])
    return InlineKeyboardMarkup(rows)


async def show_surah_list(query, page=0):
    total_pages = math.ceil(len(SURAH_NAMES) / PAGE_SIZE_QURAN)
    page = max(0, min(page, total_pages - 1))
    await edit_screen(query, f"📖 اختر السورة\nالصفحة {page+1} من {total_pages} — 114 سورة", quran_keyboard(page))


async def send_surah(query, number):
    try:
        data = await api_get(f"https://api.alquran.cloud/v1/surah/{number}")
        if data.get("code") != 200:
            raise ValueError("فشل طلب السورة")
        surah = data["data"]
        lines = [f"📖 سورة {surah.get('name', SURAH_NAMES[number-1])}\n"]
        lines.extend([f"﴿{ayah['text']}﴾ ۞{ayah['numberInSurah']}" for ayah in surah.get("ayahs", [])])
        # تقسيم نص السورة إلى أجزاء آمنة بالنسبة لحد تيليجرام.
        chunks, current = [], ""
        for line in lines:
            if len(current) + len(line) + 1 > 3800:
                chunks.append(current)
                current = ""
            current += line + "\n"
        if current:
            chunks.append(current)
        await edit_screen(query, chunks[0], InlineKeyboardMarkup([[back_button("quran")]]))
        # الرسائل الإضافية ضرورية للسور الطويلة التي تتجاوز حد رسالة تيليجرام.
        for index, chunk in enumerate(chunks[1:], 2):
            await query.message.reply_text(f"📖 تكملة سورة {SURAH_NAMES[number-1]} ({index}/{len(chunks)})\n\n{chunk}",
                                           reply_markup=InlineKeyboardMarkup([[back_button("quran")]]))
    except Exception as exc:
        logger.warning("تعذر جلب السورة: %s", exc)
        await edit_screen(query, "تعذر تحميل السورة الآن. حاول لاحقًا.", InlineKeyboardMarkup([[back_button("quran")]]))


async def daily_ayah(query):
    try:
        rng = random.Random(int(date.today().strftime("%Y%m%d")))
        number = rng.randint(1, 6236)
        data = await api_get(f"https://api.alquran.cloud/v1/ayah/{number}/ar")
        ayah = data["data"]
        await edit_screen(query, f"🌿 آية اليوم\n\n﴿{ayah['text']}﴾\n\n📖 سورة {ayah['surah']['name']} — الآية {ayah['numberInSurah']}",
                          InlineKeyboardMarkup([[back_button("quran")]]))
    except Exception as exc:
        logger.warning("تعذر جلب آية اليوم: %s", exc)
        await edit_screen(query, "تعذر جلب آية اليوم حاليًا.", InlineKeyboardMarkup([[back_button("quran")]]))


# ==================== الاستماع والقراء ==================
_reciters_cache = {"time": 0, "items": []}


def parse_surah_list(value):
    """تحويل surah_list من API إلى أرقام سور متاحة."""
    if isinstance(value, list):
        raw = value
    elif isinstance(value, str):
        raw = value.replace(";", ",").split(",")
    elif isinstance(value, int):
        raw = [value]
    else:
        raw = []
    result = set()
    for item in raw:
        try:
            number = int(str(item).strip())
            if 1 <= number <= 114:
                result.add(number)
        except (TypeError, ValueError):
            continue
    return sorted(result)


async def fetch_reciters(force=False):
    """جلب القراء وتخزينهم في الذاكرة لمدة ساعة."""
    global _reciters_cache
    if not force and _reciters_cache["items"] and time.time() - _reciters_cache["time"] < RECITERS_CACHE_SECONDS:
        return _reciters_cache["items"]
    try:
        data = await api_get("https://www.mp3quran.net/api/v3/reciters", {"language": "ar"})
        result = []
        for reciter in data.get("reciters", []):
            reciter_id = reciter.get("id")
            for mushaf in reciter.get("moshaf", []) or []:
                server = (mushaf.get("server") or "").rstrip("/")
                available = parse_surah_list(mushaf.get("surah_list"))
                if server and available:
                    result.append({
                        "id": reciter_id,
                        "name": reciter.get("name") or "قارئ بدون اسم",
                        "server": server,
                        "surahs": available,
                        "moshaf_name": mushaf.get("name", "")
                    })
                    # نعرض القارئ مرة واحدة ونستخدم أول مصحف صالح له.
                    break
        # قد يظهر للقارئ أكثر من مصحف؛ نحتفظ بكل مصحف صالح، ونقدم ياسر الدوسري (92).
        result.sort(key=lambda item: (0 if str(item.get("id")) == "92" or "ياسر الدوسري" in item["name"] else 1, item["name"]))
        if not result:
            raise ValueError("لم تُرجع الواجهة أي قارئ صالح")
        _reciters_cache = {"time": time.time(), "items": result}
        return result
    except Exception as exc:
        logger.warning("تعذر تحميل قائمة القراء: %s", exc)
        if _reciters_cache["items"]:
            return _reciters_cache["items"]
        raise


def reciter_page_keyboard(items, page, user_id=None):
    start = page * PAGE_SIZE_RECITERS
    end = min(start + PAGE_SIZE_RECITERS, len(items))
    rows = [[InlineKeyboardButton(item["name"][:60], callback_data=f"reciter:{start+i}")]
            for i, item in enumerate(items[start:end])]
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton("⬅️ السابق", callback_data=f"recpage:{page-1}"))
    if end < len(items):
        nav.append(InlineKeyboardButton("التالي ➡️", callback_data=f"recpage:{page+1}"))
    if nav:
        rows.append(nav)
    rows.append([InlineKeyboardButton("🔎 بحث باسم القارئ", callback_data="reciter_search")])
    rows.append([InlineKeyboardButton("⭐ المفضلة", callback_data="reciter_favorites")])
    rows.append([InlineKeyboardButton("▶️ آخر سورة سمعتها", callback_data="audio_last")])
    rows.append([InlineKeyboardButton("عرض كل القراء", callback_data="reciter_all")])
    rows.append([back_button()])
    return InlineKeyboardMarkup(rows)


async def show_reciters(query, context, page=0, items=None, heading="🎧 اختر القارئ"):
    try:
        all_items = items if items is not None else await fetch_reciters()
        context.user_data["reciters_all"] = all_items
        context.user_data["reciters_shown"] = all_items
        pages = max(1, math.ceil(len(all_items) / PAGE_SIZE_RECITERS))
        page = max(0, min(page, pages - 1))
        await edit_screen(query, f"{heading}\nعدد النتائج: {len(all_items)}\nالصفحة {page+1} من {pages}", reciter_page_keyboard(all_items, page))
    except Exception:
        await edit_screen(query, "تعذر تحميل قائمة القراء الآن. حاول مرة أخرى لاحقًا.", InlineKeyboardMarkup([[back_button()]]))


def audio_surah_keyboard(reciter, page=0):
    # تعرض القائمة 114 سورة كما طلب المستخدم؛ قد يرفض خادم قارئ معين ملفًا غير متاح لديه.
    available = list(range(1, 115))
    start = page * PAGE_SIZE_AUDIO_SURAHS
    end = min(start + PAGE_SIZE_AUDIO_SURAHS, len(available))
    rows = []
    for i in range(start, end, 2):
        row = [InlineKeyboardButton(f"{n:03d} - {SURAH_NAMES[n-1]}", callback_data=f"audio:{n}")
               for n in available[i:min(i+2, end)]]
        rows.append(row)
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton("⬅️ السابق", callback_data=f"apage:{page-1}"))
    if end < len(available):
        nav.append(InlineKeyboardButton("التالي ➡️", callback_data=f"apage:{page+1}"))
    if nav:
        rows.append(nav)
    rows.append([InlineKeyboardButton("⭐ إضافة/إزالة من المفضلة", callback_data="reciter_fav_toggle")])
    rows.append([back_button("reciters")])
    return InlineKeyboardMarkup(rows)


async def show_reciter_surahs(query, context, index, page=0):
    items = context.user_data.get("reciters_shown") or context.user_data.get("reciters_all") or []
    if index < 0 or index >= len(items):
        await edit_screen(query, "القارئ غير متاح. افتح قائمة القراء من جديد.", InlineKeyboardMarkup([[back_button("reciters")]]))
        return
    reciter = items[index]
    context.user_data["selected_reciter"] = reciter
    pages = max(1, math.ceil(114 / PAGE_SIZE_AUDIO_SURAHS))
    page = max(0, min(page, pages - 1))
    await edit_screen(query, f"🎧 القارئ: {reciter['name']}\nاختر سورة من سور القرآن (114 سورة)\nالصفحة {page+1} من {pages}",
                      audio_surah_keyboard(reciter, page))


async def send_audio(query, context, surah_number):
    reciter = context.user_data.get("selected_reciter")
    if not reciter or not (1 <= surah_number <= 114):
        await edit_screen(query, "هذه السورة غير متاحة ضمن مصحف القارئ المختار.", InlineKeyboardMarkup([[back_button("reciters")]]))
        return
    url = f"{reciter['server'].rstrip('/')}/{surah_number:03d}.mp3"
    try:
        # طلب HEAD سريع للتحقق من وجود الملف قبل إرساله.
        async with httpx.AsyncClient(timeout=API_TIMEOUT, follow_redirects=True) as client:
            response = await client.head(url)
            if response.status_code >= 400:
                raise ValueError(f"HTTP {response.status_code}")
        await query.message.reply_audio(audio=url, title=f"سورة {SURAH_NAMES[surah_number-1]}", performer=reciter["name"])
        try:
            with db_connect() as conn:
                conn.execute("INSERT INTO audio_user_state(user_id,reciter_id,reciter_name,server,last_surah,updated_at) VALUES(?,?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET reciter_id=excluded.reciter_id,reciter_name=excluded.reciter_name,server=excluded.server,last_surah=excluded.last_surah,updated_at=excluded.updated_at",
                             (query.from_user.id, str(reciter.get('id','')), reciter['name'], reciter['server'], surah_number, datetime.now().isoformat(timespec='seconds')))
                conn.execute("INSERT INTO audio_listens(user_id,reciter_id,reciter_name,surah_number,listened_at) VALUES(?,?,?,?,?)",
                             (query.from_user.id, str(reciter.get('id','')), reciter['name'], surah_number, datetime.now().isoformat(timespec='seconds')))
                conn.commit()
        except Exception: logger.exception("تعذر حفظ آخر سورة وإحصائيات الاستماع")
        await edit_screen(query, f"✅ جارٍ إرسال سورة {SURAH_NAMES[surah_number-1]} بصوت {reciter['name']}.",
                          InlineKeyboardMarkup([[back_button("audio_surahs")], [back_button("home")]]))
    except Exception as exc:
        logger.warning("تعذر إرسال التلاوة %s: %s", url, exc)
        await edit_screen(query, "⚠️ تعذر تشغيل هذه السورة من خادم القارئ حاليًا.\nجرّب سورة أخرى أو اختر قارئًا آخر.",
                          InlineKeyboardMarkup([[back_button("audio_surahs")], [back_button("reciters")]]))


# ==================== الحديث والتاريخ والقبلة ====================
async def hadith_today(query):
    url = "https://cdn.jsdelivr.net/gh/fawazahmed0/hadith-api@1/editions/ara-bukhari/sections/1.json"
    try:
        data = await api_get(url)
        hadiths = data.get("hadiths", [])
        if not hadiths:
            raise ValueError("لا توجد أحاديث في الاستجابة")
        item = hadiths[date.today().toordinal() % len(hadiths)]
        text = item.get("text") or item.get("hadith") or ""
        number = item.get("hadithnumber", item.get("number", "غير متاح"))
        book = data.get("metadata", {}).get("name", "صحيح البخاري")
        if not text:
            raise ValueError("نص الحديث غير موجود")
        await edit_screen(query, f"📚 حديث اليوم\n\n{text}\n\n🔢 رقم الحديث: {number}\n📖 الكتاب: {book}\nالمصدر: واجهة بيانات الحديث",
                          InlineKeyboardMarkup([[back_button()]]))
    except Exception as exc:
        logger.warning("تعذر جلب الحديث: %s", exc)
        await edit_screen(query, "تعذر تحميل حديث اليوم الآن. لم يتم إنشاء حديث بديل.", InlineKeyboardMarkup([[back_button()]]))


async def hijri_date(query):
    today = date.today().strftime("%d-%m-%Y")
    try:
        data = await api_get(f"https://api.aladhan.com/v1/gToH/{today}")
        info = data["data"]
        hijri, gregorian = info["hijri"], info["gregorian"]
        await edit_screen(query, "🌙 التاريخ الهجري والميلادي\n\n"
                          f"الهجري: {hijri['day']} {hijri['month']['ar']} {hijri['year']} هـ\n"
                          f"الميلادي: {gregorian['day']} {gregorian['month']['en']} {gregorian['year']} م",
                          InlineKeyboardMarkup([[back_button()]]))
    except Exception as exc:
        logger.warning("تعذر جلب التاريخ: %s", exc)
        await edit_screen(query, "تعذر جلب التاريخ الآن.", InlineKeyboardMarkup([[back_button()]]))


async def ask_location(query):
    await edit_screen(query, "🧭 لحساب اتجاه القبلة:\n\nافتح إرفاق 📎 في تيليجرام ثم اختر «الموقع» وأرسل موقعك الحالي.\nلن يتم حفظ إحداثيات موقعك في قاعدة البيانات.",
                      InlineKeyboardMarkup([[back_button()]]))


async def receive_location(update: Update, context: ContextTypes.DEFAULT_TYPE):
    settings = admin_panel.load_settings()
    uid = update.effective_user.id if update.effective_user else 0
    if uid in [int(x) for x in settings.get("blocked_users", [])]:
        return
    if settings.get("maintenance") and uid not in ADMIN_IDS:
        await update.message.reply_text("🛠 البوت واقف للصيانة مؤقتًا. حاول مرة أخرى لاحقًا.")
        return
    location = update.message.location
    try:
        data = await api_get(f"https://api.aladhan.com/v1/qibla/{location.latitude}/{location.longitude}")
        direction = data["data"]["direction"]
        await update.message.reply_text(f"🧭 اتجاه القبلة\n\nاتجاه القبلة من موقعك: {direction:.2f}° من الشمال باتجاه عقارب الساعة.\nلم يتم حفظ إحداثيات موقعك.", reply_markup=main_keyboard())
    except Exception as exc:
        logger.warning("تعذر حساب القبلة: %s", exc)
        await update.message.reply_text("تعذر حساب اتجاه القبلة الآن.", reply_markup=main_keyboard())


# ==================== السبحة متعددة الأذكار ====================
def dhikr_list_keyboard(user_id):
    rows = []
    for row in list_dhikr(user_id):
        rows.append([InlineKeyboardButton(f"📿 {row['dhikr_text'][:48]} — {row['count']}", callback_data=f"dhikr:{row['dhikr_key']}")])
    rows.append([InlineKeyboardButton("➕ إضافة ذكر خاص", callback_data="dhikr_add_custom")])
    rows.append([back_button()])
    return InlineKeyboardMarkup(rows)


async def show_dhikr_list(query, user_id):
    total = get_tasbeeh(user_id)
    await edit_screen(query, f"📿 اختر الذكر الذي تريد التسبيح به:\nلكل ذكر عدّاد وهدف مستقل.\n\nإجمالي التسبيحات: {total}", dhikr_list_keyboard(user_id))


def dhikr_detail_keyboard(key, goal=0):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📿 سبّح", callback_data=f"ts:add:{key}")],
        [InlineKeyboardButton("33", callback_data=f"ts:goal:{key}:33"), InlineKeyboardButton("50", callback_data=f"ts:goal:{key}:50"), InlineKeyboardButton("99", callback_data=f"ts:goal:{key}:99"), InlineKeyboardButton("100", callback_data=f"ts:goal:{key}:100")],
        [InlineKeyboardButton("➖", callback_data=f"ts:adjust:{key}:-1"), InlineKeyboardButton(f"🎯 الهدف {goal or '—'}", callback_data=f"ts:goal:{key}:0"), InlineKeyboardButton("➕", callback_data=f"ts:adjust:{key}:1")],
        [InlineKeyboardButton("↩️ تراجع -1", callback_data=f"ts:undo:{key}"), InlineKeyboardButton("🔄 تصفير", callback_data=f"ts:reset:{key}")],
        [InlineKeyboardButton("🔁 تغيير الذكر", callback_data="menu:tasbeeh"), InlineKeyboardButton("📊 إحصائياتي", callback_data="ts:stats")],
        [InlineKeyboardButton("⏰ تذكير السبحة", callback_data="settings:tasbeeh")],
        [back_button("dhikr_list")]
    ])


def progress_bar(count, goal):
    if not goal:
        return "الهدف غير محدد"
    pct = min(100, int(count * 100 / goal))
    filled = min(10, pct // 10)
    return f"{'▓' * filled}{'░' * (10-filled)} {pct}% ({min(count, goal)}/{goal})"


async def show_dhikr_detail(query, user_id, key, notice=""):
    row = get_dhikr(user_id, key)
    if not row:
        await show_dhikr_list(query, user_id)
        return
    goal = row["goal"] or 0
    text = f"📿 {row['dhikr_text']}\n\nالعداد: {row['count']}\n{progress_bar(row['count'], goal)}\nالهدف: {goal or 'بدون هدف'}"
    if notice:
        text = notice + "\n\n" + text
    await edit_screen(query, text, dhikr_detail_keyboard(key, goal))


# ==================== إحصائيات السبحة والأذكار والورد والتذكيرات ====================
AZKAR_ITEMS = {
    "morning": [("m1","أصبحنا وأصبح الملك لله"),("m2","اللهم بك أصبحنا وبك أمسينا"),("m3","رضيت بالله ربًا وبالإسلام دينًا وبمحمد ﷺ نبيًا"),("m4","سبحان الله وبحمده"),("m5","أستغفر الله وأتوب إليه")],
    "evening": [("e1","أمسينا وأمسى الملك لله"),("e2","اللهم بك أمسينا وبك أصبحنا"),("e3","رضيت بالله ربًا وبالإسلام دينًا وبمحمد ﷺ نبيًا"),("e4","سبحان الله وبحمده"),("e5","أستغفر الله وأتوب إليه")]
}

def ensure_azkar(user_id,period):
    with db_connect() as conn:
        for key,txt in AZKAR_ITEMS[period]: conn.execute("INSERT OR IGNORE INTO azkar_progress(user_id,period,dhikr_key,dhikr_text) VALUES(?,?,?,?)",(user_id,period,key,txt))
        conn.commit()

def show_settings_keyboard(user_id):
    settings=get_settings(user_id)
    with db_connect() as conn: row=conn.execute("SELECT enabled FROM daily_dhikr_subscriptions WHERE user_id=?",(user_id,)).fetchone()
    daily_on = bool(row and row[0])
    return InlineKeyboardMarkup([[InlineKeyboardButton("⏰ تذكير السبحة",callback_data="settings:tasbeeh")],[InlineKeyboardButton("🌅 تذكير الصباح",callback_data="settings:morning")],[InlineKeyboardButton("🌇 تذكير المساء",callback_data="settings:evening")],[InlineKeyboardButton(("🟢 إيقاف ذكر اليوم" if daily_on else "🌿 تفعيل ذكر اليوم"),callback_data="daily_dhikr_toggle")],[InlineKeyboardButton("🔕 إيقاف كل التذكيرات",callback_data="settings:off")],[back_button()]])

def get_settings(user_id):
    with db_connect() as conn:
        row=conn.execute("SELECT * FROM user_settings WHERE user_id=?",(user_id,)).fetchone()
    return dict(row) if row else {"tasbeeh_reminder":None,"morning_reminder":None,"evening_reminder":None,"enabled":1}

def save_reminder(user_id,kind,value):
    col={"tasbeeh":"tasbeeh_reminder","morning":"morning_reminder","evening":"evening_reminder"}.get(kind)
    if not col: return
    with db_connect() as conn:
        conn.execute("INSERT OR IGNORE INTO user_settings(user_id) VALUES(?)",(user_id,))
        conn.execute(f"UPDATE user_settings SET {col}=?,enabled=1 WHERE user_id=?",(value,user_id)); conn.commit()

async def show_settings(query,user_id):
    st=get_settings(user_id)
    txt=("⚙️ إعدادات التذكير\n\n"+f"السبحة: {st.get('tasbeeh_reminder') or 'متوقف'}\n"+f"أذكار الصباح: {st.get('morning_reminder') or 'متوقف'}\n"+f"أذكار المساء: {st.get('evening_reminder') or 'متوقف'}")
    await edit_screen(query,txt,show_settings_keyboard(user_id))

async def show_azkar_menu(query):
    await edit_screen(query,"🌅 أذكار الصباح والمساء\nاختر الفترة لعرض الأذكار وعدّاد كل ذكر.",InlineKeyboardMarkup([[InlineKeyboardButton("🌅 أذكار الصباح",callback_data="az:period:morning")],[InlineKeyboardButton("🌇 أذكار المساء",callback_data="az:period:evening")],[InlineKeyboardButton("⏰ ضبط التذكيرات",callback_data="menu:settings")],[back_button()]]))

async def show_azkar_period(query,period,user_id):
    ensure_azkar(user_id,period)
    with db_connect() as conn: rows=conn.execute("SELECT * FROM azkar_progress WHERE user_id=? AND period=? ORDER BY rowid",(user_id,period)).fetchall()
    title="🌅 أذكار الصباح" if period=="morning" else "🌇 أذكار المساء"
    lines=[title,"\nاضغط على الذكر لزيادة عدّاده:"]
    buttons=[]
    for r in rows:
        lines.append(f"{r['dhikr_text']} — {r['count']}")
        buttons.append([InlineKeyboardButton(f"📿 {r['dhikr_text'][:28]} ({r['count']})",callback_data=f"az:add:{period}:{r['dhikr_key']}"),InlineKeyboardButton("تصفير",callback_data=f"az:reset:{period}:{r['dhikr_key']}")])
    buttons += [[InlineKeyboardButton("⏰ التذكيرات",callback_data="menu:settings")],[back_button("azkar")]]
    await edit_screen(query,"\n".join(lines),InlineKeyboardMarkup(buttons))

async def show_wird(query,user_id,notice=""):
    with db_connect() as conn: row=conn.execute("SELECT * FROM daily_wird WHERE user_id=?",(user_id,)).fetchone()
    pages=row["pages"] if row else 2
    done=bool(row and row["completed_date"]==date.today().isoformat())
    txt=f"📅 ورد القرآن اليومي\n\nوردك المحدد: {pages} صفحة يوميًا\nحالة اليوم: {'✅ مكتمل' if done else '⏳ لم يكتمل بعد'}"
    if notice: txt=notice+"\n\n"+txt
    kb=InlineKeyboardMarkup([[InlineKeyboardButton("📄 تغيير عدد الصفحات",callback_data="wird:pages")],[InlineKeyboardButton("✅ خلصت وردي",callback_data="wird:done")],[back_button()]])
    await edit_screen(query,txt,kb)

async def show_share(query,user_id):
    total=get_tasbeeh(user_id)
    text=f"أنجزت {total} تسبيحة مع نور | NOOR BOT 🤍"
    url="https://t.me/share/url?url=&text="+httpx.QueryParams({"text":text}).get("text")
    await edit_screen(query,f"📤 شارك إنجازك مع أصدقائك\n\n{text}",InlineKeyboardMarkup([[InlineKeyboardButton("📤 مشاركة الإنجاز",url=url)],[back_button()]]))

async def show_tasbeeh_leaderboard(query):
    with db_connect() as conn:
        rows=conn.execute("SELECT u.first_name,u.username,COUNT(e.id) AS total FROM tasbeeh_events e LEFT JOIN users u ON u.user_id=e.user_id GROUP BY e.user_id ORDER BY total DESC LIMIT 10").fetchall()
    if not rows: text_value="🏅 لوحة شرف المسبّحين\n\nابدأ التسبيح لتظهر هنا."
    else:
        lines=["🏅 أكثر 10 مسبّحين\n"]
        for i,r in enumerate(rows,1): lines.append(f"{i}. {r['first_name'] or 'مستخدم'} — {r['total']} تسبيحة")
        text_value="\n".join(lines)
    await edit_screen(query,text_value,InlineKeyboardMarkup([[back_button()]]))


async def show_tasbeeh_stats(query,user_id):
    now=datetime.now(); today=now.date().isoformat(); week=(now-timedelta(days=6)).isoformat(timespec="seconds")
    with db_connect() as conn:
        d=conn.execute("SELECT COUNT(*) n FROM tasbeeh_events WHERE user_id=? AND substr(created_at,1,10)=?",(user_id,today)).fetchone()["n"]
        w=conn.execute("SELECT COUNT(*) n FROM tasbeeh_events WHERE user_id=? AND created_at>=?",(user_id,week)).fetchone()["n"]
        alltime=conn.execute("SELECT COUNT(*) n FROM tasbeeh_events WHERE user_id=?",(user_id,)).fetchone()["n"]
        sessions=conn.execute("SELECT COUNT(*) n FROM tasbeeh_sessions WHERE user_id=?",(user_id,)).fetchone()["n"]
        top=conn.execute("SELECT dhikr_key,COUNT(*) n FROM tasbeeh_events WHERE user_id=? GROUP BY dhikr_key ORDER BY n DESC LIMIT 1",(user_id,)).fetchone()
        days=conn.execute("SELECT DISTINCT substr(created_at,1,10) d FROM tasbeeh_events WHERE user_id=? ORDER BY d DESC",(user_id,)).fetchall()
    streak=0; expected=now.date()
    for r in days:
        day=date.fromisoformat(r["d"])
        if day==expected: streak+=1; expected-=timedelta(days=1)
        elif day<expected: break
    dh=get_dhikr(user_id,top["dhikr_key"]) if top else None
    txt=f"📊 إحصائياتي\n\nاليوم: {d} تسبيحة\nآخر 7 أيام: {w}\nكل الوقت: {alltime}\nالجلسات المكتملة: {sessions}\nأكثر ذكر: {dh['dhikr_text'] if dh else 'لا يوجد بعد'}\nالأيام المتتالية: {streak} يوم"
    await edit_screen(query,txt,InlineKeyboardMarkup([[back_button("dhikr_list")]]))

async def refresh_tasbeeh_job(context):
    d=context.job.data; row=get_dhikr(d["user_id"],d["key"])
    if not row: return
    goal=row["goal"] or 0; txt=f"📿 {row['dhikr_text']}\n\nالعداد: {row['count']}\n{progress_bar(row['count'],goal)}\nالهدف: {goal or 'بدون هدف'}"
    try: await context.bot.edit_message_text(chat_id=d["chat_id"],message_id=d["message_id"],text=txt,reply_markup=dhikr_detail_keyboard(d["key"],goal))
    except Exception: pass

async def reminder_tick(context):
    now=datetime.now().strftime("%H:%M")
    with db_connect() as conn: rows=conn.execute("SELECT * FROM user_settings WHERE enabled=1").fetchall()
    for row in rows:
        for kind,col in (("tasbeeh","tasbeeh_reminder"),("morning","morning_reminder"),("evening","evening_reminder")):
            if row[col]==now:
                key=f"reminder_sent:{row['user_id']}:{kind}:{date.today().isoformat()}:{now}"
                with db_connect() as conn:
                    if conn.execute("SELECT 1 FROM admin_data WHERE key=?",(key,)).fetchone(): continue
                    conn.execute("CREATE TABLE IF NOT EXISTS admin_data(key TEXT PRIMARY KEY,value TEXT)")
                    conn.execute("INSERT OR REPLACE INTO admin_data(key,value) VALUES(?,?)",(key,"1")); conn.commit()
                msg={"tasbeeh":"📿 حان وقت ورد السبحة اليومي. افتح نور وأكمل ذكرك.","morning":"🌅 حان وقت أذكار الصباح.","evening":"🌇 حان وقت أذكار المساء."}[kind]
                try: await context.bot.send_message(row["user_id"],msg,reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("فتح نور",callback_data="menu:tasbeeh")]]))
                except Exception: pass


# ==================== المسابقة ولوحة الشرف ====================
def load_questions():
    with open(QUESTIONS_FILE, "r", encoding="utf-8") as file:
        questions = json.load(file)
    if not isinstance(questions, list) or len(questions) < 30:
        raise ValueError("يجب أن يحتوي ملف الأسئلة على 30 سؤالًا على الأقل")
    return questions


async def start_quiz(query, context):
    questions = load_questions()
    question = random.choice(questions)
    context.user_data["quiz_question"] = question
    buttons = [[InlineKeyboardButton(option, callback_data=f"answer:{question['id']}:{i}")]
               for i, option in enumerate(question["options"])]
    buttons.append([back_button()])
    await edit_screen(query, f"🎮 المسابقة الإسلامية\n\n{question['question']}", InlineKeyboardMarkup(buttons))


async def leaderboard_text():
    rows = leaderboard()
    if not rows:
        return "🏆 لوحة الشرف\n\nلا توجد نقاط مسجلة بعد."
    lines = ["🏆 أفضل 10 متسابقين\n"]
    for i, row in enumerate(rows, 1):
        lines.append(f"{i}. {row['first_name'] or 'مستخدم'} — {row['points']} نقطة")
    return "\n".join(lines)


def random_dhikr_text():
    return random.choice([text for _, text in DEFAULT_DHIKR])


# ==================== لوحة الأدمن ====================
async def admin_command(update, context):
    await admin_panel_extra.command(update, context, ADMIN_IDS)


async def begin_admin_action(query, context, action):
    if query.from_user.id not in ADMIN_IDS:
        await query.answer("هذا القسم خاص بالإدارة.", show_alert=True)
        return
    context.user_data["admin_action"] = action
    label = "رسالة الإذاعة" if action == "broadcast" else "منشور القناة"
    await edit_screen(query, f"✍️ أرسل الآن نص {label}.\nللإلغاء استخدم /cancel", InlineKeyboardMarkup([[back_button()]]))


async def admin_message(update, context):
    action = context.user_data.get("admin_action")
    if not action or update.effective_user.id not in ADMIN_IDS:
        return False
    message = update.message.text or update.message.caption or ""
    context.user_data.pop("admin_action", None)
    if action == "publish":
        try:
            await context.bot.send_message(chat_id=CHANNEL_ID, text=message)
            await update.message.reply_text("تم نشر الرسالة في القناة.")
        except Exception:
            await update.message.reply_text("تعذر النشر. راجع CHANNEL_ID وصلاحيات البوت.")
        return True
    sent = failed = 0
    for target in all_user_ids():
        try:
            await context.bot.send_message(chat_id=target, text=message)
            sent += 1
        except Exception:
            failed += 1
        await asyncio.sleep(0.05)
    await update.message.reply_text(f"📢 انتهت الإذاعة\nوصلت: {sent}\nفشلت: {failed}")
    return True


# ==================== التنقل بين الشاشات ====================
async def go_back(query, context, target):
    # الرجوع يلغي أي انتظار إدخال مرتبط بالشاشة السابقة.
    context.user_data.pop("admin_action", None)
    context.user_data.pop("awaiting_custom_dhikr", None)
    context.user_data.pop("awaiting_reciter_search", None)
    if target == "home":
        await edit_screen(query, home_text(), main_keyboard())
    elif target == "quran":
        await show_surah_list(query, 0)
    elif target == "reciters":
        items = context.user_data.get("reciters_all")
        await show_reciters(query, context, 0, items)
    elif target == "audio_surahs":
        reciter = context.user_data.get("selected_reciter")
        if reciter:
            await show_reciter_surahs(query, context, context.user_data.get("selected_reciter_index", 0), 0)
        else:
            await show_reciters(query, context)
    elif target == "dhikr_list":
        await show_dhikr_list(query, query.from_user.id)
    elif target == "azkar":
        await show_azkar_menu(query)
    elif target == "settings":
        await show_settings(query, query.from_user.id)
    elif target == "wird":
        await show_wird(query, query.from_user.id)
    else:
        await edit_screen(query, home_text(), main_keyboard())


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    data = query.data or ""
    user_id = query.from_user.id
    admin_panel.track_user(query.from_user)
    settings = admin_panel.load_settings()
    if await full_backup.handle_callback(query, context, ADMIN_IDS, db_connect): return
    if data.startswith("newuser:"):
        if user_id not in ADMIN_IDS: await query.answer("غير مصرح", show_alert=True); return
        try:
            _, action, target_s = data.split(":", 2); target = int(target_s)
            if action == "block":
                st = admin_panel.load_settings(); blocked = set(int(x) for x in st.get("blocked_users", [])); blocked.add(target); st["blocked_users"] = sorted(blocked); admin_panel.save_settings(st)
                await query.answer("تم حظر المستخدم")
                await query.edit_message_reply_markup(reply_markup=None)
            else:
                with db_connect() as conn: row = conn.execute("SELECT * FROM users WHERE user_id=?", (target,)).fetchone()
                await query.answer()
                await query.message.reply_text("👤 بيانات المستخدم\n" + ("\n".join(f"{k}: {row[k]}" for k in row.keys()) if row else "المستخدم غير موجود"))
        except Exception: logger.exception("خطأ زر إشعار المستخدم"); await query.answer("تعذر تنفيذ الإجراء", show_alert=True)
        return
    if user_id in [int(x) for x in settings.get("blocked_users", [])]:
        await query.answer()
        return
    if settings.get("maintenance") and user_id not in ADMIN_IDS and not data.startswith("ap:"):
        await query.answer("🛠 البوت واقف للصيانة مؤقتًا.", show_alert=True)
        return
    if await admin_panel_extra.handle_callback(query, context, ADMIN_IDS, db_connect):
        return
    if await admin_panel.handle_callback(query, context, ADMIN_IDS, db_connect, CHANNEL_ID, random_dhikr_text):
        return
    # بطاقات الأذكار متوقفة افتراضيًا وتعرض رسالة التطوير فقط.
    if data == "menu:dhikr_cards" and not settings.get("dhikr_cards_enabled", False):
        await edit_screen(query, "🚧 هذه الميزة تحت التطوير، قريبًا إن شاء الله", InlineKeyboardMarkup([[back_button()]]))
        return
    if data.startswith("card:") and not settings.get("dhikr_cards_enabled", False):
        await edit_screen(query, "🚧 هذه الميزة تحت التطوير، قريبًا إن شاء الله", InlineKeyboardMarkup([[back_button()]]))
        return
    await query.answer()

    # تمرير الأزرار الجديدة إلى ملفات الميزات المستقلة قبل المعالج القديم.
    for feature_handler in (prayer_reminders.handle, allah_names.handle, prophets_stories.handle, weekly_challenge.handle, duas.handle, zakat_calculator.handle, dhikr_cards.handle, group_khatma.handle):
        try:
            if feature_handler is prayer_reminders.handle:
                handled = await feature_handler(query, context, data)
            elif feature_handler is allah_names.handle or feature_handler is prophets_stories.handle or feature_handler is weekly_challenge.handle or feature_handler is duas.handle:
                handled = await feature_handler(query, data)
            elif feature_handler is zakat_calculator.handle:
                handled = await feature_handler(query, data, context)
            elif feature_handler is dhikr_cards.handle:
                handled = await feature_handler(query, data, context)
            elif feature_handler is group_khatma.handle:
                handled = await feature_handler(query, data, context)
            else:
                handled = False
            if handled:
                return
        except Exception as exc:
            logger.exception("تعذر تنفيذ ميزة إضافية: %s", exc)
            await edit_screen(query, "تعذر تنفيذ هذا القسم الآن. حاول مرة أخرى.", InlineKeyboardMarkup([[back_button()]]))
            return

    if data.startswith("menu:"):
        section = data.split(":", 1)[1]
        if section == "prayer":
            await show_prayer(query, user_id)
        elif section == "quran":
            await show_surah_list(query, 0)
        elif section == "audio":
            await show_reciters(query, context)
        elif section == "hadith":
            await hadith_today(query)
        elif section == "hijri":
            await hijri_date(query)
        elif section == "qibla":
            await ask_location(query)
        elif section == "tasbeeh":
            await show_dhikr_list(query, user_id)
        elif section == "azkar":
            await show_azkar_menu(query)
        elif section == "wird":
            await show_wird(query, user_id)
        elif section == "settings":
            await show_settings(query, user_id)
        elif section == "share":
            await show_share(query, user_id)
        elif section == "invite":
            try:
                me = await context.bot.get_me()
                link = f"https://t.me/{me.username}" if me.username else ""
                if link:
                    await edit_screen(query, f"🔗 شارك بوت نور مع أصدقائك\n\n{link}", InlineKeyboardMarkup([[InlineKeyboardButton("📤 مشاركة رابط البوت", url=f"https://t.me/share/url?url={link}")],[back_button()]]))
                else: await edit_screen(query, "تعذر الحصول على رابط البوت الآن.", InlineKeyboardMarkup([[back_button()]]))
            except Exception: logger.exception("تعذر إنشاء رابط المشاركة"); await edit_screen(query, "تعذر إنشاء رابط المشاركة الآن.", InlineKeyboardMarkup([[back_button()]]))
        elif section == "quiz":
            try:
                await start_quiz(query, context)
            except Exception as exc:
                logger.exception("خطأ في المسابقة: %s", exc)
                await edit_screen(query, "تعذر بدء المسابقة. تحقق من ملف questions.json بجوار bot.py.", InlineKeyboardMarkup([[back_button()]]))
        elif section == "leaderboard":
            await edit_screen(query, await leaderboard_text(), InlineKeyboardMarkup([[back_button()]]))
        elif section == "tasbeeh_leaders":
            await show_tasbeeh_leaderboard(query)
        elif section == "about":
            await edit_screen(query, "✨ نور | NOOR BOT\nبوت إسلامي يضم مواقيت الصلاة والقرآن والاستماع والأحاديث والسبحة والمسابقة.\n\n👨‍💻 المطور: @elite_fx_editor", InlineKeyboardMarkup([[back_button()]]))

    elif data.startswith("back:"):
        await go_back(query, context, data.split(":", 1)[1])
    elif data == "prayer:change":
        await edit_screen(query, "🕌 اختر مدينتك:", city_keyboard())
    elif data.startswith("city:"):
        city = data.split(":", 1)[1]
        if city not in CITIES:
            await edit_screen(query, "المدينة غير معروفة.", InlineKeyboardMarkup([[back_button()]]))
        else:
            save_city(user_id, city)
            await send_prayer_times(query, city)

    elif data.startswith("qpage:"):
        await show_surah_list(query, int(data.split(":")[1]))
    elif data.startswith("surah:"):
        number = int(data.split(":")[1])
        if 1 <= number <= 114:
            await send_surah(query, number)
    elif data == "daily_ayah":
        await daily_ayah(query)
    elif data == "daily_dhikr_toggle":
        try:
            with db_connect() as conn:
                row=conn.execute("SELECT enabled FROM daily_dhikr_subscriptions WHERE user_id=?",(user_id,)).fetchone()
                enabled = 0 if row and row[0] else 1
                conn.execute("INSERT INTO daily_dhikr_subscriptions(user_id,enabled) VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET enabled=excluded.enabled",(user_id,enabled)); conn.commit()
            await edit_screen(query, "🌿 تم تفعيل إرسال ذكر اليوم يوميًا." if enabled else "🔕 تم إيقاف إرسال ذكر اليوم.", show_settings_keyboard(user_id))
        except Exception: logger.exception("تعذر تغيير اشتراك ذكر اليوم"); await query.answer("تعذر تحديث الإعداد",show_alert=True)

    elif data == "reciter_favorites":
        try:
            with db_connect() as conn: favs = conn.execute("SELECT * FROM audio_favorites WHERE user_id=? ORDER BY reciter_name", (user_id,)).fetchall()
            items = [{"id":r["reciter_id"],"name":r["reciter_name"],"server":r["server"],"surahs":json.loads(r["surahs"])} for r in favs]
            context.user_data["reciters_shown"] = items
            if items: await edit_screen(query, "⭐ القراء المفضلون", reciter_page_keyboard(items, 0, user_id))
            else: await edit_screen(query, "لا توجد قراء في المفضلة بعد.", InlineKeyboardMarkup([[back_button("reciters")]]))
        except Exception: logger.exception("تعذر تحميل المفضلة"); await edit_screen(query, "تعذر تحميل المفضلة.", InlineKeyboardMarkup([[back_button("reciters")]]))
    elif data == "reciter_fav_toggle":
        rec = context.user_data.get("selected_reciter")
        if rec:
            try:
                with db_connect() as conn:
                    found = conn.execute("SELECT 1 FROM audio_favorites WHERE user_id=? AND reciter_id=?", (user_id, str(rec.get("id","")))).fetchone()
                    if found: conn.execute("DELETE FROM audio_favorites WHERE user_id=? AND reciter_id=?", (user_id, str(rec.get("id","")))); note="تمت إزالة القارئ من المفضلة."
                    else: conn.execute("INSERT OR IGNORE INTO audio_favorites VALUES(?,?,?,?,?)", (user_id, str(rec.get("id","")), rec["name"], rec["server"], json.dumps(rec["surahs"]))); note="⭐ تمت إضافة القارئ للمفضلة."
                    conn.commit()
                await query.answer(note, show_alert=True)
            except Exception: logger.exception("تعذر تعديل المفضلة"); await query.answer("تعذر تحديث المفضلة", show_alert=True)
    elif data == "audio_last":
        try:
            with db_connect() as conn: row = conn.execute("SELECT * FROM audio_user_state WHERE user_id=?", (user_id,)).fetchone()
            if not row: await edit_screen(query, "لم تستمع إلى سورة من قبل.", InlineKeyboardMarkup([[back_button("reciters")]]))
            else:
                rec = {"id":row["reciter_id"],"name":row["reciter_name"],"server":row["server"],"surahs":list(range(1,115))}
                context.user_data["selected_reciter"] = rec
                await send_audio(query, context, int(row["last_surah"]))
        except Exception: logger.exception("تعذر تشغيل آخر سورة"); await edit_screen(query, "تعذر استعادة آخر سورة.", InlineKeyboardMarkup([[back_button("reciters")]]))
    elif data == "reciter_all":
        await show_reciters(query, context, 0, context.user_data.get("reciters_all"))
    elif data.startswith("recpage:"):
        page = int(data.split(":")[1])
        items = context.user_data.get("reciters_shown") or context.user_data.get("reciters_all") or []
        pages = max(1, math.ceil(len(items) / PAGE_SIZE_RECITERS))
        page = max(0, min(page, pages - 1))
        context.user_data["reciter_page"] = page
        await edit_screen(query, f"🎧 اختر القارئ\nعدد النتائج: {len(items)}\nالصفحة {page+1} من {pages}", reciter_page_keyboard(items, page))
    elif data == "reciter_search":
        context.user_data["awaiting_reciter_search"] = True
        await edit_screen(query, "🔎 اكتب اسم القارئ الذي تبحث عنه في رسالة منفصلة.", InlineKeyboardMarkup([[back_button("reciters")]]))
    elif data.startswith("reciter:"):
        index = int(data.split(":")[1])
        context.user_data["selected_reciter_index"] = index
        await show_reciter_surahs(query, context, index, 0)
    elif data.startswith("apage:"):
        reciter = context.user_data.get("selected_reciter")
        if reciter:
            page = int(data.split(":")[1])
            pages = max(1, math.ceil(114 / PAGE_SIZE_AUDIO_SURAHS))
            page = max(0, min(page, pages - 1))
            await edit_screen(query, f"🎧 القارئ: {reciter['name']}\nاختر سورة من سور القرآن (114 سورة)\nالصفحة {page+1} من {pages}", audio_surah_keyboard(reciter, page))
    elif data.startswith("audio:"):
        await send_audio(query, context, int(data.split(":")[1]))

    elif data.startswith("dhikr:"):
        await show_dhikr_detail(query, user_id, data.split(":", 1)[1])
    elif data.startswith("dhadd:"):
        key = data.split(":", 1)[1]
        increment_dhikr(user_id, key)
        await show_dhikr_detail(query, user_id, key)
    elif data.startswith("dhreset:"):
        key = data.split(":", 1)[1]
        reset_dhikr(user_id, key)
        await show_dhikr_detail(query, user_id, key, "🔄 تم تصفير عداد هذا الذكر.")
    elif data.startswith("dhgoal:"):
        _, key, goal = data.split(":")
        set_dhikr_goal(user_id, key, int(goal))
        await show_dhikr_detail(query, user_id, key, "🎯 تم تحديث الهدف.")
    elif data == "dhikr_add_custom":
        context.user_data["input_action"] = "custom_dhikr"
        context.user_data["input_message"] = (query.message.chat_id, query.message.message_id)
        await edit_screen(query, "✍️ اكتب الذكر الخاص بك (حتى 100 حرف).", InlineKeyboardMarkup([[back_button("dhikr_list")]]))

    elif data.startswith("ts:"):
        parts = data.split(":")
        action = parts[1]
        if action == "stats":
            await show_tasbeeh_stats(query, user_id)
        elif action == "add":
            key = parts[2]
            row = get_dhikr(user_id, key)
            if row:
                before = row["count"]
                increment_dhikr(user_id, key)
                now = datetime.now().isoformat(timespec="seconds")
                with db_connect() as conn:
                    conn.execute("INSERT INTO tasbeeh_events(user_id,dhikr_key,created_at) VALUES(?,?,?)", (user_id,key,now))
                    goal = row["goal"] or 0
                    if goal and before < goal <= before + 1:
                        conn.execute("INSERT INTO tasbeeh_sessions(user_id,dhikr_key,completed_at) VALUES(?,?,?)", (user_id,key,now))
                    conn.commit()
                # حماية من التحديث المتكرر: تسجيل كل ضغطة فورًا، وتحديث الشاشة مرة كل ثانية.
                last = context.user_data.get("last_tasbeeh_edit", 0)
                if time.monotonic() - last >= 1.0:
                    context.user_data["last_tasbeeh_edit"] = time.monotonic()
                    notice = "🎉 ما شاء الله! اكتمل الهدف، أحسنت." if goal and before < goal <= before+1 else ""
                    await show_dhikr_detail(query, user_id, key, notice)
                else:
                    await query.answer("تم تسجيل التسبيحة 📿")
                    context.user_data["pending_tasbeeh"] = {"chat_id": query.message.chat_id, "message_id": query.message.message_id, "key": key, "user_id": user_id}
                    if context.job_queue and not context.job_queue.get_jobs_by_name(f"ts-refresh-{user_id}"):
                        context.job_queue.run_once(refresh_tasbeeh_job, 1.0, data={"user_id":user_id,"chat_id":query.message.chat_id,"message_id":query.message.message_id,"key":key}, name=f"ts-refresh-{user_id}")
        elif action == "goal":
            key, goal = parts[2], int(parts[3])
            set_dhikr_goal(user_id, key, goal)
            await show_dhikr_detail(query, user_id, key, "🎯 تم تحديث الهدف.")
        elif action == "adjust":
            key, delta = parts[2], int(parts[3])
            row = get_dhikr(user_id,key)
            if row:
                current = row["goal"] or 33
                set_dhikr_goal(user_id,key,max(33,min(100,current+int(delta))))
                await show_dhikr_detail(query,user_id,key,"تم تعديل الهدف.")
        elif action == "undo":
            key=parts[2]
            with db_connect() as conn:
                conn.execute("UPDATE dhikr_counters SET count=MAX(0,count-1) WHERE user_id=? AND dhikr_key=?",(user_id,key))
                conn.execute("UPDATE users SET tasbeeh=MAX(0,tasbeeh-1) WHERE user_id=?",(user_id,))
                conn.execute("DELETE FROM tasbeeh_events WHERE id=(SELECT id FROM tasbeeh_events WHERE user_id=? AND dhikr_key=? ORDER BY id DESC LIMIT 1)",(user_id,key))
                conn.commit()
            await show_dhikr_detail(query,user_id,key,"↩️ تم التراجع عن آخر تسبيحة.")
        elif action == "reset":
            key=parts[2]
            reset_dhikr(user_id,key)
            await show_dhikr_detail(query,user_id,key,"🔄 تم تصفير العداد.")

    elif data.startswith("az:"):
        parts=data.split(":")
        if parts[1] == "period": await show_azkar_period(query,parts[2],user_id)
        elif parts[1] == "add":
            period,key=parts[2],parts[3]
            with db_connect() as conn:
                conn.execute("UPDATE azkar_progress SET count=count+1 WHERE user_id=? AND period=? AND dhikr_key=?",(user_id,period,key)); conn.commit()
            await show_azkar_period(query,period,user_id)
        elif parts[1] == "reset":
            period,key=parts[2],parts[3]
            with db_connect() as conn:
                conn.execute("UPDATE azkar_progress SET count=0 WHERE user_id=? AND period=? AND dhikr_key=?",(user_id,period,key)); conn.commit()
            await show_azkar_period(query,period,user_id)

    elif data.startswith("wird:"):
        action=data.split(":")[1]
        if action=="done":
            with db_connect() as conn:
                conn.execute("INSERT INTO daily_wird(user_id,pages,completed_date) VALUES(?,2,?) ON CONFLICT(user_id) DO UPDATE SET completed_date=excluded.completed_date",(user_id,date.today().isoformat())); conn.commit()
            await show_wird(query,user_id,"🌟 تقبل الله وردك!")
        elif action=="pages":
            context.user_data["input_action"]="wird_pages"; context.user_data["input_message"]=(query.message.chat_id,query.message.message_id)
            await edit_screen(query,"📄 أرسل عدد الصفحات اليومي (من 1 إلى 100).",InlineKeyboardMarkup([[back_button("wird")]]))

    elif data.startswith("settings:"):
        kind=data.split(":",1)[1]
        if kind == "off":
            with db_connect() as conn:
                conn.execute("UPDATE user_settings SET enabled=0,tasbeeh_reminder=NULL,morning_reminder=NULL,evening_reminder=NULL WHERE user_id=?",(user_id,)); conn.commit()
            await show_settings(query,user_id)
            return
        context.user_data["input_action"]="reminder_"+kind; context.user_data["input_message"]=(query.message.chat_id,query.message.message_id)
        await edit_screen(query,"⏰ أرسل وقت التذكير بصيغة 08:30، أو اكتب إيقاف لإلغاء التذكير.",InlineKeyboardMarkup([[back_button("settings")]]))

    elif data.startswith("answer:"):
        _, question_id, answer_index = data.split(":")
        question = context.user_data.get("quiz_question")
        if not question or str(question.get("id")) != question_id:
            await edit_screen(query, "انتهى السؤال. ابدأ المسابقة من جديد.", InlineKeyboardMarkup([[back_button()]]))
            return
        if question_id in context.user_data.get("answered_questions", []):
            await edit_screen(query, "لقد أجبت عن هذا السؤال بالفعل.", InlineKeyboardMarkup([[back_button()]]))
            return
        context.user_data.setdefault("answered_questions", []).append(question_id)
        if int(answer_index) == int(question["correct"]):
            add_points(user_id, 1)
            result = f"✅ إجابة صحيحة! حصلت على نقطة.\nمجموع نقاطك: {get_points(user_id)}"
        else:
            correct = question["options"][int(question["correct"])]
            result = f"❌ ليست الإجابة الصحيحة.\nالإجابة الصحيحة: {correct}"
        await edit_screen(query, result, InlineKeyboardMarkup([[InlineKeyboardButton("🔁 سؤال جديد", callback_data="menu:quiz")], [back_button()]]))

    elif data.startswith("admin:"):
        action = data.split(":", 1)[1]
        if action in ("broadcast", "publish"):
            await begin_admin_action(query, context, action)
    else:
        await query.answer("هذا الخيار غير معروف.", show_alert=True)


# ==================== استقبال النصوص والأوامر ====================
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.pop("admin_action", None)
    context.user_data.pop("ap_wait", None)
    context.user_data.pop("ap_broadcast_source", None)
    context.user_data.pop("awaiting_custom_dhikr", None)
    context.user_data.pop("awaiting_reciter_search", None)
    await update.effective_message.reply_text("تم إلغاء العملية.", reply_markup=main_keyboard())


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.effective_user:
        return
    settings = admin_panel.load_settings()
    uid = update.effective_user.id
    if uid in [int(x) for x in settings.get("blocked_users", [])]:
        return
    if settings.get("maintenance") and uid not in ADMIN_IDS:
        await update.message.reply_text("🛠 البوت واقف للصيانة مؤقتًا. حاول مرة أخرى لاحقًا.")
        return
    register_user(update.effective_user)
    if await admin_panel_extra.handle_message(update, context, ADMIN_IDS):
        return
    if await admin_panel.handle_message(update, context, ADMIN_IDS, context.bot, db_connect):
        return
    text = (update.message.text or "").strip()
    # استقبال مدخلات الحاسبة والبطاقات قبل معالج النصوص العام.
    if await zakat_calculator.handle_text(update, context):
        return
    if await dhikr_cards.handle_text(update, context):
        return
    input_action = context.user_data.pop("input_action", None)
    if input_action:
        target = context.user_data.pop("input_message", None)
        response = ""; keyboard = main_keyboard()
        if input_action == "wird_pages":
            try:
                pages = int(text)
                if not 1 <= pages <= 100: raise ValueError
                with db_connect() as conn:
                    conn.execute("INSERT INTO daily_wird(user_id,pages) VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET pages=excluded.pages",(update.effective_user.id,pages)); conn.commit()
                response = f"✅ تم ضبط وردك اليومي على {pages} صفحة."; keyboard=InlineKeyboardMarkup([[InlineKeyboardButton("📅 عرض الورد",callback_data="menu:wird")],[back_button()]])
            except ValueError:
                response="أرسل رقمًا صحيحًا من 1 إلى 100."; context.user_data["input_action"]="wird_pages"; context.user_data["input_message"]=target
        elif input_action.startswith("reminder_"):
            kind=input_action.replace("reminder_","")
            if text.strip()=="إيقاف":
                save_reminder(update.effective_user.id,kind,None); response="🔕 تم إيقاف التذكير."
            elif len(text)==5 and text[2]==":" and text[:2].isdigit() and text[3:].isdigit() and int(text[:2])<24 and int(text[3:])<60:
                save_reminder(update.effective_user.id,kind,text); response=f"✅ تم ضبط التذكير يوميًا الساعة {text}."
            else:
                response="صيغة الوقت غير صحيحة. أرسل الوقت مثل 08:30 أو إيقاف."; context.user_data["input_action"]=input_action; context.user_data["input_message"]=target
            keyboard=InlineKeyboardMarkup([[InlineKeyboardButton("⚙️ إعداداتي",callback_data="menu:settings")],[back_button()]])
        elif input_action == "custom_dhikr":
            if not text or len(text)>100:
                response="الذكر لا بد أن يكون من 1 إلى 100 حرف."; context.user_data["input_action"]="custom_dhikr"; context.user_data["input_message"]=target
            else:
                add_custom_dhikr(update.effective_user.id,text); response="✅ تمت إضافة الذكر الخاص."; keyboard=dhikr_list_keyboard(update.effective_user.id)
        if target:
            try: await context.bot.edit_message_text(chat_id=target[0],message_id=target[1],text=response,reply_markup=keyboard)
            except Exception: await update.message.reply_text(response,reply_markup=keyboard)
        else: await update.message.reply_text(response,reply_markup=keyboard)
        return
    if await admin_message(update, context):
        return
    if context.user_data.pop("awaiting_custom_dhikr", False):
        if not text or len(text) > 100:
            context.user_data["awaiting_custom_dhikr"] = True
            await update.message.reply_text("الذكر يجب ألا يكون فارغًا وألا يتجاوز 100 حرف. أرسله مرة أخرى.")
            return
        add_custom_dhikr(update.effective_user.id, text)
        await update.message.reply_text("✅ تمت إضافة الذكر الخاص إلى قائمتك.", reply_markup=dhikr_list_keyboard(update.effective_user.id))
        return

    if context.user_data.pop("awaiting_reciter_search", False):
        items = context.user_data.get("reciters_all") or []
        matches = [item for item in items if text.casefold() in item["name"].casefold()]
        if not matches:
            context.user_data["awaiting_reciter_search"] = True
            await update.message.reply_text("لم أجد قارئًا بهذا الاسم. جرّب اسمًا آخر أو /cancel للإلغاء.")
            return
        context.user_data["reciters_shown"] = matches
        pages = math.ceil(len(matches) / PAGE_SIZE_RECITERS)
        await update.message.reply_text(f"🔎 نتائج البحث: {len(matches)} قارئ", reply_markup=reciter_page_keyboard(matches, 0))
        return

    await update.message.reply_text("استخدم أزرار القائمة داخل الرسالة لاختيار القسم.", reply_markup=main_keyboard())


async def handle_admin_photo(update, context):
    uid = update.effective_user.id if update.effective_user else 0
    settings = admin_panel.load_settings()
    if uid in [int(x) for x in settings.get("blocked_users", [])]:
        return
    if settings.get("maintenance") and uid not in ADMIN_IDS:
        await update.message.reply_text("🛠 البوت واقف للصيانة مؤقتًا. حاول مرة أخرى لاحقًا.")
        return
    if await admin_panel_extra.handle_message(update, context, ADMIN_IDS):
        return
    if await admin_panel.handle_message(update, context, ADMIN_IDS, context.bot, db_connect):
        return


async def restore_admin_backup(update, context):
    if await full_backup.document_handler(update, context, ADMIN_IDS, db_connect): return
    await admin_panel_extra.restore_document(update, context, ADMIN_IDS)



async def chat_member_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """تسجيل حظر البوت وعودة المستخدم وإبلاغ الإدارة."""
    try:
        cm = update.my_chat_member
        if not cm or cm.chat.type != "private": return
        uid = cm.chat.id; old = cm.old_chat_member.status; new = cm.new_chat_member.status
        blocked_now = new in ("kicked", "left") and old not in ("kicked", "left")
        returned = old in ("kicked", "left") and new in ("member", "restricted")
        if not (blocked_now or returned): return
        with db_connect() as conn:
            row = conn.execute("SELECT first_name,username,joined_at FROM users WHERE user_id=?", (uid,)).fetchone()
            if blocked_now:
                conn.execute("INSERT INTO user_presence(user_id,blocked_at,status) VALUES(?,?,?) ON CONFLICT(user_id) DO UPDATE SET blocked_at=excluded.blocked_at,status='blocked'", (uid, datetime.now().isoformat(timespec='seconds'), 'blocked'))
            else:
                conn.execute("UPDATE user_presence SET status='active' WHERE user_id=?", (uid,))
            conn.commit()
        if not row: return
        joined = row['joined_at'] or datetime.now().isoformat()
        try: duration = str(datetime.now() - datetime.fromisoformat(joined)).split('.')[0]
        except Exception: duration = "غير معروف"
        total = user_count()
        msg = (f"🚨 المستخدم حظر البوت\n👤 {row['first_name'] or 'بدون اسم'}\n🔗 @{row['username'] or 'لا يوجد'}\n🆔 {uid}\n⏳ مدة الاستخدام: {duration}\n👥 الإجمالي: {total}" if blocked_now else f"✅ المستخدم رجع تاني\n👤 {row['first_name'] or 'بدون اسم'}\n🔗 @{row['username'] or 'لا يوجد'}\n🆔 {uid}\n👥 الإجمالي: {total}")
        for admin in ADMIN_IDS:
            try: await context.bot.send_message(chat_id=admin, text=msg)
            except Exception: logger.exception("تعذر إرسال إشعار حالة المستخدم")
    except Exception: logger.exception("خطأ في معالج my_chat_member")

async def admin_publish_job(context):
    await admin_panel.auto_publish_tick(context, CHANNEL_ID, random_dhikr_text)


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    admin_panel_extra.record_error(context.error)
    logger.exception("حدث خطأ أثناء معالجة تحديث: %s", context.error)
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text("حدث خطأ غير متوقع. حاول مرة أخرى بعد قليل.", reply_markup=main_keyboard())
        except Exception:
            pass


async def daily_dhikr_tick(context):
    try:
        with db_connect() as conn: users=[r[0] for r in conn.execute("SELECT user_id FROM daily_dhikr_subscriptions WHERE enabled=1")]
        today=date.today().isoformat()
        with db_connect() as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS daily_dhikr_sent(user_id INTEGER, sent_date TEXT, PRIMARY KEY(user_id,sent_date))")
            sent={r[0] for r in conn.execute("SELECT user_id FROM daily_dhikr_sent WHERE sent_date=?",(today,))}
        text="🌿 ذكر اليوم\n\n"+random_dhikr_text()+"\n\nاللهم أعنّا على ذكرك وشكرك وحسن عبادتك."
        for uid in users:
            if uid in sent: continue
            try:
                await context.bot.send_message(chat_id=uid,text=text)
                with db_connect() as conn: conn.execute("INSERT OR IGNORE INTO daily_dhikr_sent(user_id,sent_date) VALUES(?,?)",(uid,today)); conn.commit()
            except Exception: logger.exception("تعذر إرسال ذكر اليوم للمستخدم %s",uid)
    except Exception: logger.exception("خطأ مهمة ذكر اليوم")


async def full_daily_backup_job(context):
    try: await full_backup.send_backup(context.bot, ADMIN_IDS, db_connect, "💾 النسخة الاحتياطية الكاملة اليومية")
    except Exception: logger.exception("فشل النسخ الاحتياطي اليومي الكامل")

async def prayer_reminder_job(context):
    await prayer_reminders.tick(context.bot)


async def allah_name_job(context):
    await allah_names.tick(context.bot)


async def group_khatma_job(context):
    await group_khatma.completion_job(context.bot)


def main():
    if BOT_TOKEN == "ضع_توكن_البوت_هنا" or not BOT_TOKEN.strip():
        raise SystemExit("ضع توكن البوت في المتغير BOT_TOKEN أعلى ملف bot.py")
    init_db()
    admin_panel.init_db(db_connect)
    # إنشاء جداول الإضافات فقط، دون المساس بالجداول القديمة.
    prayer_reminders.init_db()
    allah_names.init_db()
    weekly_challenge.init_db()
    duas.init_db()
    group_khatma.init_db()
    if not os.path.exists(QUESTIONS_FILE):
        raise SystemExit("ملف questions.json غير موجود بجوار bot.py")
    load_questions()

    app = Application.builder().token(BOT_TOKEN).build()
    app.bot_data["admin_ids"] = list(ADMIN_IDS)
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_command))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CommandHandler("broadcast", broadcast_start))
    app.add_handler(CommandHandler("publish", publish_start))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(ChatMemberHandler(chat_member_status, ChatMemberHandler.MY_CHAT_MEMBER))
    app.add_handler(MessageHandler(filters.Document.ALL, restore_admin_backup))
    app.add_handler(MessageHandler(filters.PHOTO, handle_admin_photo))
    app.add_handler(MessageHandler(filters.LOCATION, receive_location))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_error_handler(error_handler)
    if app.job_queue:
        app.job_queue.run_repeating(reminder_tick, interval=15, first=5, name="noor-reminders")
        app.job_queue.run_repeating(prayer_reminder_job, interval=60, first=10, name="prayer-reminder-check")
        app.job_queue.run_repeating(allah_name_job, interval=300, first=20, name="allah-name-daily")
        app.job_queue.run_repeating(group_khatma_job, interval=60, first=30, name="group-khatma-completion")
        app.job_queue.run_repeating(admin_publish_job, interval=60, first=45, name="admin-auto-publish")
        app.job_queue.run_repeating(full_daily_backup_job, interval=86400, first=86400, name="noor-full-daily-backup")
        app.job_queue.run_daily(daily_dhikr_tick, time=datetime.strptime("09:00", "%H:%M").time().replace(tzinfo=ZoneInfo("Africa/Cairo")), name="noor-daily-dhikr")
    else:
        logger.warning("التذكيرات تحتاج تثبيت python-telegram-bot[job-queue].")
    logger.info("تم تشغيل نور | NOOR BOT")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


async def begin_admin_action_from_command(update, context, action):
    if update.effective_user.id not in ADMIN_IDS:
        return
    context.user_data["admin_action"] = action
    label = "رسالة الإذاعة" if action == "broadcast" else "منشور القناة"
    await update.effective_message.reply_text(f"✍️ أرسل الآن نص {label}.\nللإلغاء استخدم /cancel", reply_markup=InlineKeyboardMarkup([[back_button()]]))


async def broadcast_start(update, context):
    await begin_admin_action_from_command(update, context, "broadcast")


async def publish_start(update, context):
    await begin_admin_action_from_command(update, context, "publish")


if __name__ == "__main__":
    main()
