# -*- coding: utf-8 -*-
"""إضافات لوحة إدارة NOOR BOT - ملف مستقل للحفاظ على لوحة الإدارة الأساسية."""
import asyncio, json, logging, os, time
from datetime import datetime, timedelta
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, InputFile
from telegram.error import Forbidden

log = logging.getLogger("NOOR_ADMIN_EXTRA")
STARTED_AT = time.time()
ERRORS = []
ADMIN_LOG = []

try:
    import admin_panel as base
except Exception:
    base = None


def _settings():
    return base.load_settings()

def _save_settings(s):
    return base.save_settings(s)

def _users():
    return base.load_users()

def _save_users(u):
    return base.save_users(u)

def _is_admin(uid, ids):
    try: return int(uid) in [int(x) for x in ids]
    except Exception: return False

def _log(uid, action):
    try:
        entry = {"user_id": int(uid), "action": str(action)[:120], "at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
        ADMIN_LOG.append(entry); del ADMIN_LOG[:-10]
        if base:
            settings = base.load_settings(); history = settings.get("admin_log", [])
            if not isinstance(history, list): history = []
            history.append(entry); settings["admin_log"] = history[-10:]; base.save_settings(settings)
    except Exception: pass

def record_error(error):
    try:
        ERRORS.append({"at": time.time(), "text": str(error)[:300]})
        cutoff = time.time() - 86400
        ERRORS[:] = [e for e in ERRORS if e["at"] >= cutoff]
    except Exception: pass

def _kb(rows=None):
    rows = list(rows or [])
    rows.append([InlineKeyboardButton("🔙 رجوع", callback_data="ax:home")])
    return InlineKeyboardMarkup(rows)

def home_keyboard():
    # نحتفظ بكل أزرار اللوحة الأصلية ونضيف إليها أقسام التطوير.
    old = base.home_keyboard()
    rows = list(old.inline_keyboard)
    rows.extend([
        [InlineKeyboardButton("📥 رفع نسخة", callback_data="ax:upload"), InlineKeyboardButton("🔍 بحث عن مستخدم", callback_data="ax:search")],
        [InlineKeyboardButton("📈 إحصائيات متقدمة", callback_data="ax:advanced")],
        [InlineKeyboardButton("📝 رسالة الترحيب", callback_data="ax:welcome")],
        [InlineKeyboardButton("⏰ جدولة رسالة", callback_data="ax:schedule"), InlineKeyboardButton("🎯 فئة مستهدفة", callback_data="ax:segment")],
        [InlineKeyboardButton("🧹 تنظيف المحظورين", callback_data="ax:clean")],
        [InlineKeyboardButton("🔔 إشعار المستخدم الجديد", callback_data="ax:notify")],
        [InlineKeyboardButton("🩺 حالة البوت", callback_data="ax:health"), InlineKeyboardButton("📜 سجل الأدمن", callback_data="ax:log")],
        [InlineKeyboardButton("🎴 بطاقات الأذكار", callback_data="ax:cards")]
    ])
    return InlineKeyboardMarkup(rows)

async def command(update, context, admin_ids):
    if not update.effective_user or not _is_admin(update.effective_user.id, admin_ids): return
    try:
        await update.effective_message.reply_text("🛠 لوحة إدارة نور | NOOR BOT\n\nاختر القسم المطلوب:", reply_markup=home_keyboard())
    except Exception: log.exception("تعذر فتح لوحة الأدمن")

async def _show(query, text, rows=None):
    try: await query.edit_message_text(text, reply_markup=_kb(rows))
    except Exception: log.exception("تعذر تحديث شاشة لوحة الأدمن")

async def handle_callback(query, context, admin_ids, db_connect=None):
    data = query.data or ""
    if data in ("ap:home", "ap:exit"):
        if not _is_admin(query.from_user.id, admin_ids):
            await query.answer("غير مصرح.", show_alert=True); return True
        try:
            await query.answer()
            await query.edit_message_text("🛠 لوحة إدارة نور | NOOR BOT\n\nاختر القسم المطلوب:", reply_markup=home_keyboard())
        except Exception: log.exception("تعذر الرجوع للوحة الأدمن")
        return True
    if data.startswith("ap:") and _is_admin(query.from_user.id, admin_ids):
        _log(query.from_user.id, "استخدام لوحة الإدارة: " + data[3:])
    if not data.startswith("ax:"): return False
    if not _is_admin(query.from_user.id, admin_ids):
        await query.answer("⛔ هذا القسم للأدمن فقط", show_alert=True); return True
    try: await query.answer()
    except Exception: pass
    uid = query.from_user.id
    action = data[3:]
    try:
        if action == "home":
            context.user_data.pop("ax_wait", None)
            await query.edit_message_text("🛠 لوحة إدارة نور | NOOR BOT\n\nاختر القسم المطلوب:", reply_markup=home_keyboard())
        elif action == "upload":
            context.user_data["ax_wait"] = "upload"
            await _show(query, "📥 أرسل ملف users.json أو settings.json الآن.\nسيتم فحصه أولًا ولن تتغير البيانات إلا بعد تأكيدك.")
        elif action == "search":
            context.user_data["ax_wait"] = "search"
            await _show(query, "🔍 أرسل ID المستخدم أو username (مع @ أو بدونها).")
        elif action == "advanced":
            users = _users(); now = datetime.now(); days = []
            for offset in range(6, -1, -1):
                d = (now - timedelta(days=offset)).date(); count = 0
                for u in users:
                    try:
                        if datetime.fromisoformat(str(u.get("joined_at", ""))).date() == d: count += 1
                    except Exception: pass
                days.append((d.strftime("%d/%m"), count))
            mx = max([x[1] for x in days] or [1]) or 1
            lines = ["📈 نمو المستخدمين - آخر 7 أيام", ""]
            for label, count in days:
                bars = "▇" * max(1, round(count / mx * 8)) if count else "·"
                lines.append(f"{label}  {bars}  {count}")
            top = []
            if db_connect:
                with db_connect() as conn:
                    top = conn.execute("SELECT feature, uses FROM admin_feature_usage ORDER BY uses DESC LIMIT 5").fetchall()
            lines += ["", "🏆 أكثر 5 ميزات استخدامًا:"]
            lines += [f"{i}. {r['feature']} — {r['uses']} مرة" for i, r in enumerate(top, 1)] or ["لا توجد بيانات استخدام كافية بعد."]
            await _show(query, "\n".join(lines))
        elif action == "welcome":
            context.user_data["ax_wait"] = "welcome"
            current = _settings().get("welcome_text") or "الرسالة الافتراضية"
            await _show(query, f"📝 أرسل رسالة الترحيب الجديدة.\n\nالحالية:\n{current}")
        elif action == "schedule":
            context.user_data["ax_wait"] = "schedule_text"
            await _show(query, "⏰ أرسل نص الرسالة الجماعية التي تريد جدولتها.")
        elif action == "segment":
            rows = [[InlineKeyboardButton("🟢 النشطون آخر 24 ساعة", callback_data="ax:seg:active")],
                    [InlineKeyboardButton("🆕 المستخدمون الجدد آخر 7 أيام", callback_data="ax:seg:new")]]
            await _show(query, "🎯 اختر الفئة المستهدفة، ثم أرسل نص الرسالة.", rows)
        elif action.startswith("seg:"):
            segment = action.split(":", 1)[1]
            if segment not in ("active", "new"): return True
            context.user_data["ax_segment"] = segment
            context.user_data["ax_wait"] = "segment_text"
            await _show(query, "✍️ أرسل نص الرسالة للفئة المختارة.")
        elif action == "notify":
            s = _settings(); s["notify_new_users"] = not bool(s.get("notify_new_users", False)); _save_settings(s)
            _log(uid, "تغيير إشعار المستخدم الجديد")
            status = "🟢 مفعّل" if s["notify_new_users"] else "🔴 متوقف"
            await _show(query, f"🔔 إشعار المستخدم الجديد: {status}")
        elif action == "clean":
            context.user_data["ax_wait"] = "clean_confirm"
            await _show(query, "🧹 سيتم فحص المستخدمين وإزالة من حظروا البوت عند محاولة مراسلتهم. اضغط تأكيد للبدء.", [[InlineKeyboardButton("✅ تأكيد التنظيف", callback_data="ax:clean_now")]])
        elif action == "clean_now":
            users = _users(); kept=[]; removed=0
            for u in users:
                try:
                    await context.bot.send_chat_action(chat_id=int(u["user_id"]), action="typing")
                    kept.append(u)
                except Forbidden: removed += 1
                except Exception: kept.append(u)
                await asyncio.sleep(0.05)
            _save_users(kept); _log(uid, f"تنظيف المستخدمين: {removed}")
            await _show(query, f"🧹 انتهى الفحص.\nتم حذف {removed} مستخدم حظروا البوت.")
        elif action == "health":
            recent = [e for e in ERRORS if e["at"] >= time.time()-86400]
            last = recent[-1]["text"] if recent else "لا يوجد"
            uptime = int(time.time()-STARTED_AT); hours, rem = divmod(uptime, 3600); mins = rem//60
            await _show(query, f"🩺 حالة البوت\n\n⏱ مدة التشغيل: {hours} ساعة و{mins} دقيقة\n⚠️ الأخطاء آخر 24 ساعة: {len(recent)}\n🧾 آخر خطأ: {last}")
        elif action == "log":
            history = _settings().get("admin_log", ADMIN_LOG)
            lines = ["📜 آخر 10 عمليات أدمن:"]
            lines += [f"{x.get('at','')} | {x.get('user_id','')} | {x.get('action','')}" for x in reversed(history[-10:])]
            await _show(query, "\n".join(lines) if len(lines)>1 else "📜 لا توجد عمليات مسجلة بعد.")
        elif action == "cards":
            s = _settings(); enabled = bool(s.get("dhikr_cards_enabled", False))
            status = "🟢 مفعّلة" if enabled else "🔴 متوقفة"
            label = "🔴 إيقاف البطاقات" if enabled else "🟢 تشغيل البطاقات"
            await _show(query, f"🎴 إعداد بطاقات الأذكار\n\nالحالة الحالية: {status}", [[InlineKeyboardButton(label, callback_data="ax:cards_toggle")]])
        elif action == "cards_toggle":
            s = _settings(); s["dhikr_cards_enabled"] = not bool(s.get("dhikr_cards_enabled", False)); _save_settings(s)
            _log(uid, "تغيير حالة بطاقات الأذكار")
            status = "🟢 مفعّلة" if s["dhikr_cards_enabled"] else "🔴 متوقفة"
            label = "🔴 إيقاف البطاقات" if s["dhikr_cards_enabled"] else "🟢 تشغيل البطاقات"
            await _show(query, f"🎴 تم تحديث الحالة: {status}", [[InlineKeyboardButton(label, callback_data="ax:cards_toggle")]])
        elif action == "find:block" or action == "find:unblock":
            target = int(context.user_data.get("ax_found_user", 0))
            if not target: await _show(query, "لم يتم تحديد مستخدم."); return True
            s = _settings(); blocked = set(int(x) for x in s.get("blocked_users", []))
            if action == "find:block": blocked.add(target); result="🚫 تم حظر المستخدم."
            else: blocked.discard(target); result="✅ تم فك الحظر."
            s["blocked_users"] = sorted(blocked); _save_settings(s); _log(uid, f"{result} {target}")
            await _show(query, result + f"\n🆔 {target}")
        elif action == "restore_confirm":
            pending = context.user_data.pop("ax_restore_pending", None)
            if not pending: await _show(query, "انتهت صلاحية عملية الاسترجاع. أرسل الملف من جديد."); return True
            kind, incoming = pending
            if kind == "users":
                current = {int(u.get("user_id", 0)): u for u in _users() if str(u.get("user_id", "")).isdigit()}
                for u in incoming: current[int(u["user_id"])] = {**current.get(int(u["user_id"]), {}), **u}
                _save_users(list(current.values())); count=len(incoming)
                msg=f"✅ تم دمج بيانات {count} مستخدمًا دون حذف الموجود."
            else:
                current = _settings()
                merged = dict(incoming)
                if "blocked_users" in incoming:
                    merged["blocked_users"] = sorted(set(int(x) for x in current.get("blocked_users", [])) | set(int(x) for x in incoming["blocked_users"]))
                current.update(merged); _save_settings(current); msg="✅ تم دمج إعدادات النسخة الاحتياطية دون حذف الإعدادات الأخرى."
            _log(uid, f"استرجاع {kind}.json")
            await _show(query, msg)
        elif action == "restore_cancel":
            context.user_data.pop("ax_restore_pending", None); await _show(query, "❎ تم إلغاء الاسترجاع.")
        elif action == "schedule_confirm":
            pending = context.user_data.pop("ax_schedule_pending", None)
            if not pending: await _show(query, "لا توجد رسالة مجدولة."); return True
            text, when = pending
            if not context.job_queue: await _show(query, "⚠️ جدولة الرسائل تحتاج تثبيت python-telegram-bot[job-queue]."); return True
            dt = datetime.strptime(when, "%Y-%m-%d %H:%M")
            delay = (dt - datetime.now()).total_seconds()
            if delay <= 0: await _show(query, "❌ الوقت يجب أن يكون في المستقبل."); return True
            context.job_queue.run_once(scheduled_send, delay, data={"text": text, "admin": uid}, name=f"noor-scheduled-{uid}-{int(time.time())}")
            _log(uid, "جدولة رسالة جماعية")
            await _show(query, f"✅ تمت جدولة الرسالة في {when}.")
        elif action == "segment_confirm":
            text = context.user_data.pop("ax_segment_pending", None)
            if not text: await _show(query, "لا توجد رسالة معلقة."); return True
            segment = context.user_data.pop("ax_segment", "active")
            users = _users(); now=datetime.now(); sent=failed=0
            for u in users:
                try:
                    last = datetime.fromisoformat(u.get("last_active", ""))
                    joined = datetime.fromisoformat(u.get("joined_at", ""))
                except Exception: continue
                if segment == "active" and now-last > timedelta(hours=24): continue
                if segment == "new" and now-joined > timedelta(days=7): continue
                try: await context.bot.send_message(chat_id=int(u["user_id"]), text=text); sent += 1
                except Exception: failed += 1
                await asyncio.sleep(0.05)
            _log(uid, f"رسالة فئة {segment}")
            await _show(query, f"🎯 انتهى الإرسال\n✅ ناجح: {sent}\n❌ فشل: {failed}")
        return True
    except Exception as exc:
        log.exception("خطأ في لوحة الأدمن الإضافية")
        await _show(query, "⚠️ حصل خطأ أثناء تنفيذ الطلب. لم يتوقف البوت، حاول مرة أخرى.")
        return True

async def handle_message(update, context, admin_ids):
    user = update.effective_user
    if not user or not _is_admin(user.id, admin_ids): return False
    wait = context.user_data.get("ax_wait")
    if not wait: return False
    msg = update.effective_message
    try:
        if wait == "upload":
            await msg.reply_text("📥 أرسل ملف JSON كمستند باسم users.json أو settings.json.")
            return True
        if wait == "search":
            query = (msg.text or "").strip().lstrip("@").casefold()
            users = _users(); found = None
            if query.isdigit(): found = next((u for u in users if str(u.get("user_id")) == query), None)
            else: found = next((u for u in users if str(u.get("username", "")).casefold() == query), None)
            if not found:
                await msg.reply_text("🔎 لم يتم العثور على المستخدم.", reply_markup=home_keyboard()); context.user_data.pop("ax_wait", None); return True
            target = int(found["user_id"]); context.user_data["ax_found_user"] = target
            blocked = target in [int(x) for x in _settings().get("blocked_users", [])]
            status = "🚫 محظور" if blocked else "🟢 غير محظور"
            rows = [[InlineKeyboardButton("✅ فك الحظر" if blocked else "🚫 حظر", callback_data="ax:find:unblock" if blocked else "ax:find:block")]]
            await msg.reply_text(f"👤 بيانات المستخدم\n\nالاسم: {found.get('first_name','—')}\nUsername: @{found.get('username','—')}\n🆔 ID: {target}\n📅 الانضمام: {found.get('joined_at','—')}\nالحالة: {status}", reply_markup=_kb(rows))
            context.user_data.pop("ax_wait", None); return True
        if wait == "welcome":
            text = (msg.text or "").strip()
            if not text or len(text)>3500: await msg.reply_text("⚠️ أرسل نصًا من 1 إلى 3500 حرف."); return True
            s=_settings(); s["welcome_text"]=text; _save_settings(s); _log(user.id,"تعديل رسالة الترحيب")
            context.user_data.pop("ax_wait",None); await msg.reply_text("✅ تم حفظ رسالة الترحيب.",reply_markup=home_keyboard()); return True
        if wait == "schedule_text":
            text=(msg.text or "").strip()
            if not text: await msg.reply_text("أرسل نص الرسالة."); return True
            context.user_data["ax_schedule_text"]=text; context.user_data["ax_wait"]="schedule_time"
            await msg.reply_text("⏰ أرسل موعد الإرسال بالتوقيت المحلي بصيغة:\n2026-12-05 18:30"); return True
        if wait == "schedule_time":
            when=(msg.text or "").strip()
            try:
                dt=datetime.strptime(when,"%Y-%m-%d %H:%M")
                if dt <= datetime.now(): raise ValueError
            except Exception:
                await msg.reply_text("❌ صيغة أو وقت غير صحيح. مثال: 2026-12-05 18:30"); return True
            context.user_data["ax_schedule_pending"]=(context.user_data.pop("ax_schedule_text"),when)
            context.user_data.pop("ax_wait",None)
            await msg.reply_text(f"⏰ تأكيد جدولة الرسالة في {when}؟",reply_markup=_kb([[InlineKeyboardButton("✅ تأكيد",callback_data="ax:schedule_confirm"),InlineKeyboardButton("❌ إلغاء",callback_data="ax:home")]])); return True
        if wait == "segment_text":
            text=(msg.text or "").strip()
            if not text: await msg.reply_text("أرسل نص الرسالة."); return True
            context.user_data["ax_segment_pending"]=text; context.user_data.pop("ax_wait",None)
            await msg.reply_text("🎯 هل تؤكد إرسال الرسالة للفئة المختارة؟",reply_markup=_kb([[InlineKeyboardButton("✅ تأكيد الإرسال",callback_data="ax:segment_confirm"),InlineKeyboardButton("❌ إلغاء",callback_data="ax:home")]])); return True
        return False
    except Exception:
        log.exception("تعذر معالجة إدخال الأدمن")
        await msg.reply_text("⚠️ تعذر تنفيذ العملية، حاول مرة أخرى.")
        return True

async def restore_document(update, context, admin_ids):
    if not update.effective_user or not _is_admin(update.effective_user.id, admin_ids): return False
    doc = update.effective_message.document if update.effective_message else None
    if not doc: return False
    wait = context.user_data.get("ax_wait")
    if wait != "upload": return False
    name = (doc.file_name or "").lower()
    if name not in ("users.json", "settings.json"):
        await update.effective_message.reply_text("❌ الملف غير صالح. ارفع users.json أو settings.json فقط."); return True
    try:
        tg = await context.bot.get_file(doc.file_id); raw = await tg.download_as_bytearray()
        parsed = json.loads(bytes(raw).decode("utf-8-sig"))
        if name == "users.json":
            if not isinstance(parsed,list): raise ValueError()
            cleaned=[]; seen=set()
            for x in parsed:
                if not isinstance(x,dict) or not str(x.get("user_id", "")).isdigit(): raise ValueError()
                uid=int(x["user_id"])
                if uid <= 0: raise ValueError()
                if uid in seen: continue
                seen.add(uid)
                cleaned.append({"user_id":uid,"first_name":str(x.get("first_name", "")),"username":str(x.get("username", "")),"joined_at":str(x.get("joined_at", datetime.now().isoformat(timespec="seconds"))),"last_active":str(x.get("last_active", x.get("joined_at", datetime.now().isoformat(timespec="seconds"))))})
            pending=("users",cleaned); desc=f"هتتدمج بيانات {len(cleaned)} مستخدم"
        else:
            if not isinstance(parsed,dict): raise ValueError()
            allowed={"blocked_users","maintenance","auto_publish","publish_interval_hours","next_publish_at","welcome_text","notify_new_users","dhikr_cards_enabled","daily_backup_enabled","admin_log"}
            if not parsed or any(k not in allowed for k in parsed): raise ValueError()
            if "blocked_users" in parsed and (not isinstance(parsed["blocked_users"],list) or any(not str(x).isdigit() for x in parsed["blocked_users"])): raise ValueError()
            for key in ("maintenance","auto_publish","notify_new_users","dhikr_cards_enabled","daily_backup_enabled"):
                if key in parsed and not isinstance(parsed[key],bool): raise ValueError()
            if "publish_interval_hours" in parsed and parsed["publish_interval_hours"] not in (1,3,6,12): raise ValueError()
            if "welcome_text" in parsed and not isinstance(parsed["welcome_text"], str): raise ValueError()
            if "admin_log" in parsed and not isinstance(parsed["admin_log"], list): raise ValueError()
            pending=("settings",parsed); desc="هتتدمج إعدادات الملف مع الإعدادات الحالية"
        context.user_data["ax_restore_pending"]=pending; context.user_data.pop("ax_wait",None)
        await update.effective_message.reply_text(f"📥 {desc}.\nهل تؤكد الاسترجاع؟",reply_markup=_kb([[InlineKeyboardButton("✅ تأكيد الاسترجاع",callback_data="ax:restore_confirm"),InlineKeyboardButton("❌ إلغاء",callback_data="ax:restore_cancel")]]))
    except Exception:
        log.exception("ملف النسخة الاحتياطية غير صالح")
        await update.effective_message.reply_text("❌ الملف غير صالح. تأكد من صيغة JSON ومحتواه.",reply_markup=home_keyboard())
        context.user_data.pop("ax_wait",None)
    return True

async def scheduled_send(context):
    data=context.job.data or {}; text=data.get("text","")
    blocked = set(int(x) for x in _settings().get("blocked_users", []))
    for u in _users():
        try:
            target = int(u["user_id"])
            if target in blocked: continue
            await context.bot.send_message(chat_id=target,text=text)
        except Exception: pass
        await asyncio.sleep(0.05)

async def daily_backup(context):
    try:
        settings=_settings()
        if not settings.get("daily_backup_enabled", True): return
        _save_settings(settings)
        _save_users(_users())
        admins=context.application.bot_data.get("admin_ids", [])
        for uid in admins:
            try:
                for path, caption in ((base.USERS_FILE,"💾 نسخة users.json اليومية"),(base.SETTINGS_FILE,"⚙️ نسخة settings.json اليومية")):
                    if os.path.exists(path):
                        with open(path,"rb") as f: await context.bot.send_document(chat_id=uid,document=InputFile(f,filename=os.path.basename(path)),caption=caption)
            except Exception: log.exception("تعذر إرسال النسخة اليومية إلى الأدمن %s",uid)
    except Exception: log.exception("خطأ في النسخة اليومية")
