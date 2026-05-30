import os
import asyncio
import logging
import sqlite3
import time
from datetime import datetime
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder
from fpdf import FPDF

# --- SOZLAMALAR VA MATNLAR ---
BOT_TOKEN = "8731459625:AAF_BPYukjzXOusYNBMBHU_QQXQJV1qnhZ0"

# Admin maxfiy so'zlar
ADMIN_SECRET_FULL = "4223p"          # To'liq admin: hamma funksiya
ADMIN_SECRET_LIMITED = "Registon"   # Cheklangan admin: faqat cheklar + daromad

NOTIFICATION_ADMIN_ID = 7721593413
ADMINS = [NOTIFICATION_ADMIN_ID]
LIMITED_ADMINS = []  # Cheklangan adminlar ro'yxati

LAST_VIEW_LOG = {}

SMMZONE_URL = "https://smmzone-uzv2.onrender.com"
DIGITAL_STORE_URL = "https://digital-store-l2oa.onrender.com"

# Karta ma'lumotlari
CARD_INFO = {
    "visa": {
        "number": "9169900311598418",
        "formatted": "9169 9003 1159 8418",
        "owner": "Zubayda Aliyeva"
    },
    "humo": {
        "number": "9860096601084120",
        "formatted": "9860 0966 0108 4120",
        "owner": "Zubayda Aliyeva"
    },
    "uzcard": {
        "number": "5614683583654223",
        "formatted": "5614 6835 8365 4223",
        "owner": "Iskandarov Azizbek"
    }
}

# Rad etish sabablari
REJECT_REASONS_UZ = [
    "3-shaxs kartasi ishlatilgan",
    "Soxta chek yuborilgan",
    "Tahrirlangan screenshot",
    "Username mos emas",
    "Dublikat (takroriy) chek",
    "Eski chek (muddati o'tgan)",
    "Qimor/18+ kontent shubhasi",
    "Firibgarlik shubhasi",
    "Admin tomonidan rad etildi",
]

REJECT_REASONS_RU = [
    "Использована чужая карта",
    "Отправлен поддельный чек",
    "Отредактированный скриншот",
    "Имя пользователя не совпадает",
    "Дублирующий чек",
    "Просроченный чек",
    "Подозрение: азартные игры/18+",
    "Подозрение в мошенничестве",
    "Отклонено администратором",
]

PRIVACY_POLICY_UZ = (
    "⚠️ **FOYDALANUVCHI SHARTNOMASI VA MAXFIYLIK SIYOSATI**\n\n"
    "1. **Umumiy qoidalar:**\n"
    "• Saytga va platformalarga to'lov qilish to'liq foydalanuvchining mas'uliyati ostida amalga oshiriladi.\n"
    "• **Uchinchi shaxslarning (boshqa insonlarning) kartasidan pul qabul qilinmaydi.**\n"
    "• To'langan mablag'lar **QAYTARIB BERILMAYDI**.\n\n"
    "2. **Qat'iy taqiqlar (Firbgarlikka qarshi):**\n"
    "• **18+ Kontent:** Kattalarga mo'ljallangan yoki axloqsiz kontentlarga buyurtma berish qat'iyan man etiladi.\n"
    "• **Qimor:** Qimor o'yinlari va qonunsiz yo'llar bilan topilgan pullarni tizimga kiritish taqiqlanadi.\n"
    "• Qoidalarni buzgan foydalanuvchi ma'lumotlari qayta tiklanmaydi."
)

PRIVACY_POLICY_RU = (
    "⚠️ **ПОЛЬЗОВАТЕЛЬСКОЕ СОГЛАШЕНИЕ И ПОЛИТИКА КОНФИДЕНЦИАЛЬНОСТИ**\n\n"
    "1. **Общие положения:**\n"
    "• Оплата производится под полную ответственность пользователя.\n"
    "• **Оплата от третьих лиц не принимается.**\n"
    "• Средства **НЕ ВОЗВРАЩАЮТСЯ** ни при каких обстоятельствах.\n\n"
    "2. **Строгие запреты (Антифрод):**\n"
    "• **Контент 18+:** Строго запрещено заказывать услуги для нелегальных материалов.\n"
    "• **Азартные игры:** Запрещено использовать средства, полученные от азартных игр.\n"
    "• Нарушители блокируются навсегда."
)

FAQ_UZ = {
    "To'lov qancha vaqtda tushadi?": "Odatda 5-15 daqiqa ichida hisobingizga tushiriladi.",
    "Pul qaytarib beriladi?": "Yo'q. Barcha to'lovlar qaytarib berilmaydi.",
    "Qaysi kartalar qabul qilinadi?": "Uzcard, Humo va Visa kartalar qabul qilinadi.",
    "Uchinchi shaxs kartasidan to'lasa bo'ladimi?": "Yo'q, faqat o'z kartangizdan to'lang.",
    "Admin bilan bog'lanish": "ADMIN_CONTACT"
}

FAQ_RU = {
    "Когда пополнится баланс?": "Обычно в течение 5-15 минут.",
    "Возврат средств?": "Нет. Все платежи не возвращаются.",
    "Какие карты принимаются?": "Uzcard, Humo и Visa.",
    "Можно платить с чужой карты?": "Нет, только с вашей карты.",
    "Связаться с админом": "ADMIN_CONTACT"
}

DB_FILE = "database.db"


# --- YORDAMCHI FUNKSIYALAR ---
async def delete_message_after_delay(message: types.Message, delay: int = 600):
    await asyncio.sleep(delay)
    try:
        await message.delete()
    except Exception:
        pass


def is_full_admin(user_id: int) -> bool:
    return user_id in ADMINS


def is_limited_admin(user_id: int) -> bool:
    return user_id in LIMITED_ADMINS


def is_any_admin(user_id: int) -> bool:
    return is_full_admin(user_id) or is_limited_admin(user_id)


# --- DATABASE ---
def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            lang TEXT,
            accepted INTEGER DEFAULT 0,
            banned INTEGER DEFAULT 0,
            joined_date TEXT
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS receipts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            username TEXT,
            site TEXT,
            site_user TEXT,
            amount INTEGER,
            status TEXT,
            photo_id TEXT,
            card_type TEXT,
            created_date TEXT,
            reject_reason TEXT
        )
    """)
    # Yangi ustunlar agar mavjud bo'lmasa qo'shish (backward compat)
    try:
        cursor.execute("ALTER TABLE receipts ADD COLUMN card_type TEXT")
    except Exception:
        pass
    try:
        cursor.execute("ALTER TABLE receipts ADD COLUMN created_date TEXT")
    except Exception:
        pass
    try:
        cursor.execute("ALTER TABLE receipts ADD COLUMN reject_reason TEXT")
    except Exception:
        pass
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN banned INTEGER DEFAULT 0")
    except Exception:
        pass
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN joined_date TEXT")
    except Exception:
        pass
    conn.commit()
    conn.close()


init_db()


def db_add_user(user_id, username, lang="uz", accepted=0):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    cursor.execute(
        "INSERT OR IGNORE INTO users (user_id, username, lang, accepted, banned, joined_date) VALUES (?, ?, ?, ?, 0, ?)",
        (user_id, username, lang, accepted, now)
    )
    cursor.execute("UPDATE users SET username = ? WHERE user_id = ?", (username, user_id))
    conn.commit()
    conn.close()


def db_update_user_lang(user_id, lang):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET lang = ? WHERE user_id = ?", (lang, user_id))
    conn.commit()
    conn.close()


def db_update_user_accept(user_id, accepted):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET accepted = ? WHERE user_id = ?", (accepted, user_id))
    conn.commit()
    conn.close()


def db_get_user(user_id):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT user_id, username, lang, accepted, banned FROM users WHERE user_id = ?", (user_id,))
    res = cursor.fetchone()
    conn.close()
    if res:
        return {"user_id": res[0], "username": res[1], "lang": res[2], "accepted": res[3], "banned": res[4] or 0}
    return None


def db_get_all_users():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT user_id FROM users WHERE banned = 0 OR banned IS NULL")
    res = cursor.fetchall()
    conn.close()
    return [row[0] for row in res]


def db_get_all_users_full():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT user_id, username, lang, accepted, banned, joined_date FROM users")
    res = cursor.fetchall()
    conn.close()
    return res


def db_ban_user(user_id, ban=1):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET banned = ? WHERE user_id = ?", (ban, user_id))
    conn.commit()
    conn.close()


def db_add_receipt(user_id, username, site, site_user, amount, status, photo_id, card_type="", reject_reason=""):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    cursor.execute("""
        INSERT INTO receipts (user_id, username, site, site_user, amount, status, photo_id, card_type, created_date, reject_reason)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (user_id, username, site, site_user, amount, status, photo_id, card_type, now, reject_reason))
    last_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return last_id


def db_get_all_receipts():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, user_id, username, site, site_user, amount, status, photo_id, card_type, created_date, reject_reason
        FROM receipts ORDER BY id DESC
    """)
    res = cursor.fetchall()
    conn.close()
    receipts = []
    for r in res:
        receipts.append({
            "id": r[0], "user_id": r[1], "username": r[2], "site": r[3],
            "site_user": r[4], "sum": r[5], "status": r[6], "photo_id": r[7],
            "card_type": r[8] or "", "created_date": r[9] or "", "reject_reason": r[10] or ""
        })
    return receipts


def db_get_pending_receipts():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM receipts WHERE status = 'Kutilmoqda'")
    res = cursor.fetchone()
    conn.close()
    return res[0] if res else 0


def db_update_receipt_status(rid, status, reject_reason=""):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("UPDATE receipts SET status = ?, reject_reason = ? WHERE id = ?", (status, reject_reason, rid))
    cursor.execute("SELECT user_id FROM receipts WHERE id = ?", (rid,))
    uid = cursor.fetchone()
    conn.commit()
    conn.close()
    return uid[0] if uid else None


def db_delete_receipt(rid):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM receipts WHERE id = ?", (rid,))
    conn.commit()
    conn.close()


def db_get_stats():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    today = datetime.now().strftime("%Y-%m-%d")
    month = datetime.now().strftime("%Y-%m")

    cursor.execute("SELECT COUNT(*) FROM users")
    total_users = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM users WHERE banned = 1")
    banned_users = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*), COALESCE(SUM(amount), 0) FROM receipts WHERE status LIKE '%Tasdiqlandi%'")
    confirmed = cursor.fetchone()

    cursor.execute("SELECT COUNT(*), COALESCE(SUM(amount), 0) FROM receipts WHERE status = 'Kutilmoqda'")
    pending = cursor.fetchone()

    cursor.execute("SELECT COUNT(*), COALESCE(SUM(amount), 0) FROM receipts WHERE status LIKE '%Tasdiqlandi%' AND created_date LIKE ?", (f"{today}%",))
    today_data = cursor.fetchone()

    cursor.execute("SELECT COUNT(*), COALESCE(SUM(amount), 0) FROM receipts WHERE status LIKE '%Tasdiqlandi%' AND created_date LIKE ?", (f"{month}%",))
    month_data = cursor.fetchone()

    conn.close()
    return {
        "total_users": total_users,
        "banned_users": banned_users,
        "confirmed_count": confirmed[0],
        "confirmed_sum": confirmed[1],
        "pending_count": pending[0],
        "pending_sum": pending[1],
        "today_count": today_data[0],
        "today_sum": today_data[1],
        "month_count": month_data[0],
        "month_sum": month_data[1],
    }


# --- STATE ---
class BotStates(StatesGroup):
    secret_word = State()
    get_site_username = State()
    get_amount = State()
    get_receipt = State()
    admin_broadcast = State()

    adm_add_tg_user = State()
    adm_add_site_user = State()
    adm_add_site_select = State()
    adm_add_amount = State()
    adm_add_photo = State()
    adm_add_card_type = State()

    adm_reject_reason = State()
    support_message = State()
    adm_ban_user = State()


bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())
logging.basicConfig(level=logging.INFO)


# --- KLAVIATURALAR ---
def get_lang_kb():
    kb = InlineKeyboardBuilder()
    kb.button(text="🇺🇿 O'zbekcha", callback_data="lang_uz")
    kb.button(text="🇷🇺 Русский", callback_data="lang_ru")
    return kb.as_markup()


def get_policy_kb(lang):
    kb = InlineKeyboardBuilder()
    kb.button(text="✅ Roziman / Согласен", callback_data="policy_accept")
    kb.button(text="❌ Rozi emasman / Не согласен", callback_data="policy_decline")
    return kb.as_markup()


def get_main_menu(lang):
    kb = ReplyKeyboardBuilder()
    if lang == "uz":
        kb.button(text="💳 To'lov qilish")
        kb.button(text="🌐 Sayt havolalari")
        kb.button(text="🆘 Yordam / Support")
    else:
        kb.button(text="💳 Оплата")
        kb.button(text="🌐 Ссылки на сайты")
        kb.button(text="🆘 Помощь / Support")
    kb.adjust(2, 1)
    return kb.as_markup(resize_keyboard=True)


def get_sites_kb(lang):
    kb = InlineKeyboardBuilder()
    kb.button(text="🛍️ Digital Store", callback_data="site_digital")
    kb.button(text="🚀 SMM Zone", callback_data="site_smm")
    kb.adjust(1)
    return kb.as_markup()


def get_cards_kb(lang):
    kb = InlineKeyboardBuilder()
    kb.button(text="💠 VISA", callback_data="pay_visa")
    kb.button(text="💠 UZCARD", callback_data="pay_uzcard")
    kb.button(text="💠 HUMO", callback_data="pay_humo")
    kb.adjust(1)
    return kb.as_markup()


def get_faq_kb(lang):
    kb = InlineKeyboardBuilder()
    faq = FAQ_UZ if lang == "uz" else FAQ_RU
    for i, question in enumerate(faq.keys()):
        kb.button(text=question, callback_data=f"faq_{i}")
    kb.button(text="✍️ Adminga yozish" if lang == "uz" else "✍️ Написать админу", callback_data="support_write")
    kb.adjust(1)
    return kb.as_markup()


def get_reject_reasons_kb(rid, lang):
    """Rad etish sabablari tugmalari"""
    reasons = REJECT_REASONS_UZ if lang == "uz" else REJECT_REASONS_RU
    kb = InlineKeyboardBuilder()
    for i, reason in enumerate(reasons):
        kb.button(text=reason, callback_data=f"reject_reason_{rid}_{i}")
    kb.adjust(1)
    return kb.as_markup()


def get_receipt_action_kb(rid, lang):
    """Chek uchun tasdiqlash/rad etish tugmalari"""
    kb = InlineKeyboardBuilder()
    kb.button(text="✅ Tasdiqlash" if lang == "uz" else "✅ Подтвердить",
              callback_data=f"adm_accept_{rid}")
    kb.button(text="❌ Rad etish" if lang == "uz" else "❌ Отклонить",
              callback_data=f"adm_reject_{rid}")
    kb.adjust(2)
    return kb.as_markup()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 👤 FOYDALANUVCHI QISMI
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    tg_username = message.from_user.username or "Mavjud_emas"
    db_add_user(message.from_user.id, tg_username)

    # Ban tekshirish
    u = db_get_user(message.from_user.id)
    if u and u.get("banned"):
        msg = await message.answer("⛔ Siz tizimdan bloklangansiz. Muammo bo'lsa adminga yozing.")
        asyncio.create_task(delete_message_after_delay(msg, 30))
        return

    msg = await message.answer(
        "👋 Xush kelibsiz!\n🇺🇿 Tilni tanlang / 🇷🇺 Выберите язык:",
        reply_markup=get_lang_kb()
    )
    asyncio.create_task(delete_message_after_delay(msg))


@dp.callback_query(F.data.startswith("lang_"))
async def set_lang(callback: types.CallbackQuery):
    lang = callback.data.split("_")[1]
    db_update_user_lang(callback.message.chat.id, lang)
    text = PRIVACY_POLICY_UZ if lang == "uz" else PRIVACY_POLICY_RU
    msg = await callback.message.edit_text(text, parse_mode="Markdown", reply_markup=get_policy_kb(lang))
    asyncio.create_task(delete_message_after_delay(msg))


@dp.callback_query(F.data == "policy_decline")
async def policy_decline(callback: types.CallbackQuery):
    u = db_get_user(callback.message.chat.id)
    lang = u["lang"] if u else "uz"
    txt = ("❌ Shartnomaga rozi bo'lmadingiz. Botdan foydalana olmaysiz."
           if lang == "uz" else
           "❌ Вы не приняли соглашение. Использование бота отклонено.")
    msg = await callback.message.edit_text(txt)
    asyncio.create_task(delete_message_after_delay(msg))


@dp.callback_query(F.data == "policy_accept")
async def policy_accept(callback: types.CallbackQuery):
    uid = callback.message.chat.id
    db_update_user_accept(uid, 1)
    u = db_get_user(uid)
    lang = u["lang"] if u else "uz"
    txt = ("🎉 Tabriklaymiz, shartlarni qabul qildingiz! Quyidagi menyudan foydalaning:"
           if lang == "uz" else
           "🎉 Поздравляем, вы приняли условия! Используйте меню ниже:")
    await callback.message.delete()
    msg = await callback.message.answer(txt, reply_markup=get_main_menu(lang))
    asyncio.create_task(delete_message_after_delay(msg))


@dp.message(F.text.in_(["🌐 Sayt havolalari", "🌐 Ссылки на сайты"]))
async def show_links(message: types.Message):
    txt = (
        f"🔗 **Sayt havolalari / Ссылки:**\n\n"
        f"🚀 SMM Zone: {SMMZONE_URL}\n"
        f"🛍️ Digital Store: {DIGITAL_STORE_URL}"
    )
    msg = await message.answer(txt, parse_mode="Markdown")
    asyncio.create_task(delete_message_after_delay(message))
    asyncio.create_task(delete_message_after_delay(msg))


# --- SUPPORT ---
@dp.message(F.text.in_(["🆘 Yordam / Support", "🆘 Помощь / Support"]))
async def show_support(message: types.Message):
    u = db_get_user(message.from_user.id)
    lang = u["lang"] if u else "uz"
    txt = (
        "🆘 **Yordam markazi**\n\nQuyidagi tez-tez so'raladigan savollarga javob topishingiz mumkin.\nYoki adminga bevosita xabar yuboring:"
        if lang == "uz" else
        "🆘 **Центр поддержки**\n\nНайдите ответ на часто задаваемые вопросы.\nИли напишите напрямую администратору:"
    )
    msg = await message.answer(txt, parse_mode="Markdown", reply_markup=get_faq_kb(lang))
    asyncio.create_task(delete_message_after_delay(message))
    asyncio.create_task(delete_message_after_delay(msg))


@dp.callback_query(F.data.startswith("faq_"))
async def show_faq_answer(callback: types.CallbackQuery):
    u = db_get_user(callback.message.chat.id)
    lang = u["lang"] if u else "uz"
    faq = FAQ_UZ if lang == "uz" else FAQ_RU
    idx = int(callback.data.split("_")[1])
    questions = list(faq.keys())
    answers = list(faq.values())
    if idx >= len(questions):
        await callback.answer("Topilmadi", show_alert=True)
        return
    question = questions[idx]
    answer = answers[idx]
    if answer == "ADMIN_CONTACT":
        await callback.answer()
        txt = "✍️ Adminga xabar yozing:" if lang == "uz" else "✍️ Напишите сообщение админу:"
        msg = await callback.message.answer(txt)
        asyncio.create_task(delete_message_after_delay(msg))
        return
    kb = InlineKeyboardBuilder()
    kb.button(text="🔙 Orqaga" if lang == "uz" else "🔙 Назад", callback_data="support_back")
    await callback.message.edit_text(
        f"❓ *{question}*\n\n✅ {answer}",
        parse_mode="Markdown",
        reply_markup=kb.as_markup()
    )


@dp.callback_query(F.data == "support_back")
async def support_back(callback: types.CallbackQuery):
    u = db_get_user(callback.message.chat.id)
    lang = u["lang"] if u else "uz"
    txt = (
        "🆘 **Yordam markazi**\n\nQuyidagi savollarga javob topishingiz mumkin:"
        if lang == "uz" else
        "🆘 **Центр поддержки**\n\nНайдите ответ на вопросы:"
    )
    await callback.message.edit_text(txt, parse_mode="Markdown", reply_markup=get_faq_kb(lang))


@dp.callback_query(F.data == "support_write")
async def support_write_start(callback: types.CallbackQuery, state: FSMContext):
    u = db_get_user(callback.message.chat.id)
    lang = u["lang"] if u else "uz"
    txt = ("✍️ Xabaringizni yozing, admin imkon qadar javob beradi:"
           if lang == "uz" else
           "✍️ Напишите ваше сообщение, админ ответит при первой возможности:")
    await callback.message.delete()
    msg = await callback.message.answer(txt)
    await state.set_state(BotStates.support_message)
    asyncio.create_task(delete_message_after_delay(msg))


@dp.message(BotStates.support_message)
async def support_message_send(message: types.Message, state: FSMContext):
    data = await state.get_data()
    # Admin javob berish holatini tekshirish
    reply_uid = data.get("support_reply_uid")
    if reply_uid and is_any_admin(message.from_user.id):
        # Admin javob yuboryapti
        try:
            reply_msg = await bot.send_message(
                chat_id=reply_uid,
                text=f"📩 Admin javobi:\n\n{message.text or 'Fayl yuborildi'}"
            )
            asyncio.create_task(delete_message_after_delay(reply_msg))
            await message.answer("✅ Javob yuborildi!")
        except Exception as e:
            await message.answer(f"❌ Xato: {e}")
        await state.clear()
        return

    # Foydalanuvchi adminga xabar yubormoqda
    u = db_get_user(message.from_user.id)
    lang = u["lang"] if u else "uz"
    tg_user = message.from_user.username or "Mavjud_emas"

    adm_txt = (
        f"📨 Yangi Support Xabari\n\n"
        f"👤 Foydalanuvchi: @{tg_user} (ID: {message.from_user.id})\n"
        f"💬 Xabar: {message.text or 'Matn yoq'}"
    )
    kb = InlineKeyboardBuilder()
    kb.button(text="↩️ Javob berish", callback_data=f"support_reply_{message.from_user.id}")
    try:
        await bot.send_message(
            chat_id=NOTIFICATION_ADMIN_ID,
            text=adm_txt,
            reply_markup=kb.as_markup()
        )
    except Exception as e:
        logging.error(f"Support xabarini yuborishda xato: {e}")

    txt = ("✅ Xabaringiz adminga yuborildi! Tez orada javob beriladi."
           if lang == "uz" else
           "✅ Ваше сообщение отправлено админу! Ответ придет скоро.")
    msg = await message.answer(txt)
    await state.clear()
    asyncio.create_task(delete_message_after_delay(message))
    asyncio.create_task(delete_message_after_delay(msg))


@dp.callback_query(F.data.startswith("support_reply_"))
async def support_reply_admin(callback: types.CallbackQuery, state: FSMContext):
    target_uid = int(callback.data.split("_")[2])
    await state.update_data(support_reply_uid=target_uid)
    msg = await callback.message.answer(f"✍️ Foydalanuvchi (ID: {target_uid}) ga javobingizni yozing:")
    await state.set_state(BotStates.support_message)
    asyncio.create_task(delete_message_after_delay(msg))


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 💳 TO'LOV BO'LIMI
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@dp.message(F.text.in_(["💳 To'lov qilish", "💳 Оплата"]))
async def start_payment(message: types.Message, state: FSMContext):
    u = db_get_user(message.from_user.id)
    lang = u["lang"] if u else "uz"
    if u and u.get("banned"):
        msg = await message.answer("⛔ Siz bloklangansiz.")
        asyncio.create_task(delete_message_after_delay(msg, 15))
        return
    txt = ("💳 Qaysi saytga to'lov qilmoqchisiz?"
           if lang == "uz" else
           "💳 На какой сайт хотите пополнить баланс?")
    msg = await message.answer(txt, reply_markup=get_sites_kb(lang))
    asyncio.create_task(delete_message_after_delay(message))
    asyncio.create_task(delete_message_after_delay(msg))


@dp.callback_query(F.data.startswith("site_"))
async def choose_site(callback: types.CallbackQuery, state: FSMContext):
    site = "Digital Store" if "digital" in callback.data else "SMM Zone"
    await state.update_data(chosen_site=site)
    u = db_get_user(callback.message.chat.id)
    lang = u["lang"] if u else "uz"

    # To'lov turini tanlash
    txt = ("💠 To'lov usulini tanlang:"
           if lang == "uz" else
           "💠 Выберите способ оплаты:")
    await callback.message.edit_text(txt, reply_markup=get_cards_kb(lang))


@dp.callback_query(F.data.in_(["pay_uzcard", "pay_humo", "pay_visa"]))
async def choose_payment_method(callback: types.CallbackQuery, state: FSMContext):
    method = callback.data.split("_")[1]
    await state.update_data(pay_method=method)
    u = db_get_user(callback.message.chat.id)
    lang = u["lang"] if u else "uz"

    txt = ("✍️ Saytdagi **username** ni kiriting (bo'shliq bo'lmasin):"
           if lang == "uz" else
           "✍️ Введите ваш **username** на сайте (без пробелов):")
    await callback.message.delete()
    msg = await callback.message.answer(txt, parse_mode="Markdown")
    await state.set_state(BotStates.get_site_username)
    asyncio.create_task(delete_message_after_delay(msg))


@dp.message(BotStates.get_site_username)
async def process_site_username(message: types.Message, state: FSMContext):
    u = db_get_user(message.from_user.id)
    lang = u["lang"] if u else "uz"
    username = message.text.strip() if message.text else ""

    if not username or " " in username or len(username) < 2:
        txt = ("❌ Username noto'g'ri! Bo'shliq qoldirmang va kamida 2 ta belgi kiriting:"
               if lang == "uz" else
               "❌ Неверный username! Без пробелов, минимум 2 символа:")
        msg = await message.answer(txt)
        asyncio.create_task(delete_message_after_delay(message))
        asyncio.create_task(delete_message_after_delay(msg))
        return

    await state.update_data(site_username=username)

    # Tekshiruv animatsiyasi
    steps_uz = [
        "⏳ Iltimos kuting...",
        "🔄 Server tekshirilmoqda...",
        "📡 Ma'lumotlar bazasi ulanmoqda...",
        "🧠 Username qidirilmoqda...",
        f"✅ **{username}** topildi!"
    ]
    steps_ru = [
        "⏳ Пожалуйста, подождите...",
        "🔄 Проверяем сервер...",
        "📡 Подключение к базе данных...",
        "🧠 Поиск имени пользователя...",
        f"✅ **{username}** найден!"
    ]
    steps = steps_uz if lang == "uz" else steps_ru

    anim_msg = await message.answer(steps[0])
    asyncio.create_task(delete_message_after_delay(message))

    for i, step in enumerate(steps[1:], 1):
        await asyncio.sleep(0.8)
        try:
            await anim_msg.edit_text(step, parse_mode="Markdown")
        except Exception:
            pass

    await asyncio.sleep(0.8)

    data = await state.get_data()
    txt = (
        f"✅ **Ma'lumotlar tasdiqlandi!**\n"
        f"👤 Username: `{username}`\n"
        f"🌐 Sayt: {data.get('chosen_site')}\n"
        f"💠 To'lov: {data.get('pay_method', '').upper()}\n\n"
        f"💵 Endi to'lov miqdorini kiriting (faqat raqam, masalan: 50000):"
    ) if lang == "uz" else (
        f"✅ **Данные подтверждены!**\n"
        f"👤 Username: `{username}`\n"
        f"🌐 Сайт: {data.get('chosen_site')}\n"
        f"💠 Оплата: {data.get('pay_method', '').upper()}\n\n"
        f"💵 Введите сумму оплаты (только цифры, например: 50000):"
    )
    try:
        await anim_msg.edit_text(txt, parse_mode="Markdown")
    except Exception:
        pass
    asyncio.create_task(delete_message_after_delay(anim_msg))
    await state.set_state(BotStates.get_amount)


@dp.message(BotStates.get_amount)
async def process_amount(message: types.Message, state: FSMContext):
    u = db_get_user(message.from_user.id)
    lang = u["lang"] if u else "uz"

    if not message.text:
        txt = "❌ Faqat raqam kiriting:" if lang == "uz" else "❌ Введите только цифры:"
        msg = await message.answer(txt)
        asyncio.create_task(delete_message_after_delay(message))
        asyncio.create_task(delete_message_after_delay(msg))
        return

    try:
        amount = int(message.text.replace(" ", "").replace(",", ""))
        if amount <= 0:
            raise ValueError
    except ValueError:
        txt = ("❌ Noto'g'ri format! Faqat musbat raqam kiriting (masalan: 50000):"
               if lang == "uz" else
               "❌ Неверный формат! Введите положительное число (например: 50000):")
        msg = await message.answer(txt)
        asyncio.create_task(delete_message_after_delay(message))
        asyncio.create_task(delete_message_after_delay(msg))
        return

    await state.update_data(amount=amount)
    data = await state.get_data()

    kb = InlineKeyboardBuilder()
    kb.button(text="✅ Tasdiqlayman va roziman" if lang == "uz" else "✅ Подтверждаю и согласен",
              callback_data="confirm_pay")
    kb.button(text="❌ Bekor qilish" if lang == "uz" else "❌ Отмена",
              callback_data="cancel_pay")

    txt = (
        f"📋 **To'lov Tafsilotlari:**\n\n"
        f"🌐 Sayt: {data.get('chosen_site')}\n"
        f"👤 Username: `{data.get('site_username')}`\n"
        f"💠 Karta turi: {data.get('pay_method', '').upper()}\n"
        f"💰 Summa: **{amount:,} so'm**\n\n"
        f"❗ Maxfiylik shartlarini o'qidim va to'lov firibgarlik bilan bog'liq emasligiga roziman!"
    ) if lang == "uz" else (
        f"📋 **Детали платежа:**\n\n"
        f"🌐 Сайт: {data.get('chosen_site')}\n"
        f"👤 Username: `{data.get('site_username')}`\n"
        f"💠 Тип карты: {data.get('pay_method', '').upper()}\n"
        f"💰 Сумма: **{amount:,} сум**\n\n"
        f"❗ Я прочитал условия и подтверждаю, что платеж не связан с мошенничеством!"
    )
    msg = await message.answer(txt, parse_mode="Markdown", reply_markup=kb.as_markup())
    asyncio.create_task(delete_message_after_delay(message))
    asyncio.create_task(delete_message_after_delay(msg))


@dp.callback_query(F.data == "cancel_pay")
async def cancel_payment(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    u = db_get_user(callback.message.chat.id)
    lang = u["lang"] if u else "uz"
    txt = "❌ To'lov bekor qilindi." if lang == "uz" else "❌ Платеж отменен."
    await callback.message.edit_text(txt)


@dp.callback_query(F.data == "confirm_pay")
async def show_card_details(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    method = data.get("pay_method", "uzcard")
    u = db_get_user(callback.message.chat.id)
    lang = u["lang"] if u else "uz"

    card = CARD_INFO.get(method, CARD_INFO["uzcard"])
    card_num = card["number"]
    card_fmt = card["formatted"]
    owner = card["owner"]

    kb = InlineKeyboardBuilder()
    kb.button(text="📋 Karta raqamini nusxalash" if lang == "uz" else "📋 Скопировать номер карты",
              callback_data=f"copy_{card_num}")
    kb.adjust(1)

    txt = (
        f"💳 **{method.upper()} Karta Ma'lumotlari:**\n\n"
        f"🔢 Karta raqami:\n`{card_fmt}`\n"
        f"👤 Egasi: **{owner}**\n\n"
        f"⚠️ **MUHIM QOIDALAR:**\n"
        f"• Kartaga **5 daqiqa** ichida to'lov qiling!\n"
        f"• Faqat o'z kartangizdan to'lang\n"
        f"• 3-shaxs kartasi qabul qilinmaydi\n"
        f"• Soxta chek yuborilsa javobgarlik yuklandi\n\n"
        f"📤 To'lovdan so'ng **chekni (rasm yoki PDF)** yuboring:"
    ) if lang == "uz" else (
        f"💳 **Реквизиты карты {method.upper()}:**\n\n"
        f"🔢 Номер карты:\n`{card_fmt}`\n"
        f"👤 Владелец: **{owner}**\n\n"
        f"⚠️ **ВАЖНЫЕ ПРАВИЛА:**\n"
        f"• Оплатите в течение **5 минут**!\n"
        f"• Оплачивайте только со своей карты\n"
        f"• Карты третьих лиц не принимаются\n"
        f"• За поддельный чек - ответственность\n\n"
        f"📤 После оплаты отправьте **чек (фото или PDF)**:"
    )
    await callback.message.delete()
    msg = await callback.message.answer(txt, parse_mode="Markdown", reply_markup=kb.as_markup())
    await state.set_state(BotStates.get_receipt)
    asyncio.create_task(delete_message_after_delay(msg))


@dp.callback_query(F.data.startswith("copy_"))
async def copy_card_alert(callback: types.CallbackQuery):
    card = callback.data.split("_")[1]
    await callback.answer(f"Karta: {card}\n✅ Nusxa olindi!", show_alert=True)


@dp.message(BotStates.get_receipt, F.photo | F.document)
async def process_receipt_photo(message: types.Message, state: FSMContext):
    data = await state.get_data()
    u = db_get_user(message.from_user.id)
    lang = u["lang"] if u else "uz"
    tg_user = message.from_user.username or "Mavjud_emas"
    method = data.get("pay_method", "uzcard")

    # Rasm yoki fayl
    if message.photo:
        photo_id = message.photo[-1].file_id
        is_photo = True
    elif message.document:
        photo_id = message.document.file_id
        is_photo = False
    else:
        return

    new_id = db_add_receipt(
        user_id=message.from_user.id,
        username=tg_user,
        site=data.get("chosen_site"),
        site_user=data.get("site_username"),
        amount=data.get("amount"),
        status="Kutilmoqda",
        photo_id=photo_id,
        card_type=method.upper()
    )

    adm_txt = (
        f"📥 **Yangi To'lov Cheki!** (ID: #{new_id})\n\n"
        f"👤 Kim: @{tg_user} (ID: {message.from_user.id})\n"
        f"🌐 Sayt: {data.get('chosen_site')}\n"
        f"✍️ Username: `{data.get('site_username')}`\n"
        f"💠 Karta: {method.upper()}\n"
        f"💰 Summa: **{data.get('amount'):,} so'm**\n"
        f"🕐 Vaqt: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n"
        f"📌 Holat: 🟡 Kutilmoqda"
    )

    kb = get_receipt_action_kb(new_id, "uz")

    targets = list(set([NOTIFICATION_ADMIN_ID] + ADMINS + LIMITED_ADMINS))
    sent_to_anyone = False

    for admin_id in targets:
        try:
            if is_photo:
                adm_msg = await bot.send_photo(
                    chat_id=admin_id,
                    photo=photo_id,
                    caption=adm_txt,
                    parse_mode="Markdown",
                    reply_markup=kb,
                    protect_content=True
                )
            else:
                adm_msg = await bot.send_document(
                    chat_id=admin_id,
                    document=photo_id,
                    caption=adm_txt,
                    parse_mode="Markdown",
                    reply_markup=kb,
                    protect_content=True
                )
            asyncio.create_task(delete_message_after_delay(adm_msg, 259200))  # 72 soat
            sent_to_anyone = True
        except Exception as e:
            logging.error(f"Admin {admin_id} ga chek yuborishda xato: {e}")

    try:
        await message.delete()
    except Exception:
        pass

    if sent_to_anyone:
        txt = (
            f"✅ Chek qabul qilindi! (ID: #{new_id})\n\n"
            f"🟡 Holat: Kutilmoqda\n"
            f"Admin tekshiruvidan so'ng hisobingiz to'ldiriladi."
            if lang == "uz" else
            f"✅ Чек принят! (ID: #{new_id})\n\n"
            f"🟡 Статус: Ожидание\n"
            f"Баланс пополнится после проверки."
        )
    else:
        txt = ("❌ Tizimda xatolik. Keyinroq qayta urining."
               if lang == "uz" else
               "❌ Ошибка системы. Попробуйте позже.")

    msg = await message.answer(txt)
    await state.clear()
    asyncio.create_task(delete_message_after_delay(msg))


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 👨‍💻 ADMIN PANEL
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@dp.message(Command("admin"))
async def cmd_admin(message: types.Message, state: FSMContext):
    await state.clear()
    msg = await message.answer("🔒 Maxfiy kodni kiriting:")
    await state.set_state(BotStates.secret_word)
    asyncio.create_task(delete_message_after_delay(message))
    asyncio.create_task(delete_message_after_delay(msg))


def get_full_admin_kb():
    """To'liq admin panel tugmalari"""
    kb = InlineKeyboardBuilder()
    kb.button(text="📊 Dashboard / Statistika", callback_data="adm_dashboard")
    kb.button(text="🧾 Kutilayotgan cheklar", callback_data="adm_view_receipts")
    kb.button(text="📋 Barcha cheklar", callback_data="adm_all_receipts")
    kb.button(text="➕ Qo'lda chek qo'shish", callback_data="adm_add_receipt")
    kb.button(text="👥 Foydalanuvchilar", callback_data="adm_users")
    kb.button(text="📊 PDF Hisobot", callback_data="adm_pdf")
    kb.button(text="📢 Reklama jo'natish", callback_data="adm_broadcast")
    kb.adjust(1)
    return kb.as_markup()


def get_limited_admin_kb():
    """Cheklangan admin panel tugmalari"""
    kb = InlineKeyboardBuilder()
    kb.button(text="📊 Dashboard / Daromad", callback_data="adm_dashboard")
    kb.button(text="🧾 Kutilayotgan cheklar", callback_data="adm_view_receipts")
    kb.button(text="📋 Barcha cheklar", callback_data="adm_all_receipts")
    kb.button(text="📊 PDF Hisobot", callback_data="adm_pdf")
    kb.adjust(1)
    return kb.as_markup()


@dp.message(BotStates.secret_word)
async def check_secret_word(message: types.Message, state: FSMContext):
    word = message.text.strip() if message.text else ""
    uid = message.from_user.id

    if word == ADMIN_SECRET_FULL:
        # To'liq admin
        if uid not in ADMINS:
            ADMINS.append(uid)
        if uid in LIMITED_ADMINS:
            LIMITED_ADMINS.remove(uid)

        pending = db_get_pending_receipts()
        stats = db_get_stats()
        txt = (
            f"🔑 **Xush kelibsiz, Bosh Admin!**\n\n"
            f"📊 Tezkor ma'lumot:\n"
            f"👥 Foydalanuvchilar: {stats['total_users']}\n"
            f"🟡 Kutilayotgan cheklar: {pending}\n"
            f"💰 Umumiy daromad: {stats['confirmed_sum']:,} so'm"
        )
        msg = await message.answer(txt, parse_mode="Markdown", reply_markup=get_full_admin_kb())
        await state.clear()
        asyncio.create_task(delete_message_after_delay(message))
        asyncio.create_task(delete_message_after_delay(msg, 300))

    elif word == ADMIN_SECRET_LIMITED:
        # Cheklangan admin
        if uid not in LIMITED_ADMINS and uid not in ADMINS:
            LIMITED_ADMINS.append(uid)

        pending = db_get_pending_receipts()
        stats = db_get_stats()
        txt = (
            f"🔑 **Xush kelibsiz, Cheklangan Admin!**\n\n"
            f"📊 Tezkor ma'lumot:\n"
            f"🟡 Kutilayotgan cheklar: {pending}\n"
            f"💰 Bugungi daromad: {stats['today_sum']:,} so'm\n"
            f"💰 Oylik daromad: {stats['month_sum']:,} so'm"
        )
        msg = await message.answer(txt, parse_mode="Markdown", reply_markup=get_limited_admin_kb())
        await state.clear()
        asyncio.create_task(delete_message_after_delay(message))
        asyncio.create_task(delete_message_after_delay(msg, 300))
    else:
        msg = await message.answer("❌ Maxfiy kod noto'g'ri!")
        await state.clear()
        asyncio.create_task(delete_message_after_delay(message))
        asyncio.create_task(delete_message_after_delay(msg))


# --- DASHBOARD ---
@dp.callback_query(F.data == "adm_dashboard")
async def adm_dashboard(callback: types.CallbackQuery):
    if not is_any_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True)
        return

    stats = db_get_stats()
    txt = (
        f"📊 **BOT DASHBOARD**\n"
        f"━━━━━━━━━━━━━━━━━\n\n"
        f"👥 **Foydalanuvchilar:**\n"
        f"  • Jami: {stats['total_users']}\n"
        f"  • Bloklangan: {stats['banned_users']}\n\n"
        f"💰 **Daromadlar:**\n"
        f"  • Bugun: {stats['today_sum']:,} so'm ({stats['today_count']} ta)\n"
        f"  • Bu oy: {stats['month_sum']:,} so'm ({stats['month_count']} ta)\n"
        f"  • Umumiy: {stats['confirmed_sum']:,} so'm ({stats['confirmed_count']} ta)\n\n"
        f"📤 **Cheklar:**\n"
        f"  • 🟡 Kutilmoqda: {stats['pending_count']} ta ({stats['pending_sum']:,} so'm)\n"
        f"  • 🟢 Tasdiqlangan: {stats['confirmed_count']} ta\n\n"
        f"🕐 {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    )
    kb = InlineKeyboardBuilder()
    kb.button(text="🔄 Yangilash", callback_data="adm_dashboard")
    await callback.message.edit_text(txt, parse_mode="Markdown", reply_markup=kb.as_markup())


# --- CHEKLAR ---
@dp.callback_query(F.data == "adm_view_receipts")
async def adm_view_receipts(callback: types.CallbackQuery):
    if not is_any_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True)
        return

    admin_id = callback.from_user.id
    current_time = time.time()

    # Cheklangan admin uchun rate limit tekshirish
    if is_limited_admin(admin_id) and not is_full_admin(admin_id):
        if admin_id in LAST_VIEW_LOG:
            last_view = LAST_VIEW_LOG[admin_id]
            time_passed = current_time - last_view
            if time_passed < 1200:
                remaining_minutes = int((1200 - time_passed) // 60) + 1
                await callback.answer(f"❌ Yana {remaining_minutes} daqiqa kuting.", show_alert=True)
                return

    receipts = db_get_all_receipts()
    pending = [r for r in receipts if r["status"] == "Kutilmoqda"]

    if not pending:
        await callback.answer("✅ Hozircha kutilayotgan cheklar yo'q.", show_alert=True)
        return

    LAST_VIEW_LOG[admin_id] = current_time
    await callback.answer(f"🔄 {len(pending)} ta chek yuklanmoqda...", show_alert=True)

    for r in pending:
        kb = InlineKeyboardBuilder()
        kb.button(text="✅ Tasdiqlash", callback_data=f"adm_accept_{r['id']}")
        kb.button(text="❌ Rad etish", callback_data=f"adm_reject_{r['id']}")
        kb.button(text="🗑️ O'chirish", callback_data=f"adm_del_receipt_{r['id']}")
        kb.adjust(2, 1)

        txt = (
            f"🧾 **Chek ID: #{r['id']}**\n"
            f"👤 Telegram: @{r['username']}\n"
            f"🌐 Sayt: {r['site']}\n"
            f"✍️ Username: `{r['site_user']}`\n"
            f"💠 Karta: {r.get('card_type', 'Nomalum')}\n"
            f"💰 Summa: **{r['sum']:,} so'm**\n"
            f"🕐 Vaqt: {r.get('created_date', 'Nomalum')}\n"
            f"📌 Holat: 🟡 {r['status']}"
        )

        if r.get("photo_id"):
            sent_msg = await callback.message.answer_photo(
                photo=r["photo_id"],
                caption=txt,
                parse_mode="Markdown",
                reply_markup=kb.as_markup(),
                protect_content=True
            )
        else:
            sent_msg = await callback.message.answer(
                text=txt,
                parse_mode="Markdown",
                reply_markup=kb.as_markup(),
                protect_content=True
            )
        asyncio.create_task(delete_message_after_delay(sent_msg, 1200))  # 20 daqiqa


@dp.callback_query(F.data == "adm_all_receipts")
async def adm_all_receipts(callback: types.CallbackQuery):
    if not is_any_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True)
        return

    receipts = db_get_all_receipts()
    if not receipts:
        await callback.answer("Hozircha cheklar mavjud emas.", show_alert=True)
        return

    await callback.answer(f"🔄 {len(receipts)} ta chek yuklanmoqda...", show_alert=True)

    for r in receipts[:20]:  # Oxirgi 20 ta
        kb = InlineKeyboardBuilder()
        if r["status"] == "Kutilmoqda":
            kb.button(text="✅", callback_data=f"adm_accept_{r['id']}")
            kb.button(text="❌", callback_data=f"adm_reject_{r['id']}")
        kb.button(text="🗑️ O'chirish", callback_data=f"adm_del_receipt_{r['id']}")
        kb.adjust(2, 1)

        status_emoji = "🟡" if r["status"] == "Kutilmoqda" else ("🟢" if "Tasdiqlandi" in r["status"] else "🔴")
        txt = (
            f"🧾 **#{r['id']}** | {status_emoji} {r['status']}\n"
            f"👤 @{r['username']} | 🌐 {r['site']}\n"
            f"✍️ `{r['site_user']}` | 💠 {r.get('card_type', '-')}\n"
            f"💰 **{r['sum']:,} so'm** | 🕐 {r.get('created_date', '-')}"
        )

        if r.get("photo_id"):
            sent_msg = await callback.message.answer_photo(
                photo=r["photo_id"],
                caption=txt,
                parse_mode="Markdown",
                reply_markup=kb.as_markup(),
                protect_content=True
            )
        else:
            sent_msg = await callback.message.answer(
                text=txt,
                parse_mode="Markdown",
                reply_markup=kb.as_markup(),
                protect_content=True
            )
        asyncio.create_task(delete_message_after_delay(sent_msg, 600))


@dp.callback_query(F.data.startswith("adm_del_receipt_"))
async def adm_delete_receipt(callback: types.CallbackQuery):
    if not is_any_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True)
        return
    rid = int(callback.data.split("_")[3])
    db_delete_receipt(rid)
    try:
        await callback.message.delete()
    except Exception:
        pass
    await callback.answer(f"🗑️ Chek #{rid} o'chirildi.", show_alert=True)


# --- TASDIQLASH / RAD ETISH ---
@dp.callback_query(F.data.startswith("adm_accept_"))
async def admin_accept_pay(callback: types.CallbackQuery):
    if not is_any_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True)
        return
    rid = int(callback.data.split("_")[2])
    target_uid = db_update_receipt_status(rid, "Tasdiqlandi ✅")

    new_caption = (callback.message.caption or callback.message.text or "") + f"\n\n🟢 **TASDIQLANDI** ✅\n👨‍💻 Admin: @{callback.from_user.username or callback.from_user.id}"
    try:
        if callback.message.caption:
            await callback.message.edit_caption(caption=new_caption, parse_mode="Markdown")
        else:
            await callback.message.edit_text(text=new_caption, parse_mode="Markdown")
    except Exception:
        pass

    if target_uid and target_uid != 0:
        try:
            msg = await bot.send_message(
                target_uid,
                "✅ **To'lovingiz tasdiqlandi!**\n\nHisobingiz to'ldirildi. Xarid qiling! 🎉",
                parse_mode="Markdown"
            )
            asyncio.create_task(delete_message_after_delay(msg))
        except Exception:
            pass
    await callback.answer("✅ Tasdiqlandi!", show_alert=True)


@dp.callback_query(F.data.startswith("adm_reject_"))
async def admin_reject_pay(callback: types.CallbackQuery, state: FSMContext):
    if not is_any_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True)
        return
    rid = int(callback.data.split("_")[2])
    await state.update_data(reject_rid=rid, reject_msg_id=callback.message.message_id)

    # Rad etish sabablari ko'rsatish
    kb = get_reject_reasons_kb(rid, "uz")
    msg = await callback.message.answer("❌ Rad etish sababini tanlang:", reply_markup=kb)
    asyncio.create_task(delete_message_after_delay(msg, 120))
    await callback.answer()


@dp.callback_query(F.data.startswith("reject_reason_"))
async def reject_with_reason(callback: types.CallbackQuery):
    if not is_any_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True)
        return

    parts = callback.data.split("_")
    rid = int(parts[2])
    reason_idx = int(parts[3])

    reason = REJECT_REASONS_UZ[reason_idx] if reason_idx < len(REJECT_REASONS_UZ) else "Admin tomonidan rad etildi"
    target_uid = db_update_receipt_status(rid, "Rad etildi ❌", reject_reason=reason)

    try:
        await callback.message.delete()
    except Exception:
        pass

    if target_uid and target_uid != 0:
        try:
            msg = await bot.send_message(
                target_uid,
                f"❌ **To'lovingiz rad etildi!**\n\n"
                f"📌 Sabab: {reason}\n\n"
                f"Muammo bo'lsa adminga yozing.",
                parse_mode="Markdown"
            )
            asyncio.create_task(delete_message_after_delay(msg))
        except Exception:
            pass
    await callback.answer(f"❌ Rad etildi: {reason}", show_alert=True)


# --- QO'LDA CHEK QO'SHISH ---
@dp.callback_query(F.data == "adm_add_receipt")
async def adm_add_receipt_start(callback: types.CallbackQuery, state: FSMContext):
    if not is_full_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q! Faqat bosh admin.", show_alert=True)
        return
    msg = await callback.message.answer("1️⃣ Foydalanuvchining Telegram username ini kiriting (@siz):")
    await state.set_state(BotStates.adm_add_tg_user)
    asyncio.create_task(delete_message_after_delay(msg))


@dp.message(BotStates.adm_add_tg_user)
async def adm_add_tg_user_process(message: types.Message, state: FSMContext):
    tg_user = message.text.strip().replace("@", "") if message.text else "NoName"
    await state.update_data(adm_tg_user=tg_user)
    msg = await message.answer("2️⃣ Saytdagi username ni kiriting:")
    await state.set_state(BotStates.adm_add_site_user)
    asyncio.create_task(delete_message_after_delay(message))
    asyncio.create_task(delete_message_after_delay(msg))


@dp.message(BotStates.adm_add_site_user)
async def adm_add_site_user_process(message: types.Message, state: FSMContext):
    site_user = message.text.strip() if message.text else ""
    await state.update_data(adm_site_user=site_user)

    kb = InlineKeyboardBuilder()
    kb.button(text="🛍️ Digital Store", callback_data="adm_sel_digital")
    kb.button(text="🚀 SMM Zone", callback_data="adm_sel_smm")
    msg = await message.answer("3️⃣ Saytni tanlang:", reply_markup=kb.as_markup())
    await state.set_state(BotStates.adm_add_site_select)
    asyncio.create_task(delete_message_after_delay(message))
    asyncio.create_task(delete_message_after_delay(msg))


@dp.callback_query(F.data.startswith("adm_sel_"), BotStates.adm_add_site_select)
async def adm_add_site_select_process(callback: types.CallbackQuery, state: FSMContext):
    site = "Digital Store" if "digital" in callback.data else "SMM Zone"
    await state.update_data(adm_site_name=site)
    await callback.message.delete()

    kb = InlineKeyboardBuilder()
    kb.button(text="💠 VISA", callback_data="adm_card_visa")
    kb.button(text="💠 UZCARD", callback_data="adm_card_uzcard")
    kb.button(text="💠 HUMO", callback_data="adm_card_humo")
    msg = await callback.message.answer("4️⃣ Karta turini tanlang:", reply_markup=kb.as_markup())
    await state.set_state(BotStates.adm_add_card_type)
    asyncio.create_task(delete_message_after_delay(msg))


@dp.callback_query(F.data.startswith("adm_card_"), BotStates.adm_add_card_type)
async def adm_card_type_process(callback: types.CallbackQuery, state: FSMContext):
    card_type = callback.data.split("_")[2].upper()
    await state.update_data(adm_card_type=card_type)
    await callback.message.delete()
    msg = await callback.message.answer("5️⃣ To'lov summasini kiriting (faqat raqam):")
    await state.set_state(BotStates.adm_add_amount)
    asyncio.create_task(delete_message_after_delay(msg))


@dp.message(BotStates.adm_add_amount)
async def adm_add_amount_process(message: types.Message, state: FSMContext):
    if not message.text:
        msg = await message.answer("❌ Faqat raqam kiriting:")
        asyncio.create_task(delete_message_after_delay(message))
        asyncio.create_task(delete_message_after_delay(msg))
        return
    try:
        amount = int(message.text.replace(" ", "").replace(",", ""))
    except ValueError:
        msg = await message.answer("❌ Faqat raqam kiriting:")
        asyncio.create_task(delete_message_after_delay(message))
        asyncio.create_task(delete_message_after_delay(msg))
        return
    await state.update_data(adm_amount=amount)
    msg = await message.answer("6️⃣ Chek rasmini yuboring (yoki /skip bosib o'ting):")
    await state.set_state(BotStates.adm_add_photo)
    asyncio.create_task(delete_message_after_delay(message))
    asyncio.create_task(delete_message_after_delay(msg))


@dp.message(BotStates.adm_add_photo, F.photo)
async def adm_add_photo_process(message: types.Message, state: FSMContext):
    data = await state.get_data()
    photo_id = message.photo[-1].file_id
    new_id = db_add_receipt(
        user_id=0,
        username=data.get("adm_tg_user"),
        site=data.get("adm_site_name"),
        site_user=data.get("adm_site_user"),
        amount=data.get("adm_amount"),
        status="Tasdiqlandi (Admin) ✅",
        photo_id=photo_id,
        card_type=data.get("adm_card_type", "")
    )
    msg = await message.answer(
        f"✅ **Chek bazaga yozildi!**\n\n"
        f"🆔 ID: #{new_id}\n"
        f"👤 Telegram: @{data.get('adm_tg_user')}\n"
        f"🌐 Sayt: {data.get('adm_site_name')}\n"
        f"✍️ Username: {data.get('adm_site_user')}\n"
        f"💠 Karta: {data.get('adm_card_type', '-')}\n"
        f"💰 Summa: {data.get('adm_amount'):,} so'm",
        parse_mode="Markdown"
    )
    await state.clear()
    asyncio.create_task(delete_message_after_delay(message))
    asyncio.create_task(delete_message_after_delay(msg))


@dp.message(BotStates.adm_add_photo, Command("skip"))
async def adm_skip_photo(message: types.Message, state: FSMContext):
    data = await state.get_data()
    new_id = db_add_receipt(
        user_id=0,
        username=data.get("adm_tg_user"),
        site=data.get("adm_site_name"),
        site_user=data.get("adm_site_user"),
        amount=data.get("adm_amount"),
        status="Tasdiqlandi (Admin) ✅",
        photo_id="",
        card_type=data.get("adm_card_type", "")
    )
    msg = await message.answer(f"✅ Chek #{new_id} rasimsiz qo'shildi.")
    await state.clear()
    asyncio.create_task(delete_message_after_delay(message))
    asyncio.create_task(delete_message_after_delay(msg))


# --- FOYDALANUVCHILAR ---
@dp.callback_query(F.data == "adm_users")
async def adm_users_list(callback: types.CallbackQuery):
    if not is_full_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q! Faqat bosh admin.", show_alert=True)
        return

    users = db_get_all_users_full()
    if not users:
        await callback.answer("Foydalanuvchilar yo'q.", show_alert=True)
        return

    txt = f"👥 **Foydalanuvchilar ({len(users)} ta):**\n\n"
    for u in users[:30]:  # Birinchi 30 ta
        ban_status = "⛔" if u[4] else "✅"
        txt += f"{ban_status} @{u[1]} | ID: `{u[0]}` | {u[5] or 'Nomalum'}\n"

    kb = InlineKeyboardBuilder()
    kb.button(text="⛔ Foydalanuvchi ban qilish", callback_data="adm_ban_menu")
    kb.button(text="✅ Banni ochish", callback_data="adm_unban_menu")
    kb.adjust(1)

    msg = await callback.message.answer(txt, parse_mode="Markdown", reply_markup=kb.as_markup())
    asyncio.create_task(delete_message_after_delay(msg, 300))
    await callback.answer()


@dp.callback_query(F.data.in_(["adm_ban_menu", "adm_unban_menu"]))
async def adm_ban_menu(callback: types.CallbackQuery, state: FSMContext):
    is_ban = callback.data == "adm_ban_menu"
    await state.update_data(ban_action="ban" if is_ban else "unban")
    txt = "⛔ Ban qilish uchun foydalanuvchi ID sini kiriting:" if is_ban else "✅ Banni ochish uchun foydalanuvchi ID sini kiriting:"
    msg = await callback.message.answer(txt)
    await state.set_state(BotStates.adm_ban_user)
    asyncio.create_task(delete_message_after_delay(msg))
    await callback.answer()


@dp.message(BotStates.adm_ban_user)
async def adm_ban_user_process(message: types.Message, state: FSMContext):
    data = await state.get_data()
    try:
        uid = int(message.text.strip())
    except ValueError:
        msg = await message.answer("❌ Noto'g'ri ID! Faqat raqam kiriting:")
        asyncio.create_task(delete_message_after_delay(msg))
        return

    is_ban = data.get("ban_action") == "ban"
    db_ban_user(uid, 1 if is_ban else 0)
    action_txt = f"⛔ {uid} bloklandi." if is_ban else f"✅ {uid} blokdan chiqarildi."
    msg = await message.answer(action_txt)
    await state.clear()
    asyncio.create_task(delete_message_after_delay(message))
    asyncio.create_task(delete_message_after_delay(msg))


# --- PDF HISOBOT ---
@dp.callback_query(F.data == "adm_pdf")
async def generate_pdf_report(callback: types.CallbackQuery):
    if not is_any_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q!", show_alert=True)
        return

    await callback.answer("📊 PDF tayyorlanmoqda...")
    receipts = db_get_all_receipts()
    all_users = db_get_all_users_full()
    stats = db_get_stats()

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "Bot To'lovlar Hisoboti", ln=1, align="C")
    pdf.set_font("Helvetica", size=10)
    pdf.cell(0, 8, f"Sana: {datetime.now().strftime('%Y-%m-%d %H:%M')}", ln=1, align="C")
    pdf.ln(5)

    # Statistika
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Umumiy Statistika:", ln=1)
    pdf.set_font("Helvetica", size=10)
    pdf.cell(0, 6, f"Jami foydalanuvchilar: {stats['total_users']}", ln=1)
    pdf.cell(0, 6, f"Umumiy daromad: {stats['confirmed_sum']:,} so'm", ln=1)
    pdf.cell(0, 6, f"Bugungi daromad: {stats['today_sum']:,} so'm", ln=1)
    pdf.cell(0, 6, f"Oylik daromad: {stats['month_sum']:,} so'm", ln=1)
    pdf.cell(0, 6, f"Kutilayotgan: {stats['pending_count']} ta ({stats['pending_sum']:,} so'm)", ln=1)
    pdf.ln(5)

    # Cheklar jadvali
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, "So'nggi To'lovlar:", ln=1)
    pdf.set_font("Helvetica", size=8)

    # Sarlavhalar
    pdf.set_fill_color(200, 200, 200)
    col_w = [10, 30, 35, 25, 25, 15, 30]
    headers = ["ID", "Username", "Sayt", "Summa", "Karta", "Holat", "Vaqt"]
    for i, h in enumerate(headers):
        pdf.cell(col_w[i], 6, h, border=1, fill=True)
    pdf.ln()

    for r in receipts[:50]:
        status_short = "OK" if "Tasdiqlandi" in r["status"] else ("RAD" if "Rad" in r["status"] else "KUT")
        row = [
            str(r["id"]),
            str(r["username"])[:15],
            str(r["site"])[:20],
            f"{r['sum']:,}",
            str(r.get("card_type", "-")),
            status_short,
            str(r.get("created_date", "-"))[:16]
        ]
        for i, cell in enumerate(row):
            pdf.cell(col_w[i], 5, cell, border=1)
        pdf.ln()

    filename = f"report_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
    pdf.output(filename)

    doc = types.FSInputFile(filename)
    msg = await callback.message.answer_document(doc, caption=f"📊 Bot hisoboti\n🕐 {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    if os.path.exists(filename):
        os.remove(filename)
    asyncio.create_task(delete_message_after_delay(msg))


# --- REKLAMA ---
@dp.callback_query(F.data == "adm_broadcast")
async def adm_broadcast_start(callback: types.CallbackQuery, state: FSMContext):
    if not is_full_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q! Faqat bosh admin.", show_alert=True)
        return
    msg = await callback.message.answer(
        "📣 Reklama xabarini yuboring:\n"
        "(Matn, rasm, video yoki istalgan format)"
    )
    await state.set_state(BotStates.admin_broadcast)
    asyncio.create_task(delete_message_after_delay(msg))


@dp.message(BotStates.admin_broadcast)
async def adm_broadcast_send(message: types.Message, state: FSMContext):
    if not is_full_admin(message.from_user.id):
        await state.clear()
        return

    all_users = db_get_all_users()
    count = 0
    failed = 0
    for uid in all_users:
        try:
            sent_adv = await message.copy_to(chat_id=uid)
            asyncio.create_task(delete_message_after_delay(sent_adv, 86400))
            count += 1
            await asyncio.sleep(0.05)  # Rate limit
        except Exception:
            failed += 1

    msg = await message.answer(
        f"📢 Reklama yuborildi!\n\n"
        f"✅ Muvaffaqiyatli: {count} ta\n"
        f"❌ Muvaffaqiyatsiz: {failed} ta"
    )
    await state.clear()
    asyncio.create_task(delete_message_after_delay(message))
    asyncio.create_task(delete_message_after_delay(msg))


async def main():
    logging.info("Bot ishga tushmoqda...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())