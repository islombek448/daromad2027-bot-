import logging
from datetime import datetime, timezone, timedelta

from telegram import Update
from telegram.ext import ContextTypes

import db
import texts
from keyboards import (
    main_menu_kb, subscribe_kb, back_kb, withdraw_method_kb,
    withdraw_confirm_kb,
)

log = logging.getLogger(__name__)

MEMBER_STATUSES = {"member", "administrator", "creator"}


def bot_username(context):
    return context.bot_data.get("bot_username")


def _chat_id(ref):
    """ref: '@name', 'name', '-100123...', '123' -> getChatMember uchun id."""
    if ref.startswith("@"):
        return ref
    if ref.lstrip("-").isdigit():
        return int(ref)
    return f"@{ref}"


async def check_one_chat(context, ref, user_id):
    try:
        member = await context.bot.get_chat_member(chat_id=_chat_id(ref), user_id=user_id)
        return member.status in MEMBER_STATUSES
    except Exception as e:
        log.warning("Obuna tekshiruvi xatosi (chat=%s, user=%s): %s", ref, user_id, e)
        return False


async def missing_subscriptions(context, user_id):
    """Obuna bo'lmagan chatlar ro'yxati."""
    if db.is_admin(user_id):
        return []
    if not db.setting_flag("subscription_required", "1"):
        return []
    chats = db.get_required_chats()
    if not chats:
        return []
    missing = []
    for ch in chats:
        if not await check_one_chat(context, ch["ref"], user_id):
            missing.append(ch)
    return missing


async def is_subscribed(context, user_id):
    return len(await missing_subscriptions(context, user_id)) == 0


async def subscribed_or_prompt(update, context, user):
    """Returns True if user may use the bot; otherwise sends subscribe prompt."""
    missing = await missing_subscriptions(context, user["user_id"])
    if not missing:
        return True
    msg = update.effective_message
    if msg:
        await msg.reply_text(
            texts.subscribe_text(missing),
            parse_mode="HTML",
            reply_markup=subscribe_kb(missing),
        )
    return False


def parse_payload(payload):
    if payload and payload.isdigit():
        return int(payload)
    return None


async def ensure_user(update, context):
    u = update.effective_user
    user = db.get_user(u.id)
    if user is None:
        referrer_id = parse_payload(context.args[0] if context.args else None)
        if referrer_id == u.id:
            referrer_id = None
        if referrer_id and db.get_user(referrer_id) is None:
            referrer_id = None
        user = db.create_user(u.id, u.username, u.first_name, referrer_id)
        db.log_admin(0, "user_join", f"{u.id} ref={referrer_id}") if referrer_id else None
    else:
        db.update_user_profile(u.id, u.username, u.first_name)
    return user


async def send_main_menu(message, context, user_id=None):
    uname = bot_username(context) or "bot"
    is_adm = db.is_admin(user_id) if user_id else False
    await message.reply_text(
        texts.welcome_text(uname),
        parse_mode="HTML",
        reply_markup=main_menu_kb(is_admin=is_adm),
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = await ensure_user(update, context)
    if db.is_admin(user["user_id"]):
        from keyboards import admin_menu_kb
        await update.message.reply_text(
            "🛡 <b>Admin panel</b>", parse_mode="HTML", reply_markup=admin_menu_kb()
        )
        return
    if not await subscribed_or_prompt(update, context, user):
        return
    await send_main_menu(update.message, context, user["user_id"])


async def sub_check(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user = db.get_user(query.from_user.id)
    if user is None:
        user = db.create_user(query.from_user.id, query.from_user.username, query.from_user.first_name)
    missing = await missing_subscriptions(context, query.from_user.id)
    if not missing:
        await query.answer("✅ Obuna tasdiqlandi!")
        uname = bot_username(context) or "bot"
        chats = db.get_required_chats()
        await query.edit_message_text(
            texts.welcome_text(uname),
            parse_mode="HTML",
            reply_markup=main_menu_kb(is_admin=db.is_admin(query.from_user.id)),
        )
    else:
        names = ", ".join(m.get("title") or m["ref"] for m in missing)
        await query.answer(
            f"❌ Siz obuna bo'lmagansiz!\n\nObuna bo'ling: {names}",
            show_alert=True,
        )


async def menu_home(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["wstate"] = None
    user = db.get_user(query.from_user.id)
    if user and await subscribed_or_prompt(update, context, user):
        uname = bot_username(context) or "bot"
        chats = db.get_required_chats()
        await query.edit_message_text(
            texts.welcome_text(uname),
            parse_mode="HTML",
            reply_markup=main_menu_kb(is_admin=db.is_admin(query.from_user.id)),
        )


async def show_balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user = db.get_user(query.from_user.id)
    if not user or not await subscribed_or_prompt(update, context, user):
        return
    await query.edit_message_text(
        texts.balance_text(user), parse_mode="HTML", reply_markup=back_kb()
    )


async def show_referral(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user = db.get_user(query.from_user.id)
    if not user or not await subscribed_or_prompt(update, context, user):
        return
    stats = db.referral_stats(user["user_id"])
    uname = bot_username(context)
    text = texts.referral_text(uname, user["user_id"], stats)
    link = f"https://t.me/{uname}?start={user['user_id']}"
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("📤 Havolani ulashish", url=link)],
        [InlineKeyboardButton("🔙 Orqaga", callback_data="m:menu")],
    ])
    await query.edit_message_text(text, parse_mode="HTML", reply_markup=kb)


async def claim_bonus(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user = db.get_user(query.from_user.id)
    if not user or not await subscribed_or_prompt(update, context, user):
        return
    if not db.setting_flag("bonus_enabled", "1"):
        await query.edit_message_text(texts.bonus_disabled_text(), reply_markup=back_kb())
        return

    amount = db.setting_int("bonus_amount", 100)
    interval_hours = db.setting_int("bonus_interval_hours", 24)

    result = db.claim_bonus(user["user_id"], amount, interval_hours)
    if result == "wait":
        # Qolgan vaqtni hisoblash
        last = datetime.fromisoformat(user["last_bonus_at"])
        remaining = timedelta(hours=interval_hours) - (datetime.now(timezone.utc) - last)
        hours, rem = divmod(int(remaining.total_seconds()), 3600)
        minutes = rem // 60
        await query.edit_message_text(
            texts.bonus_wait_text(f"{hours} soat {minutes} daqiqa"),
            parse_mode="HTML", reply_markup=back_kb(),
        )
        return
    if result != "ok":
        await query.edit_message_text(texts.generic_error(), reply_markup=back_kb())
        return

    # Referal mukofotini faollashtirish (referal qilingan foydalanuvchi birinchi bonusini oldi)
    reward = db.reward_pending_referral(user["user_id"])
    text = texts.bonus_ready_text(amount)
    if reward and reward["reward"] > 0:
        text += f"\n\n🎁 Referal uchun ham <b>{texts.money(reward['reward'])}</b> qo'shildi!"
    await query.edit_message_text(text, parse_mode="HTML", reply_markup=back_kb())


# ---------- withdraw state machine ----------
# context.user_data['wstate'] = 'method' | 'card' | 'amount' | 'confirm'

async def start_withdraw(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user = db.get_user(query.from_user.id)
    if not user or not await subscribed_or_prompt(update, context, user):
        return
    min_amount = db.setting_int("withdraw_min", 5000)
    if user["balance"] < min_amount:
        await query.edit_message_text(
            texts.withdraw_low_balance(user["balance"], min_amount),
            parse_mode="HTML", reply_markup=back_kb(),
        )
        return
    context.user_data["wstate"] = "amount"
    await query.edit_message_text(
        texts.withdraw_ask_amount(user["balance"], min_amount),
        parse_mode="HTML", reply_markup=back_kb("m:menu"),
    )


async def withdraw_method(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    method = query.data.split(":")[2]
    context.user_data["wstate"] = "card"
    context.user_data["wmethod"] = method
    await query.edit_message_text(
        texts.withdraw_ask_card(method), parse_mode="HTML", reply_markup=back_kb("m:wd")
    )


async def withdraw_confirm_no(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer("Bekor qilindi")
    context.user_data["wstate"] = None
    await query.edit_message_text("❌ Ariza bekor qilindi.", reply_markup=main_menu_kb())


async def withdraw_confirm_yes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user = db.get_user(query.from_user.id)
    data = context.user_data
    amount = data.get("wamount")
    method = data.get("wmethod")
    card = data.get("wcard")
    if not user or not amount or not method or not card:
        data["wstate"] = None
        await query.edit_message_text("❌ Ariza ma'lumotlari topilmadi.", reply_markup=main_menu_kb())
        return

    min_amount = db.setting_int("withdraw_min", 5000)
    if amount < min_amount or amount > user["balance"]:
        data["wstate"] = None
        await query.edit_message_text(
            texts.withdraw_low_balance(user["balance"], min_amount),
            parse_mode="HTML", reply_markup=back_kb("m:wd"),
        )
        return

    if not db.withdraw_hold(user["user_id"], amount, f"Yechish arizasi #{method}"):
        data["wstate"] = None
        await query.edit_message_text(texts.generic_error(), reply_markup=main_menu_kb())
        return

    wid = db.create_withdrawal(user["user_id"], amount, method, card)
    data["wstate"] = None

    await query.edit_message_text(
        texts.withdraw_done_text(wid, amount), parse_mode="HTML", reply_markup=main_menu_kb()
    )

    # Adminlarga xabar
    card_short = card[:4] + "****" + card[-4:]
    notice = (
        f"💳 <b>Yangi to'lov arizasi #{wid}</b>\n\n"
        f"👤 Foydalanuvchi: <code>{user['user_id']}</code>"
        + (f" (@{user['username']})" if user["username"] else "") + "\n"
        f"💵 Summa: <b>{texts.money(amount)}</b>\n"
        f"💳 {method}: <code>{card_short}</code>"
    )
    from keyboards import withdrawal_detail_kb
    for admin_id in _admin_ids():
        try:
            await context.bot.send_message(
                admin_id, notice, parse_mode="HTML",
                reply_markup=withdrawal_detail_kb(wid, "pending"),
            )
        except Exception as e:
            log.warning("Adminga xabar yuborilmadi (%s): %s", admin_id, e)


def _admin_ids():
    ids = {a["user_id"] for a in db.list_admins()}
    return ids


async def show_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(texts.help_text(), parse_mode="HTML", reply_markup=back_kb())


async def handle_user_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handles text input while withdrawal state machine is active."""
    state = context.user_data.get("wstate")
    if not state:
        return False
    user = db.get_user(update.effective_user.id)
    if not user:
        context.user_data["wstate"] = None
        return False

    text = (update.message.text or "").strip()

    if state == "amount":
        if not text.isdigit():
            await update.message.reply_text("❌ Iltimos, faqat raqam kiriting:")
            return True
        amount = int(text)
        min_amount = db.setting_int("withdraw_min", 5000)
        if amount < min_amount or amount > user["balance"]:
            await update.message.reply_text(
                f"❌ Summa {texts.money(min_amount)} dan {texts.money(user['balance'])} gacha bo'lishi kerak."
            )
            return True
        context.user_data["wamount"] = amount
        context.user_data["wstate"] = "card"
        await update.message.reply_text(
            texts.withdraw_ask_card(),
            parse_mode="HTML",
            reply_markup=back_kb("m:menu"),
        )
        return True

    if state == "card":
        digits = "".join(ch for ch in text if ch.isdigit())
        if not (12 <= len(digits) <= 19):
            await update.message.reply_text(
                "❌ Karta raqami noto'g'ri. Iltimos, 12-19 xonali Humo yoki Uzcard karta raqamini kiriting:"
            )
            return True
        amount = context.user_data.get("wamount")
        min_amount = db.setting_int("withdraw_min", 5000)
        if not amount or amount < min_amount or amount > user["balance"]:
            context.user_data["wstate"] = None
            await update.message.reply_text(
                texts.withdraw_low_balance(user["balance"], min_amount),
                parse_mode="HTML", reply_markup=main_menu_kb(),
            )
            return True

        if digits.startswith("9860"):
            method = "Humo"
        elif digits.startswith(("8600", "5614")):
            method = "Uzcard"
        else:
            method = "Karta"

        if not db.withdraw_hold(user["user_id"], amount, f"Yechish arizasi #{method}"):
            context.user_data["wstate"] = None
            await update.message.reply_text(texts.generic_error(), reply_markup=main_menu_kb())
            return True

        wid = db.create_withdrawal(user["user_id"], amount, method, digits)
        context.user_data["wstate"] = None

        await update.message.reply_text(
            texts.withdraw_done_text(wid, amount),
            parse_mode="HTML",
            reply_markup=main_menu_kb(),
        )

        # Adminlarga chiroyli formatda xabar yuborish
        uname_str = f"@{user['username']}" if user["username"] else "yo'q"
        fname = user["first_name"] or "Foydalanuvchi"
        notice = (
            f"💳 <b>YANGI PUL YECHISH SO'ROVI #{wid}</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"👤 <b>Foydalanuvchi:</b> {fname} ({uname_str})\n"
            f"🆔 <b>ID:</b> <code>{user['user_id']}</code>\n"
            f"💵 <b>Summa:</b> <b>{texts.money(amount)}</b>\n"
            f"💳 <b>Karta ({method}):</b> <code>{digits}</code>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"📌 <i>Tasdiqlash yoki bekor qilish uchun quyidagi tugmalardan foydalaning:</i>"
        )
        from keyboards import withdrawal_detail_kb
        for admin_id in _admin_ids():
            try:
                await context.bot.send_message(
                    admin_id, notice, parse_mode="HTML",
                    reply_markup=withdrawal_detail_kb(wid, "pending"),
                )
            except Exception as e:
                log.warning("Adminga xabar yuborilmadi (%s): %s", admin_id, e)
        return True

    return False
