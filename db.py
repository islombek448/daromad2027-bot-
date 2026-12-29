import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta

from config import DB_PATH


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


@contextmanager
def tx():
    """Atomic write transaction (BEGIN IMMEDIATE)."""
    c = sqlite3.connect(DB_PATH, isolation_level=None)
    c.row_factory = sqlite3.Row
    c.execute("BEGIN IMMEDIATE")
    try:
        yield c
        c.execute("COMMIT")
    except Exception:
        c.execute("ROLLBACK")
        raise
    finally:
        c.close()


DEFAULT_SETTINGS = {
    "bonus_amount": "100",
    "bonus_interval_hours": "24",
    "bonus_enabled": "1",
    "referral_reward": "500",
    "referral_enabled": "1",
    "channel_username": "",
    "required_chats": "",
    "subscription_required": "1",
    "withdraw_min": "5000",
    "pay_card_number": "",
    "pay_card_name": "",
    "bot_paused": "0",
}


def init_db():
    with conn() as c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                balance INTEGER NOT NULL DEFAULT 0,
                referrer_id INTEGER,
                joined_at TEXT NOT NULL,
                last_bonus_at TEXT,
                blocked INTEGER NOT NULL DEFAULT 0,
                referral_earnings INTEGER NOT NULL DEFAULT 0,
                bonus_earnings INTEGER NOT NULL DEFAULT 0,
                withdrawn_total INTEGER NOT NULL DEFAULT 0,
                paid_total INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS referrals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                referrer_id INTEGER NOT NULL,
                referred_id INTEGER NOT NULL UNIQUE,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL,
                rewarded_at TEXT
            );
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                amount INTEGER NOT NULL,
                kind TEXT NOT NULL,
                reason TEXT,
                admin_id INTEGER,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS withdrawals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                amount INTEGER NOT NULL,
                method TEXT,
                card TEXT,
                status TEXT NOT NULL DEFAULT 'pending',
                tx_ref TEXT,
                created_at TEXT NOT NULL,
                processed_at TEXT,
                admin_id INTEGER
            );
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            );
            CREATE TABLE IF NOT EXISTS admins (
                user_id INTEGER PRIMARY KEY,
                added_by INTEGER,
                added_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS admin_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                admin_id INTEGER NOT NULL,
                action TEXT NOT NULL,
                details TEXT,
                created_at TEXT NOT NULL
            );
            """
        )
        for k, v in DEFAULT_SETTINGS.items():
            c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))
        c.execute(
            "INSERT OR IGNORE INTO admins (user_id, added_by, added_at) VALUES (?, 0, ?)",
            (9297212575, now()),
        )
        # Eski bitta kanal sozlamasini required_chats ro'yxatiga ko'chirish
        ch = c.execute("SELECT value FROM settings WHERE key='channel_username'").fetchone()
        rc = c.execute("SELECT value FROM settings WHERE key='required_chats'").fetchone()
        if ch and ch["value"] and (rc is None or not rc["value"]):
            chats = [{"ref": ch["value"], "title": ch["value"], "link": ""}]
            c.execute(
                "INSERT INTO settings (key, value) VALUES ('required_chats', ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (json.dumps(chats, ensure_ascii=False),),
            )
        elif rc is None or not rc["value"]:
            default_chats = [
                {"ref": "-1005851262801", "title": "1WIN CHAT", "link": "https://t.me/+3uGf33gaFxszMGE6"},
                {"ref": "ilhomforex", "title": "@ilhomforex", "link": "https://t.me/ilhomforex"},
                {"ref": "darmod_isbot_chat", "title": "@darmod_isbot_chat", "link": "https://t.me/darmod_isbot_chat"},
            ]
            c.execute(
                "INSERT INTO settings (key, value) VALUES ('required_chats', ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (json.dumps(default_chats, ensure_ascii=False),),
            )


# ---------- required chats (kanal + chatlar) ----------

def normalize_chat_ref(raw):
    """'https://t.me/name', '@name', 'name', '-100123' -> kanonik ref."""
    s = (raw or "").strip()
    if "t.me/" in s:
        s = s.split("t.me/", 1)[1].split("?")[0].split("/")[0]
    s = s.lstrip("@")
    return s


def get_required_chats():
    raw = get_setting("required_chats", "")
    if raw:
        try:
            chats = json.loads(raw)
            if isinstance(chats, list) and chats:
                return chats
        except (ValueError, TypeError):
            pass
    ch = get_setting("channel_username", "")
    return [{"ref": ch, "title": ch, "link": ""}] if ch else []


def set_required_chats(chats):
    set_setting("required_chats", json.dumps(chats, ensure_ascii=False))
    # Birinchi kanalni eski sozlama bilan sinxronlab qo'yish (orqaga moslik)
    if chats:
        set_setting("channel_username", chats[0]["ref"])
    else:
        set_setting("channel_username", "")


# ---------- settings ----------

def get_setting(key, default=None):
    with conn() as c:
        r = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    if r is None:
        return default if default is not None else DEFAULT_SETTINGS.get(key)
    return r["value"]


def set_setting(key, value):
    with conn() as c:
        c.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, str(value)),
        )


def setting_int(key, default=0):
    try:
        return int(get_setting(key, default))
    except (TypeError, ValueError):
        return default


def setting_flag(key, default="1"):
    return get_setting(key, default) == "1"


# ---------- users ----------

def get_user(user_id):
    with conn() as c:
        return c.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone()


def create_user(user_id, username, first_name, referrer_id=None):
    with tx() as c:
        c.execute(
            "INSERT OR IGNORE INTO users (user_id, username, first_name, referrer_id, joined_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, username or "", first_name or "", referrer_id, now()),
        )
        if referrer_id:
            c.execute(
                "INSERT OR IGNORE INTO referrals (referrer_id, referred_id, created_at) VALUES (?, ?, ?)",
                (referrer_id, user_id, now()),
            )
    return get_user(user_id)


def update_user_profile(user_id, username, first_name):
    with conn() as c:
        c.execute(
            "UPDATE users SET username=?, first_name=? WHERE user_id=?",
            (username or "", first_name or "", user_id),
        )


def set_blocked(user_id, blocked):
    with conn() as c:
        c.execute("UPDATE users SET blocked=? WHERE user_id=?", (1 if blocked else 0, user_id))


def all_user_ids():
    with conn() as c:
        return [r["user_id"] for r in c.execute("SELECT user_id FROM users WHERE blocked=0")]


# ---------- balance / transactions ----------

def add_balance(user_id, amount, kind, reason="", admin_id=None):
    """Atomic balance change. Returns True on success, False if insufficient funds."""
    if amount == 0:
        return True
    with tx() as c:
        u = c.execute("SELECT balance FROM users WHERE user_id=?", (user_id,)).fetchone()
        if u is None:
            return False
        new_balance = u["balance"] + amount
        if new_balance < 0:
            return False
        c.execute("UPDATE users SET balance=? WHERE user_id=?", (new_balance, user_id))
        if kind == "bonus":
            c.execute("UPDATE users SET bonus_earnings=bonus_earnings+? WHERE user_id=?", (amount, user_id))
        elif kind == "referral":
            c.execute("UPDATE users SET referral_earnings=referral_earnings+? WHERE user_id=?", (amount, user_id))
        c.execute(
            "INSERT INTO transactions (user_id, amount, kind, reason, admin_id, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, amount, kind, reason, admin_id, now()),
        )
    return True


def claim_bonus(user_id, amount, interval_hours):
    """Atomically check cooldown and credit daily bonus.
    Returns 'ok', 'wait', or 'no_user'."""
    with tx() as c:
        u = c.execute(
            "SELECT balance, last_bonus_at FROM users WHERE user_id=?", (user_id,)
        ).fetchone()
        if u is None:
            return "no_user"
        now = datetime.now(timezone.utc)
        ts = now.isoformat(timespec="seconds")
        if u["last_bonus_at"]:
            last = datetime.fromisoformat(u["last_bonus_at"])
            if now - last < timedelta(hours=interval_hours):
                return "wait"
        c.execute(
            "UPDATE users SET balance=balance+?, bonus_earnings=bonus_earnings+?, last_bonus_at=? WHERE user_id=?",
            (amount, amount, ts, user_id),
        )
        c.execute(
            "INSERT INTO transactions (user_id, amount, kind, reason, created_at) VALUES (?, ?, 'bonus', 'Kunlik bonus', ?)",
            (user_id, amount, ts),
        )
    return "ok"


def withdraw_hold(user_id, amount, reason=""):
    """Deduct balance for a withdrawal request atomically."""
    with tx() as c:
        u = c.execute("SELECT balance FROM users WHERE user_id=?", (user_id,)).fetchone()
        if u is None or u["balance"] < amount:
            return False
        c.execute(
            "UPDATE users SET balance=balance-?, withdrawn_total=withdrawn_total+? WHERE user_id=?",
            (amount, amount, user_id),
        )
        c.execute(
            "INSERT INTO transactions (user_id, amount, kind, reason, created_at) VALUES (?, ?, 'withdraw', ?, ?)",
            (user_id, -amount, reason, now()),
        )
    return True


def withdraw_refund(user_id, amount, reason=""):
    return add_balance(user_id, amount, "refund", reason)


def mark_withdrawal_paid(withdrawal_id, admin_id, tx_ref):
    with tx() as c:
        w = c.execute("SELECT * FROM withdrawals WHERE id=?", (withdrawal_id,)).fetchone()
        if w is None or w["status"] != "pending":
            return False
        c.execute(
            "UPDATE withdrawals SET status='paid', tx_ref=?, processed_at=?, admin_id=? WHERE id=?",
            (tx_ref, now(), admin_id, withdrawal_id),
        )
        c.execute("UPDATE users SET paid_total=paid_total+? WHERE user_id=?", (w["amount"], w["user_id"]))
    return True


def mark_withdrawal_rejected(withdrawal_id, admin_id, reason=""):
    with tx() as c:
        w = c.execute("SELECT * FROM withdrawals WHERE id=?", (withdrawal_id,)).fetchone()
        if w is None or w["status"] != "pending":
            return False
        c.execute(
            "UPDATE withdrawals SET status='rejected', processed_at=?, admin_id=? WHERE id=?",
            (now(), admin_id, withdrawal_id),
        )
        u = c.execute("SELECT balance FROM users WHERE user_id=?", (w["user_id"],)).fetchone()
        c.execute(
            "UPDATE users SET balance=balance+?, withdrawn_total=withdrawn_total-? WHERE user_id=?",
            (w["amount"], w["amount"], w["user_id"]),
        )
        c.execute(
            "INSERT INTO transactions (user_id, amount, kind, reason, admin_id, created_at) VALUES (?, ?, 'refund', ?, ?, ?)",
            (w["user_id"], w["amount"], reason or "To'lov rad etildi", admin_id, now()),
        )
    return True


def create_withdrawal(user_id, amount, method, card):
    with tx() as c:
        cur = c.execute(
            "INSERT INTO withdrawals (user_id, amount, method, card, status, created_at) VALUES (?, ?, ?, ?, 'pending', ?)",
            (user_id, amount, method, card, now()),
        )
        return cur.lastrowid


def get_withdrawal(wid):
    with conn() as c:
        return c.execute("SELECT * FROM withdrawals WHERE id=?", (wid,)).fetchone()


def pending_withdrawals(limit=10):
    with conn() as c:
        return c.execute(
            "SELECT * FROM withdrawals WHERE status='pending' ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()


def count_pending_withdrawals():
    with conn() as c:
        return c.execute("SELECT COUNT(*) n FROM withdrawals WHERE status='pending'").fetchone()["n"]


def recent_withdrawals(limit=20):
    with conn() as c:
        return c.execute("SELECT * FROM withdrawals ORDER BY id DESC LIMIT ?", (limit,)).fetchall()


def user_withdrawals(user_id, limit=10):
    with conn() as c:
        return c.execute(
            "SELECT * FROM withdrawals WHERE user_id=? ORDER BY id DESC LIMIT ?", (user_id, limit)
        ).fetchall()


def recent_transactions(user_id=None, limit=10):
    with conn() as c:
        if user_id:
            return c.execute(
                "SELECT * FROM transactions WHERE user_id=? ORDER BY id DESC LIMIT ?", (user_id, limit)
            ).fetchall()
        return c.execute("SELECT * FROM transactions ORDER BY id DESC LIMIT ?", (limit,)).fetchall()


# ---------- referrals ----------

def get_referral_for(referred_id):
    with conn() as c:
        return c.execute(
            "SELECT * FROM referrals WHERE referred_id=?", (referred_id,)
        ).fetchone()


def referral_stats(user_id):
    with conn() as c:
        total = c.execute("SELECT COUNT(*) n FROM referrals WHERE referrer_id=?", (user_id,)).fetchone()["n"]
        rewarded = c.execute(
            "SELECT COUNT(*) n FROM referrals WHERE referrer_id=? AND status='rewarded'", (user_id,)
        ).fetchone()["n"]
        pending = c.execute(
            "SELECT COUNT(*) n FROM referrals WHERE referrer_id=? AND status='pending'", (user_id,)
        ).fetchone()["n"]
        earnings = c.execute("SELECT referral_earnings FROM users WHERE user_id=?", (user_id,)).fetchone()
    return {
        "total": total,
        "rewarded": rewarded,
        "pending": pending,
        "earnings": earnings["referral_earnings"] if earnings else 0,
    }


def reward_pending_referral(referred_id):
    """Called when referred user completes an activation step (first bonus).
    Marks referral successful and pays the referrer atomically."""
    with tx() as c:
        r = c.execute(
            "SELECT * FROM referrals WHERE referred_id=? AND status='pending'", (referred_id,)
        ).fetchone()
        if r is None:
            return None
        reward = setting_int_in(c, "referral_reward", 0)
        enabled = setting_val_in(c, "referral_enabled", "1") == "1"
        c.execute(
            "UPDATE referrals SET status='success' WHERE id=?", (r["id"],)
        )
        paid = 0
        if enabled and reward > 0:
            ref = c.execute("SELECT balance FROM users WHERE user_id=?", (r["referrer_id"],)).fetchone()
            if ref is not None:
                c.execute(
                    "UPDATE users SET balance=balance+?, referral_earnings=referral_earnings+? WHERE user_id=?",
                    (reward, reward, r["referrer_id"]),
                )
                c.execute(
                    "INSERT INTO transactions (user_id, amount, kind, reason, created_at) VALUES (?, ?, 'referral', ?, ?)",
                    (r["referrer_id"], reward, f"Referal mukofoti (ID: {referred_id})", now()),
                )
                paid = reward
        c.execute(
            "UPDATE referrals SET status='rewarded', rewarded_at=? WHERE id=?",
            (now(), r["id"]),
        )
        return {"referrer_id": r["referrer_id"], "reward": paid}


def setting_val_in(c, key, default=None):
    r = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    if r is None:
        return DEFAULT_SETTINGS.get(key, default)
    return r["value"]


def setting_int_in(c, key, default=0):
    try:
        return int(setting_val_in(c, key, default))
    except (TypeError, ValueError):
        return default


# ---------- admins ----------

def is_super_admin(user_id):
    from config import ADMIN_ID
    return ADMIN_ID != 0 and user_id == ADMIN_ID


def is_admin(user_id):
    if is_super_admin(user_id):
        return True
    with conn() as c:
        return c.execute("SELECT 1 FROM admins WHERE user_id=?", (user_id,)).fetchone() is not None


def list_admins():
    from config import ADMIN_ID
    with conn() as c:
        rows = c.execute("SELECT * FROM admins ORDER BY user_id").fetchall()
    return [{"user_id": ADMIN_ID, "super": True}] + [
        {"user_id": r["user_id"], "added_by": r["added_by"], "added_at": r["added_at"]} for r in rows
    ]


def add_admin(user_id, added_by):
    with conn() as c:
        c.execute(
            "INSERT OR IGNORE INTO admins (user_id, added_by, added_at) VALUES (?, ?, ?)",
            (user_id, added_by, now()),
        )


def remove_admin(user_id):
    with conn() as c:
        c.execute("DELETE FROM admins WHERE user_id=?", (user_id,))


def admin_count():
    from config import ADMIN_ID
    with conn() as c:
        n = c.execute("SELECT COUNT(*) n FROM admins").fetchone()["n"]
    return n + (1 if ADMIN_ID else 0)


def log_admin(admin_id, action, details=""):
    with conn() as c:
        c.execute(
            "INSERT INTO admin_logs (admin_id, action, details, created_at) VALUES (?, ?, ?, ?)",
            (admin_id, action, details, now()),
        )


def recent_admin_logs(limit=20):
    with conn() as c:
        return c.execute("SELECT * FROM admin_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()


# ---------- stats ----------

def stats():
    with conn() as c:
        today = now()[:10]
        total_users = c.execute("SELECT COUNT(*) n FROM users").fetchone()["n"]
        today_users = c.execute(
            "SELECT COUNT(*) n FROM users WHERE joined_at LIKE ?", (today + "%",)
        ).fetchone()["n"]
        active_today = c.execute(
            "SELECT COUNT(DISTINCT user_id) n FROM transactions WHERE created_at LIKE ?", (today + "%",)
        ).fetchone()["n"]
        total_refs = c.execute("SELECT COUNT(*) n FROM referrals").fetchone()["n"]
        bonus_paid = c.execute(
            "SELECT COALESCE(SUM(amount),0) s FROM transactions WHERE kind='bonus'"
        ).fetchone()["s"]
        paid_total = c.execute("SELECT COALESCE(SUM(paid_total),0) s FROM users").fetchone()["s"]
        pending_sum = c.execute(
            "SELECT COALESCE(SUM(amount),0) s FROM withdrawals WHERE status='pending'"
        ).fetchone()["s"]
        pending_cnt = c.execute(
            "SELECT COUNT(*) n FROM withdrawals WHERE status='pending'"
        ).fetchone()["n"]
        rejected_cnt = c.execute(
            "SELECT COUNT(*) n FROM withdrawals WHERE status='rejected'"
        ).fetchone()["n"]
    return {
        "total_users": total_users,
        "today_users": today_users,
        "active_today": active_today,
        "total_refs": total_refs,
        "bonus_paid": bonus_paid,
        "paid_total": paid_total,
        "pending_sum": pending_sum,
        "pending_cnt": pending_cnt,
        "rejected_cnt": rejected_cnt,
    }


def search_users(query, limit=10):
    with conn() as c:
        if str(query).lstrip("-").isdigit():
            return c.execute(
                "SELECT * FROM users WHERE user_id=?", (int(query),)
            ).fetchall()
        return c.execute(
            "SELECT * FROM users WHERE username LIKE ? OR first_name LIKE ? ORDER BY joined_at DESC LIMIT ?",
            (f"%{query}%", f"%{query}%", limit),
        ).fetchall()


def recent_users(limit=10):
    with conn() as c:
        return c.execute("SELECT * FROM users ORDER BY joined_at DESC LIMIT ?", (limit,)).fetchall()


def user_referrals(user_id, limit=20):
    with conn() as c:
        return c.execute(
            "SELECT r.*, u.username, u.first_name FROM referrals r "
            "LEFT JOIN users u ON u.user_id = r.referred_id "
            "WHERE r.referrer_id=? ORDER BY r.id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
