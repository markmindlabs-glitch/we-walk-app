# WeWalk_v9.py
# WE WALK — v9 (Activity Selector + Group Badges + Live Walk + Editable Funds + Clean Wellness)
# Run: streamlit run WeWalk_v9.py
import streamlit as st
import sqlite3
import datetime
import random
import re
import pandas as pd
import base64
import hashlib
import time
import html
import json
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
import pydeck as pdk
import math

# ---------------------------
# Config
# ---------------------------
DB_FILE = "we_walk_full_v9.db"
APP_TITLE = "WE WALK — v9 (Activity + Badges)"
DEFAULT_CONTRIBUTION = 1000
DEFAULT_DEMO_USER = "carlin"
DEFAULT_DEMO_GROUP_ID = 1
DEFAULT_ACCENT = "#22c55e"  # green
DAY_GOAL_KM = 5.0
ACTIVITY_OPTIONS = ["🚶 Walking", "🚴 Cycling", "🏃 Running"]

# ---------------------------
# Streamlit compatibility helpers
# ---------------------------
def do_rerun():
    try:
        st.rerun()
    except AttributeError:
        st.experimental_rerun()

def set_query_params(**kwargs):
    try:
        st.query_params.update(kwargs)
    except AttributeError:
        st.experimental_set_query_params(**kwargs)

# ---------------------------
# Health Tips (expanded + non-repeating)
# ---------------------------
HEALTH_TIPS = [
    "Walk briskly for 30 minutes to boost cardiovascular health.",
    "Take a ten-minute walk after meals to aid digestion.",
    "Hydrate before and after your walk.",
    "Mix brisk intervals with easy pace to increase fitness gains.",
    "Stretch gently before and after your walk to avoid injury.",
    "Morning sunlight improves mood and Vitamin D levels.",
    "Wear supportive shoes to protect your feet.",
    "Maintain good posture — head up, shoulders relaxed.",
    "Choose stairs over elevators whenever possible.",
    "A 5-minute walk break every hour keeps energy up.",
    "Drink water before your morning coffee  ☕ ",
    "Stretch for 5 minutes after waking up  🧘 ‍ ♀️ ",
    "Take a short walk in sunlight  🌞 ",
    "Eat a protein-rich breakfast  🍳 ",
    "Smile — it reduces stress instantly  😊 ",
    "Breathe deeply for one minute  🌬️ ",
    "Avoid checking your phone first thing  📵 ",
    "Plan your day calmly with tea  ☕ ",
    "Keep posture upright while walking  🚶 ‍ ♂️ ",
    "Add fruit to your breakfast  🍎 ",
    "Walk 500 steps after every meal  🚶 ‍ ♀️ ",
    "Hydrate — 2 glasses before 9 AM  💧 ",
    "Practice gratitude before starting work  🙏 ",
    "Stand up every 30 minutes  🪑⬆️ ",
    "Take stairs, not the elevator today  🏃 ‍ ♀️ ",
    "Replace sugar with honey or fruit  🍯 ",
    "Listen to calming music while getting ready  🎶 ",
    "Check your breathing — slow and deep  🌬️ ",
    "Take your vitamins regularly  💊 ",
    "Smile at someone — spread positive energy  🌻 ",
    "Spend 2 minutes in sunlight  🌞 ",
    "Do 10 bodyweight squats  🏋️ ‍ ♂️ ",
    "Skip one sugary drink today  🚫🥤 ",
    "Sit less, move more!  💪 ",
    "Meditate for 2 minutes  🧘 ",
    "Focus on your posture while sitting  🪑 ",
    "Walk while you talk today  📞🚶 ",
    "Eat something green at breakfast  🥬 ",
    "Take a mindful pause mid-morning  ⏸️ ",
    "Laugh — it boosts immunity  😄 ",
]

QUOTE_OF_DAY_POOL = [
    "The journey of a thousand miles begins with a single step. — Lao Tzu",
    "Walking is man's best medicine. — Hippocrates",
    "An early-morning walk is a blessing for the whole day. — Henry David Thoreau",
    "To walk: it is the soul's love-language. — Unknown",
    "You must do the thing you think you cannot do. — Eleanor Roosevelt",
]

# ---------------------------
# DB Helpers
# ---------------------------
def get_conn():
    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def ensure_column(cur, table, column_def):
    col_name = column_def.split()[0]
    cur.execute(f"PRAGMA table_info({table})")
    cols = [r[1] for r in cur.fetchall()]
    if col_name not in cols:
        try:
            cur.execute(f"ALTER TABLE {table} ADD COLUMN {column_def}")
        except Exception as e:
            print("Could not add column:", e)

# ---------------------------
# Initialize DB (safe upgrades)
# ---------------------------
def init_db():
    conn = get_conn()
    cur = conn.cursor()
    # Basic tables
    cur.execute("""CREATE TABLE IF NOT EXISTS groups (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        group_name TEXT,
        default_alarm TEXT DEFAULT '05:30',
        daily_target_km REAL DEFAULT 5.0
    );""")
    cur.execute("""CREATE TABLE IF NOT EXISTS members (
        id TEXT PRIMARY KEY,
        display_name TEXT,
        email TEXT,
        mobile TEXT,
        password_hash TEXT,
        dob TEXT,
        anniversary TEXT,
        photo BLOB,
        device_sync INTEGER DEFAULT 0,
        privacy TEXT DEFAULT 'group',
        contribution INTEGER DEFAULT 1000,
        group_id INTEGER DEFAULT 1,
        personal_alarm TEXT DEFAULT '',
        is_admin INTEGER DEFAULT 0,
        is_active INTEGER DEFAULT 0,
        last_login TEXT DEFAULT '',
        activity_type TEXT DEFAULT '🚶 Walking'
    );""")
    cur.execute("""CREATE TABLE IF NOT EXISTS attendance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        member_id TEXT,
        group_id INTEGER,
        date TEXT,
        start_time TEXT,
        steps INTEGER,
        distance REAL,
        duration_min INTEGER,
        status TEXT,
        notes TEXT,
        badge TEXT DEFAULT '❌ None',
        completion_pct REAL DEFAULT 0.0
    );""")
    cur.execute("""CREATE TABLE IF NOT EXISTS walking_stats (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        member_id TEXT,
        group_id INTEGER,
        date TEXT,
        steps INTEGER,
        distance REAL,
        duration_min INTEGER
    );""")
    cur.execute("""CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        group_id INTEGER,
        date TEXT,
        description TEXT,
        amount INTEGER,
        uploaded_by TEXT,
        image BLOB
    );""")
    cur.execute("""CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    );""")
    cur.execute("""CREATE TABLE IF NOT EXISTS events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        group_id INTEGER,
        title TEXT,
        date TEXT,
        description TEXT
    );""")
    cur.execute("""CREATE TABLE IF NOT EXISTS wellness (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        member_id TEXT,
        group_id INTEGER,
        date TEXT,
        mood TEXT,
        notes TEXT,
        water_glasses INTEGER DEFAULT 0,
        sleep_hours REAL DEFAULT 0
    );""")
    cur.execute("""CREATE TABLE IF NOT EXISTS leaderboard (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        member_id TEXT,
        group_id INTEGER,
        total_steps INTEGER DEFAULT 0,
        badges TEXT
    );""")
    cur.execute("""CREATE TABLE IF NOT EXISTS chat_messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        group_id INTEGER,
        member_id TEXT,
        timestamp TEXT,
        message TEXT
    );""")
    cur.execute("""CREATE TABLE IF NOT EXISTS ai_tips (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        group_id INTEGER,
        member_id TEXT,
        date TEXT,
        tip TEXT
    );""")
    cur.execute("""CREATE TABLE IF NOT EXISTS fund_adjustments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        group_id INTEGER,
        kind TEXT CHECK(kind IN ('collected','spent','balance')) NOT NULL,
        amount REAL NOT NULL,
        reason TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        created_by TEXT
    );""")
    cur.execute("""CREATE TABLE IF NOT EXISTS fund_audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        group_id INTEGER,
        action TEXT,
        details TEXT,
        actor TEXT,
        timestamp TEXT DEFAULT CURRENT_TIMESTAMP
    );""")
    cur.execute("""CREATE TABLE IF NOT EXISTS alarms (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        group_id INTEGER DEFAULT 1,
        type TEXT DEFAULT 'individual',
        target TEXT,
        time TEXT,
        message TEXT,
        active INTEGER DEFAULT 1,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );""")
    cur.execute("""CREATE TABLE IF NOT EXISTS badges (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        member_id TEXT,
        badge_key TEXT,
        awarded_at TEXT DEFAULT CURRENT_TIMESTAMP
    );""")
    cur.execute("""CREATE TABLE IF NOT EXISTS stretch_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        member_id TEXT,
        date TEXT,
        stretch_name TEXT,
        completed INTEGER DEFAULT 0
    );""")
    cur.execute("""CREATE TABLE IF NOT EXISTS breathing_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        member_id TEXT,
        date TEXT,
        pattern TEXT,
        duration_min INTEGER,
        completed INTEGER DEFAULT 0
    );""")
    conn.commit()
    # Safe column upgrades
    updates = {
        "members": ["created_by TEXT", "created_at TEXT", "activity_type TEXT"],
        "groups": ["daily_target_km REAL DEFAULT 5.0"],
        "attendance": ["badge TEXT", "completion_pct REAL"]
    }
    for table, cols in updates.items():
        for c in cols:
            ensure_column(cur, table, c)
    conn.commit()
    # Seed group + demo members
    cur.execute("INSERT OR IGNORE INTO groups (id, group_name, default_alarm, daily_target_km) VALUES (1, 'We Walk Group', '05:30', 5.0);")
    conn.commit()
    cur.execute("SELECT COUNT(*) AS c FROM members")
    if cur.fetchone()["c"] == 0:
        seed = [
            ("carlin", "Carlin Venishiya", "carlin@example.com", "9999999999", "", "", "", None, 1, "group",
             DEFAULT_CONTRIBUTION, 1, "05:30", 1, 1, datetime.date.today().isoformat(), "🚶 Walking"),
            ("john", "John Kumar", "john@example.com", "9999999998", "", "", "", None, 0, "group",
             DEFAULT_CONTRIBUTION, 1, "", 0, 0, "", "🚶 Walking"),
            ("meena", "Meena Rao", "meena@example.com", "9999999997", "", "", "", None, 0, "group",
             DEFAULT_CONTRIBUTION, 1, "", 0, 0, "", "🚶 Walking")
        ]
        cur.executemany("""
            INSERT INTO members (
                id, display_name, email, mobile, password_hash, dob, anniversary, photo,
                device_sync, privacy, contribution, group_id, personal_alarm, is_admin, is_active, last_login, activity_type
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, seed)
        conn.commit()
    # default settings
    cur.execute("INSERT OR IGNORE INTO settings (key,value) VALUES ('last_tip_date','')")
    cur.execute("INSERT OR IGNORE INTO settings (key,value) VALUES ('tip_index','0')")
    cur.execute("INSERT OR IGNORE INTO settings (key,value) VALUES ('accent_color', ?)", (DEFAULT_ACCENT,))
    cur.execute("INSERT OR IGNORE INTO settings (key,value) VALUES ('theme','light')")
    cur.execute("INSERT OR IGNORE INTO settings (key,value) VALUES ('quote_of_day','')")
    cur.execute("INSERT OR IGNORE INTO settings (key,value) VALUES ('daily_tip_date','')")
    cur.execute("INSERT OR IGNORE INTO settings (key,value) VALUES ('daily_tip_value','')")
    cur.execute("INSERT OR IGNORE INTO settings (key,value) VALUES ('daily_tip_history','[]')")
    conn.commit()
    conn.close()

# ---------------------------
# Utilities
# ---------------------------
def set_setting(key, value):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, str(value)))
    conn.commit()
    conn.close()

def get_setting(key, default=None):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT value FROM settings WHERE key=?", (key,))
    row = cur.fetchone()
    conn.close()
    return row[0] if row else default

def hash_password(pw):
    return hashlib.sha256(pw.encode()).hexdigest()

def parse_amount_from_filename(filename: str):
    if not filename:
        return 0
    matches = re.findall(r"\d+(?:[.,]\d+)?", filename)
    if matches:
        try:
            return int(float(matches[-1].replace(",", "")))
        except:
            return 0
    return 0

def save_uploaded_image(file):
    return file.read() if file else None

def data_url(bytestr):
    if not bytestr:
        return None
    return "data:image/png;base64," + base64.b64encode(bytestr).decode()

def get_quote_of_day():
    q = get_setting("quote_of_day", "")
    if not q:
        q = random.choice(QUOTE_OF_DAY_POOL)
        set_setting("quote_of_day", q)
    return q

def get_daily_tip():
    today = datetime.date.today().isoformat()
    tip_date = get_setting("daily_tip_date", "")
    tip_value = get_setting("daily_tip_value", "")
    hist_raw = get_setting("daily_tip_history", "[]")
    try:
        history = json.loads(hist_raw) if hist_raw else []
    except Exception:
        history = []
    if tip_date == today and tip_value:
        return tip_value
    used = set(history)
    available = [t for t in HEALTH_TIPS if t not in used]
    if not available:
        history = []
        available = HEALTH_TIPS[:]
    new_tip = random.choice(available)
    history.append(new_tip)
    set_setting("daily_tip_date", today)
    set_setting("daily_tip_value", new_tip)
    set_setting("daily_tip_history", json.dumps(history[-200:]))
    return new_tip

def get_user_geo():
    try:
        from streamlit_js_eval import get_geolocation
        loc = get_geolocation()
        if isinstance(loc, dict) and "coords" in loc and loc["coords"]:
            c = loc["coords"]
            lat = c.get("latitude"); lon = c.get("longitude")
            if lat is not None and lon is not None:
                return float(lat), float(lon)
    except Exception:
        pass
    try:
        from streamlit_geolocation import geolocate
        loc = geolocate()
        if isinstance(loc, dict):
            lat = loc.get("lat") or loc.get("latitude")
            lon = loc.get("lng") or loc.get("longitude")
            if lat is not None and lon is not None:
                return float(lat), float(lon)
    except Exception:
        pass
    return None

# ---------------------------
# NEW: Badge Assignment Logic
# ---------------------------
def assign_badge(distance_km, target_km):
    if target_km <= 0:
        return "❌ None", 0.0
    percent = (distance_km / target_km) * 100
    if percent >= 100:
        return "🥇 Gold", percent
    elif percent >= 75:
        return "🥈 Silver", percent
    elif percent >= 50:
        return "🥉 Bronze", percent
    else:
        return "❌ None", percent

# ---------------------------
# Members / Leaderboard / Attendance
# ---------------------------
def fetch_members_df(group_id=1):
    conn = get_conn()
    df = pd.read_sql_query("""
        SELECT id, display_name, email, mobile, dob, anniversary, device_sync, privacy,
               contribution, group_id, personal_alarm, is_admin, last_login, activity_type
        FROM members WHERE group_id = ? ORDER BY display_name
    """, conn, params=(group_id,))
    conn.close()
    return df

def get_member(member_id):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM members WHERE id=?", (member_id,))
    row = cur.fetchone()
    conn.close()
    return row

def update_member_activity(member_id, activity_type):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE members SET activity_type = ? WHERE id = ?", (activity_type, member_id))
    conn.commit()
    conn.close()

def add_member(member_id, display_name, email, mobile, password_hash="", dob="", anniversary="",
               photo_bytes=None, device_sync=0, privacy="group", contribution=DEFAULT_CONTRIBUTION,
               group_id=1, personal_alarm="", is_admin=0, is_active=1, activity_type="🚶 Walking"):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        INSERT OR REPLACE INTO members (
            id, display_name, email, mobile, password_hash, dob, anniversary, photo,
            device_sync, privacy, contribution, group_id, personal_alarm, is_admin, is_active, last_login, activity_type
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (member_id, display_name, email, mobile, password_hash, dob, anniversary, photo_bytes,
          int(device_sync), privacy, int(contribution), int(group_id), personal_alarm, int(is_admin), int(is_active),
          datetime.date.today().isoformat(), activity_type))
    conn.commit()
    conn.close()

def get_group_target(group_id=1):
    conn = get_conn()
    row = conn.execute("SELECT daily_target_km FROM groups WHERE id=?", (group_id,)).fetchone()
    conn.close()
    return float(row["daily_target_km"]) if row else DAY_GOAL_KM

def record_attendance(member_id, group_id=1, steps=0, distance_km=0.0, duration_min=0, notes=None, status="Present"):
    conn = get_conn()
    cur = conn.cursor()
    date = datetime.date.today().isoformat()
    start_time = datetime.datetime.now().strftime("%H:%M:%S")
    target = get_group_target(group_id)
    badge, pct = assign_badge(distance_km, target)
    cur.execute("""
        INSERT INTO attendance (member_id, group_id, date, start_time, steps, distance, duration_min, status, notes, badge, completion_pct)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (member_id, group_id, date, start_time, int(steps), float(distance_km), int(duration_min), status, notes, badge, float(pct)))
    conn.commit()
    conn.close()
    update_leaderboard(member_id, group_id, int(steps))
    save_walking_stat(member_id, group_id, date, int(steps), float(distance_km), int(duration_min))

def save_walking_stat(member_id, group_id, date, steps, distance_km, duration_min):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO walking_stats (member_id, group_id, date, steps, distance, duration_min)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (member_id, group_id, date, steps, distance_km, duration_min))
    conn.commit()
    conn.close()

def get_attendance(group_id=1, limit=1000):
    conn = get_conn()
    df = pd.read_sql_query("""
        SELECT * FROM attendance WHERE group_id = ? ORDER BY date DESC, start_time DESC LIMIT ?
    """, conn, params=(group_id, limit))
    conn.close()
    return df

def update_leaderboard(member_id, group_id, steps):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT total_steps FROM leaderboard WHERE member_id = ? AND group_id = ?", (member_id, group_id))
    r = cur.fetchone()
    if r:
        cur.execute("UPDATE leaderboard SET total_steps = total_steps + ? WHERE member_id = ? AND group_id = ?",
                    (steps, member_id, group_id))
    else:
        cur.execute("INSERT INTO leaderboard (member_id, group_id, total_steps, badges) VALUES (?, ?, ?, ?)",
                    (member_id, group_id, steps, ""))
    conn.commit()
    conn.close()

def get_leaderboard(group_id=1):
    conn = get_conn()
    df = pd.read_sql_query("""
        SELECT l.member_id, m.display_name AS name, l.total_steps, l.badges, m.activity_type
        FROM leaderboard l LEFT JOIN members m ON l.member_id = m.id
        WHERE l.group_id = ?
        ORDER BY l.total_steps DESC
    """, conn, params=(group_id,))
    conn.close()
    return df

# ---------------------------
# Alarms helpers and accessors
# ---------------------------
def get_group_default_alarm(group_id=DEFAULT_DEMO_GROUP_ID):
    conn = get_conn()
    row = conn.execute("SELECT default_alarm FROM groups WHERE id=?", (group_id,)).fetchone()
    conn.close()
    return (row["default_alarm"] if row and row["default_alarm"] else "05:30")

def set_group_default_alarm(new_time, group_id=DEFAULT_DEMO_GROUP_ID):
    conn = get_conn()
    conn.execute("UPDATE groups SET default_alarm=? WHERE id=?", (new_time, group_id))
    conn.commit()
    conn.close()

def get_member_personal_alarm(member_id=DEFAULT_DEMO_USER):
    conn = get_conn()
    row = conn.execute("SELECT personal_alarm FROM members WHERE id=?", (member_id,)).fetchone()
    conn.close()
    return (row["personal_alarm"] if row and row["personal_alarm"] else "")

def set_member_personal_alarm(member_id, new_time):
    conn = get_conn()
    conn.execute("UPDATE members SET personal_alarm=? WHERE id=?", (new_time, member_id))
    conn.commit()
    conn.close()

# ---------------------------
# Transactions / Funds
# ---------------------------
def add_transaction(description, amount, uploaded_by, group_id=1, image_bytes=None):
    conn = get_conn()
    cur = conn.cursor()
    date = datetime.date.today().isoformat()
    cur.execute("""
        INSERT INTO transactions (group_id, date, description, amount, uploaded_by, image)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (group_id, date, description, int(amount), uploaded_by, image_bytes))
    conn.commit()
    conn.close()

def get_transactions(group_id=1, limit=1000):
    conn = get_conn()
    df = pd.read_sql_query("""
        SELECT id, date, description, amount, uploaded_by
        FROM transactions WHERE group_id = ? ORDER BY date DESC, id DESC LIMIT ?
    """, conn, params=(group_id, limit))
    conn.close()
    return df

def log_audit(action, details, actor, group_id=DEFAULT_DEMO_GROUP_ID):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO fund_audit_log (group_id, action, details, actor)
        VALUES (?, ?, ?, ?)
    """, (group_id, action, details, actor))
    conn.commit()
    conn.close()

def add_adjustment(kind, amount, reason, actor, group_id=DEFAULT_DEMO_GROUP_ID):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO fund_adjustments (group_id, kind, amount, reason, created_by)
        VALUES (?, ?, ?, ?, ?)
    """, (group_id, kind, float(amount), reason, actor))
    conn.commit()
    conn.close()
    log_audit("Adjustment", f"{kind}: ₹{amount} — {reason}", actor, group_id)

def get_adjustments(group_id=DEFAULT_DEMO_GROUP_ID):
    conn = get_conn()
    df = pd.read_sql_query("""
        SELECT id, created_at, kind, amount, reason, created_by
        FROM fund_adjustments
        WHERE group_id = ?
        ORDER BY created_at DESC, id DESC
    """, conn, params=(group_id,))
    conn.close()
    return df

def get_fund_totals_with_adjustments(group_id=DEFAULT_DEMO_GROUP_ID):
    members = fetch_members_df(group_id)
    base_collected = int(members['contribution'].sum()) if not members.empty else 0
    tx = get_transactions(group_id)
    expenses = int(tx['amount'].sum()) if not tx.empty else 0
    adj = get_adjustments(group_id)
    if adj.empty:
        a_collected = a_spent = a_balance = 0
    else:
        a_collected = int(adj[adj['kind'] == 'collected']['amount'].sum())
        a_spent     = int(adj[adj['kind'] == 'spent']['amount'].sum())
        a_balance   = int(adj[adj['kind'] == 'balance']['amount'].sum())
    total_collected = base_collected + a_collected
    total_spent     = expenses + a_spent
    balance         = total_collected - total_spent + a_balance
    return {
        "base_collected": base_collected,
        "expenses": expenses,
        "adj_collected": a_collected,
        "adj_spent": a_spent,
        "adj_balance": a_balance,
        "total_collected": total_collected,
        "total_spent": total_spent,
        "balance": balance,
    }

def set_target_total(kind: str, target_value: int, group_id=DEFAULT_DEMO_GROUP_ID, actor=DEFAULT_DEMO_USER):
    totals = get_fund_totals_with_adjustments(group_id)
    current_map = {
        "collected": totals["total_collected"],
        "spent": totals["total_spent"],
        "balance": totals["balance"],
    }
    if kind not in current_map:
        raise ValueError("kind must be one of: collected, spent, balance")
    current_val = int(current_map[kind])
    target_val  = int(target_value)
    diff = target_val - current_val
    if diff == 0:
        return totals
    reason = f"Manual override -> set {kind} to ₹{target_val:,} (Δ ₹{diff:+,})"
    add_adjustment(kind, diff, reason, actor, group_id)
    return get_fund_totals_with_adjustments(group_id)

# ---------------------------
# Events / Wellness basic / Chat
# ---------------------------
def add_event(title, date, description, group_id=1):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("INSERT INTO events (group_id, title, date, description) VALUES (?, ?, ?, ?)",
                (group_id, title, date, description))
    conn.commit()
    conn.close()

def get_events(group_id=1, limit=1000):
    conn = get_conn()
    df = pd.read_sql_query("SELECT * FROM events WHERE group_id = ? ORDER BY date ASC LIMIT ?",
                           conn, params=(group_id, limit))
    conn.close()
    return df

def log_wellness(member_id, mood, notes, water_glasses=0, sleep_hours=0, group_id=1):
    conn = get_conn()
    cur = conn.cursor()
    date = datetime.date.today().isoformat()
    cur.execute("""
        INSERT INTO wellness (member_id, group_id, date, mood, notes, water_glasses, sleep_hours)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (member_id, group_id, date, mood, notes, int(water_glasses), float(sleep_hours)))
    conn.commit()
    conn.close()

def get_wellness(group_id=1, limit=1000):
    conn = get_conn()
    df = pd.read_sql_query("""
        SELECT * FROM wellness WHERE group_id = ? ORDER BY date DESC LIMIT ?
    """, conn, params=(group_id, limit))
    conn.close()
    return df

def add_chat_message(member_id, message, group_id=1):
    conn = get_conn()
    cur = conn.cursor()
    ts = datetime.datetime.now().isoformat()
    cur.execute("""
        INSERT INTO chat_messages (group_id, member_id, timestamp, message)
        VALUES (?, ?, ?, ?)
    """, (group_id, member_id, ts, message))
    conn.commit()
    conn.close()

def get_chat(group_id=1, limit=200):
    conn = get_conn()
    df = pd.read_sql_query("""
        SELECT * FROM chat_messages WHERE group_id = ? ORDER BY timestamp DESC LIMIT ?
    """, conn, params=(group_id, limit))
    conn.close()
    return df

def save_badge(member_id, badge_key):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("INSERT INTO badges (member_id, badge_key) VALUES (?, ?)", (member_id, badge_key))
    conn.commit()
    conn.close()

def get_badges(member_id):
    conn = get_conn()
    df = pd.read_sql_query("SELECT badge_key, awarded_at FROM badges WHERE member_id=?", conn, params=(member_id,))
    conn.close()
    return df

# ---------------------------
# Alerts / Alarms utilities
# ---------------------------
def browser_alert_and_sound(title: str, message: str, play_sound=True, confetti=True):
    safe_title = html.escape(title)
    safe_message = html.escape(message)
    sound_url = "https://actions.google.com/sounds/v1/alarms/alarm_clock.ogg" if play_sound else ""
    confetti_js = """
    <canvas id="confettiCanvas" style="position:fixed;left:0;top:0;z-index:999999;pointer-events:none;width:100%;height:100%;"></canvas>
    <script>(function(){try{
      var duration=3000, end=Date.now()+duration, c=document.getElementById('confettiCanvas');
      c.width=window.innerWidth; c.height=window.innerHeight; var ctx=c.getContext('2d');
      function r(a,b){return Math.random()*(b-a)+a}
      var p=[]; for(var i=0;i<120;i++) p.push({x:r(0,c.width),y:r(-c.height,0),r:r(2,6),d:r(1,3),color:'hsl('+Math.floor(Math.random()*360)+',70%,50%)'});
      function draw(){ctx.clearRect(0,0,c.width,c.height); p.forEach(function(o){ctx.beginPath();ctx.fillStyle=o.color;ctx.rect(o.x,o.y,o.r*2,o.r);ctx.fill();o.y+=o.d; if(o.y>c.height) o.y=-10;});
        if(Date.now()<end) requestAnimationFrame(draw); else c.remove(); } draw();
    }catch(e){}})();</script>
    """ if confetti else ""
    js = f"""
    <script>(function(){{
      try{{
        var box=document.createElement('div'); box.style.cssText='position:fixed;left:16px;top:16px;z-index:999999;background:#fff;padding:12px 14px;border:2px solid #333;border-radius:10px;box-shadow:0 6px 20px rgba(0,0,0,0.12)';
        box.innerHTML='<strong>{safe_title}</strong><div style="margin-top:6px;">{safe_message}</div>'; document.body.appendChild(box);
        setTimeout(function(){{box.remove()}},15000);
        var url="{sound_url}"; if(url) {{ var a=new Audio(url); a.play().catch(()=>{{}}); }}
      }}catch(e){{}}
    }})();</script>
    """
    st.components.v1.html(js + confetti_js, height=1)

def check_alarms_now(group_id=DEFAULT_DEMO_GROUP_ID):
    now = datetime.datetime.now().strftime("%H:%M")
    conn = get_conn()
    df = pd.read_sql_query(
        "SELECT id, type, target, time, message FROM alarms WHERE group_id=? AND active=1 AND time=?",
        conn, params=(group_id, now)
    )
    conn.close()
    return df

def add_alarm(kind, target, time_str, message, group_id=DEFAULT_DEMO_GROUP_ID):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("INSERT INTO alarms (group_id, type, target, time, message, active) VALUES (?, ?, ?, ?, ?, 1)",
                (group_id, kind, target, time_str, message))
    conn.commit()
    conn.close()

def get_alarms(group_id=DEFAULT_DEMO_GROUP_ID):
    conn = get_conn()
    df = pd.read_sql_query(
        "SELECT id, type, target, time, message, active, created_at FROM alarms WHERE group_id=? ORDER BY time ASC",
        conn, params=(group_id,)
    )
    conn.close()
    return df

def deactivate_alarm(alarm_id):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("UPDATE alarms SET active=0 WHERE id=?", (alarm_id,))
    conn.commit()
    conn.close()

def minutes_until(time_str):
    try:
        t = datetime.datetime.strptime(time_str, "%H:%M").time()
        now = datetime.datetime.now()
        target = datetime.datetime.combine(now.date(), t)
        if target < now:
            target += datetime.timedelta(days=1)
        return int((target - now).total_seconds() // 60)
    except Exception:
        return None

# ---------------------------
# UI Helpers
# ---------------------------
def make_avatar(initials: str, size=120, bg="#22c55e", fg="#ffffff"):
    img = Image.new("RGBA", (size, size), bg)
    draw = ImageDraw.Draw(img)
    try:
        fnt = ImageFont.truetype("DejaVuSans-Bold.ttf", size // 2)
    except Exception:
        fnt = ImageFont.load_default()
    try:
        left, top, right, bottom = draw.textbbox((0, 0), initials, font=fnt)
        w, h = right - left, bottom - top
    except Exception:
        try:
            w, h = fnt.getsize(initials)
        except Exception:
            w = h = size // 2
    x = (size - w) / 2
    y = (size - h) / 2
    draw.text((x, y), initials, font=fnt, fill=fg, align="center")
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

def inject_theme_css(accent_color, theme):
    if theme == "dark":
        bg = "#0b1220"; panel = "#0f1724"; text = "#e6eef5"
    else:
        bg = "#ffffff"; panel = "#f8fafc"; text = "#0b2447"
    css = f"""
    <style>
    :root {{ --accent:{accent_color}; --bg:{bg}; --panel:{panel}; --text:{text}; }}
    .stApp {{ background: var(--bg); color: var(--text); }}
    .wewalk-accent {{ color: var(--accent)!important; }}
    .wewalk-btn-accent {{ background: var(--accent)!important; color:#fff!important; border:none!important; }}
    .ring {{ width:160px;height:160px;border-radius:999px;position:relative;display:flex;align-items:center;justify-content:center;
             background: conic-gradient(var(--accent) calc(var(--pct)*1%), #e5e7eb 0); }}
    .ring::after {{ content:""; position:absolute; width:120px;height:120px;border-radius:999px;background:var(--bg);
                    box-shadow: inset 0 0 0 2px rgba(0,0,0,0.04); }}
    .ring .center {{ position:absolute; text-align:center; font-weight:700; }}
    .dash-card {{ background: var(--panel); padding:14px; border-radius:16px; box-shadow:0 1px 10px rgba(0,0,0,0.04); }}
    </style>
    """
    st.components.v1.html(css, height=1)

# ---------------------------
# Wellness helpers (Stretch + Breathing)
# ---------------------------
STRETCH_ROTATION = {
    0: {"name":"Shoulder Rolls",     "instruction":"15 times forward + 15 backward","level":" 🟢  Beginner","seconds":120},
    1: {"name":"Side Bends",         "instruction":"10 times each side",            "level":" 🟢  Beginner","seconds":120},
    2: {"name":"Hamstring Stretch",  "instruction":"Hold for 20s, repeat 3x",       "level":" 🟡  Intermediate","seconds":180},
    3: {"name":"Wrist Circles",      "instruction":"20 rotations each wrist",       "level":" 🟢  Beginner","seconds":90},
    4: {"name":"Seated Torso Twist", "instruction":"10 reps per side",              "level":" 🟡  Intermediate","seconds":120},
    5: {"name":"Quad Stretch",       "instruction":"Hold 15s per leg",              "level":" 🟡  Intermediate","seconds":90},
    6: {"name":"Cat-Cow Stretch",    "instruction":"10 slow repetitions",           "level":" 🟢  Beginner","seconds":120},
}
BREATH_PATTERNS = {
    "Box Breathing (4-4-4-4)":   {"inh":4,"hold":4,"ex":4,"post":0,"suggest_min":3,"desc":"Calm focus"},
    "4-7-8 Relaxation":          {"inh":4,"hold":7,"ex":8,"post":0,"suggest_min":5,"desc":"Deep relaxation"},
    "Equal Breathing (5-5)":     {"inh":5,"hold":0,"ex":5,"post":0,"suggest_min":3,"desc":"Balanced and steady"},
    "Alternate Nostril (guided)":{"inh":4,"hold":4,"ex":4,"post":0,"suggest_min":3,"desc":"Mind-centering"},
    "Calm Reset (3-3-6)":        {"inh":3,"hold":3,"ex":6,"post":0,"suggest_min":5,"desc":"Stress relief"},
}

def get_today_stretch():
    return STRETCH_ROTATION.get(datetime.date.today().weekday(), STRETCH_ROTATION[0])

def record_stretch_completion(member_id, stretch_name):
    conn = get_conn()
    cur = conn.cursor()
    today = datetime.date.today().isoformat()
    cur.execute("""INSERT INTO stretch_log (member_id, date, stretch_name, completed) VALUES (?, ?, ?, 1)""",
                (member_id, today, stretch_name))
    conn.commit()
    conn.close()

def get_stretch_streak_days(member_id):
    conn = get_conn()
    rows = conn.execute(
        "SELECT date FROM stretch_log WHERE member_id=? AND completed=1 ORDER BY date DESC LIMIT 30",
        (member_id,)
    ).fetchall()
    conn.close()
    if not rows: return 0
    ds = [datetime.datetime.strptime(r[0], "%Y-%m-%d").date() for r in rows]
    streak, today = 0, datetime.date.today()
    for i, d in enumerate(ds):
        if d == today - datetime.timedelta(days=i):
            streak += 1
        else:
            break
    return streak

def record_breathing_session(member_id, pattern, duration_min):
    conn = get_conn()
    cur = conn.cursor()
    today = datetime.date.today().isoformat()
    cur.execute("""INSERT INTO breathing_log (member_id, date, pattern, duration_min, completed)
                   VALUES (?, ?, ?, ?, 1)""", (member_id, today, pattern, int(duration_min)))
    conn.commit()
    conn.close()

def get_mindful_minutes_this_week(member_id):
    today = datetime.date.today()
    monday = today - datetime.timedelta(days=today.weekday())
    conn = get_conn()
    df = pd.read_sql_query("""
        SELECT date, duration_min FROM breathing_log WHERE member_id=? AND completed=1
    """, conn, params=(member_id,))
    conn.close()
    if df.empty: return 0
    df['date'] = pd.to_datetime(df['date']).dt.date
    df = df[(df['date'] >= monday) & (df['date'] <= today)]
    return int(df['duration_min'].sum())

# ---------------------------
# Distance / calories helpers for Live Walk
# ---------------------------
def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0088
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlambda/2)**2
    return 2 * R * math.asin(math.sqrt(a))

def estimate_steps_from_distance(distance_km, stride_m=0.78):
    if stride_m <= 0: stride_m = 0.78
    return int(round((distance_km * 1000.0) / stride_m))

def estimate_calories(distance_km, minutes, weight_kg=70):
    if minutes <= 0: minutes = 1
    base = 0.75 * weight_kg * distance_km
    met = 3.3
    met_time = (met * 3.5 * weight_kg / 200.0) * (minutes)
    return int(round(0.7 * base + 0.3 * met_time))

def pace_min_per_km(distance_km, seconds):
    if distance_km <= 0: return "--"
    mins = seconds / 60.0
    p = mins / max(distance_km, 1e-9)
    m = int(p); s = int(round((p - m) * 60))
    return f"{m}:{s:02d} min/km"

# ---------------------------
# NEW: First-Time Activity Selector
# ---------------------------
def show_activity_selector():
    st.title("🌟 Welcome to WeWalk!")
    with st.container(border=True):
        st.subheader("👟 What will you be using WeWalk for?")
        choice = st.radio(
            "Select your main activity:",
            ACTIVITY_OPTIONS,
            horizontal=True
        )
        if st.button("Continue"):
            st.session_state.user_purpose = choice
            update_member_activity(DEFAULT_DEMO_USER, choice)
            st.success(f"Awesome! You selected {choice}.")
            do_rerun()

# ---------------------------
# Dashboard (4 modes)
# ---------------------------
def page_dashboard():
    # First-time check
    if "user_purpose" not in st.session_state:
        user_row = get_member(DEFAULT_DEMO_USER)
        if user_row and user_row["activity_type"]:
            st.session_state.user_purpose = user_row["activity_type"]
        else:
            show_activity_selector()
            return

    st.title(" 🏠  Dashboard — Summary & Quick Actions")
    group_id = DEFAULT_DEMO_GROUP_ID
    current_user = DEFAULT_DEMO_USER
    accent = get_setting("accent_color", DEFAULT_ACCENT)
    theme = get_setting("theme", "light")
    inject_theme_css(accent, theme)
    st.markdown("**Dashboard Mode**")
    mode = st.segmented_control(
        "Pick a style",
        options=["Focus Mode", "Data Grid", "Wellness Command Center", "Alarm Console"],
        default="Focus Mode"
    )
    members = fetch_members_df(group_id)
    totals = get_fund_totals_with_adjustments(group_id)
    df_att = get_attendance(group_id, limit=365)
    total_steps = int(df_att['steps'].sum()) if not df_att.empty else 0
    today_tip = get_daily_tip()
    quote = get_quote_of_day()
    if mode == "Focus Mode":
        render_focus_mode(current_user, members, totals, df_att, total_steps, today_tip, quote)
    elif mode == "Data Grid":
        render_data_grid_mode(group_id, members, totals, df_att, total_steps)
    elif mode == "Wellness Command Center":
        render_wellness_command_center(group_id, current_user, members, totals, df_att, today_tip, quote)
    else:
        render_alarm_console_mode(group_id, current_user, today_tip)

def render_focus_mode(current_user, members, totals, df_att, total_steps, today_tip, quote):
    st.info(" 💡  **Today's Health Tip:** " + today_tip)
    c1, c2, c3, c4 = st.columns([1.5,1,1,1])
    target = get_group_target(DEFAULT_DEMO_GROUP_ID)
    c1.metric("Today Goal Progress", f"{get_today_progress(current_user):.1f} km / {target} km")
    c2.metric("Group Balance", f"₹{totals['balance']:,}")
    c3.metric("Total Steps (all time)", f"{total_steps:,}")
    c4.metric("Active Members", f"{len(members):,}")
    st.markdown("---")
    col1, col2 = st.columns([2,3])
    with col1:
        st.subheader(" 🎯  Daily Goal")
        progress_km = get_today_progress(current_user)
        pct = min(progress_km / target, 1.0)
        ring_html = f"""
        <div class="dash-card" style="display:flex;gap:18px;align-items:center;">
          <div class="ring" style="--pct:{pct*100}">
            <div class="center">{int(pct*100)}%</div>
          </div>
          <div>
            <div><b>{progress_km:.1f} km</b> / {target} km</div>
            <div style="opacity:.8;margin-top:6px;">{max(target - progress_km, 0):.2f} km left today</div>
            <div style="margin-top:8px;"><span class="wewalk-accent"> 🔥  Streak:</span> <b>{get_streak_days(current_user)}</b> days</div>
          </div>
        </div>"""
        st.markdown(ring_html, unsafe_allow_html=True)
        st.write("")
        qa1, qa2 = st.columns(2)
        if qa1.button(" ▶️  Quick Walk"):
            record_quick_walk(current_user); st.success("Quick walk recorded  ✅ "); do_rerun()
        if qa2.button(" 🏅  Claim Badge"):
            if progress_km >= target:
                save_badge(current_user, "daily_goal"); st.balloons(); st.success("Badge unlocked: Daily Goal Achiever  🏅 ")
            else:
                st.warning("Reach today's goal first to claim badge.")
    with col2:
        st.subheader(" 📈  Weekly Steps")
        last7 = prepare_weekly_trend(DEFAULT_DEMO_GROUP_ID)
        if not last7.empty: st.line_chart(last7.set_index('date')['steps'])
        else: st.info("No recent data to show.")
        st.caption(" 💬  " + quote)

def render_data_grid_mode(group_id, members, totals, df_att, total_steps):
    st.subheader("KPIs")
    k1,k2,k3,k4,k5 = st.columns(5)
    k1.metric("Members", len(members))
    k2.metric("Total Steps", f"{total_steps:,}")
    total_dist = float(df_att['distance'].sum()) if not df_att.empty else 0.0
    k3.metric("Total Distance (km)", f"{total_dist:.1f}")
    total_dur = int(df_att['duration_min'].sum()) if not df_att.empty else 0
    k4.metric("Total Duration (min)", f"{total_dur:,}")
    k5.metric("Balance", f"₹{totals['balance']:,}")
    st.divider()
    st.subheader("Attendance — Last 60 Records")
    if df_att.empty: st.info("No attendance data yet.")
    else:
        st.dataframe(df_att.head(60), use_container_width=True)
    st.markdown("---")
    st.subheader("Leaderboard Snapshot")
    lb = get_leaderboard(group_id)
    if lb.empty: st.info("No leaderboard data yet.")
    else:
        # Add badge column
        df_att_today = df_att[df_att['date'] == datetime.date.today().isoformat()]
        badge_map = dict(zip(df_att_today['member_id'], df_att_today['badge']))
        lb['Today Badge'] = lb['member_id'].map(badge_map).fillna("❌ None")
        st.dataframe(lb[['name','total_steps','Today Badge']], use_container_width=True)
    st.markdown("---")
    st.subheader("Funds — Ledger & Summary")
    tx = get_transactions(group_id)
    if tx.empty: st.info("No transactions yet.")
    else:
        st.dataframe(tx, use_container_width=True)
        st.download_button("Download CSV", data=tx.to_csv(index=False).encode(), file_name="ledger.csv")
        pie = tx.groupby("uploaded_by")["amount"].sum().reset_index()
        st.write("Donor/Spender breakdown:"); st.bar_chart(pie.set_index("uploaded_by"))
    st.markdown("---")
    st.subheader("Members Directory"); st.dataframe(members, use_container_width=True)

def render_wellness_command_center(group_id, current_user, members, totals, df_att, today_tip, quote):
    st.markdown(
        f"""<div class="dash-card" style="margin-bottom:10px;">
              <div style="font-size:18px;font-weight:700;"> 🌿  Wellness Command Center</div>
              <div style="margin-top:6px;opacity:.9;">{today_tip}</div>
              <div style="margin-top:4px;opacity:.7;"> 💬  {quote}</div>
            </div>""",
        unsafe_allow_html=True,
    )
    km_today = get_today_progress(current_user)
    k1, k2 = st.columns(2)
    k1.metric("Today (km)", f"{km_today:.2f}")
    k2.metric("Streak (days)", f"{get_streak_days(current_user)}")
    st.markdown("")
    a, b = st.columns([3, 2])
    with a:
        st.subheader(" 🛏️  Sleep & Hydration Log (Quick)")
        with st.form("quick_wellness_log"):
            wc1, wc2, wc3 = st.columns([1, 1, 2])
            with wc1:
                water = st.number_input("Water (glasses)", 0, 20, 8)
            with wc2:
                sleep = st.number_input("Sleep (hours)", 0.0, 24.0, 7.5, 0.5)
            with wc3:
                mood = st.selectbox("Mood", [" 🙂  Fine", " 😄  Great", " 😐  Okay", " 😴  Tired", " 😣  Stressed"])
            notes = st.text_input("Notes (optional)")
            if st.form_submit_button("Save Wellness"):
                log_wellness(current_user, mood, notes, water, sleep, group_id)
                st.success("Wellness saved.")
        st.write("")
        st.subheader(" 📈  Weekly Steps Trend")
        last7 = prepare_weekly_trend(group_id)
        if not last7.empty:
            st.line_chart(last7.set_index("date")["steps"])
        else:
            st.info("No recent data to show.")
    with b:
        st.subheader(" ✅  Today ’ s Checklist")
        c1 = st.checkbox("Walk 5k steps")
        c2 = st.checkbox("Drink 8 glasses")
        c3 = st.checkbox("Stretch 5 min")
        if st.button("Mark Complete"):
            done = sum([c1, c2, c3])
            if done == 3:
                browser_alert_and_sound("Wellness Win!", "You aced today's checklist  🎉 ", True, True)
                save_badge(current_user, "wellness_win")
            else:
                st.success(f"Nice! {done}/3 tasks checked.")
        st.subheader(" 🎯  Mini-Challenges")
        if st.button("2 km before lunch"):
            st.success("Challenge accepted! Go for it  👟 ")
        if st.button("10k steps today"):
            st.success("Let's go! You can do it  🏃 ")

def render_alarm_console_mode(group_id, current_user, today_tip):
    st.info(" 💡  **Today's Health Tip:** " + today_tip)
    st.subheader(" ⏰  Alarm Console")
    st.markdown("### Individual Alarm (Self)")
    existing = get_member_personal_alarm(current_user) or get_group_default_alarm(group_id)
    t1 = st.time_input("Set your personal alarm", value=datetime.datetime.strptime(existing, "%H:%M").time() if existing else datetime.time(5,30))
    msg1 = st.text_input("Message for your personal alarm", value="Time for your walk!")
    col_i1,col_i2 = st.columns([1,1])
    with col_i1:
        if st.button("Update My Alarm"): set_member_personal_alarm(current_user, t1.strftime("%H:%M")); st.success(f"Saved your alarm: {t1.strftime('%H:%M')}")
    with col_i2:
        if st.button("Create Today’s One-time Alarm"): add_alarm("individual", current_user, t1.strftime("%H:%M"), msg1, group_id); st.success("One-time alarm scheduled for today.")
    st.markdown("---")
    st.markdown("### Group Alarm")
    cur_group_alarm = get_group_default_alarm(group_id)
    t2 = st.time_input("Set group default alarm", value=datetime.datetime.strptime(cur_group_alarm, "%H:%M").time())
    msg2 = st.text_input("Message for group alarm", value="Group walk time!", key="grpmsg")
    col_g1,col_g2 = st.columns([1,1])
    with col_g1:
        if st.button("Update Group Alarm"): set_group_default_alarm(t2.strftime("%H:%M"), group_id); st.success(f"Group default alarm updated: {t2.strftime('%H:%M')}")
    with col_g2:
        if st.button("Create Today’s Group Alarm"): add_alarm("group", "We Walk Group", t2.strftime("%H:%M"), msg2, group_id); st.success("Group alarm created for today.")
    st.markdown("---")
    st.subheader("Active Alarms (today)")
    df = get_alarms(group_id)
    if df.empty: st.info("No active alarms yet.")
    else:
        df['minutes_to'] = df['time'].apply(lambda t: minutes_until(t))
        st.dataframe(df[['time','type','target','message','active','minutes_to']], use_container_width=True, height=300)

# ---------------------------
# Dashboard helpers
# ---------------------------
def get_today_progress(member_id):
    conn = get_conn()
    today = datetime.date.today().isoformat()
    df = pd.read_sql_query("SELECT SUM(distance) as d FROM attendance WHERE member_id=? AND date=?", conn, params=(member_id, today))
    conn.close()
    return float(df['d'][0]) if df is not None and not df.empty and df['d'][0] else 0.0

def get_streak_days(member_id):
    conn = get_conn()
    rows = conn.execute("SELECT DISTINCT date FROM attendance WHERE member_id=? ORDER BY date DESC LIMIT 30", (member_id,)).fetchall()
    conn.close()
    if not rows: return 0
    streak = 0; today = datetime.date.today()
    for i, r in enumerate(rows):
        d = datetime.datetime.strptime(r[0], "%Y-%m-%d").date()
        if d == today - datetime.timedelta(days=i): streak += 1
        else: break
    return streak

def prepare_weekly_trend(group_id):
    df = get_attendance(group_id, limit=1000)
    if df.empty: return pd.DataFrame()
    df['date_dt'] = pd.to_datetime(df['date'])
    daily = df.groupby(df['date_dt'].dt.date).agg({'steps':'sum'}).reset_index()
    daily.columns = ['date','steps']; daily['date'] = daily['date'].astype(str)
    return daily.tail(14)

def record_quick_walk(member_id):
    steps = random.randint(1000, 5000)
    distance = round(steps * 0.0008, 2)
    duration = max(5, int(distance*12))
    record_attendance(member_id, DEFAULT_DEMO_GROUP_ID, steps, distance, duration)

# ---------------------------
# Walk Tracker — Live (pydeck)
# ---------------------------
def page_walk_tracker():
    st.title(" 🚶  Live Walk — Map, Stats & Save")
    group_id = DEFAULT_DEMO_GROUP_ID
    current_user = DEFAULT_DEMO_USER
    user_row = get_member(current_user)
    activity = st.session_state.get("user_purpose", user_row["activity_type"] if user_row else "🚶 Walking")
    st.caption(f"Activity mode: {activity}")
    with st.expander(" ⚙️  Personal Walk Settings", expanded=False):
        c1,c2,c3 = st.columns(3)
        with c1: weight_kg = st.number_input("Weight (kg)", 30, 200, 70)
        with c2: stride_m  = st.number_input("Stride length (m)", 0.4, 1.5, 0.78, 0.01)
        with c3: km_alert  = st.checkbox(" 🔔  1 km milestone chime", value=True)
    if "live_walk" not in st.session_state:
        st.session_state.live_walk = {"active":False,"start_ts":None,"last_ts":None,"points":[],
                                      "distance_km":0.0,"seconds":0,"last_km_chimed":0}
    lw = st.session_state.live_walk
    c_start,c_stop,c_reset = st.columns([1,1,1])
    with c_start:
        if not lw["active"]:
            if st.button(" ▶️  Start Walk", use_container_width=True):
                lw.update({"active":True,"start_ts":time.time(),"last_ts":time.time(),
                           "points":[], "distance_km":0.0,"seconds":0,"last_km_chimed":0})
                do_rerun()
        else:
            if st.button(" ⏸️  Pause", use_container_width=True):
                lw["active"] = False; do_rerun()
    with c_stop:
        if st.button(" ⏹️  End Walk", use_container_width=True):
            lw["active"] = False
            if lw["seconds"] >= 30 and lw["distance_km"] >= 0.05:
                steps_est = estimate_steps_from_distance(lw["distance_km"], stride_m)
                mins = int(round(lw["seconds"]/60))
                record_attendance(current_user, group_id, steps_est, round(lw["distance_km"],2), mins)
                browser_alert_and_sound("Walk saved", f"{lw['distance_km']:.2f} km • {mins} min • {steps_est} steps", True, True)
                st.success("Session saved to your walks.")
            else:
                st.info("Short session discarded (need ≥ 0.05 km and ≥ 30s).")
            st.session_state.live_walk = {"active":False,"start_ts":None,"last_ts":None,"points":[],
                                          "distance_km":0.0,"seconds":0,"last_km_chimed":0}
            do_rerun()
    with c_reset:
        if st.button(" 🧹  Reset", use_container_width=True):
            st.session_state.live_walk = {"active":False,"start_ts":None,"last_ts":None,"points":[],
                                          "distance_km":0.0,"seconds":0,"last_km_chimed":0}
            do_rerun()
    st.markdown("---")
    placeholder_map = st.empty()
    placeholder_stats = st.empty()
    if lw["active"]:
        end = time.time() + 6
        while time.time() < end:
            geo = get_user_geo()
            now = time.time()
            if geo:
                lat, lon = geo
                if not lw["points"] or (lat != lw["points"][-1][0] or lon != lw["points"][-1][1]):
                    if lw["points"]:
                        prev = lw["points"][-1]
                        d = haversine_km(prev[0], prev[1], lat, lon)
                        if d >= 0.005: lw["distance_km"] += d
                    lw["points"].append([lat, lon])
                lw["seconds"] += max(0, now - lw["last_ts"]); lw["last_ts"] = now
                if km_alert:
                    current_km = int(lw["distance_km"])
                    if current_km > lw["last_km_chimed"]:
                        browser_alert_and_sound("Milestone", f"{current_km} km completed! Keep going!", True, False)
                        lw["last_km_chimed"] = current_km
                if lw["points"]:
                    dfp = pd.DataFrame(lw["points"], columns=["lat","lon"])
                    view = pdk.ViewState(latitude=dfp["lat"].iloc[-1], longitude=dfp["lon"].iloc[-1], zoom=16, pitch=45)
                    layers = [
                        pdk.Layer("ScatterplotLayer", data=dfp.tail(1), get_position='[lon, lat]', get_radius=8),
                        pdk.Layer("PathLayer", data=[{"path": dfp[["lon","lat"]].values.tolist()}], get_width=4, get_color=[34,197,94])
                    ]
                    r = pdk.Deck(map_style='mapbox://styles/mapbox/streets-v12', initial_view_state=view, layers=layers,
                                 tooltip={"text":"You are here"})
                    with placeholder_map.container(): st.pydeck_chart(r, use_container_width=True)
                mins = lw["seconds"]/60.0
                kcal = estimate_calories(lw["distance_km"], mins, weight_kg)
                steps_est = estimate_steps_from_distance(lw["distance_km"], stride_m)
                pace_txt = pace_min_per_km(lw["distance_km"], lw["seconds"])
                with placeholder_stats.container():
                    c1,c2,c3,c4,c5 = st.columns(5)
                    c1.metric("Distance", f"{lw['distance_km']:.2f} km")
                    c2.metric("Duration", f"{int(lw['seconds']//60)}m {int(lw['seconds']%60)}s")
                    c3.metric("Pace", pace_txt)
                    c4.metric("Calories", f"{kcal} kcal")
                    c5.metric("Steps (est.)", f"{steps_est:,}")
            time.sleep(1)
        do_rerun()
    else:
        if lw["points"]:
            dfp = pd.DataFrame(lw["points"], columns=["lat","lon"])
            view = pdk.ViewState(latitude=dfp["lat"].iloc[-1], longitude=dfp["lon"].iloc[-1], zoom=15, pitch=45)
            layers = [
                pdk.Layer("ScatterplotLayer", data=dfp.tail(1), get_position='[lon, lat]', get_radius=8),
                pdk.Layer("PathLayer", data=[{"path": dfp[["lon","lat"]].values.tolist()}], get_width=4, get_color=[34,197,94])
            ]
            placeholder_map.pydeck_chart(pdk.Deck(map_style='mapbox://styles/mapbox/streets-v12', initial_view_state=view, layers=layers), use_container_width=True)
        else:
            st.info("Enable location access and press **Start Walk** to begin live tracking.")
        if lw["seconds"] > 0:
            mins = lw["seconds"]/60.0
            kcal = estimate_calories(lw["distance_km"], mins, weight_kg)
            steps_est = estimate_steps_from_distance(lw["distance_km"], stride_m)
            pace_txt = pace_min_per_km(lw["distance_km"], lw["seconds"])
            c1,c2,c3,c4,c5 = st.columns(5)
            c1.metric("Distance", f"{lw['distance_km']:.2f} km")
            c2.metric("Duration", f"{int(lw['seconds']//60)}m {int(lw['seconds']%60)}s")
            c3.metric("Pace", pace_txt)
            c4.metric("Calories", f"{kcal} kcal")
            c5.metric("Steps (est.)", f"{steps_est:,}")
    st.markdown("---")
    st.subheader("Recent Walks")
    df = get_attendance(group_id)
    if df.empty:
        st.info("No walks recorded yet.")
    else:
        st.dataframe(df.head(50), use_container_width=True)

# ---------------------------
# Funds (screenshot-style + editable totals)
# ---------------------------
def big_rupee_input(label: str, key: str, default_val: int):
    st.markdown(f"**{label}**")
    val = st.number_input("₹", key=key, min_value=0, value=int(default_val), step=100, format="%d")
    st.write("")
    return int(val)

def page_funds():
    st.title(" 📒  Group Ledger")
    group_id = DEFAULT_DEMO_GROUP_ID
    current_user = DEFAULT_DEMO_USER
    totals = get_fund_totals_with_adjustments(group_id)
    tx = get_transactions(group_id)
    if tx.empty:
        st.info("No transactions yet.")
    st.markdown("""<hr style="margin: 8px 0 24px 0; opacity:.2;">""", unsafe_allow_html=True)
    st.subheader("Total Collected")
    total_collected_edit = big_rupee_input("₹", "total_collected_edit", totals["total_collected"])
    if st.button("Save Total Collected", key="save_collected"):
        set_target_total("collected", total_collected_edit, group_id, current_user)
        st.success("Total Collected updated.")
        do_rerun()
    st.write("")
    st.subheader("Total Spent")
    total_spent_edit = big_rupee_input("₹", "total_spent_edit", totals["total_spent"])
    if st.button("Save Total Spent", key="save_spent"):
        set_target_total("spent", total_spent_edit, group_id, current_user)
        st.success("Total Spent updated.")
        do_rerun()
    st.write("")
    totals = get_fund_totals_with_adjustments(group_id)
    st.subheader("Balance (Auto)")
    st.metric(label="Current Balance", value=f"₹{totals['balance']:,}")
    st.caption("Balance = Total Collected − Total Spent + Balance Adjustments")
    st.markdown("""<hr style="margin: 24px 0; opacity:.2;">""", unsafe_allow_html=True)
    st.subheader("Add Entry")
    colA, colB = st.columns([2, 1])
    with colA:
        description = st.text_input("Description")
        uploaded_file = st.file_uploader("Upload bill (optional)", type=["png", "jpg", "jpeg"])
        suggested = parse_amount_from_filename(uploaded_file.name) if uploaded_file else 0
        amount = st.number_input("Amount (₹)", min_value=0, value=int(suggested), step=50)
    with colB:
        entry_type = st.radio("Type", ["Expense (Spends)", "Contribution (Collected)"], index=0)
        submit = st.button("Add Entry")
    if submit:
        if amount <= 0 or not description:
            st.warning("Enter description and a positive amount.")
        else:
            img = save_uploaded_image(uploaded_file)
            add_transaction(description, amount, current_user, group_id, img)
            if entry_type.startswith("Contribution"):
                add_adjustment("collected", amount, f"Ledger: {description}", current_user, group_id)
            else:
                add_adjustment("spent", amount, f"Ledger: {description}", current_user, group_id)
            st.success("Entry recorded.")
            do_rerun()
    st.divider()
    st.subheader("Ledger")
    tx = get_transactions(group_id)
    if tx.empty:
        st.caption("No transactions yet.")
    else:
        st.dataframe(tx, use_container_width=True)
        st.download_button("Download CSV", data=tx.to_csv(index=False).encode(), file_name="ledger.csv")
    with st.expander("Rollup Details (with adjustments)"):
        st.json(get_fund_totals_with_adjustments(group_id))

# ---------------------------
# Reports (with badge reports)
# ---------------------------
def page_reports():
    st.title(" 📊  Reports & Analytics")
    group_id = DEFAULT_DEMO_GROUP_ID
    df = get_attendance(group_id, limit=2000)
    if df.empty: st.info("No attendance data yet."); return
    df['date_dt'] = pd.to_datetime(df['date'])
    daily = df.groupby(df['date_dt'].dt.date).agg({'steps':'sum','distance':'sum'}).reset_index()
    daily.columns = ['date','steps','distance']
    st.subheader("Last 30 Days Steps"); st.line_chart(daily.tail(30).set_index('date')['steps'])
    st.subheader("Top Walkers"); lb = get_leaderboard(group_id); st.dataframe(lb.head(20)) if not lb.empty else None

    # Daily Badge Report
    today = datetime.date.today().isoformat()
    df_today = df[df['date'] == today]
    if not df_today.empty:
        st.subheader("Today’s Badge Report")
        members_df = fetch_members_df(group_id)[['id','display_name']].rename(columns={'id':'member_id','display_name':'name'})
        report = df_today.merge(members_df, on='member_id', how='left')
        st.dataframe(report[['name','distance','badge','completion_pct']].sort_values('completion_pct', ascending=False), use_container_width=True)

# ---------------------------
# Events
# ---------------------------
def page_events():
    st.title(" 📅  Events & Reminders")
    group_id = DEFAULT_DEMO_GROUP_ID
    with st.form("event_new"):
        title = st.text_input("Title"); date = st.date_input("Date"); desc = st.text_area("Description")
        if st.form_submit_button("Add Event"):
            if not title: st.warning("Please enter a title")
            else: add_event(title, date.isoformat(), desc, group_id); st.success("Event added."); do_rerun()
    st.divider(); ev = get_events(group_id); st.dataframe(ev) if not ev.empty else st.info("No upcoming events")

# ---------------------------
# Wellness (Stretch + Breathing + History)
# ---------------------------
def page_wellness():
    st.title(" 🌿  Wellness Dashboard")
    group_id = DEFAULT_DEMO_GROUP_ID; current_user = DEFAULT_DEMO_USER
    st.info(" 💡  " + get_daily_tip())
    tab_stretch, tab_breathe, tab_history = st.tabs([" 🦵  Stretch of the Day", " 🌬️  Guided Breathing", " 📘  History & Stats"])
    with tab_stretch:
        s = get_today_stretch()
        st.markdown(f"""<div class="dash-card">
            <div style="font-size:18px;font-weight:700;"> 🧘 ‍ ♂️  Stretch of the Day</div>
            <div style="margin-top:8px;font-size:22px;"><b>{s['name']}</b></div>
            <div style="opacity:.85;margin-top:4px;">{s['instruction']}</div>
            <div style="opacity:.8;margin-top:2px;">Difficulty: {s['level']}</div></div>""", unsafe_allow_html=True)
        dur = st.slider("Duration", 30, 300, s["seconds"], 10, help="Seconds for today's stretch")
        sound = st.toggle("Play completion sound  🔔 ", value=True)
        if st.button(" ▶️  Start Stretch Timer"):
            st.success("Stretch started — keep good form!")
            prog = st.progress(0); ph = st.empty()
            for i in range(dur+1):
                prog.progress(int(i*100/dur))
                if i % 4 == 0: ph.info("Breathe slowly and release tension…")
                time.sleep(1)
            ph.empty(); prog.progress(100)
            browser_alert_and_sound("Great! Stretch Complete", f"You finished {s['name']}  ✅ ", sound, True)
            record_stretch_completion(current_user, s["name"]); st.success("Marked as done for today.")
        st.markdown("---"); st.metric(" 🔥  Stretch Streak", f"{get_stretch_streak_days(current_user)} days")
        with st.expander(" ➕  Add My Own Stretch (quick note)"):
            custom_name = st.text_input("Stretch name"); note = st.text_input("Instruction / reps")
            if st.button("Mark custom stretch as completed") and custom_name:
                record_stretch_completion(current_user, custom_name); st.success(f"Logged custom stretch: {custom_name}  ✅ ")
    with tab_breathe:
        st.subheader("Guided Breathing Session")
        cols = st.columns([2,1,1])
        with cols[0]: pattern_name = st.selectbox("Pattern", list(BREATH_PATTERNS.keys()))
        with cols[1]:
            default_min = BREATH_PATTERNS[pattern_name]["suggest_min"]
            duration_min = st.selectbox("Duration (min)", [3,5], index=0 if default_min==3 else 1)
        with cols[2]: audio_on = st.toggle("Sound  🔊 ", value=True)
        p = BREATH_PATTERNS[pattern_name]
        st.caption(f"{pattern_name}: {p['desc']} — Inhale {p['inh']}s • " +
                   (f"Hold {p['hold']}s • " if p['hold'] else "") + f"Exhale {p['ex']}s")
        total_sec = duration_min * 60
        html_widget = f"""
        <div style="display:flex;gap:20px;align-items:center;flex-wrap:wrap;">
          <div id="breathCircle" style="width:160px;height:160px;border-radius:999px;background:radial-gradient(circle, rgba(255,255,255,0.9), rgba(34,197,94,0.25));box-shadow:0 0 0 6px rgba(34,197,94,0.15); transition:transform {max(p['inh'],p['ex'])}s ease-in-out;"></div>
          <div><div id="phaseText" style="font-size:22px;font-weight:700;margin-bottom:6px;">Ready…</div>
            <div id="countText" style="opacity:.8;">0s</div>
            <div id="leftText" style="opacity:.8;margin-top:4px;">Time left: {total_sec}s</div>
            <button id="startBtn" style="margin-top:10px;padding:8px 12px;border-radius:10px;border:none;background:var(--accent,#22c55e);color:white;cursor:pointer;"> ▶️  Start Session</button>
          </div>
        </div>
        <audio id="chimeIn"  src="https://actions.google.com/sounds/v1/alarms/beep_short.ogg"></audio>
        <audio id="chimeHold" src="https://actions.google.com/sounds/v1/buttons/button_4.ogg"></audio>
        <audio id="chimeOut" src="https://actions.google.com/sounds/v1/water/waves_onto_rock_beach.ogg"></audio>
        <audio id="doneBell" src="https://actions.google.com/sounds/v1/alarms/digital_watch_alarm_long.ogg"></audio>
        <script>(function(){{
            var cfg={{inh:{p['inh']},hold:{p['hold']},ex:{p['ex']},post:{p['post']},total:{total_sec},sound:{str(audio_on).lower()}}};
            var btn=document.getElementById('startBtn'), circle=document.getElementById('breathCircle');
            var phaseText=document.getElementById('phaseText'), countText=document.getElementById('countText'), leftText=document.getElementById('leftText');
            var a1=document.getElementById('chimeIn'), a2=document.getElementById('chimeHold'), a3=document.getElementById('chimeOut'), bell=document.getElementById('doneBell');
            function play(a){{ if(cfg.sound) try{{a.currentTime=0;a.play();}}catch(e){{}} }}
            function phase(label,secs,transform){{ return new Promise(function(res){{ phaseText.textContent=label; if(transform!==null) circle.style.transform=transform;
              var i=0, iv=setInterval(function(){{i++;countText.textContent=i+'s'; if(i>=secs){{clearInterval(iv);res();}}}},1000);
              if(label==='Inhale')play(a1); if(label==='Hold')play(a2); if(label==='Exhale')play(a3); }});}}
            btn.onclick=async function(){{
              btn.disabled=true; var end=Date.now()+cfg.total*1000;
              while(Date.now()<end){{ leftText.textContent='Time left: '+Math.max(0,Math.floor((end-Date.now())/1000))+'s';
                await phase('Inhale',cfg.inh,'scale(1.15)'); if(cfg.hold) await phase('Hold',cfg.hold,'scale(1.15)'); await phase('Exhale',cfg.ex,'scale(0.9)'); if(cfg.post) await phase('Rest',cfg.post,null); }}
              phaseText.textContent='Session complete  🎉 '; countText.textContent=''; leftText.textContent='Great job!'; try{{play(bell);}}catch(e){{}}
            }}; }})();</script>
        """
        st.components.v1.html(html_widget, height=230)
        st.markdown("When you finish, click to log it:")
        if st.button(" ✅  Log Session"):
            record_breathing_session(DEFAULT_DEMO_USER, pattern_name, duration_min)
            browser_alert_and_sound("Breathing Complete", f"Logged {duration_min} min — {pattern_name}", audio_on, True)
            st.success("Session saved.")
        st.markdown("---"); st.metric(" 🧘  Mindful Minutes (this week)", f"{get_mindful_minutes_this_week(DEFAULT_DEMO_USER)} min")
    with tab_history:
        st.subheader("This Week at a Glance")
        colA,colB = st.columns(2)
        with colA: st.metric(" 🔥  Stretch Streak", f"{get_stretch_streak_days(DEFAULT_DEMO_USER)} days")
        with colB: st.metric(" 🧘  Mindful Minutes", f"{get_mindful_minutes_this_week(DEFAULT_DEMO_USER)} min")
        conn = get_conn()
        df_s = pd.read_sql_query("SELECT date, stretch_name FROM stretch_log WHERE member_id=? ORDER BY date DESC LIMIT 14", conn, params=(DEFAULT_DEMO_USER,))
        df_b = pd.read_sql_query("SELECT date, pattern, duration_min FROM breathing_log WHERE member_id=? ORDER BY date DESC LIMIT 14", conn, params=(DEFAULT_DEMO_USER,))
        conn.close()
        st.markdown("###  🦵  Recent Stretches"); st.dataframe(df_s if not df_s.empty else pd.DataFrame(columns=["date","stretch_name"]), use_container_width=True, height=200)
        st.markdown("###  🌬️  Recent Breathing Sessions"); st.dataframe(df_b if not df_b.empty else pd.DataFrame(columns=["date","pattern","duration_min"]), use_container_width=True, height=200)

# ---------------------------
# Leaderboard
# ---------------------------
def page_leaderboard():
    st.title(" 🏆  Leaderboard — Shine & Compete")
    group_id = DEFAULT_DEMO_GROUP_ID
    df = get_leaderboard(group_id)
    if df.empty: st.info("No leaderboard data yet."); return
    top3 = df.head(3)
    st.subheader(" 🥇  Top 3")
    cols = st.columns(3); medals = [" 🥇 "," 🥈 "," 🥉 "]
    for i, (_, row) in enumerate(top3.iterrows()):
        with cols[i]:
            st.markdown(f"""
            <div style="padding:14px;border-radius:16px;background:linear-gradient(90deg, rgba(255,255,255,0.06), rgba(0,0,0,0.04));border:1px solid rgba(0,0,0,0.06);">
              <div style="font-size:20px;font-weight:700;">{medals[i]} {row['name']}</div>
              <div style="opacity:.85;">{row['total_steps']:,} steps</div>
            </div>""", unsafe_allow_html=True)
    st.markdown("---"); st.subheader("Full Ranks")
    # Add today's badge
    today = datetime.date.today().isoformat()
    att_today = get_attendance(group_id)
    att_today = att_today[att_today['date'] == today]
    badge_map = dict(zip(att_today['member_id'], att_today['badge']))
    rows = df.to_dict(orient="records")
    for rank, r in enumerate(rows, start=1):
        is_you = (r["member_id"] == DEFAULT_DEMO_USER)
        name = "You — " + r["name"] if is_you else r["name"]
        badge = badge_map.get(r["member_id"], "❌ None")
        line = f"{rank}. **{name}** — {r['total_steps']:,} steps — {badge}"
        st.markdown(line + ("  🔥 " if is_you else ""))
    if st.button("Simulate personal best"):
        browser_alert_and_sound("Personal Best!","You just beat your personal best — congrats!",True,True)
        st.balloons()

# ---------------------------
# Chat
# ---------------------------
def page_chat():
    st.title(" 💬  Community Chat & Motivation Wall")
    group_id = DEFAULT_DEMO_GROUP_ID; current_user = DEFAULT_DEMO_USER
    st.info(" 💡  Today's Health Tip: " + get_daily_tip())
    quick_cols = st.columns([1,1,1,1])
    for i, btn in enumerate(["Keep going!","Short walk now","Join group walk","Share photo"]):
        if quick_cols[i].button(btn): add_chat_message(current_user, btn, group_id); do_rerun()
    st.divider()
    with st.form("send_msg"):
        msg = st.text_input("Message"); voice = st.file_uploader("Upload voice note (optional)", type=["mp3","wav","m4a"])
        if st.form_submit_button("Send"):
            if not msg and not voice: st.warning("Enter message or upload voice note.")
            else:
                if voice: add_chat_message(current_user, f"[Voice note uploaded: {voice.name}]", group_id)
                if msg:
                    add_chat_message(current_user, msg, group_id)
                    if any(k in msg.lower() for k in ["motivate","motivation","tip","goal","walk","lazy"]):
                        add_chat_message("ai_assistant", random.choice([
                            "Small steps every day — keep the streak!",
                            "Invite a friend for company — makes walks fun",
                            "Try a 10-min brisk interval today"
                        ]), group_id)
                st.success("Message sent."); do_rerun()
    st.divider(); msgs = get_chat(group_id)
    if msgs.empty: st.info("No messages yet.")
    else:
        members = fetch_members_df(group_id).rename(columns={'id':'member_id','display_name':'name'})
        display = msgs.merge(members, on='member_id', how='left'); display['name'] = display['name'].fillna(display['member_id'])
        for _, row in display.iterrows(): st.markdown(f"**{row['name']}** • {row['timestamp']}\n> {row['message']}")

# ---------------------------
# Profile (with activity selector)
# ---------------------------
def page_profile_settings():
    st.title(" ⚙️  Profile & Personalization")
    group_id = DEFAULT_DEMO_GROUP_ID; current_user = DEFAULT_DEMO_USER
    row = get_member(current_user)
    if not row: st.warning("Profile not found."); return
    st.subheader("Profile"); col1,col2 = st.columns([1,3])
    initials = "".join([p[0] for p in row['display_name'].split()][:2]).upper()
    with col1: st.image(make_avatar(initials, bg=get_setting("accent_color", DEFAULT_ACCENT)), width=120)
    with col2:
        new_name = st.text_input("Display Name", value=row['display_name'])
        new_mobile = st.text_input("Mobile", value=row['mobile'])
        personal_alarm = st.time_input("Personal Alarm", value=datetime.datetime.strptime(row['personal_alarm'] if row['personal_alarm'] else "05:30","%H:%M").time())
        photo = st.file_uploader("Profile Photo", type=["png","jpg","jpeg"])
        if st.button("Save Profile"):
            photo_bytes = save_uploaded_image(photo) if photo else row['photo']
            add_member(current_user, new_name, row['email'], new_mobile, row['password_hash'],
                       row['dob'] or "", row['anniversary'] or "", photo_bytes, int(row['device_sync']),
                       row['privacy'], row['contribution'], row['group_id'],
                       personal_alarm.strftime("%H:%M"), row['is_admin'], row['is_active'], row['activity_type'])
            st.success("Profile updated."); do_rerun()
    st.markdown("---"); st.subheader("Theme & Accent")
    theme = st.radio("Theme", ["light","dark"], index=0 if get_setting("theme","light")=="light" else 1)
    accent = st.color_picker("Accent color", value=get_setting("accent_color", DEFAULT_ACCENT))
    if st.button("Save Theme"):
        set_setting("theme", theme); set_setting("accent_color", accent); st.success("Theme saved — refresh to apply."); do_rerun()
    
    st.markdown("---")
    st.subheader("Activity Mode")
    current_activity = st.session_state.get("user_purpose", row["activity_type"])
    with st.expander("⚙️ Edit Activity Mode"):
        new_choice = st.radio(
            "Change your activity type:",
            ACTIVITY_OPTIONS,
            index=ACTIVITY_OPTIONS.index(current_activity) if current_activity in ACTIVITY_OPTIONS else 0
        )
        if st.button("Save Changes"):
            st.session_state.user_purpose = new_choice
            update_member_activity(current_user, new_choice)
            st.success("Activity preference updated!")

# ---------------------------
# Alarms (Individual first)
# ---------------------------
def page_alarms():
    st.title(" ⏰  Alarms  —  Remind & Move")
    group_id = DEFAULT_DEMO_GROUP_ID
    current_user = DEFAULT_DEMO_USER
    todays_tip = get_daily_tip()
    st.info(" 💡  **Today's Health Tip:** " + todays_tip)
    tabs = st.tabs(["Individual Alarm (Self)", "Group Alarm", "Advanced (List & Monitor)"])
    with tabs[0]:
        st.subheader("Individual Alarm (Self)")
        current = get_member_personal_alarm(current_user) or get_group_default_alarm(group_id)
        t = st.time_input(
            "Set new personal alarm",
            value=datetime.datetime.strptime(current, "%H:%M").time() if current else datetime.time(5, 30),
            key="ind_time",
        )
        msg = st.text_input(
            "Message",
            value=f"Time for your walk! — Tip: {todays_tip}",
            key="ind_message",
        )
        col_i1, col_i2 = st.columns([1, 1])
        with col_i1:
            if st.button("Update Personal Alarm", key="ind_update"):
                set_member_personal_alarm(current_user, t.strftime("%H:%M"))
                st.success(f"Saved your alarm: {t.strftime('%H:%M')}")
        with col_i2:
            if st.button("Create One-time Alarm (Today)", key="ind_create_once"):
                add_alarm("individual", current_user, t.strftime("%H:%M"), msg, group_id)
                st.success("One-time alarm scheduled for today.")
    with tabs[1]:
        st.subheader("Group Alarm")
        current_group_alarm = get_group_default_alarm(group_id)
        st.write(f"**Current Group Alarm:** {current_group_alarm}")
        tg = st.time_input(
            "Set new group alarm",
            value=datetime.datetime.strptime(current_group_alarm, "%H:%M").time(),
            key="grp_time",
        )
        gmsg = st.text_input(
            "Group message",
            value=f"Group walk time! — Tip: {todays_tip}",
            key="grp_message",
        )
        g1, g2 = st.columns([1, 1])
        with g1:
            if st.button("Update Group Alarm", key="grp_update"):
                set_group_default_alarm(tg.strftime("%H:%M"), group_id)
                st.success(f"Group default alarm updated: {tg.strftime('%H:%M')}")
        with g2:
            if st.button("Create One-time Group Alarm (Today)", key="grp_create_once"):
                add_alarm("group", "We Walk Group", tg.strftime("%H:%M"), gmsg, group_id)
                st.success("Group alarm created for today.")
    with tabs[2]:
        st.subheader("Configured Alarms")
        df = get_alarms(group_id)
        if df.empty:
            st.info("No alarms.")
        else:
            df["minutes_to"] = df["time"].apply(lambda t: minutes_until(t))
            st.dataframe(df)
        st.divider()
        st.subheader("Add New Alarm (Custom)")
        colA, colB = st.columns([2, 1])
        with colA:
            kind = st.selectbox("Type", ["individual", "group"], key="adv_kind")
            target = st.text_input("Target (member id or group name)", key="adv_target")
            t_adv = st.time_input(
                "Time",
                value=datetime.datetime.now().time().replace(second=0, microsecond=0),
                key="adv_time",
            )
            append_tip = st.checkbox("Append today's health tip to message", value=True, key="adv_append_tip")
            adv_msg = st.text_input(
                "Message",
                value="Time for your walk!" + (f" — Tip: {todays_tip}" if append_tip else ""),
                key="adv_message",
            )
        with colB:
            deactivate_after = st.checkbox("Deactivate after trigger", value=True, key="adv_deactivate_after")
            play_sound = st.checkbox("Play sound", value=True, key="adv_sound")
            confetti_opt = st.checkbox("Show confetti on trigger", value=True, key="adv_confetti")
            add_btn = st.button("Add Alarm", key="adv_add_alarm")
        if add_btn:
            add_alarm(kind, target, t_adv.strftime("%H:%M"), adv_msg, group_id)
            log_audit(
                "AlarmAdd",
                f"{kind}:{target} at {t_adv.strftime('%H:%M')} — {adv_msg}",
                DEFAULT_DEMO_USER,
                group_id,
            )
            st.success("Alarm added.")
            do_rerun()
        st.markdown("---")
        st.subheader("Monitor Alarms (manual)")
        monitor_seconds = st.number_input("Monitor for (seconds)", min_value=10, max_value=600, value=60, step=10, key="adv_monitor_secs")
        start = st.button("Start Monitoring", key="adv_start_monitor")
        if start:
            placeholder = st.empty()
            end = time.time() + monitor_seconds
            while time.time() < end:
                triggers = check_alarms_now(group_id)
                if not triggers.empty:
                    for _, row in triggers.iterrows():
                        title = f"Alarm — {row['type']} {row['target']}"
                        text = f"{row['message']}  • Tip: {get_daily_tip()}"
                        browser_alert_and_sound(title, text, play_sound=play_sound, confetti=confetti_opt)
                        log_audit("AlarmTriggered", f"{row['type']}:{row['target']} @ {row['time']} -> {text}", "system", group_id)
                        if deactivate_after:
                            deactivate_alarm(row["id"])
                    placeholder.success(f"Triggered {len(triggers)} alarm(s).")
                else:
                    placeholder.info("No alarms right now...")
                time.sleep(5)
            st.success("Monitoring ended.")

# ---------------------------
# Admin (with group target edit)
# ---------------------------
def page_admin():
    st.title(" 🔧  Admin Tools")
    if st.button("Seed demo attendance & leaderboard"):
        members = fetch_members_df()
        for _, r in members.iterrows():
            for _ in range(7):
                steps = random.randint(2000, 9000)
                dist = round(steps * 0.0008, 2)
                dur = random.randint(15, 60)
                record_attendance(r['id'], r['group_id'], steps, dist, dur)
        st.success("Seeded attendance")
    if st.button("Clear temp"):
        conn = get_conn(); cur = conn.cursor()
        for t in ["attendance","transactions","events","wellness","leaderboard","chat_messages","ai_tips","fund_adjustments","fund_audit_log","alarms","badges","stretch_log","breathing_log"]:
            try: cur.execute(f"DELETE FROM {t}")
            except: pass
        conn.commit(); conn.close(); st.success("Cleared temporary tables")
    
    st.divider()
    st.subheader("Group Settings")
    group_id = DEFAULT_DEMO_GROUP_ID
    current_target = get_group_target(group_id)
    new_target = st.number_input("Daily Distance Goal (km)", min_value=0.1, max_value=50.0, value=float(current_target), step=0.5)
    if st.button("Update Group Goal"):
        conn = get_conn()
        conn.execute("UPDATE groups SET daily_target_km = ? WHERE id = ?", (new_target, group_id))
        conn.commit()
        conn.close()
        st.success(f"Group daily goal updated to {new_target} km")

# ---------------------------
# Main Router
# ---------------------------
def main():
    st.set_page_config(page_title=APP_TITLE, layout="wide", page_icon=" 🚶 ")
    init_db()
    st.sidebar.title(" 🌿  WE WALK")
    page = st.sidebar.radio("Navigate", [
        "Dashboard","Walk Tracker","Funds","Reports","Events",
        "Wellness","Leaderboard","Chat","Alarms","Profile","Admin"
    ])
    accent = get_setting("accent_color", DEFAULT_ACCENT)
    theme = get_setting("theme", "light")
    inject_theme_css(accent, theme)
    if page == "Dashboard": page_dashboard()
    elif page == "Walk Tracker": page_walk_tracker()
    elif page == "Funds": page_funds()
    elif page == "Reports": page_reports()
    elif page == "Events": page_events()
    elif page == "Wellness": page_wellness()
    elif page == "Leaderboard": page_leaderboard()
    elif page == "Chat": page_chat()
    elif page == "Alarms": page_alarms()
    elif page == "Profile": page_profile_settings()
    elif page == "Admin": page_admin()
    st.markdown("---")
    st.caption("WeWalk v9 — Activity Selector + Group Distance Badges + Editable Funds + Wellness.")

if __name__ == "__main__":
    main()