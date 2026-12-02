# -*- coding: utf-8 -*-
"""تذكيرات الصلاة حسب توقيت المدينة المختارة."""
import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo
import httpx
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

DB_FILE = "noor_bot.db"
CITY_TIMEZONES = {
    "القاهرة":"Africa/Cairo", "الإسكندرية":"Africa/Cairo", "الجيزة":"Africa/Cairo", "طنطا":"Africa/Cairo", "المنصورة":"Africa/Cairo", "الزقازيق":"Africa/Cairo", "أسيوط":"Africa/Cairo", "سوهاج":"Africa/Cairo", "الأقصر":"Africa/Cairo", "أسوان":"Africa/Cairo", "الإسماعيلية":"Africa/Cairo", "بورسعيد":"Africa/Cairo", "شرم الشيخ":"Africa/Cairo",
    "مكة المكرمة":"Asia/Riyadh", "المدينة المنورة":"Asia/Riyadh", "الرياض":"Asia/Riyadh", "جدة":"Asia/Riyadh", "الدمام":"Asia/Riyadh", "دبي":"Asia/Dubai", "أبوظبي":"Asia/Dubai", "الشارقة":"Asia/Dubai", "الكويت":"Asia/Kuwait", "الدوحة":"Asia/Qatar", "المنامة":"Asia/Bahrain", "مسقط":"Asia/Muscat", "عمّان":"Asia/Amman", "القدس":"Asia/Jerusalem", "غزة":"Asia/Gaza", "بيروت":"Asia/Beirut", "دمشق":"Asia/Damascus", "بغداد":"Asia/Baghdad", "الرباط":"Africa/Casablanca", "الدار البيضاء":"Africa/Casablanca", "الجزائر":"Africa/Algiers", "تونس":"Africa/Tunis", "طرابلس":"Africa/Tripoli", "الخرطوم":"Africa/Khartoum"
}
PRAYERS = {"Fajr":"الفجر", "Dhuhr":"الظهر", "Asr":"العصر", "Maghrib":"المغرب", "Isha":"العشاء"}
def init_db():
    with sqlite3.connect(DB_FILE) as c:
        c.execute("CREATE TABLE IF NOT EXISTS prayer_reminders (user_id INTEGER NOT NULL, city TEXT NOT NULL, prayer TEXT NOT NULL, enabled INTEGER NOT NULL DEFAULT 1, last_sent TEXT, PRIMARY KEY(user_id,prayer))")
async def show(query, user_id, city=None):
    with sqlite3.connect(DB_FILE) as c:
        rows=c.execute("SELECT city,prayer,enabled FROM prayer_reminders WHERE user_id=?",(user_id,)).fetchall()
    selected=city or (rows[0][0] if rows else None)
    if not selected:
        await query.edit_message_text("🕌 فعّل تذكير الصلاة بعد اختيار مدينتك من قسم مواقيت الصلاة أولًا.", reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🕌 مواقيت الصلاة",callback_data="menu:prayer")],[InlineKeyboardButton("🔙 رجوع",callback_data="back:home")]])); return
    state={r[1]:r[2] for r in rows}
    buttons=[[InlineKeyboardButton(("🟢 " if state.get(k,0) else "⚪️ ")+v,callback_data=f"prrem:toggle:{k}")] for k,v in PRAYERS.items()]
    buttons += [[InlineKeyboardButton("⛔ إيقاف كل التذكيرات",callback_data="prrem:off")],[InlineKeyboardButton("🔙 رجوع",callback_data="back:home")]]
    await query.edit_message_text(f"🔔 تذكير الصلاة\nالمدينة: {selected}\nاختر الصلوات التي تريد تذكيرك بها:",reply_markup=InlineKeyboardMarkup(buttons))
async def handle(query, context, data):
    uid=query.from_user.id
    if data=="menu:prayer_reminders":
        with sqlite3.connect(DB_FILE) as c: row=c.execute("SELECT city FROM users WHERE user_id=?",(uid,)).fetchone()
        await show(query,uid,row[0] if row else None); return True
    if data.startswith("prrem:"):
        with sqlite3.connect(DB_FILE) as c:
            row=c.execute("SELECT city FROM users WHERE user_id=?",(uid,)).fetchone(); city=row[0] if row else None
            if not city:
                await query.edit_message_text("اختر مدينتك أولًا من مواقيت الصلاة.",reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("رجوع",callback_data="back:home")]])); return True
            action=data.split(":")
            if action[1]=="off": c.execute("UPDATE prayer_reminders SET enabled=0 WHERE user_id=?",(uid,))
            elif action[1]=="toggle":
                p=action[2]; old=c.execute("SELECT enabled FROM prayer_reminders WHERE user_id=? AND prayer=?",(uid,p)).fetchone()
                c.execute("INSERT INTO prayer_reminders(user_id,city,prayer,enabled) VALUES(?,?,?,1) ON CONFLICT(user_id,prayer) DO UPDATE SET city=excluded.city,enabled=?",(uid,city,p,0 if old and old[0] else 1))
        await show(query,uid,city); return True
    return False
async def tick(bot):
    """فحص كل دقيقة؛ التاريخ المحلي يمنع تكرار إرسال الأذان في اليوم نفسه."""
    with sqlite3.connect(DB_FILE) as c: rows=c.execute("SELECT user_id,city,prayer,last_sent FROM prayer_reminders WHERE enabled=1").fetchall()
    cache={}
    for uid,city,prayer,last_sent in rows:
        try:
            tz=ZoneInfo(CITY_TIMEZONES.get(city,"Africa/Cairo")); now=datetime.now(tz); stamp=now.strftime("%Y-%m-%d")
            if last_sent==stamp: continue
            if city not in cache:
                # اسم المدينة وبلدها من جدول المدن الأساسي في البوت.
                from bot import CITIES
                api_city,country=CITIES[city]
                async with httpx.AsyncClient(timeout=12) as client:
                    r=await client.get("https://api.aladhan.com/v1/timingsByCity",params={"city":api_city,"country":country,"method":5}); r.raise_for_status(); cache[city]=r.json()["data"]["timings"]
            hhmm=cache[city].get(prayer,"00:00")[:5]
            if now.strftime("%H:%M")==hhmm:
                await bot.send_message(uid,f"🕌 حان الآن موعد صلاة {PRAYERS[prayer]}\nتقبّل الله طاعتكم.")
                with sqlite3.connect(DB_FILE) as c: c.execute("UPDATE prayer_reminders SET last_sent=? WHERE user_id=? AND prayer=?",(stamp,uid,prayer))
        except Exception:
            continue
