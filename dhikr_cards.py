# -*- coding: utf-8 -*-
"""إنشاء بطاقات أذكار وآيات بصور عربية باستخدام Pillow."""
import os, io, urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
try:
    import arabic_reshaper
    from bidi.algorithm import get_display
except Exception:
    arabic_reshaper=None; get_display=None
BASE=Path(__file__).parent; OUT=BASE/'generated_cards'; FONTS=BASE/'fonts'; OUT.mkdir(exist_ok=True); FONTS.mkdir(exist_ok=True)
FONT_URLS={"Amiri-Regular.ttf":"https://raw.githubusercontent.com/google/fonts/main/ofl/amiri/Amiri%5Bwght%5D.ttf", "Cairo.ttf":"https://raw.githubusercontent.com/google/fonts/main/ofl/cairo/Cairo%5Bwght%5D.ttf"}
THEMES=[((17,45,39),(230,205,143)),((24,39,75),(245,224,170)),((75,39,54),(245,220,210)),((34,48,67),(195,225,215))]
def font_path():
    for name,url in FONT_URLS.items():
        p=FONTS/name
        if p.exists() and p.stat().st_size>10000:return p
        try: urllib.request.urlretrieve(url,p)
        except Exception: pass
        if p.exists() and p.stat().st_size>10000:return p
    for p in [Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')]:
        if p.exists():return p
    raise RuntimeError('تعذر تحميل خط عربي؛ تأكد من اتصال الاستضافة بالإنترنت.')
def shape(s):
    if arabic_reshaper and get_display:return get_display(arabic_reshaper.reshape(s))
    return s
def wrap(text,font,draw,max_width):
    words=text.split(); lines=[]; line=''
    for w in words:
        test=(line+' '+w).strip()
        if draw.textbbox((0,0),shape(test),font=font)[2] <= max_width: line=test
        else:
            if line:lines.append(line)
            line=w
    if line:lines.append(line)
    return lines
def create_card(text,theme=0):
    if not text or len(text)>1200: raise ValueError('النص مطلوب وألا يتجاوز 1200 حرف.')
    bg,fg=THEMES[int(theme)%4]; im=Image.new('RGB',(1080,1350),bg); d=ImageDraw.Draw(im)
    # إطار وزخرفة هندسية بسيطة
    d.rounded_rectangle((42,42,1038,1308),radius=42,outline=fg,width=5)
    for x,y in [(90,90),(990,90),(90,1260),(990,1260)]:
        d.regular_polygon((x,y,28),n_sides=8,rotation=22,outline=fg,width=3)
    fp=font_path(); title=ImageFont.truetype(str(fp),48); body=ImageFont.truetype(str(fp),56); footer=ImageFont.truetype(str(fp),34)
    d.text((540,145),shape('ذِكْرٌ وَطُمَأْنِينَة'),font=title,fill=fg,anchor='mm',direction='rtl')
    lines=wrap(text,body,d,850); size=56
    while len(lines)>12 and size>36:
        size-=4; body=ImageFont.truetype(str(fp),size); lines=wrap(text,body,d,850)
    y=675-(len(lines)*size*1.35)/2
    for line in lines:
        d.text((540,y),shape(line),font=body,fill=(255,255,245),anchor='mm',direction='rtl',align='center'); y+=size*1.35
    d.line((330,1170,750,1170),fill=fg,width=3)
    d.text((540,1225),shape('نور | NOOR BOT'),font=footer,fill=fg,anchor='mm',direction='rtl')
    buf=io.BytesIO(); im.save(buf,format='PNG',optimize=True); buf.seek(0); return buf
async def handle(q,data,ctx):
    if data=='menu:dhikr_cards':
        ctx.user_data['card_waiting']=True
        from telegram import InlineKeyboardButton,InlineKeyboardMarkup
        await q.edit_message_text('🖼️ أرسل الذكر أو الآية التي تريد تحويلها إلى بطاقة مصوّرة (حتى 1200 حرف).',reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('🔙 رجوع',callback_data='back:home')]])); return True
    if data.startswith('card:theme:'):
        theme=int(data.rsplit(':',1)[1]); text=ctx.user_data.get('card_text','')
        try:
            buf=create_card(text,theme)
            from telegram import InlineKeyboardButton, InlineKeyboardMarkup
            share=InlineKeyboardMarkup([[InlineKeyboardButton('📤 مشاركة النص',switch_inline_query=text[:200])]])
            await q.message.reply_photo(photo=buf,caption='✨ بطاقة من نور | NOOR BOT\nيمكنك إعادة توجيه الصورة لأصدقائك.',reply_markup=share)
        except Exception as e: await q.message.reply_text('تعذر إنشاء الصورة: '+str(e)[:150])
        return True
    return False
async def handle_text(update,ctx):
    if not ctx.user_data.pop('card_waiting',False):return False
    text=(update.message.text or '').strip()
    if not text or len(text)>1200:
        ctx.user_data['card_waiting']=True; await update.message.reply_text('أرسل نصًا من 1 إلى 1200 حرف.'); return True
    ctx.user_data['card_text']=text
    from telegram import InlineKeyboardButton,InlineKeyboardMarkup
    rows=[[InlineKeyboardButton('🌿 أخضر وذهبي',callback_data='card:theme:0'),InlineKeyboardButton('🌌 أزرق وذهبي',callback_data='card:theme:1')],[InlineKeyboardButton('🌸 خمري هادئ',callback_data='card:theme:2'),InlineKeyboardButton('🩵 أزرق هادئ',callback_data='card:theme:3')],[InlineKeyboardButton('🔙 القائمة',callback_data='back:home')]]
    await update.message.reply_text('اختر قالب البطاقة:',reply_markup=InlineKeyboardMarkup(rows)); return True
