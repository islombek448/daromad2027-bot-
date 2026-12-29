import logging

from telegram import Update
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters,
    ContextTypes,
)

import db
from config import BOT_TOKEN
from handlers.user import (
    start, sub_check, menu_home, show_balance, show_referral, claim_bonus,
    start_withdraw, withdraw_method, withdraw_confirm_yes, withdraw_confirm_no,
    show_help, handle_user_text,
)
from handlers.admin import (
    admin_command, handle_admin_callback, handle_admin_text, handle_admin_photo,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
log = logging.getLogger(__name__)


async def paused_gate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Returns True if bot is paused for non-admin users."""
    if not db.setting_flag("bot_paused", "0"):
        return False
    user = update.effective_user
    if user and db.is_admin(user.id):
        return False
    msg = update.effective_message or (update.callback_query.message if update.callback_query else None)
    if msg:
        await msg.reply_text("🔧 Bot vaqtincha to'xtatilgan. Iltimos, keyinroq qayta urinib ko'ring.")
    return True


async def log_chat_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Har bir xabardagi chat ID ni logga yozadi (diagnostika uchun)."""
    chat = update.effective_chat
    if chat:
        log.info("CHAT id=%s type=%s title=%s username=%s",
                 chat.id, chat.type, chat.title, chat.username)


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await paused_gate(update, context):
        return
    # avval admin oqimi
    if await handle_admin_text(update, context):
        return
    # keyin foydalanuvchi yechish state machine
    await handle_user_text(update, context)


async def on_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await paused_gate(update, context):
        return
    await handle_admin_photo(update, context)


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if await paused_gate(update, context):
        return
    query = update.callback_query
    data = query.data or ""

    if data.startswith("adm:"):
        await handle_admin_callback(query, context)
        return

    user_handlers = {
        "m:menu": menu_home,
        "sub:check": sub_check,
        "m:bal": show_balance,
        "m:ref": show_referral,
        "m:bonus": claim_bonus,
        "m:wd": start_withdraw,
        "m:help": show_help,
    }
    if data in user_handlers:
        await user_handlers[data](update, context)
        return
    if data.startswith("w:method:"):
        await withdraw_method(update, context)
    elif data == "w:confirm:yes":
        await withdraw_confirm_yes(update, context)
    elif data == "w:confirm:no":
        await withdraw_confirm_no(update, context)
    else:
        await query.answer()


async def post_init(app: Application):
    me = await app.bot.get_me()
    app.bot_data["bot_username"] = me.username
    log.info("Bot ishga tushdi: @%s", me.username)


def main():
    db.init_db()
    app = Application.builder().token(BOT_TOKEN).post_init(post_init).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_command))
    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(MessageHandler(filters.ALL, log_chat_id), group=1)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.add_handler(MessageHandler(filters.PHOTO, on_photo))

    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
