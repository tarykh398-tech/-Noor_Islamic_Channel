# -*- coding: utf-8 -*-
"""حاسبة زكاة المال - تعتمد على سعر الذهب الذي يدخله المستخدم."""
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

def menu(q,ctx):
    ctx.user_data['zakat_step']='amount'
    return q.edit_message_text('💰 **حاسبة زكاة المال**\nأرسل إجمالي المال الذي تملكه وتريد حساب زكاته (رقم فقط).',parse_mode='Markdown',reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('🔙 رجوع',callback_data='back:home')]]))
async def handle(q,data,ctx):
    if data=='menu:zakat': await menu(q,ctx); return True
    return False
async def handle_text(update,ctx):
    step=ctx.user_data.get('zakat_step')
    if not step:return False
    raw=(update.message.text or '').replace(',','').replace('٬','').strip()
    if step=='amount':
        try: v=float(raw)
        except ValueError: await update.message.reply_text('أرسل مبلغًا رقميًا صحيحًا.'); return True
        if v<=0: await update.message.reply_text('المبلغ يجب أن يكون أكبر من صفر.'); return True
        ctx.user_data['zakat_amount']=v; ctx.user_data['zakat_step']='currency'
        await update.message.reply_text('اكتب العملة (مثال: جنيه مصري، ريال، دولار).'); return True
    if step=='currency':
        if len(raw)>20 or not raw: await update.message.reply_text('اكتب اسم العملة باختصار.'); return True
        ctx.user_data['zakat_currency']=raw; ctx.user_data['zakat_step']='gold'
        await update.message.reply_text('أرسل سعر جرام الذهب عيار 24 بنفس العملة التي اخترتها (رقم فقط).'); return True
    if step=='gold':
        try: gold=float(raw)
        except ValueError: await update.message.reply_text('أرسل سعرًا رقميًا صحيحًا.'); return True
        if gold<=0: await update.message.reply_text('سعر الذهب يجب أن يكون أكبر من صفر.'); return True
        amount=ctx.user_data['zakat_amount']; currency=ctx.user_data['zakat_currency']; nisab=85*gold; due=amount>=nisab; zakat=amount*.025 if due else 0
        ctx.user_data.pop('zakat_step',None)
        msg=(f'💰 نتيجة حساب الزكاة\nالمبلغ: {amount:,.2f} {currency}\nسعر جرام الذهب: {gold:,.2f} {currency}\nالنصاب (85 جرامًا): {nisab:,.2f} {currency}\n\n'+('✅ بلغ المال النصاب؛ الزكاة المقدرة: ' + f'{zakat:,.2f} {currency} (2.5%).' if due else 'ℹ️ المبلغ أقل من النصاب وفق البيانات المدخلة؛ لا تظهر زكاة في هذه الحسبة.')+'\n\n⚠️ هذه حاسبة تقريبية، بافتراض اكتمال الحول وانطباق شروط الزكاة، ولا تخصم الديون أو الالتزامات. راجع دار الإفتاء أو جهة شرعية موثوقة للتأكد من حالتك.')
        await update.message.reply_text(msg,reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton('🔄 حساب جديد',callback_data='menu:zakat')],[InlineKeyboardButton('🔙 القائمة',callback_data='back:home')]])); return True
    return False
