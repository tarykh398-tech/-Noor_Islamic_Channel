# -*- coding: utf-8 -*-
# بوت نور الإسلامي | تحديث شامل للأزرار الداخلية والقرآن والاستماع والسبحة
# متوافق مع python-telegram-bot 20+

import os
import json
import math
import random
import sqlite3
import logging
import time
from datetime import date, datetime

import httpx
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.error import BadRequest
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ContextTypes, filters
)

# ==================== الإعدادات الأساسية ====================
BOT_TOKEN = "9080205912:AAFtA01c5R1kd2CApj6YafH_ueDr8DsJAgk"
ADMIN_ID = 123456789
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
        conn.commit()


def register_user(user):
    with db_connect() as conn:
        conn.execute("""INSERT INTO users (user_id, first_name, username, joined_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
            first_name=excluded.first_name, username=excluded.username""",
            (user.id, user.first_name or "", user.username or "", datetime.now().isoformat(timespec="seconds")))
        conn.commit()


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
        [InlineKeyboardButton("🏆 لوحة الشرف", callback_data="menu:leaderboard"), InlineKeyboardButton("ℹ️ حول البوت", callback_data="menu:about")]
    ]
    return InlineKeyboardMarkup(rows)


def home_text():
    return ("✨ أهلاً بك في نور | NOOR BOT\n\n"
            "🤍 رفيقك للقرآن والذكر والمعرفة الإسلامية.\n"
            "اختر القسم الذي تريد من الأزرار بالأسفل.")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    register_user(update.effective_user)
    context.user_data.clear()
    await update.effective_message.reply_text(home_text(), reply_markup=main_keyboard())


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


def reciter_page_keyboard(items, page):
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
    available = reciter["surahs"]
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
    rows.append([back_button("reciters")])
    return InlineKeyboardMarkup(rows)


async def show_reciter_surahs(query, context, index, page=0):
    items = context.user_data.get("reciters_shown") or context.user_data.get("reciters_all") or []
    if index < 0 or index >= len(items):
        await edit_screen(query, "القارئ غير متاح. افتح قائمة القراء من جديد.", InlineKeyboardMarkup([[back_button("reciters")]]))
        return
    reciter = items[index]
    context.user_data["selected_reciter"] = reciter
    pages = max(1, math.ceil(len(reciter["surahs"]) / PAGE_SIZE_AUDIO_SURAHS))
    page = max(0, min(page, pages - 1))
    await edit_screen(query, f"🎧 القارئ: {reciter['name']}\nاختر سورة متاحة ({len(reciter['surahs'])} سورة)\nالصفحة {page+1} من {pages}",
                      audio_surah_keyboard(reciter, page))


async def send_audio(query, context, surah_number):
    reciter = context.user_data.get("selected_reciter")
    if not reciter or surah_number not in reciter.get("surahs", []):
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


def dhikr_detail_keyboard(key):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📿 تسبيح +1", callback_data=f"dhadd:{key}"), InlineKeyboardButton("🔄 تصفير", callback_data=f"dhreset:{key}")],
        [InlineKeyboardButton("🎯 الهدف: بدون", callback_data=f"dhgoal:{key}:0"), InlineKeyboardButton("33", callback_data=f"dhgoal:{key}:33"), InlineKeyboardButton("100", callback_data=f"dhgoal:{key}:100")],
        [back_button("dhikr_list")]
    ])


async def show_dhikr_detail(query, user_id, key, notice=""):
    row = get_dhikr(user_id, key)
    if not row:
        await show_dhikr_list(query, user_id)
        return
    goal = row["goal"] or 0
    goal_text = str(goal) if goal else "بدون هدف"
    text = f"📿 {row['dhikr_text']}\n\nالعداد: {row['count']}\nالهدف: {goal_text}"
    if goal and row["count"] >= goal:
        text += "\n\n🎉 أحسنت! وصلت إلى هدفك."
    if notice:
        text = notice + "\n\n" + text
    await edit_screen(query, text, dhikr_detail_keyboard(key))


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


# ==================== لوحة الأدمن ====================
async def admin_command(update, context):
    if update.effective_user.id != ADMIN_ID:
        return
    await update.effective_message.reply_text(
        f"🛠 لوحة الأدمن\n\nعدد المستخدمين: {user_count()}\n\nاختر العملية:",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("📢 إذاعة رسالة", callback_data="admin:broadcast")],
            [InlineKeyboardButton("📣 نشر في القناة", callback_data="admin:publish")],
            [back_button()]
        ])
    )


async def begin_admin_action(query, context, action):
    if query.from_user.id != ADMIN_ID:
        await query.answer("هذا القسم خاص بالمطور.", show_alert=True)
        return
    context.user_data["admin_action"] = action
    label = "رسالة الإذاعة" if action == "broadcast" else "منشور القناة"
    await edit_screen(query, f"✍️ أرسل الآن نص {label}.\nللإلغاء استخدم /cancel", InlineKeyboardMarkup([[back_button()]]))


async def admin_message(update, context):
    action = context.user_data.get("admin_action")
    if not action or update.effective_user.id != ADMIN_ID:
        return False
    message = update.message.text or ""
    context.user_data.pop("admin_action", None)
    if action == "publish":
        try:
            await context.bot.send_message(chat_id=CHANNEL_ID, text=message)
            await update.message.reply_text("✅ تم إرسال المنشور إلى القناة.", reply_markup=main_keyboard())
        except Exception as exc:
            logger.warning("فشل النشر في القناة: %s", exc)
            await update.message.reply_text("تعذر النشر. تأكد أن البوت مشرف في القناة وأن CHANNEL_ID صحيح.", reply_markup=main_keyboard())
        return True
    sent, failed = 0, 0
    for user_id in all_user_ids():
        try:
            await context.bot.send_message(chat_id=user_id, text=message)
            sent += 1
        except Exception as exc:
            logger.info("تعذر إرسال الإذاعة إلى %s: %s", user_id, exc)
            failed += 1
    await update.message.reply_text(f"📢 انتهت الإذاعة.\nتم الإرسال: {sent}\nتعذر الإرسال: {failed}", reply_markup=main_keyboard())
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
    else:
        await edit_screen(query, home_text(), main_keyboard())


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data or ""
    user_id = query.from_user.id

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
        elif section == "quiz":
            try:
                await start_quiz(query, context)
            except Exception as exc:
                logger.exception("خطأ في المسابقة: %s", exc)
                await edit_screen(query, "تعذر بدء المسابقة. تحقق من ملف questions.json بجوار bot.py.", InlineKeyboardMarkup([[back_button()]]))
        elif section == "leaderboard":
            await edit_screen(query, await leaderboard_text(), InlineKeyboardMarkup([[back_button()]]))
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
            pages = max(1, math.ceil(len(reciter["surahs"]) / PAGE_SIZE_AUDIO_SURAHS))
            page = max(0, min(page, pages - 1))
            await edit_screen(query, f"🎧 القارئ: {reciter['name']}\nاختر سورة متاحة\nالصفحة {page+1} من {pages}", audio_surah_keyboard(reciter, page))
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
        context.user_data["awaiting_custom_dhikr"] = True
        await edit_screen(query, "✍️ اكتب الذكر الخاص بك في رسالة منفصلة (حتى 100 حرف).", InlineKeyboardMarkup([[back_button("dhikr_list")]]))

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
    context.user_data.pop("awaiting_custom_dhikr", None)
    context.user_data.pop("awaiting_reciter_search", None)
    await update.effective_message.reply_text("تم إلغاء العملية.", reply_markup=main_keyboard())


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.effective_user:
        return
    register_user(update.effective_user)
    if await admin_message(update, context):
        return

    text = (update.message.text or "").strip()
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


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    logger.exception("حدث خطأ أثناء معالجة تحديث: %s", context.error)
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text("حدث خطأ غير متوقع. حاول مرة أخرى بعد قليل.", reply_markup=main_keyboard())
        except Exception:
            pass


def main():
    if BOT_TOKEN == "ضع_توكن_البوت_هنا" or not BOT_TOKEN.strip():
        raise SystemExit("ضع توكن البوت في المتغير BOT_TOKEN أعلى ملف bot.py")
    init_db()
    if not os.path.exists(QUESTIONS_FILE):
        raise SystemExit("ملف questions.json غير موجود بجوار bot.py")
    load_questions()

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_command))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CommandHandler("broadcast", broadcast_start))
    app.add_handler(CommandHandler("publish", publish_start))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.LOCATION, receive_location))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_error_handler(error_handler)
    logger.info("تم تشغيل نور | NOOR BOT")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


async def begin_admin_action_from_command(update, context, action):
    if update.effective_user.id != ADMIN_ID:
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
