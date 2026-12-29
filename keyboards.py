from telegram import InlineKeyboardButton, InlineKeyboardMarkup


def main_menu_kb(is_admin=False):
    rows = [
        [InlineKeyboardButton("💰 Balansim", callback_data="m:bal"),
         InlineKeyboardButton("🎁 Kunlik bonus", callback_data="m:bonus")],
        [InlineKeyboardButton("👥 Referal taklif qilish", callback_data="m:ref"),
         InlineKeyboardButton("💳 Pul yechish", callback_data="m:wd")],
        [InlineKeyboardButton("☎️ Yordam", callback_data="m:help")],
    ]
    if is_admin:
        rows.append([InlineKeyboardButton("🛡 Admin panel", callback_data="adm:menu")])
    return InlineKeyboardMarkup(rows)


def subscribe_kb(chats):
    rows = []
    for ch in chats:
        ref = ch.get("ref", "")
        link = ch.get("link") or (f"https://t.me/{ref}" if not ref.startswith("-") and not ref.isdigit() else "")
        if link:
            rows.append([InlineKeyboardButton(f"📢 {ch.get('title') or ref} ga o'tish", url=link)])
    rows.append([InlineKeyboardButton("✅ Obuna bo'ldim", callback_data="sub:check")])
    return InlineKeyboardMarkup(rows)


def back_kb(target="m:menu"):
    return InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Orqaga", callback_data=target)]])


def withdraw_method_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("💳 Uzcard", callback_data="w:method:Uzcard"),
         InlineKeyboardButton("💳 Humo", callback_data="w:method:Humo")],
        [InlineKeyboardButton("🔙 Orqaga", callback_data="m:menu")],
    ])


def withdraw_confirm_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Tasdiqlash", callback_data="w:confirm:yes"),
         InlineKeyboardButton("❌ Bekor qilish", callback_data="w:confirm:no")],
    ])


def admin_menu_kb(pending_count=0):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 Umumiy statistika", callback_data="adm:stats")],
        [InlineKeyboardButton("👥 Foydalanuvchilar", callback_data="adm:users"),
         InlineKeyboardButton("💳 To'lov arizalari", callback_data="adm:pay")],
        [InlineKeyboardButton("💰 Balans boshqaruvi", callback_data="adm:bmanage"),
         InlineKeyboardButton("📢 Kanal sozlamalari", callback_data="adm:chan")],
        [InlineKeyboardButton("🎁 Bonus sozlamalari", callback_data="adm:bonus"),
         InlineKeyboardButton("🔗 Referal sozlamalari", callback_data="adm:ref")],
        [InlineKeyboardButton("📣 Xabar yuborish", callback_data="adm:bc")],
        [InlineKeyboardButton("📜 Tranzaksiyalar", callback_data="adm:tx"),
         InlineKeyboardButton("⚙️ Bot sozlamalari", callback_data="adm:gen")],
        [InlineKeyboardButton("🛡 Adminlar", callback_data="adm:admins"),
         InlineKeyboardButton("📋 Loglar", callback_data="adm:logs")],
    ])


def admin_payments_kb(withdrawals):
    rows = []
    for w in withdrawals:
        rows.append([InlineKeyboardButton(
            f"#{w['id']} — {w['amount']:,} so'm — {w['user_id']}",
            callback_data=f"adm:p:{w['id']}",
        )])
    rows.append([InlineKeyboardButton("🔙 Orqaga", callback_data="adm:menu")])
    return InlineKeyboardMarkup(rows)


def withdrawal_detail_kb(wid, status):
    rows = []
    if status == "pending":
        rows.append([
            InlineKeyboardButton("✅ Tasdiqlash", callback_data=f"adm:p:paid:{wid}"),
            InlineKeyboardButton("❌ Bekor qilish", callback_data=f"adm:p:rej:{wid}"),
        ])
    rows.append([InlineKeyboardButton("✉️ Xabar yuborish", callback_data=f"adm:p:msg:{wid}")])
    rows.append([InlineKeyboardButton("🔙 Ro'yxat", callback_data="adm:pay")])
    return InlineKeyboardMarkup(rows)


def reject_confirm_kb(wid):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("❌ Ha, rad etish", callback_data=f"adm:p:rejok:{wid}"),
         InlineKeyboardButton("🔙 Orqaga", callback_data=f"adm:p:{wid}")],
    ])


def broadcast_type_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("✉️ Matn", callback_data="adm:bc:text")],
        [InlineKeyboardButton("🖼 Rasm + matn", callback_data="adm:bc:photo")],
        [InlineKeyboardButton("🔘 Tugmali matn", callback_data="adm:bc:btn")],
        [InlineKeyboardButton("🔙 Orqaga", callback_data="adm:menu")],
    ])


def broadcast_confirm_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📤 Yuborish", callback_data="adm:bc:send")],
        [InlineKeyboardButton("❌ Bekor qilish", callback_data="adm:menu")],
    ])


def settings_bonus_kb(bonus_enabled):
    state = "🟢 Yoqilgan" if bonus_enabled else "🔴 O'chirilgan"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("💵 Bonus miqdori", callback_data="adm:in:bonus_amount")],
        [InlineKeyboardButton("⏱ Bonus oralig'i (soat)", callback_data="adm:in:bonus_interval_hours")],
        [InlineKeyboardButton(f"{state} — yoqish/o'chirish", callback_data="adm:t:bonus_enabled")],
        [InlineKeyboardButton("🔙 Orqaga", callback_data="adm:menu")],
    ])


def settings_referral_kb(referral_enabled):
    state = "🟢 Yoqilgan" if referral_enabled else "🔴 O'chirilgan"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("💰 Referal mukofoti", callback_data="adm:in:referral_reward")],
        [InlineKeyboardButton(f"{state} — yoqish/o'chirish", callback_data="adm:t:referral_enabled")],
        [InlineKeyboardButton("ℹ️ Shartlar", callback_data="adm:refinfo")],
        [InlineKeyboardButton("🔙 Orqaga", callback_data="adm:menu")],
    ])


def settings_channel_kb(sub_required):
    state = "🟢 Majburiy" if sub_required else "🔴 Ixtiyoriy"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Holat (yoqish/o'chirish)", callback_data="adm:t:subscription_required")],
        [InlineKeyboardButton("🔙 Orqaga", callback_data="adm:menu")],
    ])


def chats_list_kb(chats, sub_required):
    rows = []
    for i, ch in enumerate(chats):
        ref = ch.get("ref", "")
        kind = "📢" if not str(ref).startswith("-") and not ref.isdigit() else "💬"
        rows.append([
            InlineKeyboardButton(f"{kind} {ch.get('title') or ref}", callback_data="adm:noop"),
            InlineKeyboardButton("🗑", callback_data=f"adm:ch:del:{i}"),
        ])
    rows.append([InlineKeyboardButton("➕ Yangi chat/kanal qo'shish", callback_data="adm:ch:add")])
    state = "🟢 Majburiy obuna" if sub_required else "🔴 Obuna ixtiyoriy"
    rows.append([InlineKeyboardButton(state, callback_data="adm:t:subscription_required")])
    rows.append([InlineKeyboardButton("🔙 Orqaga", callback_data="adm:menu")])
    return InlineKeyboardMarkup(rows)


def settings_general_kb(bot_paused):
    state = "🟢 Ishlayapti" if not bot_paused else "🔴 To'xtatilgan"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("💸 Min. yechish summasi", callback_data="adm:in:withdraw_min")],
        [InlineKeyboardButton("💳 Karta raqami", callback_data="adm:in:pay_card_number")],
        [InlineKeyboardButton("👤 Karta egasi", callback_data="adm:in:pay_card_name")],
        [InlineKeyboardButton(f"{state} — botni to'xtatish/yoqish", callback_data="adm:t:bot_paused")],
        [InlineKeyboardButton("🔙 Orqaga", callback_data="adm:menu")],
    ])


def user_card_kb(user_id, blocked):
    ban_label = "✅ Blokdan chiqarish" if blocked else "🚫 Bloklash"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ Balansga qo'shish", callback_data=f"adm:u:add:{user_id}"),
         InlineKeyboardButton("➖ Balansdan ayirish", callback_data=f"adm:u:sub:{user_id}")],
        [InlineKeyboardButton(ban_label, callback_data=f"adm:u:ban:{user_id}")],
        [InlineKeyboardButton("📜 Tranzaksiyalari", callback_data=f"adm:u:tx:{user_id}")],
        [InlineKeyboardButton("🔙 Orqaga", callback_data="adm:users")],
    ])


def admins_kb(admins, is_super):
    rows = []
    for a in admins:
        label = f"{a['user_id']}" + (" 👑" if a.get("super") else "")
        if not a.get("super") and is_super:
            rows.append([InlineKeyboardButton(f"❌ {label} o'chirish", callback_data=f"adm:adm:del:{a['user_id']}")])
        else:
            rows.append([InlineKeyboardButton(label, callback_data="adm:noop")])
    if is_super:
        rows.append([InlineKeyboardButton("➕ Yangi admin qo'shish", callback_data="adm:adm:add")])
    rows.append([InlineKeyboardButton("🔙 Orqaga", callback_data="adm:menu")])
    return InlineKeyboardMarkup(rows)
