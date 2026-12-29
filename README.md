# DAROMAD PLUS — Telegram Bot

O'zbek tilidagi daromad platformasi: kanal obunasi, referal tizimi, kunlik bonus, balans va pul yechish + to'liq admin panel.

## Texnologiyalar
- Python 3.10+
- `python-telegram-bot` 22.x
- SQLite (ma'lumotlar bazasiz, bir faylda saqlanadi)

## O'rnatish

```bash
cd daromad-plus
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

`.env` faylini to'ldiring:

```
BOT_TOKEN=...        # @BotFather dan olingan token
ADMIN_ID=...         # asosiy admin Telegram ID (sizniki)
DB_PATH=daromad_plus.sqlite3
```

## Ishga tushirish

```bash
python bot.py
```

## Admin panel

Telegramda `/admin` buyrug'ini yuboring (faqat admin ID larga).

## Muhim sozlamalar (admin panel orqali)

- **Kanal**: admin panel → Kanal sozlamalari. Botni kanalga **administrator** qilib qo'shing, aks holda obuna tekshiruvi ishlamaydi.
- **Bonus**: miqdor (standart 100 so'm), oralig'i (24 soat), yoqish/o'chirish.
- **Referal**: mukofot miqdori, yoqish/o'chirish. Mukofot referal qilingan foydalanuvchi birinchi bonusini olgach beriladi.
- **To'lov**: minimal yechish summasi, karta raqami va egasi — Pul yechish bo'limida ko'rsatiladi.

## Xavfsizlik eslatmalari

1. **Bot tokeni chatda ochiq yozildi** — @BotFather → `/revoke` bilan tokenni yangilang va `.env` ga qo'ying. Tokenni hech qachon gitga yoki chatga yozmang.
2. `.env` `.gitignore` da — commit qilmang.
3. Admin ID lar bazada va env da — faqat siz belgilangan ID lar panelga kira oladi.

## Deploy (VPS misol)

```bash
git clone <repo> && cd daromad-plus
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# .env ni yarating
nohup python bot.py > bot.log 2>&1 &
# yoki systemd service sifatida
```
