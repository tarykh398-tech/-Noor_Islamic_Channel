# -*- coding: utf-8 -*-
# بوت نور الإسلامي - متوافق مع python-telegram-bot 20+

import os
import json
import math
import random
import sqlite3
import logging
from datetime import date, datetime
from urllib.parse import quote

import httpx
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
)
from telegram.constants import ParseMode
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ContextTypes, filters
)

# ==================== الإعدادات الأساسية ====================
BOT_TOKEN = "9080205912:AAFtA01c5R1kd2CApj6YafH_ueDr8DsJAgk"
ADMIN_ID = 123456789
CHANNEL_ID = "@Noor_Islamic_Channel"

# ==================== إعدادات عامة ====================
DB_FILE = "noor_bot.db"
QUESTIONS_FILE = "questions.json"
API_TIMEOUT = 20

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger("NOOR_BOT")

CITIES = {
    "القاهرة": ("Cairo", "Egypt"),
    "الإسكندرية": ("Alexandria", "Egypt"),
    "الجيزة": ("Giza", "Egypt"),
    "طنطا": ("Tanta", "Egypt"),
    "المنصورة": ("Mansoura", "Egypt"),
    "الزقازيق": ("Zagazig", "Egypt"),
    "أسيوط": ("Asyut", "Egypt"),
    "سوهاج": ("Sohag", "Egypt"),
    "الأقصر": ("Luxor", "Egypt"),
    "أسوان": ("Aswan", "Egypt"),
    "الإسماعيلية": ("Ismailia", "Egypt"),
    "بورسعيد": ("Port Said", "Egypt"),
    "شرم الشيخ": ("Sharm El Sheikh", "Egypt"),
    "مكة المكرمة": ("Makkah", "Saudi Arabia"),
    "المدينة المنورة": ("Medina", "Saudi Arabia"),
    "الرياض": ("Riyadh", "Saudi Arabia"),
    "جدة": ("Jeddah", "Saudi Arabia"),
    "الدمام": ("Dammam", "Saudi Arabia"),
    "دبي": ("Dubai", "United Arab Emirates"),
    "أبوظبي": ("Abu Dhabi", "United Arab Emirates"),
    "الشارقة": ("Sharjah", "United Arab Emirates"),
    "الكويت": ("Kuwait City", "Kuwait"),
    "الدوحة": ("Doha", "Qatar"),
    "المنامة": ("Manama", "Bahrain"),
    "مسقط": ("Muscat", "Oman"),
    "عمّان": ("Amman", "Jordan"),
    "القدس": ("Jerusalem", "Palestine"),
    "غزة": ("Gaza", "Palestine"),
    "بيروت": ("Beirut", "Lebanon"),
    "دمشق": ("Damascus", "Syria"),
    "بغداد": ("Baghdad", "Iraq"),
    "الرباط": ("Rabat", "Morocco"),
    "الدار البيضاء": ("Casablanca", "Morocco"),
    "الجزائر": ("Algiers", "Algeria"),
    "تونس": ("Tunis", "Tunisia"),
    "طرابلس": ("Tripoli", "Libya"),
    "الخرطوم": ("Khartoum", "Sudan"),
}

MAIN_MENU = [
    ["🕌 مواقيت الصلاة", "📖 القرآن"],
    ["🎧 استماع", "📚 حديث اليوم"],
    ["🌙 التاريخ الهجري", "🧭 القبلة"],
    ["📿 سبحة إلكترونية", "🎮 مسابقة"],
    ["🏆 لوحة الشرف", "ℹ️ حول البوت"],
]
BACK = "🔙 رجوع"

# خوادم احتياطية للقراء؛ يتم أيضًا جلب القراء من واجهة MP3Quran.
RECITERS = [
    {"name": "ياسر الدوسري", "server": "https://cdn.mp3quran.net/audio/yasser-dosari/r1"},
    {"name": "ماهر المعيقلي", "server": "https://server12.mp3quran.net/maher"},
    {"name": "عبدالرحمن السديس", "server": "https://server11.mp3quran.net/sds"},
    {"name": "مشاري العفاسي", "server": "https://server8.mp3quran.net/afs"},
]

def db_connect():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db_connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                first_name TEXT,
                username TEXT,
                city TEXT,
                points INTEGER DEFAULT 0,
                tasbeeh INTEGER DEFAULT 0,
                joined_at TEXT
            )
        """)
        conn.commit()

def register_user(user):
    with db_connect() as conn:
        conn.execute("""
            INSERT INTO users (user_id, first_name, username, joined_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                first_name=excluded.first_name,
                username=excluded.username
        """, (user.id, user.first_name or "", user.username or "",
              datetime.now().isoformat(timespec="seconds")))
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
        return conn.execute("""
            SELECT first_name, username, points FROM users
            ORDER BY points DESC, user_id ASC LIMIT 10
        """).fetchall()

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

async def api_get(url, params=None):
    async with httpx.AsyncClient(timeout=API_TIMEOUT, follow_redirects=True) as client:
        response = await client.get(url, params=params)
        response.raise_for_status()
        return response.json()

def main_keyboard():
    return ReplyKeyboardMarkup(MAIN_MENU, resize_keyboard=True)

def back_keyboard():
    return ReplyKeyboardMarkup([[BACK]], resize_keyboard=True)

def city_keyboard():
    names = list(CITIES.keys())
    rows = [[KeyboardButton(name) for name in names[i:i+2]] for i in range(0, len(names), 2)]
    rows.append([KeyboardButton(BACK)])
    return ReplyKeyboardMarkup(rows, resize_keyboard=True)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    register_user(update.effective_user)
    context.user_data.clear()
    await update.message.reply_text(
        "✨ أهلاً بك في نور | NOOR BOT\n\n"
        "رفيقك للقرآن والذكر والمعرفة الإسلامية.\n"
        "اختر من القائمة ما تريد، نسأل الله أن ينفعنا وإياكم.",
        reply_markup=main_keyboard()
    )

async def show_prayer(update, context):
    city = get_city(update.effective_user.id)
    if not city:
        await update.message.reply_text("اختر مدينتك لعرض مواقيت الصلاة:", reply_markup=city_keyboard())
        context.user_data["waiting_city"] = True
        return
    await send_prayer_times(update, city)

async def send_prayer_times(update, city):
    city_api, country = CITIES[city]
    url = "https://api.aladhan.com/v1/timingsByCity"
    try:
        data = await api_get(url, {"city": city_api, "country": country, "method": 5})
        if data.get("code") != 200:
            raise ValueError("استجابة غير مكتملة")
        timings = data["data"]["timings"]
        date_text = data["data"]["date"]["readable"]
        text = (
            f"🕌 مواقيت الصلاة — {city}\n"
            f"📅 {date_text}\n\n"
            f"الفجر: {timings.get('Fajr', '--')}\n"
            f"الشروق: {timings.get('Sunrise', '--')}\n"
            f"الظهر: {timings.get('Dhuhr', '--')}\n"
            f"العصر: {timings.get('Asr', '--')}\n"
            f"المغرب: {timings.get('Maghrib', '--')}\n"
            f"العشاء: {timings.get('Isha', '--')}\n\n"
            "لتغيير المدينة اضغط زر «تغيير المدينة»."
        )
        keyboard = ReplyKeyboardMarkup(
            [["تغيير المدينة"], [BACK]], resize_keyboard=True
        )
        await update.message.reply_text(text, reply_markup=keyboard)
    except Exception as exc:
        logger.warning("تعذر جلب مواقيت الصلاة: %s", exc)
        await update.message.reply_text("تعذر جلب مواقيت الصلاة الآن. حاول مرة أخرى لاحقًا.", reply_markup=back_keyboard())

async def show_surah_list(update, context):
    buttons = []
    for number in range(1, 115):
        buttons.append(InlineKeyboardButton(f"{number}. {SURAH_NAMES[number-1]}", callback_data=f"surah:{number}"))
    rows = [buttons[i:i+3] for i in range(0, len(buttons), 3)]
    rows.append([InlineKeyboardButton("آية عشوائية اليوم", callback_data="daily_ayah")])
    await update.message.reply_text("📖 اختر السورة:", reply_markup=InlineKeyboardMarkup(rows))

SURAH_NAMES = [
"الفاتحة","البقرة","آل عمران","النساء","المائدة","الأنعام","الأعراف","الأنفال","التوبة","يونس",
"هود","يوسف","الرعد","إبراهيم","الحجر","النحل","الإسراء","الكهف","مريم","طه",
"الأنبياء","الحج","المؤمنون","النور","الفرقان","الشعراء","النمل","القصص","العنكبوت","الروم",
"لقمان","السجدة","الأحزاب","سبأ","فاطر","يس","الصافات","ص","الزمر","غافر",
"فصلت","الشورى","الزخرف","الدخان","الجاثية","الأحقاف","محمد","الفتح","الحجرات","ق",
"الذاريات","الطور","النجم","القمر","الرحمن","الواقعة","الحديد","المجادلة","الحشر","الممتحنة",
"الصف","الجمعة","المنافقون","التغابن","الطلاق","التحريم","الملك","القلم","الحاقة","المعارج",
"نوح","الجن","المزمل","المدثر","القيامة","الإنسان","المرسلات","النبأ","النازعات","عبس",
"التكوير","الانفطار","المطففين","الانشقاق","البروج","الطارق","الأعلى","الغاشية","الفجر","البلد",
"الشمس","الليل","الضحى","الشرح","التين","العلق","القدر","البينة","الزلزلة","العاديات",
"القارعة","التكاثر","العصر","الهمزة","الفيل","قريش","الماعون","الكوثر","الكافرون","النصر",
"المسد","الإخلاص","الفلق","الناس"
]

async def send_surah(query, number):
    try:
        data = await api_get(f"https://api.alquran.cloud/v1/surah/{number}")
        if data.get("code") != 200:
            raise ValueError("فشل طلب السورة")
        surah = data["data"]
        header = f"📖 سورة {surah.get('name', SURAH_NAMES[number-1])}\n\n"
        verses = [f"﴿{a['text']}﴾  ۞{a['numberInSurah']}" for a in surah.get("ayahs", [])]
        full = header + "\n".join(verses)
        # تقسيم النص إلى رسائل قصيرة لتجنب حد تيليجرام.
        chunks, current = [], ""
        for line in full.splitlines(True):
            if len(current) + len(line) > 3800:
                chunks.append(current)
                current = ""
            current += line
        if current:
            chunks.append(current)
        for chunk in chunks:
            await query.message.reply_text(chunk)
    except Exception as exc:
        logger.warning("تعذر جلب السورة: %s", exc)
        await query.message.reply_text("تعذر تحميل السورة الآن. حاول لاحقًا.")

async def daily_ayah(query):
    try:
        day_seed = int(date.today().strftime("%Y%m%d"))
        rng = random.Random(day_seed)
        number = rng.randint(1, 6236)
        data = await api_get(f"https://api.alquran.cloud/v1/ayah/{number}/ar")
        ayah = data["data"]
        await query.message.reply_text(
            f"🌿 آية اليوم\n\n﴿{ayah['text']}﴾\n\n"
            f"📖 سورة {ayah['surah']['name']} — الآية {ayah['numberInSurah']}"
        )
    except Exception as exc:
        logger.warning("تعذر جلب آية اليوم: %s", exc)
        await query.message.reply_text("تعذر جلب آية اليوم حاليًا.")

async def fetch_reciters():
    try:
        data = await api_get("https://www.mp3quran.net/api/v3/reciters", {"language": "ar"})
        result = []
        for reciter in data.get("reciters", []):
            moshaffs = reciter.get("moshaf", [])
            for mushaf in moshaffs:
                server = (mushaf.get("server") or "").rstrip("/")
                if server:
                    result.append({
                        "name": reciter.get("name", "قارئ"),
                        "server": server,
                    })
                    break
        if result:
            return result[:30]
    except Exception as exc:
        logger.warning("تعذر تحميل قائمة القراء: %s", exc)
    return RECITERS

async def show_reciters(update, context):
    reciters = await fetch_reciters()
    context.user_data["reciters"] = reciters
    rows = []
    for i, reciter in enumerate(reciters):
        rows.append([InlineKeyboardButton(reciter["name"], callback_data=f"reciter:{i}")])
    await update.message.reply_text("🎧 اختر القارئ:", reply_markup=InlineKeyboardMarkup(rows))

async def show_surah_audio(query, context, reciter_index):
    reciters = context.user_data.get("reciters") or await fetch_reciters()
    context.user_data["reciters"] = reciters
    if reciter_index >= len(reciters):
        await query.message.reply_text("القارئ غير متاح. افتح قسم الاستماع من جديد.")
        return
    context.user_data["selected_reciter"] = reciter_index
    buttons = []
    for number in range(1, 115):
        buttons.append(InlineKeyboardButton(str(number), callback_data=f"audio:{number}"))
    rows = [buttons[i:i+8] for i in range(0, len(buttons), 8)]
    await query.message.reply_text(
        f"القارئ: {reciters[reciter_index]['name']}\nاختر رقم السورة:",
        reply_markup=InlineKeyboardMarkup(rows)
    )

async def send_audio(query, context, surah_number):
    reciters = context.user_data.get("reciters") or RECITERS
    index = context.user_data.get("selected_reciter", 0)
    if index >= len(reciters):
        index = 0
    server = reciters[index]["server"].rstrip("/")
    url = f"{server}/{surah_number:03d}.mp3"
    try:
        # نتحقق من أن الرابط متاح قبل إرساله.
        async with httpx.AsyncClient(timeout=API_TIMEOUT, follow_redirects=True) as client:
            response = await client.head(url)
            response.raise_for_status()
        await query.message.reply_audio(audio=url, title=f"سورة {SURAH_NAMES[surah_number-1]}",
                                        performer=reciters[index]["name"])
    except Exception as exc:
        logger.warning("تعذر إرسال ملف التلاوة %s: %s", url, exc)
        await query.message.reply_text(
            "عذرًا، ملف هذه السورة غير متاح على خادم القارئ حاليًا. جرّب قارئًا آخر أو سورة أخرى."
        )

async def hadith_today(update, context):
    # نستخدم حديثًا موجودًا فعليًا في ملف القسم، ولا ننشئ نصوص أحاديث.
    url = "https://cdn.jsdelivr.net/gh/fawazahmed0/hadith-api@1/editions/ara-bukhari/sections/1.json"
    try:
        data = await api_get(url)
        hadiths = data.get("hadiths", [])
        if not hadiths:
            raise ValueError("لا توجد أحاديث في الاستجابة")
        index = date.today().toordinal() % len(hadiths)
        item = hadiths[index]
        text = item.get("text") or item.get("hadith") or ""
        number = item.get("hadithnumber", item.get("number", "غير متاح"))
        book = data.get("metadata", {}).get("name", "صحيح البخاري")
        if not text:
            raise ValueError("نص الحديث غير موجود")
        await update.message.reply_text(
            f"📚 حديث اليوم\n\n{text}\n\n"
            f"🔢 رقم الحديث: {number}\n📖 الكتاب: {book}\n"
            "المصدر: واجهة بيانات الحديث"
        )
    except Exception as exc:
        logger.warning("تعذر جلب الحديث: %s", exc)
        await update.message.reply_text("تعذر تحميل حديث اليوم الآن. لم يتم إنشاء حديث بديل.")

async def hijri_date(update, context):
    today = date.today().strftime("%d-%m-%Y")
    try:
        data = await api_get(f"https://api.aladhan.com/v1/gToH/{today}")
        info = data["data"]
        hijri = info["hijri"]
        gregorian = info["gregorian"]
        await update.message.reply_text(
            "🌙 التاريخ الهجري والميلادي\n\n"
            f"الهجري: {hijri['day']} {hijri['month']['ar']} {hijri['year']} هـ\n"
            f"الميلادي: {gregorian['day']} {gregorian['month']['en']} {gregorian['year']} م"
        )
    except Exception as exc:
        logger.warning("تعذر جلب التاريخ: %s", exc)
        await update.message.reply_text("تعذر جلب التاريخ الآن.")

async def ask_location(update, context):
    keyboard = ReplyKeyboardMarkup(
        [[KeyboardButton("📍 إرسال موقعي الحالي", request_location=True)], [BACK]],
        resize_keyboard=True, one_time_keyboard=True
    )
    await update.message.reply_text(
        "أرسل موقعك الحالي باختيارك من زر الموقع لحساب اتجاه القبلة.\n"
        "لن أحفظ إحداثيات موقعك في قاعدة البيانات.",
        reply_markup=keyboard
    )

async def receive_location(update, context):
    location = update.message.location
    try:
        data = await api_get(f"https://api.aladhan.com/v1/qibla/{location.latitude}/{location.longitude}")
        direction = data["data"]["direction"]
        await update.message.reply_text(
            f"🧭 اتجاه القبلة\n\nاتجاه القبلة من موقعك: {direction:.2f}° من الشمال باتجاه عقارب الساعة.\n"
            "تم استخدام الموقع لحساب الاتجاه فقط ولم يتم حفظ إحداثياته.",
            reply_markup=main_keyboard()
        )
    except Exception as exc:
        logger.warning("تعذر حساب القبلة: %s", exc)
        await update.message.reply_text("تعذر حساب اتجاه القبلة الآن.", reply_markup=main_keyboard())

async def tasbeeh(update, context):
    count = get_tasbeeh(update.effective_user.id)
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📿 تسبيح +1", callback_data="tasbeeh_add")],
        [InlineKeyboardButton("🔄 تصفير العداد", callback_data="tasbeeh_reset")]
    ])
    await update.message.reply_text(f"📿 سبحتك الإلكترونية\n\nالعدد الحالي: {count}", reply_markup=keyboard)

def load_questions():
    with open(QUESTIONS_FILE, "r", encoding="utf-8") as file:
        questions = json.load(file)
    if not isinstance(questions, list) or len(questions) < 30:
        raise ValueError("يجب أن يحتوي ملف الأسئلة على 30 سؤالًا على الأقل")
    return questions

async def start_quiz(update, context):
    questions = load_questions()
    question = random.choice(questions)
    context.user_data["quiz_question"] = question
    buttons = []
    for index, option in enumerate(question["options"]):
        buttons.append([InlineKeyboardButton(option, callback_data=f"answer:{question['id']}:{index}")])
    await update.message.reply_text(
        f"🎮 المسابقة الإسلامية\n\n{question['question']}",
        reply_markup=InlineKeyboardMarkup(buttons)
    )

async def leaderboard_text():
    rows = leaderboard()
    if not rows:
        return "🏆 لوحة الشرف\n\nلا توجد نقاط مسجلة بعد."
    lines = ["🏆 أفضل 10 متسابقين\n"]
    for i, row in enumerate(rows, 1):
        name = row["first_name"] or "مستخدم"
        lines.append(f"{i}. {name} — {row['points']} نقطة")
    return "\n".join(lines)

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data or ""

    if data.startswith("surah:"):
        await send_surah(query, int(data.split(":")[1]))
    elif data == "daily_ayah":
        await daily_ayah(query)
    elif data.startswith("reciter:"):
        await show_surah_audio(query, context, int(data.split(":")[1]))
    elif data.startswith("audio:"):
        await send_audio(query, context, int(data.split(":")[1]))
    elif data == "tasbeeh_add":
        add_tasbeeh(query.from_user.id)
        count = get_tasbeeh(query.from_user.id)
        await query.edit_message_text(
            f"📿 سبحتك الإلكترونية\n\nالعدد الحالي: {count}",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📿 تسبيح +1", callback_data="tasbeeh_add")],
                [InlineKeyboardButton("🔄 تصفير العداد", callback_data="tasbeeh_reset")]
            ])
        )
    elif data == "tasbeeh_reset":
        reset_tasbeeh(query.from_user.id)
        await query.edit_message_text(
            "📿 تم تصفير العداد.\n\nالعدد الحالي: 0",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📿 تسبيح +1", callback_data="tasbeeh_add")],
                [InlineKeyboardButton("🔄 تصفير العداد", callback_data="tasbeeh_reset")]
            ])
        )
    elif data.startswith("answer:"):
        _, question_id, answer_index = data.split(":")
        question = context.user_data.get("quiz_question")
        if not question or str(question.get("id")) != question_id:
            await query.message.reply_text("انتهى السؤال. ابدأ المسابقة من جديد.")
            return
        if question_id in context.user_data.get("answered_questions", []):
            await query.message.reply_text("لقد أجبت عن هذا السؤال بالفعل.")
            return
        context.user_data.setdefault("answered_questions", []).append(question_id)
        if int(answer_index) == int(question["correct"]):
            add_points(query.from_user.id, 1)
            await query.edit_message_text(
                f"✅ إجابة صحيحة! حصلت على نقطة.\nمجموع نقاطك: {get_points(query.from_user.id)}"
            )
        else:
            correct = question["options"][int(question["correct"])]
            await query.edit_message_text(f"❌ ليست الإجابة الصحيحة.\nالإجابة الصحيحة: {correct}")
    else:
        await query.message.reply_text("هذا الخيار غير معروف.")

async def admin_command(update, context):
    if update.effective_user.id != ADMIN_ID:
        return
    await update.message.reply_text(
        f"🛠 لوحة الأدمن\n\nعدد المستخدمين: {user_count()}\n\n"
        "الأوامر:\n/broadcast — إذاعة رسالة للمستخدمين\n/publish — نشر رسالة في القناة",
        reply_markup=main_keyboard()
    )

async def broadcast_start(update, context):
    if update.effective_user.id != ADMIN_ID:
        return
    context.user_data["admin_action"] = "broadcast"
    await update.message.reply_text("أرسل الآن نص الرسالة التي تريد إذاعتها لكل المستخدمين.", reply_markup=ReplyKeyboardRemove())

async def publish_start(update, context):
    if update.effective_user.id != ADMIN_ID:
        return
    context.user_data["admin_action"] = "publish"
    await update.message.reply_text("أرسل الآن نص المنشور الذي تريد نشره في القناة.", reply_markup=ReplyKeyboardRemove())

async def admin_message(update, context):
    action = context.user_data.get("admin_action")
    if not action or update.effective_user.id != ADMIN_ID:
        return False
    message = update.message.text
    context.user_data.pop("admin_action", None)
    if action == "publish":
        try:
            await context.bot.send_message(chat_id=CHANNEL_ID, text=message)
            await update.message.reply_text("✅ تم إرسال طلب النشر إلى القناة.", reply_markup=main_keyboard())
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
    await update.message.reply_text(
        f"📢 انتهت الإذاعة.\nتم الإرسال: {sent}\nتعذر الإرسال: {failed}",
        reply_markup=main_keyboard()
    )
    return True

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.effective_user:
        return
    register_user(update.effective_user)

    if await admin_message(update, context):
        return

    text = update.message.text.strip()
    if text == BACK:
        context.user_data.pop("waiting_city", None)
        await update.message.reply_text("القائمة الرئيسية:", reply_markup=main_keyboard())
        return

    if context.user_data.get("waiting_city") or text == "تغيير المدينة":
        if text in CITIES:
            save_city(update.effective_user.id, text)
            context.user_data.pop("waiting_city", None)
            await update.message.reply_text(f"تم حفظ مدينتك: {text}", reply_markup=main_keyboard())
            await send_prayer_times(update, text)
        else:
            await update.message.reply_text("اختر مدينة من الأزرار الموجودة.", reply_markup=city_keyboard())
        return

    if text == "🕌 مواقيت الصلاة":
        await show_prayer(update, context)
    elif text == "📖 القرآن":
        await show_surah_list(update, context)
    elif text == "🎧 استماع":
        await show_reciters(update, context)
    elif text == "📚 حديث اليوم":
        await hadith_today(update, context)
    elif text == "🌙 التاريخ الهجري":
        await hijri_date(update, context)
    elif text == "🧭 القبلة":
        await ask_location(update, context)
    elif text == "📿 سبحة إلكترونية":
        await tasbeeh(update, context)
    elif text == "🎮 مسابقة":
        try:
            await start_quiz(update, context)
        except Exception as exc:
            logger.exception("خطأ في المسابقة: %s", exc)
            await update.message.reply_text("تعذر بدء المسابقة. تحقق من وجود ملف questions.json بجوار bot.py.")
    elif text == "🏆 لوحة الشرف":
        await update.message.reply_text(await leaderboard_text(), reply_markup=back_keyboard())
    elif text == "ℹ️ حول البوت":
        await update.message.reply_text(
            "✨ نور | NOOR BOT\nبوت إسلامي يضم مواقيت الصلاة والقرآن والاستماع والأحاديث والسبحة والمسابقة.",
            reply_markup=back_keyboard()
        )
    else:
        await update.message.reply_text("اختر أحد أقسام القائمة الرئيسية.", reply_markup=main_keyboard())

async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    logger.exception("حدث خطأ أثناء معالجة تحديث: %s", context.error)
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text("حدث خطأ غير متوقع. حاول مرة أخرى بعد قليل.")
        except Exception:
            pass

def main():
    if BOT_TOKEN == "ضع_توكن_البوت_هنا" or not BOT_TOKEN.strip():
        raise SystemExit("ضع توكن البوت في المتغير BOT_TOKEN أعلى ملف bot.py")
    init_db()
    # فحص ملف الأسئلة مبكرًا حتى يظهر الخطأ بوضوح قبل تشغيل البوت.
    if not os.path.exists(QUESTIONS_FILE):
        raise SystemExit("ملف questions.json غير موجود بجوار bot.py")
    load_questions()

    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_command))
    app.add_handler(CommandHandler("broadcast", broadcast_start))
    app.add_handler(CommandHandler("publish", publish_start))
    app.add_handler(CallbackQueryHandler(handle_callback))
    app.add_handler(MessageHandler(filters.LOCATION, receive_location))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_error_handler(error_handler)

    logger.info("تم تشغيل نور | NOOR BOT")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
