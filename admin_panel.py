# -*- coding: utf-8 -*-
"""لوحة إدارة نور: إحصائيات، إذاعة، حظر، نشر، نسخ احتياطي وصيانة."""
import asyncio
import json
import logging
import os
import tempfile
from datetime import datetime, timedelta

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, InputFile
from telegram.error import Forbidden, BadRequest

logger = logging.getLogger("NOOR_ADMIN")
USERS_FILE = "users.json"
SETTINGS_FILE = "settings.json"
DEFAULT_SETTINGS = {
    "blocked_users": [], "maintenance": False,
    "auto_publish": False, "publish_interval_hours": 3,
    "next_publish_at": None
}


def _load_json(path, default):
    try:
        if not os.path.exists(path):
            return default.copy() if isinstance(default, dict) else list(default)
        with open(path, "r", encoding="utf-8") as f:
            value = json.load(f)
        return value if isinstance(value, type(default)) else (default.copy() if isinstance(default, dict) else list(default))
    except Exception:
        logger.exception("تعذر تحميل %s", path)
        return default.copy() if isinstance(default, dict) else list(default)


def _save_json(path, data):
    """حفظ ذري لتقليل احتمال تلف الملف عند توقف الاستضافة."""
    temp = path + ".tmp"
    try:
        with open(temp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(temp, path)
        return True
    except Exception:
        logger.exception("تعذر حفظ %s", path)
        try:
            if os.path.exists(temp): os.remove(temp)
        except Exception: pass
        return False


def load_settings():
    data = _load_json(SETTINGS_FILE, DEFAULT_SETTINGS)
    for key, value in DEFAULT_SETTINGS.items():
        data.setdefault(key, value)
    return data


def save_settings(data):
    return _save_json(SETTINGS_FILE, data)


def load_users():
    data = _load_json(USERS_FILE, [])
    return data if isinstance(data, list) else []


def save_users(users):
    return _save_json(USERS_FILE, users)


def track_user(user):
    users = load_users()
    now = datetime.now().isoformat(timespec="seconds")
    uid = int(user.id)
    found = next((u for u in users if int(u.get("user_id", 0)) == uid), None)
    if found:
        found["first_name"] = user.first_name or ""
        found["username"] = user.username or ""
        found["last_active"] = now
    else:
        users.append({"user_id": uid, "first_name": user.first_name or "",
                      "username": user.username or "", "joined_at": now,
                      "last_active": now})
    save_users(users)


def init_db(db_connect):
    """إنشاء جداول إحصاءات جديدة فقط، دون تعديل الجداول الحالية."""
    with db_connect() as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS admin_feature_usage (feature TEXT PRIMARY KEY, uses INTEGER NOT NULL DEFAULT 0)")
        conn.commit()
    load_settings()
    users = load_users()
    # مزامنة المستخدمين المسجلين سابقًا في قاعدة البيانات الحالية إلى users.json.
    try:
        with db_connect() as conn:
            rows = conn.execute("SELECT user_id, first_name, username, joined_at FROM users").fetchall()
        known = {int(u.get("user_id", 0)) for u in users}
        for row in rows:
            uid = int(row["user_id"])
            if uid not in known:
                joined = row["joined_at"] or datetime.now().isoformat(timespec="seconds")
                users.append({"user_id": uid, "first_name": row["first_name"] or "",
                              "username": row["username"] or "", "joined_at": joined,
                              "last_active": joined})
        save_users(users)
    except Exception:
        logger.exception("تعذرت مزامنة المستخدمين السابقين")


def is_admin(user_id, admin_ids):
    return int(user_id or 0) in admin_ids


def _kb(rows):
    rows.append([InlineKeyboardButton("🔙 رجوع", callback_data="ap:home")])
    return InlineKeyboardMarkup(rows)


def home_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 الإحصائيات", callback_data="ap:stats"), InlineKeyboardButton("📢 رسالة جماعية", callback_data="ap:broadcast")],
        [InlineKeyboardButton("🚫 حظر / فك حظر", callback_data="ap:block")],
        [InlineKeyboardButton("📡 النشر في القناة", callback_data="ap:publish")],
        [InlineKeyboardButton("👥 قائمة المستخدمين", callback_data="ap:users")],
        [InlineKeyboardButton("💾 نسخة احتياطية", callback_data="ap:backup")],
        [InlineKeyboardButton("⚙️ إعدادات البوت", callback_data="ap:settings")],
        [InlineKeyboardButton("🔙 رجوع", callback_data="ap:exit")]
    ])


async def show_home(query):
    await query.edit_message_text("🛠 لوحة إدارة نور | NOOR BOT\n\nاختر القسم المطلوب:", reply_markup=home_keyboard())


async def command(update, context, admin_ids):
    if not is_admin(update.effective_user.id, admin_ids):
        return
    await update.effective_message.reply_text("🛠 لوحة إدارة نور | NOOR BOT\n\nاختر القسم المطلوب:", reply_markup=home_keyboard())


def _stats(db_connect):
    users = load_users()
    now = datetime.now()
    today = now.date()
    joined_today = active = 0
    for u in users:
        try:
            joined = datetime.fromisoformat(u.get("joined_at", ""))
            if joined.date() == today: joined_today += 1
        except Exception: pass
        try:
            last = datetime.fromisoformat(u.get("last_active", ""))
            if now - last <= timedelta(hours=24): active += 1
        except Exception: pass
    with db_connect() as conn:
        top = conn.execute("SELECT feature, uses FROM admin_feature_usage ORDER BY uses DESC LIMIT 1").fetchone()
    return len(users), joined_today, active, (top["feature"] if top else "لا توجد بيانات"), (top["uses"] if top else 0)


def _feature_name(data):
    data = data or ""
    if data.startswith("back:") or data in ("home", "noop"):
        return None
    if data.startswith("menu:"):
        section = data.split(":", 1)[1]
        menu_names = {"prayer": "مواقيت الصلاة", "quran": "القرآن الكريم", "audio": "الاستماع",
                      "hadith": "حديث اليوم", "hijri": "التاريخ الهجري", "qibla": "القبلة",
                      "tasbeeh": "السبحة", "quiz": "المسابقة", "azkar": "الأذكار",
                      "wird": "الورد اليومي", "allah_names": "أسماء الله الحسنى",
                      "prophets": "قصص الأنبياء", "weekly_challenge": "تحدي الأسبوع",
                      "duas": "الأدعية", "zakat": "زكاة المال", "dhikr_cards": "بطاقات الأذكار",
                      "khatma": "الختمة الجماعية"}
        return menu_names.get(section, section)[:60]
    prefix = data.split(":", 1)[0]
    names = {"surah": "القرآن الكريم", "qpage": "القرآن الكريم", "audio": "الاستماع",
             "reciter": "الاستماع", "apage": "الاستماع", "dhikr": "السبحة", "dhadd": "السبحة",
             "dhreset": "السبحة", "dhgoal": "السبحة", "ts": "السبحة", "az": "الأذكار",
             "daily_ayah": "آية اليوم", "prayer": "مواقيت الصلاة", "city": "مواقيت الصلاة",
             "quiz": "المسابقة", "answer": "المسابقة", "card": "بطاقات الأذكار",
             "duas": "الأدعية", "allah": "أسماء الله الحسنى", "prophet": "قصص الأنبياء",
             "khatma": "الختمة الجماعية", "zakat": "زكاة المال"}
    return names.get(prefix, prefix or "أخرى")[:60]


async def handle_callback(query, context, admin_ids, db_connect, channel_id, random_dhikr):
    data = query.data or ""
    uid = query.from_user.id
    if data in ("ap:confirm_broadcast", "ap:cancel_broadcast"):
        return await confirm_broadcast(query, context, admin_ids)
    if not data.startswith("ap:"):
        # تسجيل استخدام المزايا للمستخدمين العاديين.
        if not is_admin(uid, admin_ids):
            feature = _feature_name(data)
            if feature:
                with db_connect() as conn:
                    conn.execute("INSERT INTO admin_feature_usage(feature,uses) VALUES(?,1) ON CONFLICT(feature) DO UPDATE SET uses=uses+1", (feature,))
                    conn.commit()
        return False
    if not is_admin(uid, admin_ids):
        await query.answer("⛔ هذا القسم خاص بالإدارة.", show_alert=True)
        return True
    await query.answer()
    action = data.split(":", 1)[1]
    if action in ("home", "exit"):
        context.user_data.pop("ap_wait", None)
        context.user_data.pop("ap_broadcast_source", None)
        await show_home(query)
    elif action == "stats":
        total, today, active, feature, uses = _stats(db_connect)
        await query.edit_message_text(
            f"📊 إحصائيات نور\n\n👥 إجمالي المستخدمين: {total}\n🆕 الجدد اليوم: {today}\n🟢 النشطون آخر 24 ساعة: {active}\n⭐ أكثر ميزة استخدامًا: {feature} ({uses} مرة)",
            reply_markup=_kb([]))
    elif action == "broadcast":
        context.user_data["ap_wait"] = "broadcast"
        context.user_data["ap_panel_message"] = (query.message.chat_id, query.message.message_id)
        await query.edit_message_text("📢 أرسل الآن نص الرسالة أو صورة مع تعليق.\n\nلن يتم الإرسال إلا بعد تأكيدك.", reply_markup=_kb([]))
    elif action == "block":
        context.user_data["ap_wait"] = "block_id"
        context.user_data["ap_panel_message"] = (query.message.chat_id, query.message.message_id)
        await query.edit_message_text("🚫 أرسل ID المستخدم للحظر أو فك الحظر.\n\nلو المستخدم محظور سيتم فك الحظر تلقائيًا.", reply_markup=_kb([]))
    elif action == "publish":
        settings = load_settings()
        status = "🟢 مفعّل" if settings["auto_publish"] else "🔴 متوقف"
        rows = [[InlineKeyboardButton("📿 انشر ذكر الآن", callback_data="ap:publish_now")],
                [InlineKeyboardButton(f"النشر التلقائي: {status}", callback_data="ap:auto")],
                [InlineKeyboardButton("⏱ تغيير الفاصل", callback_data="ap:interval")]]
        await query.edit_message_text("📡 إعدادات النشر في القناة\n\n" + status + f"\nالفاصل الحالي: كل {settings['publish_interval_hours']} ساعة", reply_markup=_kb(rows))
    elif action == "publish_now":
        try:
            await context.bot.send_message(chat_id=channel_id, text=random_dhikr())
            await query.edit_message_text("✅ تم نشر ذكر عشوائي في القناة.", reply_markup=_kb([]))
        except Exception:
            logger.exception("فشل النشر اليدوي")
            await query.edit_message_text("❌ تعذر النشر. راجع CHANNEL_ID وصلاحيات البوت في القناة.", reply_markup=_kb([]))
    elif action == "auto":
        settings = load_settings(); settings["auto_publish"] = not settings["auto_publish"]
        if settings["auto_publish"]:
            settings["next_publish_at"] = (datetime.now() + timedelta(hours=int(settings["publish_interval_hours"]))).isoformat(timespec="seconds")
        else: settings["next_publish_at"] = None
        save_settings(settings)
        rows = [[InlineKeyboardButton("📿 انشر ذكر الآن", callback_data="ap:publish_now")],
                [InlineKeyboardButton("🔄 تحديث حالة النشر", callback_data="ap:publish")],
                [InlineKeyboardButton("⏱ تغيير الفاصل", callback_data="ap:interval")]]
        await query.edit_message_text("✅ تم تحديث حالة النشر التلقائي.", reply_markup=_kb(rows))
    elif action == "interval":
        rows = [[InlineKeyboardButton(f"كل {h} ساعة", callback_data=f"ap:setinterval:{h}")] for h in (1, 3, 6, 12)]
        await query.edit_message_text("⏱ اختر الفاصل الزمني للنشر التلقائي:", reply_markup=_kb(rows))
    elif action.startswith("setinterval:"):
        hours = int(action.split(":")[1])
        if hours not in (1, 3, 6, 12): hours = 3
        settings = load_settings(); settings["publish_interval_hours"] = hours
        if settings["auto_publish"]:
            settings["next_publish_at"] = (datetime.now() + timedelta(hours=hours)).isoformat(timespec="seconds")
        save_settings(settings)
        await query.edit_message_text(f"✅ تم ضبط النشر كل {hours} ساعة.", reply_markup=_kb([[InlineKeyboardButton("📡 إعدادات النشر", callback_data="ap:publish")]]))
    elif action == "users":
        users = sorted(load_users(), key=lambda u: u.get("joined_at", ""), reverse=True)[:20]
        lines = ["👥 آخر 20 مستخدمًا:\n"]
        for i, u in enumerate(users, 1):
            uname = "@" + u["username"] if u.get("username") else "بدون username"
            lines.append(f"{i}) {u.get('first_name') or 'بدون اسم'} | {uname}\n🆔 {u.get('user_id')} | 📅 {u.get('joined_at', 'غير معروف')[:10]}")
        await query.edit_message_text("\n\n".join(lines), reply_markup=_kb([]))
    elif action == "backup":
        path = USERS_FILE
        if not os.path.exists(path): save_users(load_users())
        with open(path, "rb") as f:
            await context.bot.send_document(chat_id=uid, document=InputFile(f, filename="users.json"), caption="💾 نسخة احتياطية من قائمة المستخدمين.")
        await query.edit_message_text("✅ أرسلت ملف users.json إليك في المحادثة.", reply_markup=_kb([]))
    elif action == "settings":
        settings = load_settings(); status = "🟠 مفعّلة" if settings["maintenance"] else "🟢 متوقفة"
        rows = [[InlineKeyboardButton(f"🛠 الصيانة: {status}", callback_data="ap:maintenance")]]
        await query.edit_message_text("⚙️ إعدادات البوت\n\nحالة الصيانة: " + status, reply_markup=_kb(rows))
    elif action == "maintenance":
        settings = load_settings(); settings["maintenance"] = not settings["maintenance"]; save_settings(settings)
        status = "🟠 مفعّلة" if settings["maintenance"] else "🟢 متوقفة"
        await query.edit_message_text(f"✅ تم تحديث وضع الصيانة: {status}", reply_markup=_kb([[InlineKeyboardButton("⚙️ الإعدادات", callback_data="ap:settings")]]))
    return True


async def handle_message(update, context, admin_ids, bot, db_connect):
    """التعامل مع نص/صورة الإذاعة ومعرّف الحظر وتأكيد الإرسال."""
    if not update.effective_user or not is_admin(update.effective_user.id, admin_ids):
        return False
    uid = update.effective_user.id
    wait = context.user_data.get("ap_wait")
    if wait == "broadcast":
        if not update.message.text and not update.message.photo:
            await update.message.reply_text("⚠️ أرسل نصًا أو صورة مع تعليق، أو /cancel للإلغاء.")
            return True
        context.user_data["ap_broadcast_source"] = {"chat_id": update.effective_chat.id, "message_id": update.message.message_id}
        context.user_data.pop("ap_wait", None)
        preview = "📢 معاينة الرسالة الجماعية\n\n" + (update.message.text or update.message.caption or "🖼️ صورة")
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("✅ تأكيد الإرسال", callback_data="ap:confirm_broadcast"), InlineKeyboardButton("❌ إلغاء", callback_data="ap:cancel_broadcast")],
            [InlineKeyboardButton("🔙 رجوع", callback_data="ap:home")]
        ])
        panel = context.user_data.pop("ap_panel_message", None)
        if panel:
            try: await bot.edit_message_text(chat_id=panel[0], message_id=panel[1], text=preview + "\n\nهل تؤكد الإرسال لكل المستخدمين؟", reply_markup=keyboard)
            except Exception: await update.message.reply_text(preview + "\n\nهل تؤكد الإرسال لكل المستخدمين؟", reply_markup=keyboard)
        else:
            await update.message.reply_text(preview + "\n\nهل تؤكد الإرسال لكل المستخدمين؟", reply_markup=keyboard)
        return True
    if wait == "block_id":
        try: target = int((update.message.text or "").strip())
        except Exception:
            await update.message.reply_text("❌ أرسل ID رقميًا صحيحًا.")
            return True
        settings = load_settings(); blocked = set(int(x) for x in settings.get("blocked_users", []))
        if target in blocked:
            blocked.remove(target); result = "✅ تم فك الحظر عن المستخدم."
        else:
            blocked.add(target); result = "🚫 تم حظر المستخدم، وسيتجاهل البوت رسائله."
        settings["blocked_users"] = sorted(blocked); save_settings(settings)
        context.user_data.pop("ap_wait", None)
        panel = context.user_data.pop("ap_panel_message", None)
        if panel:
            try: await bot.edit_message_text(chat_id=panel[0], message_id=panel[1], text=result, reply_markup=home_keyboard())
            except Exception: await update.message.reply_text(result, reply_markup=home_keyboard())
        else:
            await update.message.reply_text(result, reply_markup=home_keyboard())
        return True
    return False


async def handle_photo(update, context, admin_ids):
    return await handle_message(update, context, admin_ids, context.bot, None)


async def confirm_broadcast(query, context, admin_ids):
    if not is_admin(query.from_user.id, admin_ids):
        await query.answer("غير مصرح.", show_alert=True); return True
    data = query.data
    await query.answer()
    if data == "ap:cancel_broadcast":
        context.user_data.pop("ap_broadcast_source", None)
        await query.edit_message_text("❎ تم إلغاء الإذاعة.", reply_markup=_kb([])); return True
    if data != "ap:confirm_broadcast": return False
    source = context.user_data.pop("ap_broadcast_source", None)
    if not source:
        await query.edit_message_text("انتهت صلاحية عملية الإذاعة. ابدأ من جديد.", reply_markup=_kb([])); return True
    users = load_users(); sent = failed = 0; blocked = set(int(x) for x in load_settings().get("blocked_users", []))
    await query.edit_message_text("⏳ جاري إرسال الرسالة الجماعية...\nسيظهر ملخص النتيجة بعد الانتهاء.")
    for user in list(users):
        target = int(user.get("user_id", 0))
        if not target or target in blocked: continue
        try:
            await context.bot.copy_message(chat_id=target, from_chat_id=source["chat_id"], message_id=source["message_id"])
            sent += 1
        except Forbidden:
            failed += 1; users = [u for u in users if int(u.get("user_id", 0)) != target]
        except Exception:
            failed += 1
        await asyncio.sleep(0.05)
    save_users(users)
    try: await query.edit_message_text(f"📢 انتهت الإذاعة\n\n✅ وصلت إلى: {sent}\n❌ فشلت: {failed}\n🧹 تمت إزالة من حظروا البوت من users.json.", reply_markup=home_keyboard())
    except Exception: pass
    return True


async def restore_document(update, context, admin_ids):
    if not update.effective_user or not is_admin(update.effective_user.id, admin_ids): return False
    doc = update.message.document
    if not doc or doc.file_name != "users.json": return False
    try:
        tg_file = await context.bot.get_file(doc.file_id)
        raw = await tg_file.download_as_bytearray()
        imported = json.loads(bytes(raw).decode("utf-8"))
        if not isinstance(imported, list): raise ValueError("الملف ليس قائمة مستخدمين")
        cleaned = []
        for item in imported:
            if isinstance(item, dict) and str(item.get("user_id", "")).isdigit():
                cleaned.append({"user_id": int(item["user_id"]), "first_name": str(item.get("first_name", "")),
                                "username": str(item.get("username", "")),
                                "joined_at": str(item.get("joined_at", datetime.now().isoformat(timespec="seconds"))),
                                "last_active": str(item.get("last_active", item.get("joined_at", datetime.now().isoformat(timespec="seconds"))))})
        if not cleaned: raise ValueError("الملف لا يحتوي مستخدمين صالحين")
        save_users(cleaned)
        await update.message.reply_text(f"✅ تمت استعادة بيانات {len(cleaned)} مستخدمًا من النسخة الاحتياطية.", reply_markup=home_keyboard())
    except Exception as exc:
        logger.exception("فشل استيراد النسخة الاحتياطية")
        await update.message.reply_text(f"❌ تعذر استعادة الملف: {str(exc)[:180]}")
    return True


async def auto_publish_tick(context, channel_id, random_dhikr):
    settings = load_settings()
    if not settings.get("auto_publish") or not channel_id or channel_id == "@your_channel": return
    try:
        due = datetime.fromisoformat(settings.get("next_publish_at") or "")
    except Exception:
        due = datetime.now()
    if datetime.now() < due: return
    try:
        await context.bot.send_message(chat_id=channel_id, text=random_dhikr())
        settings["next_publish_at"] = (datetime.now() + timedelta(hours=int(settings.get("publish_interval_hours", 3)))).isoformat(timespec="seconds")
        save_settings(settings)
    except Exception:
        logger.exception("فشل النشر التلقائي في القناة")
        # إعادة المحاولة بعد 10 دقائق بدل محاولة كل دقيقة.
        settings["next_publish_at"] = (datetime.now() + timedelta(minutes=10)).isoformat(timespec="seconds")
        save_settings(settings)
