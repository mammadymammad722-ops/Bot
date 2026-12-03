# -*- coding: utf-8 -*-
"""
==========================================================
  MOBIN x KHALEH  -  EMPIRE WARS  (Strategy Edition)
  Python | python-telegram-bot v20+ | SQLite | Pydroid 3
==========================================================
توکن:
  1) متغیر محیطی BOT_TOKEN  یا
  2) فایل token.txt کنار همین فایل  یا
  3) موقع اجرا ازت می‌پرسه و خودش توی token.txt ذخیره می‌کنه
  (توکن هیچ‌وقت داخل کد نوشته نمی‌شه)
"""

import os
import time
import math
import random
import sqlite3
import logging
import functools

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    BotCommand,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(message)s", level=logging.WARNING
)
log = logging.getLogger("empire")

try:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
except NameError:
    BASE_DIR = os.getcwd()

DB_PATH = os.path.join(BASE_DIR, "empire.db")
OLD_DB_PATH = os.path.join(BASE_DIR, "mobin_final.db")

# ==========================================
# 1) تنظیمات بازی
# ==========================================

GROUP_TYPES = ("group", "supergroup")

START_GOLD = 300
START_TROOPS = 10
BASE_ENERGY = 20            # انرژی پایه
REGEN_SEC = 120             # هر ۲ دقیقه ۱ انرژی
INCOME_CAP_HOURS = 8        # درآمد معدن حداکثر ۸ ساعت جمع می‌شه
MAX_BUILD_LEVEL = 15
TROOP_COST = 8
MIN_ATTACK_TROOPS = 5
ATTACK_ENERGY = 3
SHIELD_AFTER_RAID = 3600    # بعد از غارت ۱ ساعت سپر
ATTACK_REPEAT_CD = 600      # حمله دوباره به یک نفر: ۱۰ دقیقه
STANCE_CD = 1800            # تغییر حالت دفاعی: ۳۰ دقیقه
KW_DAILY_CAP = 15           # سقف امتیاز روزانه کلمات «مبین/خاله»
CLAN_COST = 500
CLAN_MAX = 10
PUZZLE_COST = 2
PUZZLE_TIME = 45
IRAN_OFFSET = 12600         # UTC+3:30

BUILDINGS = {
    "mine":     {"icon": "⛏", "name": "معدن",   "base": 100,
                 "desc": "درآمد ساعتی سکه (+۱۸ در هر لول)"},
    "barracks": {"icon": "🏕", "name": "پادگان", "base": 150,
                 "desc": "قدرت حمله +۶٪ و ظرفیت سرباز +۶۰ در هر لول"},
    "wall":     {"icon": "🧱", "name": "دیوار",  "base": 150,
                 "desc": "قدرت دفاع +۲۵ در هر لول"},
    "castle":   {"icon": "🏰", "name": "قلعه",   "base": 300,
                 "desc": "گاوصندوق امن +۳۰۰ و انرژی حداکثر +۲ در هر لول"},
}

ATK = ["⚔️ یورش مستقیم", "🗡 شبیخون", "🪜 محاصره"]
DEF = ["🧱 خط دفاع", "🪤 کمین", "🏹 تیراندازان"]

SHOP = {
    "shield": ("🛡 سپر ۶ ساعته", 300),
    "energy": ("⚡ معجون انرژی (+۱۰)", 150),
    "troops": ("🪖 بسته ۲۰ سرباز", 220),
}

QUESTS = [
    # (ستون, هدف, جایزه سکه, توضیح)
    ("puzzles", 3, 120, "🧩 حل ۳ معما"),
    ("trained", 20, 100, "🪖 آموزش ۲۰ سرباز"),
    ("attacks", 1, 150, "⚔️ انجام ۱ حمله"),
]
DAILY_FIELDS = {"kw", "puzzles", "trained", "attacks"}

RIDDLES = [
    ("چیست که هرچه بیشتر ازش برداری، بزرگ‌تر می‌شه؟", "چاله"),
    ("چیست که پرواز می‌کنه ولی بال نداره؟", "زمان"),
    ("چیست که دندون داره ولی گاز نمی‌گیره؟", "شانه"),
    ("چیست که چشم داره ولی نمی‌بینه؟", "سوزن"),
    ("چیست که همیشه میاد ولی هیچ‌وقت نمی‌رسه؟", "فردا"),
    ("چیست که هرچه بیشتر خشک کنه، خیس‌تر می‌شه؟", "حوله"),
    ("چیست که با گفتنش می‌شکنه؟", "سکوت"),
    ("چیست که پا نداره ولی راه می‌ره؟", "ساعت"),
    ("چیست که دهان داره ولی حرف نمی‌زنه؟", "رودخانه"),
    ("چیست که با هر بار شستن کوچک‌تر می‌شه؟", "صابون"),
    ("چیست که سر داره ولی پا نداره؟", "سنجاق"),
    ("چیست که هرچه بیشتر باشه، کمتر می‌بینی؟", "تاریکی"),
    ("چیست که پر از سوراخه ولی آب نگه می‌داره؟", "اسفنج"),
    ("چیست که شهر داره ولی خونه نداره؟", "نقشه"),
]

# ==========================================
# 2) دیتابیس
# ==========================================

db = sqlite3.connect(DB_PATH, check_same_thread=False)
db.row_factory = sqlite3.Row
db.execute("PRAGMA journal_mode=WAL")

db.executescript("""
CREATE TABLE IF NOT EXISTS players (
    chat_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    name TEXT NOT NULL DEFAULT '',
    gold INTEGER NOT NULL DEFAULT 300,
    troops INTEGER NOT NULL DEFAULT 10,
    mine INTEGER NOT NULL DEFAULT 1,
    barracks INTEGER NOT NULL DEFAULT 0,
    wall INTEGER NOT NULL DEFAULT 0,
    castle INTEGER NOT NULL DEFAULT 0,
    xp INTEGER NOT NULL DEFAULT 0,
    wins INTEGER NOT NULL DEFAULT 0,
    losses INTEGER NOT NULL DEFAULT 0,
    energy INTEGER NOT NULL DEFAULT 20,
    energy_ts REAL NOT NULL DEFAULT 0,
    last_collect REAL NOT NULL DEFAULT 0,
    shield_until REAL NOT NULL DEFAULT 0,
    stance INTEGER NOT NULL DEFAULT 0,
    clan_id INTEGER NOT NULL DEFAULT 0,
    streak INTEGER NOT NULL DEFAULT 0,
    last_daily INTEGER NOT NULL DEFAULT 0,
    pz_streak INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (chat_id, user_id)
);

CREATE TABLE IF NOT EXISTS cooldowns (
    chat_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    action TEXT NOT NULL,
    last_time REAL NOT NULL,
    PRIMARY KEY (chat_id, user_id, action)
);

CREATE TABLE IF NOT EXISTS clans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    owner INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS puzzles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    correct INTEGER NOT NULL,
    ans_text TEXT NOT NULL,
    reward INTEGER NOT NULL,
    expires REAL NOT NULL,
    done INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS daily (
    chat_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    day INTEGER NOT NULL,
    kw INTEGER NOT NULL DEFAULT 0,
    puzzles INTEGER NOT NULL DEFAULT 0,
    trained INTEGER NOT NULL DEFAULT 0,
    attacks INTEGER NOT NULL DEFAULT 0,
    claimed INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (chat_id, user_id, day)
);
""")
db.commit()


def import_old_scores():
    """امتیازهای قدیمی نسخه قبلی رو به عنوان سکه منتقل می‌کنه (فقط یک بار)."""
    try:
        if not os.path.exists(OLD_DB_PATH):
            return
        if db.execute("SELECT COUNT(*) FROM players").fetchone()[0] > 0:
            return
        old = sqlite3.connect(OLD_DB_PATH)
        rows = old.execute(
            "SELECT chat_id, user_id, name, points, wins, losses, xp FROM players"
        ).fetchall()
        old.close()
        t = time.time()
        for r in rows:
            db.execute(
                """INSERT OR IGNORE INTO players
                   (chat_id,user_id,name,gold,wins,losses,xp,energy,energy_ts,last_collect)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (r[0], r[1], r[2], max(r[3], START_GOLD), r[4], r[5], r[6],
                 BASE_ENERGY, t, t),
            )
        db.commit()
    except Exception:
        log.exception("old db import failed")


import_old_scores()

# ==========================================
# 3) ابزارهای کمکی
# ==========================================


def now():
    return time.time()


def today():
    return int((time.time() + IRAN_OFFSET) // 86400)


def fmt(n):
    return f"{int(n):,}"


def tfmt(sec):
    sec = max(0, int(math.ceil(sec)))
    if sec >= 3600:
        return f"{sec // 3600} ساعت و {(sec % 3600) // 60} دقیقه"
    if sec >= 60:
        return f"{(sec + 59) // 60} دقیقه"
    return f"{sec} ثانیه"


def level_of(xp):
    return xp // 150 + 1


def rank_of(level):
    if level >= 50:
        return "👑 خدای جنگ"
    if level >= 30:
        return "🐉 افسانه"
    if level >= 20:
        return "💎 استاد"
    if level >= 10:
        return "⚔️ فرمانده"
    if level >= 5:
        return "🛡 جنگجو"
    return "🥉 سرباز"


NW = "(gold + troops*10 + (mine+barracks+wall+castle)*200)"


def register(cid, user):
    t = now()
    db.execute(
        """INSERT OR IGNORE INTO players
           (chat_id,user_id,name,gold,troops,energy,energy_ts,last_collect)
           VALUES (?,?,?,?,?,?,?,?)""",
        (cid, user.id, user.first_name or "بازیکن", START_GOLD, START_TROOPS,
         BASE_ENERGY, t, t),
    )
    db.execute(
        "UPDATE players SET name=? WHERE chat_id=? AND user_id=?",
        (user.first_name or "بازیکن", cid, user.id),
    )
    db.commit()


def max_energy(p):
    return BASE_ENERGY + p["castle"] * 2


def troop_cap(p):
    return 100 + p["barracks"] * 60


def vault_of(p):
    return 100 + p["castle"] * 300


def P(cid, uid):
    """بازیکن رو می‌خونه و انرژی بازسازی‌شده رو اعمال می‌کنه."""
    p = db.execute(
        "SELECT * FROM players WHERE chat_id=? AND user_id=?", (cid, uid)
    ).fetchone()
    if p is None:
        return None
    mx = max_energy(p)
    e, ts = p["energy"], p["energy_ts"]
    if e < mx:
        gained = int((now() - ts) // REGEN_SEC)
        if gained > 0:
            ne = min(mx, e + gained)
            nts = ts + gained * REGEN_SEC if ne < mx else now()
            db.execute(
                "UPDATE players SET energy=?, energy_ts=? WHERE chat_id=? AND user_id=?",
                (ne, nts, cid, uid),
            )
            db.commit()
            p = db.execute(
                "SELECT * FROM players WHERE chat_id=? AND user_id=?", (cid, uid)
            ).fetchone()
    return p


def energy_eta(p):
    if p["energy"] >= max_energy(p):
        return 0
    return max(1, int(p["energy_ts"] + REGEN_SEC - now()))


def spend_energy(cid, uid, n):
    p = P(cid, uid)
    if p["energy"] < n:
        return False, p
    ts = now() if p["energy"] >= max_energy(p) else p["energy_ts"]
    db.execute(
        "UPDATE players SET energy=energy-?, energy_ts=? WHERE chat_id=? AND user_id=?",
        (n, ts, cid, uid),
    )
    db.commit()
    return True, p


def add_energy(cid, uid, n):
    p = P(cid, uid)
    mx = max_energy(p)
    new = min(mx, p["energy"] + n)
    ts = p["energy_ts"] if p["energy"] < mx else now()
    db.execute(
        "UPDATE players SET energy=?, energy_ts=? WHERE chat_id=? AND user_id=?",
        (new, ts, cid, uid),
    )
    db.commit()


def no_energy_text(p, need):
    return (
        f"⚡ انرژی کافی نداری! (نیاز: {need} | داری: {p['energy']})\n"
        f"⏳ یک انرژی بعدی: {tfmt(energy_eta(p))}"
    )


def grant(cid, uid, gold=0, xp=0):
    """سکه/XP می‌ده و اگه لول‌آپ شد متن تبریک برمی‌گردونه."""
    old = db.execute(
        "SELECT xp FROM players WHERE chat_id=? AND user_id=?", (cid, uid)
    ).fetchone()[0]
    db.execute(
        "UPDATE players SET gold=gold+?, xp=xp+? WHERE chat_id=? AND user_id=?",
        (gold, xp, cid, uid),
    )
    db.commit()
    if level_of(old + xp) > level_of(old):
        return f"\n🎉 لول‌آپ! حالا Level {level_of(old + xp)} هستی"
    return ""


def cooldown_remaining(cid, uid, action, seconds):
    row = db.execute(
        "SELECT last_time FROM cooldowns WHERE chat_id=? AND user_id=? AND action=?",
        (cid, uid, action),
    ).fetchone()
    if row is None:
        return 0
    return max(0, int(seconds - (now() - row[0]) + 0.99))


def set_cooldown(cid, uid, action):
    db.execute(
        """INSERT INTO cooldowns (chat_id,user_id,action,last_time)
           VALUES (?,?,?,?)
           ON CONFLICT(chat_id,user_id,action)
           DO UPDATE SET last_time=excluded.last_time""",
        (cid, uid, action, now()),
    )
    db.commit()


def get_daily(cid, uid):
    d = today()
    db.execute(
        "INSERT OR IGNORE INTO daily (chat_id,user_id,day) VALUES (?,?,?)",
        (cid, uid, d),
    )
    db.commit()
    return db.execute(
        "SELECT * FROM daily WHERE chat_id=? AND user_id=? AND day=?",
        (cid, uid, d),
    ).fetchone()


def bump_daily(cid, uid, field, amount=1):
    if field not in DAILY_FIELDS:
        return
    get_daily(cid, uid)
    db.execute(
        f"UPDATE daily SET {field}={field}+? WHERE chat_id=? AND user_id=? AND day=?",
        (amount, cid, uid, today()),
    )
    db.commit()


def clan_members(cid, clan_id):
    if not clan_id:
        return 0
    return db.execute(
        "SELECT COUNT(*) FROM players WHERE chat_id=? AND clan_id=?",
        (cid, clan_id),
    ).fetchone()[0]


def income_per_hour(cid, p):
    base = 20 + p["mine"] * 18
    bonus = 1 + 0.02 * min(clan_members(cid, p["clan_id"]), CLAN_MAX)
    return int(base * bonus)


def pending_income(cid, p):
    secs = min(now() - p["last_collect"], INCOME_CAP_HOURS * 3600)
    return int(max(0, secs) / 3600 * income_per_hour(cid, p))


def build_cost(key, lvl):
    return int(BUILDINGS[key]["base"] * (1.6 ** lvl))


# ==========================================
# 4) ضد اسپم و ثبت‌نام خودکار
# ==========================================

_last_cmd = {}


def game_cmd(fn):
    @functools.wraps(fn)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        u = update.effective_user
        m = update.effective_message
        c = update.effective_chat
        if not u or u.is_bot or not m or not c:
            return
        t = time.monotonic()
        if t - _last_cmd.get(u.id, 0) < 1.0:
            return
        _last_cmd[u.id] = t
        register(c.id, u)
        await fn(update, context)
    return wrapper


# ==========================================
# 5) تشخیص سازنده
# ==========================================

def normalize(text):
    text = text.replace("ي", "ی").replace("ك", "ک")
    text = text.replace("ۀ", "ه").replace("ة", "ه").replace("\u200c", " ")
    return text.lower().strip()


def word_exists(text, word):
    import re
    pattern = r"(?<![آ-یa-zA-Z0-9])" + re.escape(word) + r"(?![آ-یa-zA-Z0-9])"
    return re.search(pattern, text) is not None


def is_creator_question(text):
    text = normalize(text)
    keywords = [
        "سازنده ات کیه", "سازنده تو کیه", "سازندت کیه", "سازنده ربات کیه",
        "کی سازنده تو", "کی تو رو ساخته", "تو رو کی ساخته",
        "چه کسی تو رو ساخته", "برنامه نویست کیه", "برنامه نویس تو کیه",
        "صاحب تو کیه", "ارباب تو کیه", "کی ساختت", "تو ساخته کی هستی",
    ]
    if any(k in text for k in keywords):
        return True
    if "سازنده" in text and ("کی" in text or "چه کسی" in text):
        return True
    if "برنامه نویس" in text and "کی" in text:
        return True
    return False


# ==========================================
# 6) واکنش به کلمات (ضد اسپم: سقف روزانه)
# ==========================================

async def reaction_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user
    chat = update.effective_chat
    if not message or not user or user.is_bot or not chat:
        return
    if chat.type not in GROUP_TYPES:
        return

    text = normalize(message.text or message.caption or "")
    register(chat.id, user)

    if is_creator_question(text):
        await message.reply_text(
            "👑 ارباب محمدرضا شیخ الاسلامی\n🔥 بهترین برنامه نویس تاریخ"
        )
        return

    has_mobin = word_exists(text, "مبین")
    has_khaleh = word_exists(text, "خاله")
    if not has_mobin and not has_khaleh:
        return

    d = get_daily(chat.id, user.id)
    capped = d["kw"] >= KW_DAILY_CAP
    cd = 60 if capped else 10
    if cooldown_remaining(chat.id, user.id, "keywords", cd) > 0:
        return
    set_cooldown(chat.id, user.id, "keywords")

    answers = []
    if has_mobin:
        answers.append("خاله 😂")
    if has_khaleh:
        answers.append("مبین 😎")

    score = int(has_mobin) + int(has_khaleh)
    score = max(0, min(score, KW_DAILY_CAP - d["kw"]))

    out = " | ".join(answers)
    if score > 0:
        bump_daily(chat.id, user.id, "kw", score)
        grant(chat.id, user.id, gold=score, xp=score)
        out += f"\n🪙 +{score} سکه برای {user.first_name}"
        if d["kw"] + score >= KW_DAILY_CAP:
            out += "\n🚫 سقف امروزت پر شد! برای قدرت واقعی: /build  /puzzle  /hunt"
    await message.reply_text(out)


# ==========================================
# 7) راهنما
# ==========================================

HELP_TEXT = (
    "🏰 MOBIN × KHALEH — جنگ امپراتوری‌ها\n"
    "اینجا اسپم قدرت نمیاره؛ فکر، معما و استراتژی قدرت میاره!\n\n"
    "🏗 اقتصاد و ساخت\n"
    "/profile — پروفایل و امپراتوری\n"
    "/collect — برداشت درآمد معدن\n"
    "/build — ارتقای ساختمان‌ها\n"
    "/train عدد — آموزش سرباز\n"
    "/daily — جایزه روزانه (استریک)\n"
    "/quests — ماموریت‌های روزانه\n\n"
    "⚔️ جنگ\n"
    "/attack [تعداد] — (ریپلای) حمله به حریف\n"
    "/spy — (ریپلای) جاسوسی\n"
    "/stance — حالت دفاعی مخفی\n\n"
    "🧩 معما و ماجراجویی\n"
    "/puzzle — معما (جایزه + استریک)\n"
    "/hunt — گنج‌یابی با ریسک\n\n"
    "🤝 اجتماع\n"
    "/clan — کلن (create / join / leave / info)\n"
    "/shop — فروشگاه\n"
    "/top — برترین‌ها | /stats — آمار گروه\n"
    "/fun — مینی‌گیم شیطنت (ساعتی)\n"
    "/rules — قوانین"
)


@game_cmd
async def cmd_start(update, context):
    await update.effective_message.reply_text(HELP_TEXT)


@game_cmd
async def cmd_rules(update, context):
    await update.effective_message.reply_text(
        "📜 قوانین\n\n"
        "1️⃣ هر کاری انرژی ⚡ می‌خواد؛ هر ۲ دقیقه ۱ انرژی برمی‌گرده\n"
        f"2️⃣ کلمات «مبین/خاله» روزی فقط {KW_DAILY_CAP} سکه می‌دن — اسپم فایده نداره\n"
        "3️⃣ درآمد معدن تا ۸ ساعت جمع می‌شه؛ سر بزن و /collect کن\n"
        "4️⃣ سکه‌ای که بیشتر از گاوصندوق (قلعه) باشه قابل غارته\n"
        "5️⃣ بعد از غارت ۱ ساعت سپر می‌گیری\n"
        "6️⃣ حالت دفاعی (/stance) مخفیه؛ حریف با /spy می‌تونه ببینه\n"
        "7️⃣ هم‌کلنی‌ها نمی‌تونن همدیگه رو بزنن\n"
        "8️⃣ هر دستور بین دو بار استفاده ۱ ثانیه فاصله لازم داره"
    )


# ==========================================
# 8) پروفایل / برترین‌ها / آمار
# ==========================================

@game_cmd
async def cmd_profile(update, context):
    chat = update.effective_chat
    user = update.effective_user
    p = P(chat.id, user.id)
    lvl = level_of(p["xp"])
    mx = max_energy(p)
    nw = p["gold"] + p["troops"] * 10 + (p["mine"] + p["barracks"] + p["wall"] + p["castle"]) * 200
    pos = db.execute(
        f"SELECT COUNT(*)+1 FROM players WHERE chat_id=? AND {NW} > ?",
        (chat.id, nw),
    ).fetchone()[0]

    clan_line = "—"
    if p["clan_id"]:
        c = db.execute("SELECT name FROM clans WHERE id=?", (p["clan_id"],)).fetchone()
        if c:
            clan_line = f"{c['name']} ({clan_members(chat.id, p['clan_id'])} نفر)"

    shield = ""
    if p["shield_until"] > now():
        shield = f"\n🛡 سپر فعال: {tfmt(p['shield_until'] - now())}"

    await update.effective_message.reply_text(
        f"👤 {user.first_name}\n"
        "━━━━━━━━━━━━━━\n"
        f"🎖 {rank_of(lvl)} | Level {lvl} | ⭐ {fmt(p['xp'])} XP\n"
        f"🪙 سکه: {fmt(p['gold'])} (گاوصندوق امن: {fmt(vault_of(p))})\n"
        f"⚡ انرژی: {p['energy']}/{mx}\n"
        f"🪖 سرباز: {p['troops']}/{troop_cap(p)}\n"
        f"🧭 حالت دفاع: {DEF[p['stance']]}\n\n"
        f"⛏ معدن {p['mine']} | 🏕 پادگان {p['barracks']}\n"
        f"🧱 دیوار {p['wall']} | 🏰 قلعه {p['castle']}\n\n"
        f"💰 درآمد: {fmt(income_per_hour(chat.id, p))}/ساعت "
        f"(آماده برداشت: {fmt(pending_income(chat.id, p))})\n"
        f"🤝 کلن: {clan_line}\n"
        f"⚔️ برد: {p['wins']} | 💀 باخت: {p['losses']}\n"
        f"🏆 رتبه در گروه: {pos}"
        f"{shield}"
    )


@game_cmd
async def cmd_top(update, context):
    cid = update.effective_chat.id
    rows = db.execute(
        f"""SELECT name, gold, troops, xp, {NW} AS nw FROM players
            WHERE chat_id=? ORDER BY nw DESC LIMIT 10""",
        (cid,),
    ).fetchall()
    if not rows:
        await update.effective_message.reply_text("هنوز بازیکنی نداریم!")
        return
    medals = ["🥇", "🥈", "🥉"]
    out = "🏆 قدرتمندترین امپراتورها\n━━━━━━━━━━━━━━\n"
    for i, r in enumerate(rows):
        mk = medals[i] if i < 3 else f"{i + 1}."
        out += (
            f"{mk} {r['name']}\n"
            f"   💎 ثروت: {fmt(r['nw'])} | 🪖 {r['troops']} | Lv {level_of(r['xp'])}\n"
        )
    await update.effective_message.reply_text(out)


@game_cmd
async def cmd_stats(update, context):
    cid = update.effective_chat.id
    r = db.execute(
        "SELECT COUNT(*), SUM(gold), SUM(troops), SUM(wins), SUM(losses) FROM players WHERE chat_id=?",
        (cid,),
    ).fetchone()
    clans = db.execute("SELECT COUNT(*) FROM clans WHERE chat_id=?", (cid,)).fetchone()[0]
    await update.effective_message.reply_text(
        "📊 آمار گروه\n\n"
        f"👥 بازیکنان: {r[0] or 0}\n"
        f"🤝 کلن‌ها: {clans}\n"
        f"🪙 کل سکه: {fmt(r[1] or 0)}\n"
        f"🪖 کل سرباز: {fmt(r[2] or 0)}\n"
        f"⚔️ نبردهای برده: {r[3] or 0}\n"
        f"💀 نبردهای باخته: {r[4] or 0}"
    )


# ==========================================
# 9) اقتصاد: collect / daily / quests
# ==========================================

@game_cmd
async def cmd_collect(update, context):
    chat = update.effective_chat
    user = update.effective_user
    p = P(chat.id, user.id)
    amount = pending_income(chat.id, p)
    if amount < 1:
        await update.effective_message.reply_text("⏳ هنوز چیزی تو معدن جمع نشده!")
        return
    db.execute(
        "UPDATE players SET last_collect=? WHERE chat_id=? AND user_id=?",
        (now(), chat.id, user.id),
    )
    db.commit()
    extra = grant(chat.id, user.id, gold=amount, xp=3)
    full = " (معدن پر بود! دیرتر نکن 😉)" if now() - p["last_collect"] >= INCOME_CAP_HOURS * 3600 else ""
    await update.effective_message.reply_text(f"⛏ {fmt(amount)} سکه از معدن برداشتی{full}{extra}")


@game_cmd
async def cmd_daily(update, context):
    chat = update.effective_chat
    user = update.effective_user
    p = P(chat.id, user.id)
    d = today()
    if p["last_daily"] == d:
        await update.effective_message.reply_text("🎁 جایزه امروزت رو گرفتی! فردا برگرد.")
        return
    streak = p["streak"] + 1 if p["last_daily"] == d - 1 else 1
    reward = 100 + min(streak, 7) * 25
    db.execute(
        "UPDATE players SET last_daily=?, streak=? WHERE chat_id=? AND user_id=?",
        (d, streak, chat.id, user.id),
    )
    db.commit()
    extra = grant(chat.id, user.id, gold=reward, xp=10)
    add_energy(chat.id, user.id, 5)
    await update.effective_message.reply_text(
        f"🎁 جایزه روزانه!\n🪙 +{reward} سکه | ⚡ +5 انرژی\n"
        f"🔥 استریک: {streak} روز (تا ۷ روز جایزه بیشتر می‌شه){extra}"
    )


@game_cmd
async def cmd_quests(update, context):
    chat = update.effective_chat
    user = update.effective_user
    d = get_daily(chat.id, user.id)
    claimed = d["claimed"]
    total_gold = 0
    lines = ["📋 ماموریت‌های امروز\n━━━━━━━━━━━━━━"]
    for i, (col, target, reward, desc) in enumerate(QUESTS):
        prog = min(d[col], target)
        bit = 1 << i
        if claimed & bit:
            status = "✅ دریافت شد"
        elif d[col] >= target:
            claimed |= bit
            total_gold += reward
            status = f"🎉 تکمیل! +{reward} سکه"
        else:
            status = f"⬜ {prog}/{target} (جایزه {reward})"
        lines.append(f"{desc}: {status}")
    if total_gold:
        db.execute(
            "UPDATE daily SET claimed=? WHERE chat_id=? AND user_id=? AND day=?",
            (claimed, chat.id, user.id, today()),
        )
        db.commit()
        lines.append(grant(chat.id, user.id, gold=total_gold, xp=20).strip())
    await update.effective_message.reply_text("\n".join(l for l in lines if l))


# ==========================================
# 10) ساخت‌وساز
# ==========================================

def build_view(cid, uid):
    p = P(cid, uid)
    lines = ["🏗 ساخت‌وساز", "━━━━━━━━━━━━━━", f"🪙 سکه: {fmt(p['gold'])}", ""]
    rows = []
    for key, b in BUILDINGS.items():
        lvl = p[key]
        lines.append(f"{b['icon']} {b['name']} — Lv {lvl}\n   {b['desc']}")
        if lvl >= MAX_BUILD_LEVEL:
            rows.append([InlineKeyboardButton(f"{b['icon']} {b['name']} (حداکثر)", callback_data="noop")])
        else:
            cost = build_cost(key, lvl)
            rows.append([InlineKeyboardButton(
                f"{b['icon']} ارتقای {b['name']} — {fmt(cost)} 🪙",
                callback_data=f"bd:{uid}:{key}",
            )])
    return "\n".join(lines), InlineKeyboardMarkup(rows)


@game_cmd
async def cmd_build(update, context):
    text, kb = build_view(update.effective_chat.id, update.effective_user.id)
    await update.effective_message.reply_text(text, reply_markup=kb)


@game_cmd
async def cmd_train(update, context):
    chat = update.effective_chat
    user = update.effective_user
    m = update.effective_message
    p = P(chat.id, user.id)
    cap = troop_cap(p)

    if not context.args:
        await m.reply_text(
            f"🪖 آموزش سرباز\nهزینه هر سرباز: {TROOP_COST} 🪙\n"
            f"ظرفیت: {p['troops']}/{cap}\nمثال: /train 20"
        )
        return
    try:
        n = int(context.args[0])
    except ValueError:
        await m.reply_text("تعداد باید عدد باشه.")
        return
    if n < 1:
        await m.reply_text("تعداد معتبر نیست.")
        return

    room = cap - p["troops"]
    if room <= 0:
        await m.reply_text("🏕 پادگانت پره! پادگان رو ارتقا بده (/build).")
        return
    n = min(n, room)
    cost = n * TROOP_COST
    if p["gold"] < cost:
        await m.reply_text(f"🪙 سکه کافی نیست! برای {n} سرباز {fmt(cost)} سکه لازمه.")
        return
    need = max(1, math.ceil(n / 25))
    ok, p = spend_energy(chat.id, user.id, need)
    if not ok:
        await m.reply_text(no_energy_text(p, need))
        return
    db.execute(
        "UPDATE players SET gold=gold-?, troops=troops+? WHERE chat_id=? AND user_id=?",
        (cost, n, chat.id, user.id),
    )
    db.commit()
    bump_daily(chat.id, user.id, "trained", n)
    extra = grant(chat.id, user.id, xp=max(1, n // 5))
    await m.reply_text(f"🪖 {n} سرباز آموزش دیدند!\n🪙 -{fmt(cost)} | ⚡ -{need}{extra}")


# ==========================================
# 11) جنگ: stance / spy / attack
# ==========================================

def stance_view(uid):
    kb = [[InlineKeyboardButton(DEF[i], callback_data=f"st:{uid}:{i}")] for i in range(3)]
    text = (
        "🧭 حالت دفاعی (مخفی از حریف‌ها، مگر با جاسوسی)\n\n"
        "هر حمله با یک حالت دفاعی خنثی می‌شه و روی یکی دیگه برنده‌ست:\n"
        f"• {ATK[0]} ← با {DEF[0]} خنثی (دفاع +۵۰٪)، روی {DEF[1]} برنده (+۳۵٪)\n"
        f"• {ATK[1]} ← با {DEF[1]} خنثی، روی {DEF[2]} برنده\n"
        f"• {ATK[2]} ← با {DEF[2]} خنثی، روی {DEF[0]} برنده\n\n"
        f"⏱ هر {STANCE_CD // 60} دقیقه یک بار می‌تونی عوضش کنی."
    )
    return text, InlineKeyboardMarkup(kb)


@game_cmd
async def cmd_stance(update, context):
    p = P(update.effective_chat.id, update.effective_user.id)
    text, kb = stance_view(update.effective_user.id)
    await update.effective_message.reply_text(
        f"الان: {DEF[p['stance']]}\n\n{text}", reply_markup=kb
    )


@game_cmd
async def cmd_spy(update, context):
    chat = update.effective_chat
    user = update.effective_user
    m = update.effective_message
    if chat.type not in GROUP_TYPES:
        await m.reply_text("جاسوسی فقط داخل گروه!")
        return
    if not m.reply_to_message or not m.reply_to_message.from_user:
        await m.reply_text("🔭 روی پیام حریف ریپلای کن و بنویس /spy")
        return
    target = m.reply_to_message.from_user
    if target.is_bot or target.id == user.id:
        await m.reply_text("هدف معتبر نیست.")
        return
    register(chat.id, target)
    p = P(chat.id, user.id)
    if p["gold"] < 60:
        await m.reply_text("🪙 جاسوسی ۶۰ سکه هزینه داره.")
        return
    ok, p = spend_energy(chat.id, user.id, 1)
    if not ok:
        await m.reply_text(no_energy_text(p, 1))
        return
    db.execute(
        "UPDATE players SET gold=gold-60 WHERE chat_id=? AND user_id=?",
        (chat.id, user.id),
    )
    db.commit()
    t = P(chat.id, target.id)
    approx = int(round(t["gold"] / 50.0)) * 50
    shield = tfmt(t["shield_until"] - now()) if t["shield_until"] > now() else "ندارد"
    await m.reply_text(
        f"🔭 گزارش جاسوس از {target.first_name}\n"
        "━━━━━━━━━━━━━━\n"
        f"🪙 سکه: ~{fmt(approx)}\n"
        f"🪖 سرباز: {t['troops']}\n"
        f"🧱 دیوار: {t['wall']} | 🏕 پادگان: {t['barracks']}\n"
        f"🧭 حالت دفاع: {DEF[t['stance']]}\n"
        f"🛡 سپر: {shield}\n\n"
        "💡 حمله‌ای رو انتخاب کن که حالت دفاعش رو بزنه!"
    )


@game_cmd
async def cmd_attack(update, context):
    chat = update.effective_chat
    user = update.effective_user
    m = update.effective_message
    if chat.type not in GROUP_TYPES:
        await m.reply_text("جنگ فقط داخل گروه انجام میشه.")
        return
    if not m.reply_to_message or not m.reply_to_message.from_user:
        await m.reply_text("⚔️ روی پیام حریف ریپلای کن و بنویس /attack\nیا: /attack 30 (تعداد سرباز)")
        return
    target = m.reply_to_message.from_user
    if target.is_bot:
        await m.reply_text("با ربات نمی‌تونی جنگ کنی!")
        return
    if target.id == user.id:
        await m.reply_text("با خودت جنگ نکن 😂")
        return
    register(chat.id, target)
    a = P(chat.id, user.id)
    if a["troops"] < MIN_ATTACK_TROOPS:
        await m.reply_text(f"🪖 حداقل {MIN_ATTACK_TROOPS} سرباز لازمه! (/train)")
        return
    n = a["troops"]
    if context.args:
        try:
            n = int(context.args[0])
        except ValueError:
            pass
    n = max(1, min(n, a["troops"]))
    kb = [[InlineKeyboardButton(ATK[i], callback_data=f"atk:{user.id}:{target.id}:{n}:{i}")]
          for i in range(3)]
    await m.reply_text(
        f"⚔️ {user.first_name} با {n} سرباز به {target.first_name} حمله می‌کنه!\n"
        f"نوع حمله رو انتخاب کن (هزینه: {ATTACK_ENERGY} ⚡)\n"
        "💡 حالت دفاعی حریف رو با /spy بفهم!",
        reply_markup=InlineKeyboardMarkup(kb),
    )


def do_attack(cid, aid, did, n, t):
    """منطق نبرد. خروجی: (موفق/ناموفق, متن)"""
    a = P(cid, aid)
    d = P(cid, did)
    if not a or not d:
        return False, "بازیکن پیدا نشد."
    if aid == did:
        return False, "با خودت نمی‌تونی بجنگی."
    if a["clan_id"] and a["clan_id"] == d["clan_id"]:
        return False, "🤝 هم‌کلنی‌ات رو نمی‌تونی بزنی!"
    if d["shield_until"] > now():
        return False, f"🛡 حریف سپر داره ({tfmt(d['shield_until'] - now())} دیگه)."
    if a["troops"] < MIN_ATTACK_TROOPS:
        return False, f"حداقل {MIN_ATTACK_TROOPS} سرباز لازمه."
    cd = cooldown_remaining(cid, aid, f"atk{did}", ATTACK_REPEAT_CD)
    if cd > 0:
        return False, f"⏳ به این نفر تازه حمله کردی. {tfmt(cd)} دیگه صبر کن."
    ok, a = spend_energy(cid, aid, ATTACK_ENERGY)
    if not ok:
        return False, no_energy_text(a, ATTACK_ENERGY)
    set_cooldown(cid, aid, f"atk{did}")

    n = max(1, min(n, a["troops"]))
    s = d["stance"]
    adv = (s == (t + 1) % 3)       # حمله روی این دفاع برنده‌ست
    counter = (s == t)             # دفاع حمله رو خنثی می‌کنه

    A = n * (1 + 0.06 * a["barracks"]) * random.uniform(0.9, 1.15)
    if adv:
        A *= 1.35
    D = (d["troops"] + d["wall"] * 25 + 10) * 1.1 * random.uniform(0.9, 1.15)
    if counter:
        D *= 1.5

    an, dn = a["name"], d["name"]
    hint = ""
    if adv:
        hint = f"\n🎯 {an} حالت دفاعی رو درست زد! (+۳۵٪ حمله)"
    elif counter:
        hint = f"\n🛡 {dn} حمله رو پیش‌بینی کرده بود! (+۵۰٪ دفاع)"

    # سپر مهاجم با حمله از بین می‌ره
    db.execute(
        "UPDATE players SET shield_until=0 WHERE chat_id=? AND user_id=?", (cid, aid)
    )

    bump_daily(cid, aid, "attacks", 1)

    if A > D:
        ratio = D / A
        a_loss = int(n * min(0.5, 0.15 + 0.35 * ratio))
        d_loss = int(d["troops"] * min(0.6, 0.2 + 0.3 * (1 - ratio)))
        stealable = max(0, d["gold"] - vault_of(d))
        loot = int(stealable * min(0.35, 0.15 + 0.2 * (1 - ratio)))
        db.execute(
            """UPDATE players SET troops=MAX(0,troops-?), losses=losses+1,
               xp=xp+10, gold=gold-?, shield_until=?
               WHERE chat_id=? AND user_id=?""",
            (d_loss, loot, now() + SHIELD_AFTER_RAID, cid, did),
        )
        db.execute(
            "UPDATE players SET troops=MAX(0,troops-?), wins=wins+1 WHERE chat_id=? AND user_id=?",
            (a_loss, cid, aid),
        )
        db.commit()
        extra = grant(cid, aid, gold=loot, xp=30)
        return True, (
            "🔥 نتیجه نبرد 🔥\n"
            f"🏆 برنده: {an}\n💀 بازنده: {dn}\n"
            f"⚔️ {ATK[t]} در برابر {DEF[s]}{hint}\n\n"
            f"🔵 قدرت حمله: {int(A)}\n🔴 قدرت دفاع: {int(D)}\n\n"
            f"🪙 غنیمت: {fmt(loot)}\n"
            f"☠️ تلفات مهاجم: {a_loss} | تلفات مدافع: {d_loss}\n"
            f"🛡 {dn} یک ساعت سپر گرفت{extra}"
        )

    ratio = A / D
    a_loss = int(n * min(0.8, 0.4 + 0.4 * (1 - ratio)))
    d_loss = int(d["troops"] * 0.08)
    db.execute(
        "UPDATE players SET troops=MAX(0,troops-?), losses=losses+1, xp=xp+10 WHERE chat_id=? AND user_id=?",
        (a_loss, cid, aid),
    )
    db.execute(
        "UPDATE players SET troops=MAX(0,troops-?), wins=wins+1, xp=xp+15 WHERE chat_id=? AND user_id=?",
        (d_loss, cid, did),
    )
    db.commit()
    return True, (
        "🔥 نتیجه نبرد 🔥\n"
        f"🏆 برنده: {dn} (دفاع موفق)\n💀 بازنده: {an}\n"
        f"⚔️ {ATK[t]} در برابر {DEF[s]}{hint}\n\n"
        f"🔵 قدرت حمله: {int(A)}\n🔴 قدرت دفاع: {int(D)}\n\n"
        f"☠️ تلفات مهاجم: {a_loss} | تلفات مدافع: {d_loss}"
    )


# ==========================================
# 12) معما
# ==========================================

def num_options(ans):
    s = {ans}
    spread = [-10, -7, -5, -3, -2, -1, 1, 2, 3, 5, 7, 10]
    while len(s) < 4:
        s.add(ans + random.choice(spread))
    opts = list(s)
    random.shuffle(opts)
    return [str(o) for o in opts], opts.index(ans)


def make_puzzle(level):
    kind = random.choice(["math", "math", "seq", "riddle"])
    if kind == "math":
        d = min(level, 12)
        a = random.randint(6, 15 + d * 2)
        b = random.randint(3, 9 + d // 2)
        c = random.randint(2, 20 + d * 3)
        if random.random() < 0.5:
            ans, text = a * b + c, f"🧮 حاصل {a} × {b} + {c} چنده؟"
        else:
            ans, text = a * b - c, f"🧮 حاصل {a} × {b} − {c} چنده؟"
        opts, idx = num_options(ans)
        return text, opts, idx, 40 + level * 3
    if kind == "seq":
        k = random.choice(["arith", "geo", "square", "fib"])
        if k == "arith":
            s0, dd = random.randint(1, 20), random.randint(2, 9)
            seq = [s0 + dd * i for i in range(5)]
        elif k == "geo":
            s0, r = random.randint(1, 5), random.choice([2, 3])
            seq = [s0 * r ** i for i in range(5)]
        elif k == "square":
            o = random.randint(1, 6)
            seq = [(o + i) ** 2 for i in range(5)]
        else:
            seq = [random.randint(1, 5), random.randint(1, 5)]
            while len(seq) < 6:
                seq.append(seq[-1] + seq[-2])
            seq = seq[:6]
        ans = seq[-1]
        shown = seq[:-1]
        text = "🔢 عدد بعدی چیه؟\n" + "، ".join(map(str, shown)) + "، ؟"
        opts, idx = num_options(ans)
        return text, opts, idx, 55 + level * 3
    q, ans = random.choice(RIDDLES)
    others = random.sample([r[1] for r in RIDDLES if r[1] != ans], 3)
    opts = others + [ans]
    random.shuffle(opts)
    return "🤔 معما:\n" + q, opts, opts.index(ans), 70 + level * 3


@game_cmd
async def cmd_puzzle(update, context):
    chat = update.effective_chat
    user = update.effective_user
    m = update.effective_message
    cd = cooldown_remaining(chat.id, user.id, "puzzle", 20)
    if cd > 0:
        await m.reply_text(f"⏳ {tfmt(cd)} دیگه صبر کن.")
        return
    ok, p = spend_energy(chat.id, user.id, PUZZLE_COST)
    if not ok:
        await m.reply_text(no_energy_text(p, PUZZLE_COST))
        return
    set_cooldown(chat.id, user.id, "puzzle")

    db.execute("DELETE FROM puzzles WHERE expires < ?", (now() - 3600,))
    lvl = level_of(p["xp"])
    text, opts, idx, base = make_puzzle(lvl)
    mult = 1 + min(p["pz_streak"], 10) * 0.05
    reward = int(base * mult)
    cur = db.execute(
        "INSERT INTO puzzles (chat_id,user_id,correct,ans_text,reward,expires) VALUES (?,?,?,?,?,?)",
        (chat.id, user.id, idx, opts[idx], reward, now() + PUZZLE_TIME),
    )
    db.commit()
    pid = cur.lastrowid
    kb = [
        [InlineKeyboardButton(opts[i], callback_data=f"pz:{pid}:{i}") for i in (0, 1)],
        [InlineKeyboardButton(opts[i], callback_data=f"pz:{pid}:{i}") for i in (2, 3)],
    ]
    streak_line = f"\n🔥 استریک: {p['pz_streak']} (پاداش ×{mult:.2f})" if p["pz_streak"] else ""
    await m.reply_text(
        f"{text}\n\n💰 جایزه: {reward} 🪙 | ⏱ {PUZZLE_TIME} ثانیه | فقط یک شانس!{streak_line}",
        reply_markup=InlineKeyboardMarkup(kb),
    )


# ==========================================
# 13) گنج‌یابی
# ==========================================

@game_cmd
async def cmd_hunt(update, context):
    chat = update.effective_chat
    user = update.effective_user
    m = update.effective_message
    cd = cooldown_remaining(chat.id, user.id, "hunt", 60)
    if cd > 0:
        await m.reply_text(f"⏳ تیم اکتشافت برمی‌گرده؛ {tfmt(cd)} دیگه.")
        return
    ok, p = spend_energy(chat.id, user.id, 3)
    if not ok:
        await m.reply_text(no_energy_text(p, 3))
        return
    set_cooldown(chat.id, user.id, "hunt")

    lvl = level_of(p["xp"])
    roll = random.random()
    if roll < 0.40:
        g = random.randint(40, 120) + lvl * 8
        extra = grant(chat.id, user.id, gold=g, xp=8)
        out = f"💰 یه صندوقچه قدیمی پیدا کردی!\n🪙 +{g}{extra}"
    elif roll < 0.60:
        room = troop_cap(p) - p["troops"]
        n = min(random.randint(4, 12), max(0, room))
        if n > 0:
            db.execute(
                "UPDATE players SET troops=troops+? WHERE chat_id=? AND user_id=?",
                (n, chat.id, user.id),
            )
            db.commit()
            extra = grant(chat.id, user.id, xp=8)
            out = f"🪖 چند مزدور به ارتشت پیوستند!\n+{n} سرباز{extra}"
        else:
            out = "🪖 مزدورها اومدن ولی پادگانت جا نداشت! (/build)"
    elif roll < 0.75:
        extra = grant(chat.id, user.id, xp=5)
        out = f"🏜 فقط شن و خاک... ولی تجربه کسب کردی.{extra}"
    elif roll < 0.90:
        lost = min(p["troops"], max(1, int(p["troops"] * random.uniform(0.03, 0.08))))
        db.execute(
            "UPDATE players SET troops=MAX(0,troops-?) WHERE chat_id=? AND user_id=?",
            (lost, chat.id, user.id),
        )
        db.commit()
        out = f"🪤 تو کمین راهزن‌ها افتادی!\n☠️ -{lost} سرباز"
    else:
        g = random.randint(300, 500)
        extra = grant(chat.id, user.id, gold=g, xp=25)
        add_energy(chat.id, user.id, 3)
        out = f"💎 گنج افسانه‌ای!!!\n🪙 +{g} | ⚡ +3{extra}"
    await m.reply_text("🧭 گنج‌یابی\n" + out)


# ==========================================
# 14) کلن
# ==========================================

def find_clan(cid, name):
    return db.execute(
        "SELECT * FROM clans WHERE chat_id=? AND lower(name)=lower(?)", (cid, name)
    ).fetchone()


@game_cmd
async def cmd_clan(update, context):
    chat = update.effective_chat
    user = update.effective_user
    m = update.effective_message
    if chat.type not in GROUP_TYPES:
        await m.reply_text("کلن فقط داخل گروه!")
        return
    p = P(chat.id, user.id)
    args = context.args
    sub = args[0].lower() if args else "info"
    name = " ".join(args[1:]).strip()

    if sub == "create":
        if p["clan_id"]:
            await m.reply_text("تو الان تو یه کلن هستی. اول /clan leave")
            return
        if not (2 <= len(name) <= 20):
            await m.reply_text("اسم کلن باید ۲ تا ۲۰ حرف باشه.\nمثال: /clan create شیرها")
            return
        if find_clan(chat.id, name):
            await m.reply_text("این اسم قبلاً گرفته شده.")
            return
        if p["gold"] < CLAN_COST:
            await m.reply_text(f"ساخت کلن {CLAN_COST} سکه می‌خواد.")
            return
        cur = db.execute(
            "INSERT INTO clans (chat_id,name,owner) VALUES (?,?,?)", (chat.id, name, user.id)
        )
        db.execute(
            "UPDATE players SET gold=gold-?, clan_id=? WHERE chat_id=? AND user_id=?",
            (CLAN_COST, cur.lastrowid, chat.id, user.id),
        )
        db.commit()
        await m.reply_text(f"🤝 کلن «{name}» ساخته شد!\nبقیه با /clan join {name} می‌تونن بیان.")
        return

    if sub == "join":
        if p["clan_id"]:
            await m.reply_text("تو الان تو یه کلن هستی.")
            return
        c = find_clan(chat.id, name)
        if not c:
            await m.reply_text("کلنی با این اسم نیست.")
            return
        if clan_members(chat.id, c["id"]) >= CLAN_MAX:
            await m.reply_text("ظرفیت کلن پره.")
            return
        db.execute(
            "UPDATE players SET clan_id=? WHERE chat_id=? AND user_id=?",
            (c["id"], chat.id, user.id),
        )
        db.commit()
        await m.reply_text(f"✅ به کلن «{c['name']}» پیوستی! هر عضو +۲٪ درآمد برای همه.")
        return

    if sub == "leave":
        if not p["clan_id"]:
            await m.reply_text("تو کلنی نیستی.")
            return
        c = db.execute("SELECT * FROM clans WHERE id=?", (p["clan_id"],)).fetchone()
        if c and c["owner"] == user.id:
            db.execute("UPDATE players SET clan_id=0 WHERE chat_id=? AND clan_id=?", (chat.id, c["id"]))
            db.execute("DELETE FROM clans WHERE id=?", (c["id"],))
            db.commit()
            await m.reply_text(f"💥 رهبر رفت؛ کلن «{c['name']}» منحل شد.")
        else:
            db.execute("UPDATE players SET clan_id=0 WHERE chat_id=? AND user_id=?", (chat.id, user.id))
            db.commit()
            await m.reply_text("از کلن خارج شدی.")
        return

    # info
    c = find_clan(chat.id, name) if name else (
        db.execute("SELECT * FROM clans WHERE id=?", (p["clan_id"],)).fetchone() if p["clan_id"] else None
    )
    if not c:
        await m.reply_text(
            "🤝 کلن\n"
            f"/clan create اسم — ساخت ({CLAN_COST} سکه)\n"
            "/clan join اسم — پیوستن\n"
            "/clan leave — خروج\n"
            "/clan info [اسم] — اطلاعات\n\n"
            "هر عضو +۲٪ درآمد برای همه می‌ده و هم‌کلنی‌ها همدیگه رو نمی‌زنن."
        )
        return
    mem = db.execute(
        f"SELECT user_id, name, troops, {NW} AS nw FROM players WHERE chat_id=? AND clan_id=? ORDER BY nw DESC",
        (chat.id, c["id"]),
    ).fetchall()
    out = f"🤝 کلن «{c['name']}»\n👥 {len(mem)}/{CLAN_MAX} | 💰 بونوس درآمد: +{min(len(mem), CLAN_MAX) * 2}٪\n━━━━━━━━━━━━━━\n"
    for r in mem:
        crown = "👑 " if r["user_id"] == c["owner"] else "• "
        out += f"{crown}{r['name']} — 🪖 {r['troops']} | 💎 {fmt(r['nw'])}\n"
    await m.reply_text(out)


# ==========================================
# 15) فروشگاه
# ==========================================

def shop_view(uid):
    kb = [[InlineKeyboardButton(f"{title} — {price} 🪙", callback_data=f"shop:{uid}:{key}")]
          for key, (title, price) in SHOP.items()]
    return InlineKeyboardMarkup(kb)


@game_cmd
async def cmd_shop(update, context):
    p = P(update.effective_chat.id, update.effective_user.id)
    await update.effective_message.reply_text(
        f"🛒 فروشگاه\n🪙 سکه‌ات: {fmt(p['gold'])}\n\n"
        "🛡 سپر: تا ۶ ساعت از حمله در امانی (اگه خودت حمله کنی از بین می‌ره)\n"
        "⚡ معجون: ۱۰ انرژی فوری\n"
        "🪖 بسته سرباز: ۲۰ سرباز بدون مصرف انرژی",
        reply_markup=shop_view(update.effective_user.id),
    )


# ==========================================
# 16) مینی‌گیم شیطنت
# ==========================================

@game_cmd
async def cmd_fun(update, context):
    chat = update.effective_chat
    user = update.effective_user
    m = update.effective_message
    if chat.type not in GROUP_TYPES:
        await m.reply_text("😏 این مینی‌گیم مخصوص گروه‌هاست!")
        return
    rem = cooldown_remaining(chat.id, user.id, "fun", 3600)
    if rem > 0:
        await m.reply_text(f"⏳ هنوز خسته نشدی؟ 😏\n{tfmt(rem)} دیگه صبر کن!")
        return
    set_cooldown(chat.id, user.id, "fun")
    extra = grant(chat.id, user.id, gold=30, xp=10)
    msgs = [
        "😏 یک دور شیطنت با خاله‌مبین انجام دادی!",
        "🙈 خاله‌مبین امروز حریف شیطنتت نشد!",
        "💘 یک ماجرای بامزه با خاله‌مبین ثبت شد!",
        "🤣 خاله‌مبین از خنده تسلیم شد!",
        "✨ مأموریت شیطنت با خاله‌مبین کامل شد!",
    ]
    await m.reply_text(f"{random.choice(msgs)}\n🪙 +30{extra}")


# ==========================================
# 17) دکمه‌ها (Callback)
# ==========================================

_last_cb = {}


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if not q or not q.data:
        return
    user = q.from_user
    if q.data == "noop":
        await q.answer("به حداکثر رسیده 💪")
        return
    if not q.message:
        await q.answer()
        return

    t = time.monotonic()
    if t - _last_cb.get(user.id, 0) < 0.5:
        await q.answer()
        return
    _last_cb[user.id] = t

    cid = q.message.chat.id
    register(cid, user)
    parts = q.data.split(":")
    kind = parts[0]

    try:
        # ---------- معما ----------
        if kind == "pz":
            pid, idx = int(parts[1]), int(parts[2])
            row = db.execute("SELECT * FROM puzzles WHERE id=?", (pid,)).fetchone()
            if not row:
                await q.answer("این معما منقضی شده.", show_alert=True)
                return
            if row["user_id"] != user.id:
                await q.answer("این معما برای تو نیست 😎", show_alert=True)
                return
            changed = db.execute(
                "UPDATE puzzles SET done=1 WHERE id=? AND done=0", (pid,)
            ).rowcount
            db.commit()
            if changed != 1:
                await q.answer("قبلاً جواب دادی!", show_alert=True)
                return
            if now() > row["expires"]:
                db.execute("UPDATE players SET pz_streak=0 WHERE chat_id=? AND user_id=?", (cid, user.id))
                db.commit()
                await q.edit_message_text(f"⏰ وقت تمام شد!\nجواب درست: {row['ans_text']}\n🔥 استریک صفر شد.")
                return
            if idx == row["correct"]:
                db.execute("UPDATE players SET pz_streak=pz_streak+1 WHERE chat_id=? AND user_id=?", (cid, user.id))
                db.commit()
                bump_daily(cid, user.id, "puzzles", 1)
                extra = grant(cid, user.id, gold=row["reward"], xp=15)
                await q.edit_message_text(
                    f"✅ آفرین {user.first_name}! جواب: {row['ans_text']}\n🪙 +{row['reward']} | ⭐ +15{extra}"
                )
            else:
                db.execute("UPDATE players SET pz_streak=0 WHERE chat_id=? AND user_id=?", (cid, user.id))
                db.commit()
                await q.edit_message_text(
                    f"❌ اشتباه بود!\nجواب درست: {row['ans_text']}\n🔥 استریک صفر شد."
                )
            await q.answer()
            return

        # بقیه دکمه‌ها مخصوص صاحب دستور هستن
        if int(parts[1]) != user.id:
            await q.answer("این دکمه برای تو نیست 😉", show_alert=True)
            return

        # ---------- ساخت ----------
        if kind == "bd":
            key = parts[2]
            if key not in BUILDINGS:
                await q.answer()
                return
            p = P(cid, user.id)
            lvl = p[key]
            if lvl >= MAX_BUILD_LEVEL:
                await q.answer("به حداکثر رسیده!", show_alert=True)
                return
            cost = build_cost(key, lvl)
            if p["gold"] < cost:
                await q.answer(f"سکه کافی نیست! {fmt(cost)} لازمه.", show_alert=True)
                return
            if p["energy"] >= max_energy(p):
                db.execute("UPDATE players SET energy_ts=? WHERE chat_id=? AND user_id=?", (now(), cid, user.id))
            # برداشت درآمد قبل از ارتقای معدن تا حساب بهم نخوره
            db.execute(
                f"UPDATE players SET gold=gold-?, {key}={key}+1 WHERE chat_id=? AND user_id=?",
                (cost, cid, user.id),
            )
            db.commit()
            grant(cid, user.id, xp=10 + lvl * 3)
            text, kb = build_view(cid, user.id)
            b = BUILDINGS[key]
            await q.edit_message_text(f"✅ {b['icon']} {b['name']} به Lv {lvl + 1} رسید!\n\n{text}", reply_markup=kb)
            await q.answer()
            return

        # ---------- حالت دفاعی ----------
        if kind == "st":
            idx = int(parts[2])
            if idx not in (0, 1, 2):
                await q.answer()
                return
            cd = cooldown_remaining(cid, user.id, "stance", STANCE_CD)
            p = P(cid, user.id)
            if idx != p["stance"] and cd > 0:
                await q.answer(f"⏳ {tfmt(cd)} دیگه می‌تونی عوض کنی.", show_alert=True)
                return
            if idx != p["stance"]:
                db.execute("UPDATE players SET stance=? WHERE chat_id=? AND user_id=?", (idx, cid, user.id))
                db.commit()
                set_cooldown(cid, user.id, "stance")
            await q.edit_message_text(f"🧭 حالت دفاعی شد: {DEF[idx]}\n(حریف‌ها فقط با /spy می‌بینن)")
            await q.answer()
            return

        # ---------- حمله ----------
        if kind == "atk":
            did, n, tp = int(parts[2]), int(parts[3]), int(parts[4])
            if tp not in (0, 1, 2):
                await q.answer()
                return
            ok, text = do_attack(cid, user.id, did, n, tp)
            if not ok:
                await q.answer(text[:190], show_alert=True)
                return
            await q.edit_message_text(text)
            await q.answer()
            return

        # ---------- فروشگاه ----------
        if kind == "shop":
            key = parts[2]
            if key not in SHOP:
                await q.answer()
                return
            title, price = SHOP[key]
            p = P(cid, user.id)
            if p["gold"] < price:
                await q.answer("🪙 سکه کافی نیست!", show_alert=True)
                return
            if key == "shield":
                until = min(max(now(), p["shield_until"]) + 6 * 3600, now() + 12 * 3600)
                db.execute(
                    "UPDATE players SET gold=gold-?, shield_until=? WHERE chat_id=? AND user_id=?",
                    (price, until, cid, user.id),
                )
                msg = f"🛡 سپر فعال شد ({tfmt(until - now())})"
            elif key == "energy":
                if p["energy"] >= max_energy(p):
                    await q.answer("انرژیت پره!", show_alert=True)
                    return
                db.execute("UPDATE players SET gold=gold-? WHERE chat_id=? AND user_id=?", (price, cid, user.id))
                db.commit()
                add_energy(cid, user.id, 10)
                msg = "⚡ +۱۰ انرژی"
            else:
                room = troop_cap(p) - p["troops"]
                if room < 20:
                    await q.answer("ظرفیت پادگان کافی نیست!", show_alert=True)
                    return
                db.execute(
                    "UPDATE players SET gold=gold-?, troops=troops+20 WHERE chat_id=? AND user_id=?",
                    (price, cid, user.id),
                )
                msg = "🪖 +۲۰ سرباز"
            db.commit()
            await q.answer(msg, show_alert=True)
            return

        await q.answer()
    except Exception:
        log.exception("callback error")
        try:
            await q.answer("خطایی پیش اومد 😅", show_alert=True)
        except Exception:
            pass


# ==========================================
# 18) اجرا
# ==========================================

def load_token():
    t = os.environ.get("BOT_TOKEN", "").strip()
    if t:
        return t
    path = os.path.join(BASE_DIR, "token.txt")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            t = f.read().strip()
        if t:
            return t
    try:
        t = input("توکن ربات رو از BotFather اینجا وارد کن: ").strip()
    except EOFError:
        t = ""
    if t:
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(t)
        except OSError:
            pass
    return t


async def post_init(app):
    await app.bot.set_my_commands([
        BotCommand("profile", "پروفایل امپراتوری"),
        BotCommand("collect", "برداشت درآمد معدن"),
        BotCommand("build", "ارتقای ساختمان‌ها"),
        BotCommand("train", "آموزش سرباز"),
        BotCommand("attack", "حمله (ریپلای)"),
        BotCommand("spy", "جاسوسی (ریپلای)"),
        BotCommand("stance", "حالت دفاعی"),
        BotCommand("puzzle", "معما"),
        BotCommand("hunt", "گنج‌یابی"),
        BotCommand("daily", "جایزه روزانه"),
        BotCommand("quests", "ماموریت‌ها"),
        BotCommand("clan", "کلن"),
        BotCommand("shop", "فروشگاه"),
        BotCommand("top", "برترین‌ها"),
        BotCommand("help", "راهنما"),
    ])


async def on_error(update, context):
    log.error("Unhandled error", exc_info=context.error)


def main():
    token = load_token()
    if not token:
        print("توکن پیدا نشد! BOT_TOKEN یا token.txt رو تنظیم کن.")
        return

    app = Application.builder().token(token).post_init(post_init).build()

    app.add_handler(CommandHandler(["start", "help"], cmd_start))
    app.add_handler(CommandHandler("rules", cmd_rules))
    app.add_handler(CommandHandler("profile", cmd_profile))
    app.add_handler(CommandHandler("top", cmd_top))
    app.add_handler(CommandHandler("stats", cmd_stats))
    app.add_handler(CommandHandler("collect", cmd_collect))
    app.add_handler(CommandHandler("daily", cmd_daily))
    app.add_handler(CommandHandler("quests", cmd_quests))
    app.add_handler(CommandHandler("build", cmd_build))
    app.add_handler(CommandHandler("train", cmd_train))
    app.add_handler(CommandHandler("stance", cmd_stance))
    app.add_handler(CommandHandler("spy", cmd_spy))
    app.add_handler(CommandHandler("attack", cmd_attack))
    app.add_handler(CommandHandler("puzzle", cmd_puzzle))
    app.add_handler(CommandHandler("hunt", cmd_hunt))
    app.add_handler(CommandHandler("clan", cmd_clan))
    app.add_handler(CommandHandler("shop", cmd_shop))
    app.add_handler(CommandHandler(["fun", "sex"], cmd_fun))
    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, reaction_handler))
    app.add_error_handler(on_error)

    print("----------------------------------")
    print("MOBIN x KHALEH - EMPIRE WARS")
    print("Bot is running!")
    print("----------------------------------")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
