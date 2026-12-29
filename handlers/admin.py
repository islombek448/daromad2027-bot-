import logging

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

import db
import texts
from handlers.user import _chat_id as _chat_id_for
from keyboards import (
    admin_menu_kb, admin_payments_kb, withdrawal_detail_kb, reject_confirm_kb,
    broadcast_type_kb, broadcast_confirm_kb, settings_bonus_kb,
    settings_referral_kb, settings_general_kb, chats_list_kb,
    user_card_kb, admins_kb, back_kb,
)

log = logging.getLogger(__name__)

SETTING_LABELS = {
    "bonus_amount": "Kunlik bonus miqdori (so'm)",
    "bonus_interval_hours": "Bonus oralig'i (soat)",
    "referral_reward": "Referal mukofoti (so'm)",
    "withdraw_min": "Minimal yechish summasi (so'm)",
    "pay_card_number": "To'lov karta raqami",
    "pay_card_name": "Karta egasi ismi",
    "channel_username": "Kanal username (masalan: @kanal yoki -100xxxxxxxxx)",
}

SETTING_KEYS = set(SETTING_LABELS)

BROADCAST_DRAFT_KEY = "bc_draft"


def _is_admin(update_or_query):
    uid = update_or_query.from_user.id if hasattr(update_or_query, "from_user") else update_or_query.id
    return db.is_admin(uid)


async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if not db.is_admin(user.id):
        await update.message.reply_text("⛔ Admin paneliga kirish taqiqlangan.")
        return
    db.log_admin(user.id, "open_admin")
    await update.message.reply_text(
        "🛡 <b>Admin panel</b>", parse_mode="HTML", reply_markup=admin_menu_kb()
    )


async def open_admin_menu(query, context):
    await query.edit_message_text(
        "🛡 <b>Admin panel</b>", parse_mode="HTML", reply_markup=admin_menu_kb()
    )


# ---------- stats ----------

async def show_stats(query, context):
    s = db.stats()
    text = (
        "📊 <b>Umumiy statistika</b>\n\n"
        f"👥 Jami foydalanuvchilar: <b>{s['total_users']}</b>\n"
        f"🆕 Bugun qo'shilganlar: <b>{s['today_users']}</b>\n"
        f"🔥 Bugun faol: <b>{s['active_today']}</b>\n"
        f"🔗 Jami referallar: <b>{s['total_refs']}</b>\n"
        f"🎁 Jami berilgan bonuslar: <b>{texts.money(s['bonus_paid'])}</b>\n"
        f"💸 Jami to'langan: <b>{texts.money(s['paid_total'])}</b>\n"
        f"⏳ Kutilayotgan to'lovlar: <b>{s['pending_cnt']} ta / {texts.money(s['pending_sum'])}</b>\n"
        f"❌ Rad etilgan: <b>{s['rejected_cnt']} ta</b>"
    )
    await query.edit_message_text(text, parse_mode="HTML", reply_markup=back_kb("adm:menu"))


# ---------- users ----------

async def users_menu(query, context):
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("🔍 Foydalanuvchi qidirish", callback_data="adm:u:ask")],
        [InlineKeyboardButton("🆕 Oxirgi foydalanuvchilar", callback_data="adm:u:recent")],
        [InlineKeyboardButton("🔙 Orqaga", callback_data="adm:menu")],
    ])
    await query.edit_message_text("👥 <b>Foydalanuvchilar</b>", parse_mode="HTML", reply_markup=kb)


async def users_recent(query, context):
    rows = db.recent_users(10)
    if not rows:
        await query.edit_message_text("Foydalanuvchilar yo'q.", reply_markup=back_kb("adm:users"))
        return
    lines = ["🆕 <b>Oxirgi foydalanuvchilar</b>\n"]
    kb_rows = []
    for u in rows:
        name = f"@{u['username']}" if u["username"] else (u["first_name"] or "—")
        lines.append(f"• <code>{u['user_id']}</code> {name} — {texts.money(u['balance'])}")
        kb_rows.append([InlineKeyboardButton(f"{u['user_id']} — {name[:15]}", callback_data=f"adm:u:{u['user_id']}")])
    kb_rows.append([InlineKeyboardButton("🔙 Orqaga", callback_data="adm:users")])
    await query.edit_message_text("\n".join(lines), parse_mode="HTML",
                                  reply_markup=InlineKeyboardMarkup(kb_rows))


async def show_user_card(query, context, user_id):
    u = db.get_user(user_id)
    if not u:
        await query.edit_message_text("❌ Foydalanuvchi topilmadi.", reply_markup=back_kb("adm:users"))
        return
    refs = db.referral_stats(user_id)
    name = f"@{u['username']}" if u["username"] else (u["first_name"] or "—")
    joined = (u["joined_at"] or "")[:16].replace("T", " ")
    text = (
        f"👤 <b>Foydalanuvchi #{user_id}</b>\n\n"
        f"📝 Ism: {name}\n"
        f"💰 Balans: <b>{texts.money(u['balance'])}</b>\n"
        f"👥 Referallari: {refs['total']} (muvaffaqiyatli: {refs['rewarded']})\n"
        f"🎁 Referal daromadi: {texts.money(refs['earnings'])}\n"
        f"🎁 Bonus daromadi: {texts.money(u['bonus_earnings'])}\n"
        f"💸 Yechilgan: {texts.money(u['withdrawn_total'])} | To'langan: {texts.money(u['paid_total'])}\n"
        f"📅 Ro'yxatdan: {joined} UTC\n"
        f"🚫 Holat: {'Bloklangan' if u['blocked'] else 'Faol'}"
    )
    await query.edit_message_text(
        text, parse_mode="HTML", reply_markup=user_card_kb(user_id, bool(u["blocked"]))
    )


async def user_txs(query, context, user_id):
    txs = db.recent_transactions(user_id, 10)
    if not txs:
        text = "📜 Tranzaksiyalar yo'q."
    else:
        lines = ["📜 <b>So'nggi tranzaksiyalar</b>\n"]
        for t in txs:
            sign = "+" if t["amount"] >= 0 else ""
            lines.append(f"• {sign}{texts.money(t['amount'])} — {t['kind']} ({(t['created_at'] or '')[:10]})")
        text = "\n".join(lines)
    await query.edit_message_text(text, parse_mode="HTML", reply_markup=back_kb(f"adm:u:{user_id}"))


async def user_balance_op(query, context, user_id, op):
    context.user_data["admin_action"] = f"u_{op}:{user_id}"
    # format: u_add:<uid> / u_sub:<uid>
    label = "qo'shish" if op == "add" else "ayirish"
    await query.edit_message_text(
        f"Summa kiriting ({label}, so'm):",
        reply_markup=back_kb(f"adm:u:{user_id}"),
    )


async def user_toggle_ban(query, context, user_id):
    u = db.get_user(user_id)
    if not u:
        await query.answer("Topilmadi", show_alert=True)
        return
    db.set_blocked(user_id, not u["blocked"])
    db.log_admin(query.from_user.id, "ban_user" if not u["blocked"] else "unban_user", str(user_id))
    await query.answer("Bajarildi")
    await show_user_card(query, context, user_id)


# ---------- payments ----------

async def payments_list(query, context):
    ws = db.pending_withdrawals(15)
    if not ws:
        await query.edit_message_text(
            "💳 Kutilayotgan to'lov arizalari yo'q.", reply_markup=back_kb("adm:menu")
        )
        return
    lines = ["💳 <b>Kutilayotgan to'lov arizalari</b>\n"]
    for w in ws:
        lines.append(f"#{w['id']} — {texts.money(w['amount'])} — ID {w['user_id']} — {(w['created_at'] or '')[:16].replace('T',' ')}")
    await query.edit_message_text(
        "\n".join(lines), parse_mode="HTML",
        reply_markup=admin_payments_kb(ws),
    )


async def payment_detail(query, context, wid):
    w = db.get_withdrawal(wid)
    if not w:
        await query.edit_message_text("❌ Ariza topilmadi.", reply_markup=back_kb("adm:pay"))
        return
    u = db.get_user(w["user_id"])
    name = f"@{u['username']}" if u and u["username"] else (u["first_name"] if u else "—")
    text = texts.withdraw_status_text(w)
    text += f"\n👤 Foydalanuvchi: <code>{w['user_id']}</code> {name}"
    await query.edit_message_text(
        text, parse_mode="HTML", reply_markup=withdrawal_detail_kb(wid, w["status"])
    )


async def payment_paid_start(query, context, wid):
    w = db.get_withdrawal(wid)
    if not w or w["status"] != "pending":
        await query.answer("Ariza allaqachon ko'rilgan", show_alert=True)
        return
    ok = db.mark_withdrawal_paid(wid, query.from_user.id, "Tasdiqlangan")
    db.log_admin(query.from_user.id, "pay_withdrawal", f"#{wid}")
    await query.answer("✅ Tasdiqlandi!" if ok else "❌ Xatolik")
    if ok:
        try:
            await context.bot.send_message(
                w["user_id"],
                f"✅ <b>Yechib olish so'rovingiz (#{wid}) qabul qilindi!</b>\n\n"
                f"💵 Summa: <b>{texts.money(w['amount'])}</b>\n"
                f"💳 Kartangizni tekshiring.",
                parse_mode="HTML",
            )
        except Exception:
            pass
        # @darmod_isbot_chat kanaliga to'lov isboti yuborish
        try:
            u = db.get_user(w["user_id"])
            uname = f"@{u['username']}" if u and u["username"] else (u["first_name"] if u else "Foydalanuvchi")
            card = w["card"] or ""
            card_mask = (card[:4] + "****" + card[-4:]) if len(card) >= 8 else card
            proof = (
                f"✅ <b>TO'LOV AMALGA OSHIRILDI #{wid}</b>\n"
                f"━━━━━━━━━━━━━━━━━━━━\n"
                f"👤 <b>Foydalanuvchi:</b> {uname}\n"
                f"🆔 <b>ID:</b> <code>{w['user_id']}</code>\n"
                f"💵 <b>Summa:</b> <b>{texts.money(w['amount'])}</b>\n"
                f"💳 <b>Karta ({w['method']}):</b> <code>{card_mask}</code>\n"
                f"📌 <b>Holat:</b> ✅ To'landi"
            )
            await context.bot.send_message("@darmod_isbot_chat", proof, parse_mode="HTML")
        except Exception as e:
            log.warning("@darmod_isbot_chat ga xabar yuborilmadi: %s", e)
    await payment_detail(query, context, wid)


async def payment_reject_start(query, context, wid):
    w = db.get_withdrawal(wid)
    if not w or w["status"] != "pending":
        await query.answer("Ariza allaqachon ko'rilgan", show_alert=True)
        return
    ok = db.mark_withdrawal_rejected(wid, query.from_user.id, "Admin tomonidan rad etildi")
    db.log_admin(query.from_user.id, "reject_withdrawal", str(wid))
    await query.answer("❌ Bekor qilindi!" if ok else "❌ Xatolik")
    if ok:
        try:
            await context.bot.send_message(
                w["user_id"],
                f"❌ <b>Admin so'rovingizni (#{wid}) rad etdi.</b>\n\n"
                f"Yechmoqchi bo'lgan <b>{texts.money(w['amount'])}</b> balansingizga yana qaytarildi.",
                parse_mode="HTML",
            )
        except Exception:
            pass
    await payment_detail(query, context, wid)


async def payment_msg_start(query, context, wid):
    w = db.get_withdrawal(wid)
    if not w:
        await query.answer("Ariza topilmadi", show_alert=True)
        return
    await query.answer()
    context.user_data["admin_action"] = f"wd_msg:{wid}"
    await query.message.reply_text(
        f"✉️ <b>Ariza #{wid}</b> egasiga (<code>{w['user_id']}</code>) yubormoqchi bo'lgan xabaringizni yozing:",
        parse_mode="HTML",
        reply_markup=back_kb(f"adm:p:{wid}"),
    )


async def payment_reject_confirm(query, context, wid):
    ok = db.mark_withdrawal_rejected(wid, query.from_user.id, "Admin tomonidan rad etildi")
    await query.answer("Rad etildi" if ok else "Xatolik")
    db.log_admin(query.from_user.id, "reject_withdrawal", str(wid))
    if ok:
        w = db.get_withdrawal(wid)
        try:
            await context.bot.send_message(
                w["user_id"],
                f"❌ <b>Ariza #{wid}</b> rad etildi.\n\n{texts.money(w['amount'])} balansingizga qaytarildi.",
                parse_mode="HTML",
            )
        except Exception:
            pass
    await payment_detail(query, context, wid)


async def payment_paid_finish(query, context, wid, tx_ref):
    ok = db.mark_withdrawal_paid(wid, query.from_user.id, tx_ref)
    db.log_admin(query.from_user.id, "pay_withdrawal", f"#{wid} tx={tx_ref}")
    context.user_data.pop("admin_action", None)
    if ok:
        w = db.get_withdrawal(wid)
        try:
            await context.bot.send_message(
                w["user_id"],
                f"✅ <b>To'lovingiz amalga oshirildi!</b>\n\n"
                f"Ariza: #{wid}\nSumma: {texts.money(w['amount'])}\n"
                + (f"Tranzaksiya: <code>{tx_ref}</code>" if tx_ref else ""),
                parse_mode="HTML",
            )
        except Exception:
            pass
        await query.edit_message_text(
            f"✅ Ariza #{wid} 'To'landi' deb belgilandi.\nTranzaksiya: {tx_ref}",
            reply_markup=back_kb("adm:pay"),
        )
    else:
        await query.edit_message_text("❌ Xatolik: ariza topilmadi yoki allaqachon ko'rilgan.",
                                      reply_markup=back_kb("adm:pay"))


# ---------- broadcast ----------

async def broadcast_menu(query, context):
    total = len(db.all_user_ids())
    await query.edit_message_text(
        f"📣 <b>Xabar yuborish</b>\n\nJami foydalanuvchilar: <b>{total}</b>\n\nXabar turini tanlang:",
        parse_mode="HTML", reply_markup=broadcast_type_kb(),
    )


async def broadcast_start(query, context, kind):
    context.user_data.pop(BROADCAST_DRAFT_KEY, None)
    context.user_data["admin_action"] = f"bc_{kind}"
    prompts = {
        "text": "✉️ Yuboriladigan matnni yuboring (HTML formatida):",
        "photo": "🖼 Rasmni caption bilan yuboring:",
        "btn": "🔘 Xabar matnini yuboring (keyin tugma qo'shasiz):",
    }
    await query.edit_message_text(prompts[kind], reply_markup=back_kb("adm:bc"))


async def broadcast_confirm_view(query, context):
    draft = context.user_data.get(BROADCAST_DRAFT_KEY)
    if not draft:
        await query.answer("Draft yo'q", show_alert=True)
        return
    preview = draft.get("text", "")[:500]
    if draft.get("photo"):
        preview = "🖼 [rasm]\n" + preview
    if draft.get("button"):
        preview += f"\n🔘 Tugma: {draft['button'][0]} → {draft['button'][1]}"
    total = len(db.all_user_ids())
    await query.edit_message_text(
        f"👁 <b>Oldindan ko'rish</b>\n\n{preview}\n\n"
        f"📨 Qabul qiluvchilar: ~{total}\n\nYuborilsinmi?",
        parse_mode="HTML", reply_markup=broadcast_confirm_kb(),
    )


async def broadcast_send(query, context):
    draft = context.user_data.pop(BROADCAST_DRAFT_KEY, None)
    context.user_data.pop("admin_action", None)
    if not draft:
        await query.answer("Draft yo'q", show_alert=True)
        return
    ok_count, fail_count = 0, 0
    ids = db.all_user_ids()
    for uid in ids:
        try:
            kb = None
            if draft.get("button"):
                kb = InlineKeyboardMarkup([[InlineKeyboardButton(draft["button"][0], url=draft["button"][1])]])
            if draft.get("photo"):
                await context.bot.send_photo(uid, draft["photo"], caption=draft.get("text", ""),
                                             parse_mode="HTML", reply_markup=kb)
            else:
                await context.bot.send_message(uid, draft.get("text", ""), parse_mode="HTML", reply_markup=kb)
            ok_count += 1
        except Exception:
            fail_count += 1
    db.log_admin(query.from_user.id, "broadcast", f"ok={ok_count} fail={fail_count}")
    await query.edit_message_text(
        f"📣 Yuborildi!\n✅ Muvaffaqiyatli: {ok_count}\n❌ Xatolik: {fail_count}",
        reply_markup=back_kb("adm:menu"),
    )


# ---------- settings ----------

async def bonus_settings(query, context):
    await query.edit_message_text(
        "🎁 <b>Bonus sozlamalari</b>",
        parse_mode="HTML",
        reply_markup=settings_bonus_kb(db.setting_flag("bonus_enabled")),
    )


async def referral_settings(query, context):
    await query.edit_message_text(
        "🔗 <b>Referal sozlamalari</b>",
        parse_mode="HTML",
        reply_markup=settings_referral_kb(db.setting_flag("referral_enabled")),
    )


async def referral_info(query, context):
    reward = db.setting_int("referral_reward", 0)
    await query.edit_message_text(
        "ℹ️ <b>Referal shartlari</b>\n\n"
        f"• Referal havola orqali yangi foydalanuvchi kiradi\n"
        f"• U kanalga obuna bo'lib, <b>birinchi kunlik bonusini</b> olgach\n"
        f"• Taklif qilgan foydalanuvchiga <b>{texts.money(reward)}</b> mukofot tushadi\n\n"
        "Soxta referallar (o'zini taklif qilish, mavjud user) hisoblanmaydi.",
        parse_mode="HTML", reply_markup=back_kb("adm:ref"),
    )


async def channel_settings(query, context):
    chats = db.get_required_chats()
    req = db.setting_flag("subscription_required", "1")
    lines = ["📢 <b>Obuna chatlari</b>\n"]
    if not chats:
        lines.append("Hozircha chat qo'shilmagan.")
    for i, ch in enumerate(chats):
        ref = ch.get("ref", "")
        icon = "📢" if not str(ref).startswith("-") and not ref.isdigit() else "💬"
        lines.append(f"{i + 1}. {icon} {ch.get('title') or ref} — <code>{ref}</code>")
    lines.append(
        "\n⚠️ Bot har bir chatda <b>administrator</b> (kanal) yoki <b>a'zo</b> (chat) bo'lishi kerak,\n"
        "aks holda obuna tekshiruvi ishlamaydi."
    )
    await query.edit_message_text("\n".join(lines), parse_mode="HTML",
                                  reply_markup=chats_list_kb(chats, req))


async def chat_add_start(query, context):
    context.user_data["admin_action"] = "new_chat"
    await query.edit_message_text(
        "➕ <b>Yangi chat/kanal qo'shish</b>\n\n"
        "Quyidagi formatda yuboring:\n"
        "<code>ref | link | nom</code>\n\n"
        "• <b>ref</b> — @username, t.me/username, chat ID (-100...) yoki chat nomi\n"
        "• <b>link</b> — ixtiyoriy, chatga kirish havolasi (https://t.me/+...)\n"
        "• <b>nom</b> — ixtiyoriy ko'rinadigan nom\n\n"
        "Misollar:\n"
        "<code>@ilhomforex</code>\n"
        "<code>-1001234567890 | https://t.me/+abcdef | Mening chatim</code>\n\n"
        "Faqat ref bo'lsa ham bo'ladi: <code>ilhomforex</code>",
        parse_mode="HTML", reply_markup=back_kb("adm:chan"),
    )


async def chat_del(query, context, idx):
    chats = db.get_required_chats()
    if 0 <= idx < len(chats):
        removed = chats.pop(idx)
        db.set_required_chats(chats)
        db.log_admin(query.from_user.id, "del_required_chat", removed["ref"])
        await query.answer(f"O'chirildi: {removed['ref']}")
    else:
        await query.answer("Topilmadi", show_alert=True)
    await channel_settings(query, context)


async def general_settings(query, context):
    await query.edit_message_text(
        "⚙️ <b>Bot sozlamalari</b>", parse_mode="HTML",
        reply_markup=settings_general_kb(db.setting_flag("bot_paused", "0")),
    )


async def balance_mgmt_menu(query, context):
    await query.edit_message_text(
        "💰 <b>Balans boshqaruvi</b>\n\nFoydalanuvchi kartasini ochish uchun ID yoki username kiriting:",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔍 Qidirish", callback_data="adm:u:ask")],
                                           [InlineKeyboardButton("🔙 Orqaga", callback_data="adm:menu")]]),
    )


async def transactions_log(query, context):
    txs = db.recent_transactions(limit=15)
    if not txs:
        await query.edit_message_text("Tranzaksiyalar yo'q.", reply_markup=back_kb("adm:menu"))
        return
    lines = ["📜 <b>So'nggi tranzaksiyalar</b>\n"]
    for t in txs:
        sign = "+" if t["amount"] >= 0 else ""
        lines.append(f"• ID {t['user_id']}: {sign}{texts.money(t['amount'])} [{t['kind']}]")
    await query.edit_message_text("\n".join(lines), parse_mode="HTML", reply_markup=back_kb("adm:menu"))


async def admins_menu(query, context):
    admins = db.list_admins()
    text = "🛡 <b>Adminlar</b>\n\n" + "\n".join(
        f"• <code>{a['user_id']}</code>" + (" 👑 (asosiy)" if a.get("super") else "") for a in admins
    )
    await query.edit_message_text(
        text, parse_mode="HTML",
        reply_markup=admins_kb(admins, db.is_super_admin(query.from_user.id)),
    )


async def admin_logs(query, context):
    logs = db.recent_admin_logs(20)
    if not logs:
        await query.edit_message_text("Loglar yo'q.", reply_markup=back_kb("adm:menu"))
        return
    lines = ["📋 <b>Admin loglari</b>\n"]
    for l in logs:
        lines.append(f"• {l['admin_id']}: {l['action']} {l['details'] or ''} ({(l['created_at'] or '')[:16].replace('T',' ')})")
    await query.edit_message_text("\n".join(lines), parse_mode="HTML", reply_markup=back_kb("adm:menu"))


# ---------- toggle & text input ----------

async def toggle_setting(query, context, key):
    cur = db.setting_flag(key, "1")
    new_val = "0" if cur else "1"
    db.set_setting(key, new_val)
    db.log_admin(query.from_user.id, "toggle_setting", f"{key}={new_val}")
    label = "yoqildi" if new_val == "1" else "o'chirildi"
    await query.answer(f"{key}: {label}")
    # qayta render
    if key == "bonus_enabled":
        await bonus_settings(query, context)
    elif key == "referral_enabled":
        await referral_settings(query, context)
    elif key == "subscription_required":
        await channel_settings(query, context)
    elif key == "bot_paused":
        await general_settings(query, context)


async def setting_input_start(query, context, key):
    if key not in SETTING_KEYS:
        await query.answer("Noma'lum sozlama", show_alert=True)
        return
    context.user_data["admin_action"] = f"set:{key}"
    await query.edit_message_text(
        f"✏️ <b>{SETTING_LABELS[key]}</b>\n\nYangi qiymatni yuboring:",
        parse_mode="HTML", reply_markup=back_kb("adm:menu"),
    )


async def admin_add_start(query, context):
    context.user_data["admin_action"] = "adm_add"
    await query.edit_message_text(
        "➕ Admin qilinadigan foydalanuvchi Telegram ID'sini yuboring:",
        reply_markup=back_kb("adm:admins"),
    )


async def admin_remove(query, context, uid):
    if db.is_super_admin(uid):
        await query.answer("Asosiy adminni o'chirib bo'lmaydi", show_alert=True)
        return
    db.remove_admin(uid)
    db.log_admin(query.from_user.id, "remove_admin", str(uid))
    await query.answer("Admin o'chirildi")
    await admins_menu(query, context)


async def handle_admin_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Returns True if message was consumed by admin flow."""
    action = context.user_data.get("admin_action")
    if not action:
        return False
    if not db.is_admin(update.effective_user.id):
        context.user_data.pop("admin_action", None)
        return False
    text = (update.message.text or "").strip()
    msg = update.message

    async def done(note="✅ Saqlandi"):
        context.user_data.pop("admin_action", None)
        await msg.reply_text(note)

    # --- broadcast content steps ---
    if action == "bc_text":
        context.user_data[BROADCAST_DRAFT_KEY] = {"text": text}
        await done()
        context.user_data["admin_action"] = "bc_done"
        # preview via a fake query-like: send preview as new message
        total = len(db.all_user_ids())
        await msg.reply_text(
            f"👁 Oldindan ko'rish:\n\n{text[:500]}\n\n📨 Qabul qiluvchilar: ~{total}",
            parse_mode="HTML",
            reply_markup=broadcast_confirm_kb(),
        )
        # stash a mini-query shim is complex; instead handle send via callback on this message
        return True
    if action == "bc_btn":
        context.user_data[BROADCAST_DRAFT_KEY] = {"text": text}
        context.user_data["admin_action"] = "bc_btn_label"
        await msg.reply_text("🔘 Tugma matnini kiriting (masalan: Batafsil):")
        return True
    if action == "bc_btn_label":
        context.user_data["admin_action"] = "bc_btn_url"
        draft = context.user_data.get(BROADCAST_DRAFT_KEY, {})
        draft["_btn_label"] = text
        context.user_data[BROADCAST_DRAFT_KEY] = draft
        await msg.reply_text("🔗 Tugma havolasini yuboring (https://...):")
        return True
    if action == "bc_btn_url":
        if not text.startswith("http"):
            await msg.reply_text("❌ Havola http/https bilan boshlanishi kerak:")
            return True
        draft = context.user_data.get(BROADCAST_DRAFT_KEY, {})
        label = draft.pop("_btn_label", "Batafsil")
        draft["button"] = (label, text)
        context.user_data[BROADCAST_DRAFT_KEY] = draft
        await done()
        total = len(db.all_user_ids())
        await msg.reply_text(
            f"👁 Oldindan ko'rish:\n\n{draft['text'][:400]}\n🔘 Tugma: {label}\n\n📨 Qabul qiluvchilar: ~{total}",
            parse_mode="HTML", reply_markup=broadcast_confirm_kb(),
        )
        return True
    if action == "bc_done":
        # handled via callback adm:bc:send
        return False

    # --- direct message to withdrawal user ---
    if action.startswith("wd_msg:"):
        wid = int(action.split(":")[1])
        w = db.get_withdrawal(wid)
        context.user_data.pop("admin_action", None)
        if not w:
            await update.message.reply_text("❌ Ariza topilmadi.", reply_markup=back_kb("adm:pay"))
            return True
        try:
            await context.bot.send_message(
                w["user_id"],
                f"📩 <b>Admin xabari (Ariza #{wid}):</b>\n\n{text}",
                parse_mode="HTML",
            )
            await update.message.reply_text(
                f"✅ Xabar foydalanuvchiga (<code>{w['user_id']}</code>) yuborildi.",
                parse_mode="HTML",
                reply_markup=back_kb(f"adm:p:{wid}"),
            )
        except Exception as e:
            await update.message.reply_text(f"❌ Xabar yuborib bo'lmadi: {e}", reply_markup=back_kb(f"adm:p:{wid}"))
        return True

    # --- withdrawal paid tx ref ---
    if action.startswith("wd_paid:"):
        wid = int(action.split(":")[1])
        # recreate a minimal flow: mark paid
        w = db.get_withdrawal(wid)
        if not w or w["status"] != "pending":
            await done("❌ Ariza topilmadi yoki ko'rilgan")
            return True
        ok = db.mark_withdrawal_paid(wid, update.effective_user.id, text)
        db.log_admin(update.effective_user.id, "pay_withdrawal", f"#{wid} tx={text}")
        context.user_data.pop("admin_action", None)
        if ok:
            try:
                await context.bot.send_message(
                    w["user_id"],
                    f"✅ <b>To'lovingiz amalga oshirildi!</b>\n\nAriza: #{wid}\n"
                    f"Summa: {texts.money(w['amount'])}\nTranzaksiya: <code>{text}</code>",
                    parse_mode="HTML",
                )
            except Exception:
                pass
        await done("✅ To'landi deb belgilandi" if ok else "❌ Xatolik")
        return True

    # --- user balance ops ---
    if action.startswith("u_add:") or action.startswith("u_sub:"):
        op = "add" if action.startswith("u_add") else "sub"
        uid = int(action.split(":", 1)[1])
        if not text.isdigit() or int(text) <= 0:
            await msg.reply_text("❌ Musbat son kiriting:")
            return True
        amount = int(text)
        if op == "sub":
            amount = -amount
        ok = db.add_balance(uid, amount, "admin_add" if amount > 0 else "admin_sub",
                            f"Admin #{update.effective_user.id}", update.effective_user.id)
        db.log_admin(update.effective_user.id, f"balance_{op}", f"user={uid} amount={amount}")
        await done("✅ Balans yangilandi" if ok else "❌ Balans yetarli emas")
        return True

    # --- user search ---
    if action == "usr_search" or action == "u_ask":
        users = db.search_users(text)
        context.user_data.pop("admin_action", None)
        if not users:
            await msg.reply_text("❌ Topilmadi. ID yoki username kiriting:")
            return True
        if len(users) == 1:
            # user card via new message
            u = users[0]
            refs = db.referral_stats(u["user_id"])
            name = f"@{u['username']}" if u["username"] else (u["first_name"] or "—")
            joined = (u["joined_at"] or "")[:16].replace("T", " ")
            txt = (
                f"👤 <b>Foydalanuvchi #{u['user_id']}</b>\n\n📝 Ism: {name}\n"
                f"💰 Balans: <b>{texts.money(u['balance'])}</b>\n"
                f"👥 Referallari: {refs['total']} (muvaffaqiyatli: {refs['rewarded']})\n"
                f"📅 Ro'yxatdan: {joined} UTC\n🚫 Holat: {'Bloklangan' if u['blocked'] else 'Faol'}"
            )
            await msg.reply_text(txt, parse_mode="HTML",
                                 reply_markup=user_card_kb(u["user_id"], bool(u["blocked"])))
        else:
            lines = ["🔍 <b>Natijalar</b>\n"]
            for u in users:
                lines.append(f"• <code>{u['user_id']}</code> {u['username'] or u['first_name'] or ''}")
            await msg.reply_text("\n".join(lines), parse_mode="HTML")
        return True

    # --- new required chat ---
    if action == "new_chat":
        parts = [p.strip() for p in text.split("|")]
        ref = db.normalize_chat_ref(parts[0] if parts else "")
        if not ref:
            await msg.reply_text("❌ Chat ID/username kiritilmadi. Qayta yuboring:")
            return True
        link = parts[1] if len(parts) > 1 else ""
        title = parts[2] if len(parts) > 2 and parts[2] else ref
        chats = db.get_required_chats()
        if any(c.get("ref") == ref for c in chats):
            context.user_data.pop("admin_action", None)
            await msg.reply_text("⚠️ Bu chat allaqachon ro'yxatda.")
            return True
        chats.append({"ref": ref, "title": title, "link": link})
        db.set_required_chats(chats)
        db.log_admin(update.effective_user.id, "add_required_chat", f"{ref} | {title}")
        context.user_data.pop("admin_action", None)
        # tekshirish: bot bu chatni ko'ra oladimi?
        warn = ""
        try:
            await context.bot.get_chat(_chat_id_for(ref))
        except Exception:
            warn = ("\n⚠️ Bot bu chatni hali ko'ra olmaydi — botni kanalga admin, "
                    "chatga esa a'zo qilib qo'shing.")
        await msg.reply_text(f"✅ Qo'shildi: {title} (<code>{ref}</code>){warn}", parse_mode="HTML")
        return True

    # --- setting input ---
    if action.startswith("set:"):
        key = action.split(":", 1)[1]
        if key not in SETTING_KEYS:
            await done("❌ Noma'lum sozlama")
            return True
        # validate numeric where needed
        numeric_keys = {"bonus_amount", "bonus_interval_hours", "referral_reward", "withdraw_min"}
        if key in numeric_keys:
            if not text.isdigit():
                await msg.reply_text("❌ Iltimos, faqat musbat son kiriting:")
                return True
            db.set_setting(key, int(text))
        else:
            db.set_setting(key, text)
        db.log_admin(update.effective_user.id, "set_setting", f"{key}={text}")
        await done(f"✅ {SETTING_LABELS[key]} yangilandi")
        return True

    # --- add admin ---
    if action == "adm_add":
        context.user_data.pop("admin_action", None)
        if not text.isdigit():
            await msg.reply_text("❌ Telegram ID raqam bo'lishi kerak:")
            return True
        uid = int(text)
        if db.is_super_admin(uid):
            await msg.reply_text("Bu allaqachon asosiy admin.")
            return True
        db.add_admin(uid, update.effective_user.id)
        db.log_admin(update.effective_user.id, "add_admin", str(uid))
        await msg.reply_text(f"✅ <code>{uid}</code> admin qilindi.", parse_mode="HTML")
        return True

    return False


async def handle_admin_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handles photo broadcast content."""
    action = context.user_data.get("admin_action")
    if action != "bc_photo":
        return False
    if not db.is_admin(update.effective_user.id):
        context.user_data.pop("admin_action", None)
        return False
    photo = update.message.photo[-1]
    caption = update.message.caption or ""
    context.user_data[BROADCAST_DRAFT_KEY] = {
        "photo": photo.file_id, "text": caption,
    }
    context.user_data["admin_action"] = "bc_done"
    total = len(db.all_user_ids())
    await update.message.reply_text(
        f"👁 Oldindan ko'rish:\n\n🖼 [rasm]\n{caption[:400]}\n\n📨 Qabul qiluvchilar: ~{total}",
        parse_mode="HTML", reply_markup=broadcast_confirm_kb(),
    )
    return True


# ---------- callback dispatcher ----------

async def handle_admin_callback(query, context):
    """Returns True if callback was handled by admin flow."""
    data = query.data
    uid = query.from_user.id
    if not data.startswith("adm:"):
        return False
    if not db.is_admin(uid):
        await query.answer("⛔ Ruxsat yo'q", show_alert=True)
        return True

    parts = data.split(":")
    cmd = parts[1]

    if cmd == "menu":
        await open_admin_menu(query, context)
    elif cmd == "stats":
        await show_stats(query, context)
    elif cmd == "users":
        await users_menu(query, context)
    elif cmd == "u":
        if parts[2] == "ask":
            context.user_data["admin_action"] = "usr_search"
            await query.edit_message_text(
                "🔍 Foydalanuvchi ID yoki username kiriting:", reply_markup=back_kb("adm:users")
            )
        elif parts[2] == "recent":
            await users_recent(query, context)
        elif parts[2] == "tx":
            await user_txs(query, context, int(parts[3]))
        elif parts[2] in ("add", "sub"):
            await user_balance_op(query, context, int(parts[3]), parts[2])
        elif parts[2] == "ban":
            await user_toggle_ban(query, context, int(parts[3]))
        else:
            await show_user_card(query, context, int(parts[2]))
    elif cmd == "pay":
        if len(parts) == 2:
            await payments_list(query, context)
        elif parts[2] == "paid":
            await payment_paid_start(query, context, int(parts[3]))
        elif parts[2] == "rej":
            await payment_reject_start(query, context, int(parts[3]))
        elif parts[2] == "rejok":
            await payment_reject_confirm(query, context, int(parts[3]))
        elif parts[2] == "msg":
            await payment_msg_start(query, context, int(parts[3]))
        elif parts[2].isdigit():
            await payment_detail(query, context, int(parts[2]))
    elif cmd == "bmanage":
        await balance_mgmt_menu(query, context)
    elif cmd == "chan":
        await channel_settings(query, context)
    elif cmd == "bonus":
        await bonus_settings(query, context)
    elif cmd == "ref":
        await referral_settings(query, context)
    elif cmd == "refinfo":
        await referral_info(query, context)
    elif cmd == "bc":
        if len(parts) == 2:
            await broadcast_menu(query, context)
        elif parts[2] in ("text", "photo", "btn"):
            await broadcast_start(query, context, parts[2])
        elif parts[2] == "send":
            await broadcast_send(query, context)
    elif cmd == "tx":
        await transactions_log(query, context)
    elif cmd == "gen":
        await general_settings(query, context)
    elif cmd == "admins":
        await admins_menu(query, context)
    elif cmd == "adm":
        if parts[2] == "add":
            await admin_add_start(query, context)
        elif parts[2] == "del":
            await admin_remove(query, context, int(parts[3]))
    elif cmd == "ch":
        if parts[2] == "add":
            await chat_add_start(query, context)
        elif parts[2] == "del":
            await chat_del(query, context, int(parts[3]))
    elif cmd == "logs":
        await admin_logs(query, context)
    elif cmd == "noop":
        await query.answer()
    elif cmd == "t":
        await toggle_setting(query, context, parts[2])
    elif cmd == "in":
        await setting_input_start(query, context, parts[2])
    else:
        await query.answer()
    return True
