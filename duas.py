# -*- coding: utf-8 -*-
"""الدعاء المستجاب: أدعية موثقة ومفضلة المستخدم."""
import json, sqlite3
from pathlib import Path
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
DB='noor_bot.db'; DATA=Path(__file__).with_name('duas.json')

def init_db():
    with sqlite3.connect(DB) as c:
        c.execute('''CREATE TABLE IF NOT EXISTS dua_favorites(user_id INTEGER NOT NULL, dua_key TEXT NOT NULL, category TEXT NOT NULL, text TEXT NOT NULL, source TEXT NOT NULL, PRIMARY KEY(user_id,dua_key))''')

def load(): return json.loads(DATA.read_text(encoding='utf-8'))
def kb(rows): return InlineKeyboardMarkup(rows+[[InlineKeyboardButton('⭐ مفضلتي',callback_data='dua:favs')],[InlineKeyboardButton('🔙 رجوع',callback_data='back:home')]])
async def handle(q,data):
    if data=='menu:duas':
        await q.edit_message_text('🤲 **الدعاء حسب الموقف**\nاختر الموقف لعرض الأدعية الواردة:',reply_markup=kb([[InlineKeyboardButton(x['title'],callback_data='dua:cat:'+x['id'])] for x in load()]),parse_mode='Markdown'); return True
    if data.startswith('dua:cat:'):
        cat=next((x for x in load() if x['id']==data.split(':',2)[2]),None)
        if not cat:return True
        rows=[]
        for i,d in enumerate(cat['items']): rows.append([InlineKeyboardButton(f'🤲 الدعاء {i+1}',callback_data=f"dua:show:{cat['id']}:{i}")])
        await q.edit_message_text('🤲 أدعية: '+cat['title']+'\nاختر دعاءً:',reply_markup=kb(rows)); return True
    if data.startswith('dua:show:'):
        _,_,cid,idx=data.split(':'); cat=next(x for x in load() if x['id']==cid); d=cat['items'][int(idx)]; key=f'{cid}:{idx}'
        with sqlite3.connect(DB) as c: saved=c.execute('SELECT 1 FROM dua_favorites WHERE user_id=? AND dua_key=?',(q.from_user.id,key)).fetchone()
        text=f"🤲 {cat['title']}\n\n{d['text']}\n\n📚 المصدر: {d['source']}"
        rows=[[InlineKeyboardButton('⭐ إزالة من المفضلة' if saved else '⭐ حفظ بالمفضلة',callback_data='dua:toggle:'+key)], [InlineKeyboardButton('📋 نسخ الدعاء',callback_data='dua:copy:'+key),InlineKeyboardButton('📤 مشاركة',url='https://t.me/share/url?url='+__import__('urllib.parse').parse.quote(d['text']+' — '+d['source']))], [InlineKeyboardButton('🔙 أدعية الموقف',callback_data='dua:cat:'+cid)]]
        await q.edit_message_text(text,reply_markup=InlineKeyboardMarkup(rows)); return True
    if data.startswith('dua:copy:'):
        _,_,key=data.split(':',2); cid,idx=key.split(':'); d=next(x for x in load() if x['id']==cid)['items'][int(idx)]
        await q.message.reply_text('📋 '+d['text']+'\nالمصدر: '+d['source']); return True
    if data.startswith('dua:toggle:'):
        _,_,key=data.split(':',2); cid,idx=key.split(':'); cat=next(x for x in load() if x['id']==cid); d=cat['items'][int(idx)]
        with sqlite3.connect(DB) as c:
            exists=c.execute('SELECT 1 FROM dua_favorites WHERE user_id=? AND dua_key=?',(q.from_user.id,key)).fetchone()
            if exists:c.execute('DELETE FROM dua_favorites WHERE user_id=? AND dua_key=?',(q.from_user.id,key))
            else:c.execute('INSERT OR IGNORE INTO dua_favorites VALUES(?,?,?,?,?)',(q.from_user.id,key,cat['title'],d['text'],d['source']))
        await handle(q,'dua:show:'+key); return True
    if data=='dua:favs':
        with sqlite3.connect(DB) as c: rows=c.execute('SELECT dua_key,category,text,source FROM dua_favorites WHERE user_id=? ORDER BY rowid DESC',(q.from_user.id,)).fetchall()
        if not rows: await q.edit_message_text('لم تحفظ أدعية بعد.',reply_markup=kb([])); return True
        out='⭐ أدعيتك المفضلة\n\n'+'\n\n'.join(f'• {r[1]}\n{r[2]}\nالمصدر: {r[3]}' for r in rows[:15])
        await q.edit_message_text(out,reply_markup=kb([])); return True
    return False
