def money(n):
    return f"{int(n):,}".replace(",", " ") + " so'm"


def welcome_text(bot_username, chats=None):
    return (
        "💎 <b>DAROMAD PLUS</b> 💎\n\n"
        "Daromad platformasiga xush kelibsiz! Bu bot orqali siz:\n"
        "• 📢 Kanalga obuna bo'lib\n"
        "• 👥 Do'stlaringizni taklif qilib\n"
        "• 🎁 Har kuni bonus yig'ib\n"
        "• 💳 Balansingizni real pulga yechib\n"
        "olishingiz mumkin.\n\n"
        "👇 Quyidagi menyudan foydalaning:"
    )


def subscribe_text(chats=None):
    return (
        "📢 <b>Obuna talab qilinadi</b>\n\n"
        "Botdan to'liq foydalanish uchun quyidagi tugmalar orqali barcha kanal va chatlarga obuna bo'ling.\n\n"
        "Obuna bo'lgach <b>«✅ Obuna bo'ldim»</b> tugmasini bosing."
    )


def balance_text(u):
    return (
        "💰 <b>Balansim</b>\n\n"
        f"💵 Joriy balans: <b>{money(u['balance'])}</b>\n"
        f"👥 Referaldan: <b>{money(u['referral_earnings'])}</b>\n"
        f"🎁 Bonuslardan: <b>{money(u['bonus_earnings'])}</b>\n"
        f"💸 Yechish uchun yuborilgan: <b>{money(u['withdrawn_total'])}</b>\n"
        f"✅ To'langan: <b>{money(u['paid_total'])}</b>"
    )


def referral_text(bot_username, user_id, stats):
    link = f"https://t.me/{bot_username}?start={user_id}"
    return (
        "👥 <b>Referal taklif qilish</b>\n\n"
        "Do'stlaringizni taklif qiling va har bir faol referal uchun <b>500 so'm</b>dan mukofot oling!\n\n"
        f"🔗 <b>Sizning havolangiz:</b>\n<code>{link}</code>\n\n"
        f"👥 Taklif qilingan: <b>{stats['total']}</b>\n"
        f"✅ Muvaffaqiyatli: <b>{stats['rewarded']}</b>\n"
        f"⏳ Kutilmoqda: <b>{stats['pending']}</b>\n"
        f"💰 Referal daromadi: <b>{money(stats['earnings'])}</b>"
    )


def bonus_ready_text(amount):
    return f"🎉 Tabriklaymiz! Siz <b>{money(amount)}</b> bonus oldingiz!"


def bonus_wait_text(remaining):
    return (
        "⏳ <b>Kunlik bonus</b>\n\n"
        f"Keyingi bonusgacha hali vaqt bor.\n\n"
        f"⏱ Qolgan vaqt: <b>{remaining}</b>"
    )


def bonus_disabled_text():
    return "🎁 Kunlik bonus vaqtincha o'chirilgan. Iltimos, keyinroq qayta urinib ko'ring."


def withdraw_intro_text(balance, min_amount):
    return (
        "💳 <b>Pul yechish</b>\n\n"
        f"💵 Balansingiz: <b>{money(balance)}</b>\n"
        f"📌 Minimal summa: <b>{money(min_amount)}</b>\n\n"
        "Davom etish uchun to'lov usulini tanlang:"
    )


def withdraw_low_balance(balance, min_amount):
    return (
        "⚠️ <b>Balans yetarli emas</b>\n\n"
        f"Minimal yechish summasi: <b>{money(min_amount)}</b>\n"
        f"Sizning balansingiz: <b>{money(balance)}</b>"
    )


def withdraw_ask_card():
    return (
        "💳 <b>Karta raqamini kiriting</b>\n\n"
        "Humo yoki Uzcard karta raqamingizni yuboring (16 xonali raqam):"
    )


def withdraw_ask_amount(balance, min_amount):
    return (
        "💵 Yechiladigan summani kiriting (faqat raqam):\n\n"
        f"📌 Minimal: {money(min_amount)}\n"
        f"💰 Maksimal: {money(balance)}"
    )


def withdraw_confirm_text(method, card, amount, balance):
    return (
        "🧾 <b>Arizani tasdiqlash</b>\n\n"
        f"💳 Usul: <b>{method}</b>\n"
        f"💳 Karta: <code>{card}</code>\n"
        f"💵 Summa: <b>{money(amount)}</b>\n"
        f"💰 Qolgan balans: <b>{money(balance - amount)}</b>\n\n"
        "Tasdiqlasangiz summa balansingizdan band qilinadi va admin tekshiradi."
    )


def withdraw_done_text(wid, amount):
    return (
        f"✅ <b>So'rovingiz adminga yuborildi!</b>\n\n"
        f"🧾 Ariza raqami: <b>#{wid}</b>\n"
        f"💵 Summa: <b>{money(amount)}</b>\n\n"
        "⏳ Admin tasdiqlashini kuting."
    )


def withdraw_status_text(w):
    status_map = {
        "pending": "⏳ Kutilmoqda",
        "paid": "✅ To'landi",
        "rejected": "❌ Rad etildi",
    }
    st = status_map.get(w["status"], w["status"])
    text = (
        f"🧾 <b>Ariza #{w['id']}</b>\n\n"
        f"💵 Summa: <b>{money(w['amount'])}</b>\n"
        f"💳 Usul: {w['method']}\n"
        f"💳 Karta: <code>{w['card']}</code>\n"
        f"📌 Holat: {st}\n"
    )
    if w["tx_ref"]:
        text += f"🔖 Tranzaksiya: <code>{w['tx_ref']}</code>\n"
    return text


def help_text():
    return (
        "☎️ <b>Yordam</b>\n\n"
        "📌 <b>Bot qanday ishlaydi?</b>\n"
        "1. Kanalga obuna bo'ling 📢\n"
        "2. Kunlik bonus oling 🎁\n"
        "3. Do'stlaringizni taklif qiling 👥\n"
        "4. Balansingizni yeching 💳\n\n"
        "❓ Qanday muammo bo'lsa adminga yozing: @Bobur_637"
    )


def generic_error():
    return "❌ Xatolik yuz berdi. Iltimos, qayta urinib ko'ring."
