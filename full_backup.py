# -*- coding: utf-8 -*-
"""نسخ احتياطي كامل لقاعدة بيانات نور وملفات الإعدادات."""
import os, json, logging, tempfile
from datetime import datetime
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, InputFile
log = logging.getLogger("NOOR_FULL_BACKUP")

def make_backup(db_connect):
    with db_connect() as conn:
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        data = {}
        for table in tables:
            cols = [r[1] for r in conn.execute(f'PRAGMA table_info("{table}")')]
            rows = conn.execute(f'SELECT * FROM "{table}"').fetchall()
            data[table] = {"columns": cols, "rows": [dict(row) for row in rows]}
    files = {}
    for name in ("users.json", "settings.json"):
        try:
            with open(name, "r", encoding="utf-8") as f: files[name] = json.load(f)
        except FileNotFoundError: files[name] = [] if name == "users.json" else {}
    return {"format":"NOOR_FULL_BACKUP","version":1,"created_at":datetime.now().isoformat(timespec="seconds"),"database":{"tables":data},"files":files}

async def send_backup(bot, admin_ids, db_connect, caption="💾 النسخة الاحتياطية الكاملة"):
    payload = make_backup(db_connect)
    fd, path = tempfile.mkstemp(prefix="noor_full_backup_", suffix=".json")
    os.close(fd)
    with open(path, "w", encoding="utf-8") as f: json.dump(payload, f, ensure_ascii=False, indent=2)
    try:
        for admin in admin_ids:
            with open(path, "rb") as f: await bot.send_document(chat_id=admin, document=InputFile(f, filename="NOOR_FULL_BACKUP.json"), caption=caption)
    finally:
        try: os.remove(path)
        except OSError: pass

def restore_backup(payload, db_connect):
    if not isinstance(payload, dict) or payload.get("format") != "NOOR_FULL_BACKUP" or payload.get("version") != 1: raise ValueError("صيغة النسخة الاحتياطية غير معروفة")
    tables = payload.get("database", {}).get("tables")
    if not isinstance(tables, dict): raise ValueError("بيانات قاعدة البيانات غير موجودة")
    with db_connect() as conn:
        existing = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        conn.execute("BEGIN")
        try:
            for table, block in tables.items():
                if table not in existing or table.startswith("sqlite_"): continue
                cols, rows = block.get("columns", []), block.get("rows", [])
                actual = [r[1] for r in conn.execute(f'PRAGMA table_info("{table}")')]
                safe_cols = [c for c in cols if c in actual]
                if not safe_cols: continue
                conn.execute(f'DELETE FROM "{table}"')
                marks = ",".join("?" for _ in safe_cols)
                names = ",".join('"'+c.replace('"','""')+'"' for c in safe_cols)
                for row in rows: conn.execute(f'INSERT INTO "{table}" ({names}) VALUES ({marks})', [row.get(c) for c in safe_cols])
            conn.commit()
        except Exception: conn.rollback(); raise
    for name in ("users.json", "settings.json"):
        if name in payload.get("files", {}):
            temp = name + ".restore.tmp"
            with open(temp, "w", encoding="utf-8") as f: json.dump(payload["files"][name], f, ensure_ascii=False, indent=2)
            os.replace(temp, name)
    return sum(len(v.get("rows", [])) for v in tables.values() if isinstance(v, dict))

async def document_handler(update, context, admin_ids, db_connect):
    user, msg = update.effective_user, update.effective_message
    if not user or user.id not in admin_ids or not msg or not msg.document: return False
    if (msg.document.file_name or "").lower() != "noor_full_backup.json": return False
    try:
        tg = await context.bot.get_file(msg.document.file_id); raw = await tg.download_as_bytearray()
        parsed = json.loads(bytes(raw).decode("utf-8-sig"))
        if parsed.get("format") != "NOOR_FULL_BACKUP": raise ValueError("هذا ليس ملف نسخة نور الكاملة")
        context.user_data["noor_restore_pending"] = parsed
        kb = InlineKeyboardMarkup([[InlineKeyboardButton("✅ تأكيد الاسترجاع", callback_data="nfb:confirm"), InlineKeyboardButton("❌ إلغاء", callback_data="nfb:cancel")]])
        await msg.reply_text("⚠️ تم فحص الملف. الاسترجاع سيستبدل بيانات الجداول الموجودة بنسخة الملف. هل تؤكد؟", reply_markup=kb)
    except Exception as exc:
        log.exception("فشل فحص النسخة المرفوعة"); await msg.reply_text(f"❌ تعذر قراءة النسخة: {str(exc)[:150]}")
    return True

async def handle_callback(query, context, admin_ids, db_connect):
    if query.from_user.id not in admin_ids: await query.answer("غير مصرح", show_alert=True); return True
    if query.data == "nfb:cancel":
        context.user_data.pop("noor_restore_pending", None); await query.answer(); await query.edit_message_text("❎ تم إلغاء الاسترجاع."); return True
    if query.data == "nfb:confirm":
        payload = context.user_data.pop("noor_restore_pending", None)
        if not payload: await query.answer("انتهت صلاحية العملية", show_alert=True); return True
        try:
            count = restore_backup(payload, db_connect); await query.answer("تم الاسترجاع")
            await query.edit_message_text(f"✅ تمت استعادة النسخة الكاملة.\nعدد السجلات المستعادة عبر الجداول: {count}")
        except Exception:
            log.exception("فشل استرجاع النسخة الكاملة"); await query.answer("فشل الاسترجاع", show_alert=True); await query.edit_message_text("❌ فشل الاسترجاع. لم يكتمل تطبيق النسخة.")
        return True
    return False
