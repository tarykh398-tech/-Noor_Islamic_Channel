# -*- coding: utf-8 -*-
"""تحدي أسبوعي يبدأ كل جمعة، مع مساهمات وترتيب أفضل عشرة."""
import sqlite3
from datetime import date, timedelta
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
DB_FILE='noor_bot.db'
CHALLENGES=[('استغفار','أستغفر الله',1000),('الصلاة على النبي','اللهم صل وسلم على نبينا محمد',500)]
def week_start():
    d=date.today(); return (d-timedelta(days=(d.weekday()-4)%7)).isoformat() # الجمعة
def init_db():
    with sqlite3.connect(DB_FILE) as c:
        c.execute('CREATE TABLE IF NOT EXISTS weekly_challenge (week_start TEXT PRIMARY KEY, title TEXT NOT NULL, dhikr TEXT NOT NULL, target INTEGER NOT NULL)')
        c.execute('CREATE TABLE IF NOT EXISTS weekly_challenge_users (week_start TEXT NOT NULL,user_id INTEGER NOT NULL,amount INTEGER NOT NULL DEFAULT 0,PRIMARY KEY(week_start,user_id))')
        w=week_start(); row=c.execute('SELECT 1 FROM weekly_challenge WHERE week_start=?',(w,)).fetchone()
        if not row:
            # يتناوب نوع التحدي أسبوعيًا حتى لا يتغير منتصف الأسبوع.
            n=date.fromisoformat(w).isocalendar().week
            title,dhikr,target=CHALLENGES[n%len(CHALLENGES)]
            c.execute('INSERT INTO weekly_challenge VALUES(?,?,?,?)',(w,title,dhikr,target))
async def screen(q,uid,notice=''):
    init_db(); w=week_start()
    with sqlite3.connect(DB_FILE) as c:
        ch=c.execute('SELECT title,dhikr,target FROM weekly_challenge WHERE week_start=?',(w,)).fetchone()
        row=c.execute('SELECT amount FROM weekly_challenge_users WHERE week_start=? AND user_id=?',(w,uid)).fetchone()
        top=c.execute('SELECT u.first_name,COALESCE(c.amount,0) FROM weekly_challenge_users c LEFT JOIN users u ON u.user_id=c.user_id WHERE c.week_start=? ORDER BY c.amount DESC LIMIT 10',(w,)).fetchall()
    amount=row[0] if row else 0; title,dhikr,target=ch; pct=min(100,int(amount*100/target)); filled=pct//10
    bar='▓'*filled+'░'*(10-filled)
    leaders='\n'.join(f'{i+1}. {r[0] or "مشارك"} — {r[1]}' for i,r in enumerate(top)) or 'لا توجد مشاركات بعد.'
    await q.edit_message_text(f'🏆 تحدي الأسبوع — يبدأ كل جمعة\n🎯 {title}: {dhikr}\nالهدف الجماعي للفرد: {target}\n\n{bar} {pct}% ({amount}/{target})\n{notice}\n\n🥇 أفضل 10:\n{leaders}',reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('➕ أضف 1',callback_data='wc:add'),InlineKeyboardButton('➕ أضف 10',callback_data='wc:add10')],[InlineKeyboardButton('🔄 تحديث',callback_data='menu:weekly_challenge')],[InlineKeyboardButton('🔙 رجوع',callback_data='back:home')]]))
async def handle(q,data):
    if data=='menu:weekly_challenge': await screen(q,q.from_user.id); return True
    if data.startswith('wc:'):
        init_db(); amount=10 if data=='wc:add10' else 1; w=week_start()
        with sqlite3.connect(DB_FILE) as c:
            c.execute('INSERT INTO weekly_challenge_users(week_start,user_id,amount) VALUES(?,?,?) ON CONFLICT(week_start,user_id) DO UPDATE SET amount=amount+excluded.amount',(w,q.from_user.id,amount))
        await screen(q,q.from_user.id,'🌟 تمت إضافة مساهمتك، بارك الله فيك!'); return True
    return False
