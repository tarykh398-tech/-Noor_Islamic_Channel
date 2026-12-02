# -*- coding: utf-8 -*-
"""الختمة الجماعية: رابط انضمام وحجز فريد للأجزاء الثلاثين."""
import sqlite3, secrets
from telegram import InlineKeyboardButton,InlineKeyboardMarkup
DB='noor_bot.db'
def connect():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
def init_db():
    with connect() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS group_khatmas(id TEXT PRIMARY KEY, owner_id INTEGER NOT NULL, title TEXT NOT NULL, created_at TEXT NOT NULL, completed_notified INTEGER NOT NULL DEFAULT 0)''')
        c.execute('''CREATE TABLE IF NOT EXISTS group_khatma_parts(khatma_id TEXT NOT NULL, part_no INTEGER NOT NULL, user_id INTEGER NOT NULL, user_name TEXT, booked_at TEXT NOT NULL, PRIMARY KEY(khatma_id,part_no), UNIQUE(khatma_id,user_id), FOREIGN KEY(khatma_id) REFERENCES group_khatmas(id))''')
        c.execute('CREATE INDEX IF NOT EXISTS idx_khatma_parts_id ON group_khatma_parts(khatma_id)')
def kb(rows):return InlineKeyboardMarkup(rows+[[InlineKeyboardButton('🔙 رجوع',callback_data='back:home')]])
def progress(kid):
    with connect() as c:
        g=c.execute('SELECT * FROM group_khatmas WHERE id=?',(kid,)).fetchone(); parts=c.execute('SELECT part_no,user_id,user_name FROM group_khatma_parts WHERE khatma_id=? ORDER BY part_no',(kid,)).fetchall()
    if not g:return None
    return g,parts
def panel(kid):
    data=progress(kid)
    if not data:return 'الختمة غير موجودة.',kb([])
    g,parts=data; count=len(parts); pct=int(count/30*100); filled={r['part_no']:r for r in parts}
    bar='█'* (pct//10)+'░'*(10-pct//10)
    text=f"📖 {g['title']}\n\nالتقدم: {count}/30 جزء ({pct}%)\n{bar}\n\n"
    text+='\n'.join(f"{'✅' if i in filled else '▫️'} الجزء {i}: {filled[i]['user_name'] if i in filled else 'متاح'}" for i in range(1,31))
    rows=[]
    for start in range(1,31,5): rows.append([InlineKeyboardButton(f"{i} {'✅' if i in filled else '▫️'}",callback_data=f'kh:book:{kid}:{i}') for i in range(start,min(start+5,31))])
    rows.append([InlineKeyboardButton('❌ إلغاء حجزي',callback_data=f'kh:cancel:{kid}'),InlineKeyboardButton('🔄 تحديث',callback_data=f'kh:view:{kid}')])
    return text,kb(rows)
async def handle(q,data,ctx):
    if data=='menu:khatma':
        rows=[[InlineKeyboardButton('➕ إنشاء ختمة جديدة',callback_data='kh:create')]]
        await q.edit_message_text('📖 الختمة الجماعية\nأنشئ ختمة وشارك رابطها مع أصحابك، وكل مشارك يحجز جزءًا واحدًا.',reply_markup=kb(rows)); return True
    if data=='kh:create':
        kid=secrets.token_urlsafe(6); title='ختمة جماعية'
        with connect() as c:c.execute('INSERT INTO group_khatmas(id,owner_id,title,created_at) VALUES(?,?,?,datetime("now"))',(kid,q.from_user.id,title))
        await show(q,kid,ctx,create=True);return True
    if data.startswith('kh:'):
        p=data.split(':'); action=p[1]
        if action in ('view','book','cancel'):
            kid=p[2]
            if action=='book':
                part=int(p[3]);
                with connect() as c:
                    try:c.execute('INSERT INTO group_khatma_parts(khatma_id,part_no,user_id,user_name,booked_at) VALUES(?,?,?,?,datetime("now"))',(kid,part,q.from_user.id,q.from_user.full_name)); c.commit()
                    except sqlite3.IntegrityError:
                        await q.edit_message_text('⚠️ الجزء محجوز بالفعل، أو أنك حجزت جزءًا آخر في هذه الختمة.',reply_markup=kb([[InlineKeyboardButton('🔄 تحديث',callback_data=f'kh:view:{kid}')]])); return True
            elif action=='cancel':
                with connect() as c:c.execute('DELETE FROM group_khatma_parts WHERE khatma_id=? AND user_id=?',(kid,q.from_user.id))
            await show(q,kid,ctx);return True
    return False
async def show(q,kid,ctx,create=False):
    result=panel(kid)
    if not result: await q.edit_message_text('الختمة غير موجودة.');return
    text,markup=result
    if create:
        me=await ctx.bot.get_me(); text+='\n\n🔗 رابط دعوة الأصدقاء:\nhttps://t.me/'+me.username+'?start=kh_'+kid
    await q.edit_message_text(text,reply_markup=markup)
async def join_start(update,ctx,kid):
    data=progress(kid)
    if not data: await update.effective_message.reply_text('رابط الختمة غير صالح أو انتهت.');return
    text,markup=panel(kid); await update.effective_message.reply_text('أهلًا بك! يمكنك الانضمام وحجز جزء من الختمة:',reply_markup=markup)
async def completion_job(bot):
    with connect() as c:
        rows=c.execute('SELECT id,title,owner_id FROM group_khatmas WHERE completed_notified=0').fetchall()
        for g in rows:
            n=c.execute('SELECT COUNT(*) FROM group_khatma_parts WHERE khatma_id=?',(g['id'],)).fetchone()[0]
            if n==30:
                users=c.execute('SELECT user_id FROM group_khatma_parts WHERE khatma_id=?',(g['id'],)).fetchall()
                c.execute('UPDATE group_khatmas SET completed_notified=1 WHERE id=?',(g['id'],))
                for u in users:
                    try: await bot.send_message(u['user_id'],f'🎉 اكتملت الختمة الجماعية "{g["title"]}"! تقبل الله منكم.')
                    except Exception: pass
