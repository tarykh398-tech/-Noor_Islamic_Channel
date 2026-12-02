# -*- coding: utf-8 -*-
"""قسم أسماء الله الحسنى: عرض وتصفح واسم اليوم."""
import json, sqlite3, random
from pathlib import Path
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
DB_FILE="noor_bot.db"
def load_names(): return json.loads(Path("allah_names.json").read_text(encoding="utf-8"))
def init_db():
    with sqlite3.connect(DB_FILE) as c: c.execute("CREATE TABLE IF NOT EXISTS allah_name_settings(user_id INTEGER PRIMARY KEY,daily_enabled INTEGER NOT NULL DEFAULT 0,last_sent TEXT)")
def kb(page=0):
    names=load_names(); start=page*10; rows=[]
    for i in range(start,min(start+10,len(names))): rows.append([InlineKeyboardButton(f"{i+1}. {names[i]['name']}",callback_data=f"an:show:{i}")])
    nav=[]
    if page: nav.append(InlineKeyboardButton("⬅️ السابق",callback_data=f"an:page:{page-1}"))
    if start+10<len(names): nav.append(InlineKeyboardButton("التالي ➡️",callback_data=f"an:page:{page+1}"))
    if nav: rows.append(nav)
    rows += [[InlineKeyboardButton("🌟 اسم اليوم",callback_data="an:today"),InlineKeyboardButton("🎲 اسم عشوائي",callback_data="an:random")],[InlineKeyboardButton("🔔 تفعيل/إيقاف الاسم اليومي",callback_data="an:daily")],[InlineKeyboardButton("🔙 رجوع",callback_data="back:home")]]
    return InlineKeyboardMarkup(rows)
async def handle(q,data):
    if data=="menu:allah_names": await q.edit_message_text("🌿 أسماء الله الحسنى\nاختر اسمًا للتعرّف على معناه:",reply_markup=kb()); return True
    if data.startswith("an:"):
        a=data.split(":")
        if a[1]=="page": await q.edit_message_text("🌿 أسماء الله الحسنى — تصفح الأسماء:",reply_markup=kb(int(a[2])))
        elif a[1] in ("show","random","today"):
            names=load_names(); idx=int(a[2]) if a[1]=="show" else (0 if a[1]=="today" else random.randrange(len(names)))
            if a[1]=="today":
                from datetime import date
                idx=date.today().toordinal()%len(names)
            n=names[idx]
            await q.edit_message_text(f"🌿 الاسم {idx+1} من 99\n\n✨ {n['name']}\n📖 المعنى: {n['meaning']}",reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("⬅️ قائمة الأسماء",callback_data="an:page:"+str(idx//10))],[InlineKeyboardButton("🔙 رجوع",callback_data="back:home")]]))
        elif a[1]=="daily":
            with sqlite3.connect(DB_FILE) as c:
                old=c.execute("SELECT daily_enabled FROM allah_name_settings WHERE user_id=?",(q.from_user.id,)).fetchone(); enabled=0 if old and old[0] else 1
                c.execute("INSERT INTO allah_name_settings(user_id,daily_enabled) VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET daily_enabled=excluded.daily_enabled",(q.from_user.id,enabled))
            await q.edit_message_text("🔔 تم "+("تفعيل" if enabled else "إيقاف")+" إرسال اسم يومي صباحًا.",reply_markup=kb())
        return True
    return False
async def tick(bot):
    from datetime import date,datetime
    from zoneinfo import ZoneInfo
    local_now=datetime.now(ZoneInfo("Africa/Cairo"))
    if local_now.hour < 8:
        return
    today=local_now.date().isoformat()
    with sqlite3.connect(DB_FILE) as c: users=c.execute("SELECT user_id FROM allah_name_settings WHERE daily_enabled=1 AND (last_sent IS NULL OR last_sent<>?)",(today,)).fetchall()
    n=load_names()[date.today().toordinal()%99]
    for (uid,) in users:
        try:
            await bot.send_message(uid,f"🌅 اسم الله لهذا اليوم\n✨ {n['name']}\n📖 {n['meaning']}")
            with sqlite3.connect(DB_FILE) as c: c.execute("UPDATE allah_name_settings SET last_sent=? WHERE user_id=?",(today,uid))
        except Exception: pass
