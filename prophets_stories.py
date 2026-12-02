# -*- coding: utf-8 -*-
"""قصص موجزة من القرآن الكريم؛ كل جزء يعرض في شاشة مستقلة."""
import json
from pathlib import Path
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

def stories(): return json.loads(Path('prophets_stories.json').read_text(encoding='utf-8'))
async def show(q, prophet, part):
    items=stories(); story=items[prophet]; parts=story['parts']; part=max(0,min(part,len(parts)-1))
    nav=[]
    if part: nav.append(InlineKeyboardButton('⬅️ السابق',callback_data=f'ps:{prophet}:{part-1}'))
    if part+1<len(parts): nav.append(InlineKeyboardButton('التالي ➡️',callback_data=f'ps:{prophet}:{part+1}'))
    rows=[nav] if nav else []
    rows += [[InlineKeyboardButton('📚 قائمة الأنبياء',callback_data='ps:list')],[InlineKeyboardButton('🔙 رجوع',callback_data='back:home')]]
    await q.edit_message_text(f"📖 قصة نبي الله {story['name']}\nالجزء {part+1} من {len(parts)}\n\n{parts[part]}\n\n📌 مختصر مستفاد من الآيات المذكورة في القرآن الكريم.",reply_markup=InlineKeyboardMarkup(rows))
async def handle(q,data):
    if data=='menu:prophets':
        rows=[[InlineKeyboardButton(x['name'],callback_data=f'ps:open:{i}')] for i,x in enumerate(stories())]
        rows.append([InlineKeyboardButton('🔙 رجوع',callback_data='back:home')])
        await q.edit_message_text('📚 قصص الأنبياء\nاختر نبيًا لقراءة القصة على أجزاء:',reply_markup=InlineKeyboardMarkup(rows)); return True
    if data=='ps:list':
        rows=[[InlineKeyboardButton(x['name'],callback_data=f'ps:open:{i}')] for i,x in enumerate(stories())]
        rows.append([InlineKeyboardButton('🔙 رجوع',callback_data='back:home')]); await q.edit_message_text('📚 اختر قصة:',reply_markup=InlineKeyboardMarkup(rows)); return True
    if data.startswith('ps:'):
        _,act,*rest=data.split(':')
        if act=='open': await show(q,int(rest[0]),0)
        else: await show(q,int(act),int(rest[0]))
        return True
    return False
