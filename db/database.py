import sqlite3
import json
import os
import hashlib
from datetime import datetime

from config import DB_PATH

AUTH_SALT = "fjsp_scheduling_salt"


def _hash_password(password):
    return hashlib.sha256((password + AUTH_SALT).encode('utf-8')).hexdigest()


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    c = conn.cursor()

    c.execute("""
    CREATE TABLE IF NOT EXISTS instances (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        source TEXT,
        num_jobs INTEGER,
        num_machines INTEGER,
        avg_machines_per_op REAL,
        data_json TEXT NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS schedules (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        instance_id INTEGER NOT NULL,
        algorithm TEXT NOT NULL,
        makespan INTEGER,
        schedule_json TEXT NOT NULL,
        params_json TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (instance_id) REFERENCES instances(id)
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS training_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        instance_id INTEGER NOT NULL,
        algorithm TEXT NOT NULL,
        episode INTEGER,
        reward REAL,
        makespan INTEGER,
        timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (instance_id) REFERENCES instances(id)
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS dynamic_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        schedule_id INTEGER NOT NULL,
        event_type TEXT NOT NULL,
        event_time INTEGER NOT NULL,
        event_data_json TEXT,
        reschedule_json TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (schedule_id) REFERENCES schedules(id)
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'operator',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    conn.commit()

    c.execute("SELECT COUNT(*) FROM users")
    if c.fetchone()[0] == 0:
        now = _local_now()
        seed_users = [
            ('admin', _hash_password('admin'), 'admin', now),
            ('planner', _hash_password('planner'), 'planner', now),
            ('operator', _hash_password('operator'), 'operator', now),
        ]
        c.executemany(
            "INSERT INTO users (username, password_hash, role, created_at) VALUES (?, ?, ?, ?)",
            seed_users
        )
        conn.commit()

    conn.close()


def _local_now():
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def get_unique_instance_name(base_name: str) -> str:
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT name FROM instances")
    existing = {row[0] for row in c.fetchall()}
    conn.close()
    if base_name not in existing:
        return base_name
    idx = 2
    while f"{base_name} ({idx})" in existing:
        idx += 1
    return f"{base_name} ({idx})"


def save_instance(name, source, num_jobs, num_machines, avg_machines_per_op, data_json):
    conn = get_connection()
    c = conn.cursor()
    if isinstance(data_json, (dict, list)):
        data_json = json.dumps(data_json)
    c.execute(
        "INSERT INTO instances (name, source, num_jobs, num_machines, avg_machines_per_op, data_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (name, source, int(num_jobs), int(num_machines), float(avg_machines_per_op), data_json, _local_now())
    )
    instance_id = c.lastrowid
    conn.commit()
    conn.close()
    return instance_id


def get_instance(instance_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM instances WHERE id = ?", (instance_id,))
    row = c.fetchone()
    conn.close()
    if row:
        return dict(row)
    return None


def list_instances():
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT id, name, source, num_jobs, num_machines, avg_machines_per_op, created_at FROM instances ORDER BY id")
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def _reset_autoincrement(conn, table_name):
    c = conn.cursor()
    c.execute("DELETE FROM sqlite_sequence WHERE name = ?", (table_name,))
    conn.commit()


def delete_instance(instance_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM dynamic_events WHERE schedule_id IN (SELECT id FROM schedules WHERE instance_id = ?)", (instance_id,))
    c.execute("DELETE FROM schedules WHERE instance_id = ?", (instance_id,))
    c.execute("DELETE FROM training_logs WHERE instance_id = ?", (instance_id,))
    c.execute("DELETE FROM instances WHERE id = ?", (instance_id,))
    conn.commit()
    conn.close()


def delete_schedule(schedule_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM dynamic_events WHERE schedule_id = ?", (schedule_id,))
    c.execute("DELETE FROM schedules WHERE id = ?", (schedule_id,))
    conn.commit()
    conn.close()


def clear_all_data():
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM dynamic_events")
    c.execute("DELETE FROM training_logs")
    c.execute("DELETE FROM schedules")
    c.execute("DELETE FROM instances")
    conn.commit()

    _reset_autoincrement(conn, "instances")
    _reset_autoincrement(conn, "schedules")
    _reset_autoincrement(conn, "training_logs")
    _reset_autoincrement(conn, "dynamic_events")

    conn.close()


def save_schedule(instance_id, algorithm, makespan, schedule_json, params_json=None):
    conn = get_connection()
    c = conn.cursor()
    if isinstance(schedule_json, (dict, list)):
        schedule_json = json.dumps(schedule_json)
    if params_json is not None and isinstance(params_json, (dict, list)):
        params_json = json.dumps(params_json)
    c.execute(
        "INSERT INTO schedules (instance_id, algorithm, makespan, schedule_json, params_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (instance_id, algorithm, makespan, schedule_json, params_json, _local_now())
    )
    schedule_id = c.lastrowid
    conn.commit()
    conn.close()
    return schedule_id


def get_schedule(schedule_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM schedules WHERE id = ?", (schedule_id,))
    row = c.fetchone()
    conn.close()
    if row:
        return dict(row)
    return None


def list_schedules(instance_id=None):
    conn = get_connection()
    c = conn.cursor()
    if instance_id:
        c.execute("SELECT * FROM schedules WHERE instance_id = ? ORDER BY created_at DESC", (instance_id,))
    else:
        c.execute("SELECT * FROM schedules ORDER BY created_at DESC")
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def save_training_log(instance_id, algorithm, episode, reward, makespan):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "INSERT INTO training_logs (instance_id, algorithm, episode, reward, makespan, timestamp) VALUES (?, ?, ?, ?, ?, ?)",
        (instance_id, algorithm, episode, reward, makespan, _local_now())
    )
    conn.commit()
    conn.close()


def get_training_logs(instance_id, algorithm=None):
    conn = get_connection()
    c = conn.cursor()
    if algorithm:
        c.execute("SELECT * FROM training_logs WHERE instance_id = ? AND algorithm = ? ORDER BY episode",
                  (instance_id, algorithm))
    else:
        c.execute("SELECT * FROM training_logs WHERE instance_id = ? ORDER BY episode", (instance_id,))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def save_dynamic_event(schedule_id, event_type, event_time, event_data_json, reschedule_json=None):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "INSERT INTO dynamic_events (schedule_id, event_type, event_time, event_data_json, reschedule_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (schedule_id, event_type, event_time,
         json.dumps(event_data_json) if isinstance(event_data_json, dict) else event_data_json,
         json.dumps(reschedule_json) if reschedule_json and isinstance(reschedule_json, (dict, list)) else reschedule_json,
         _local_now())
    )
    event_id = c.lastrowid
    conn.commit()
    conn.close()
    return event_id


def get_dynamic_events(schedule_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM dynamic_events WHERE schedule_id = ? ORDER BY event_time", (schedule_id,))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def create_user(username, password, role='operator'):
    conn = get_connection()
    c = conn.cursor()
    password_hash = _hash_password(password)
    try:
        c.execute(
            "INSERT INTO users (username, password_hash, role, created_at) VALUES (?, ?, ?, ?)",
            (username, password_hash, role, _local_now())
        )
        conn.commit()
        user_id = c.lastrowid
        conn.close()
        return user_id
    except sqlite3.IntegrityError:
        conn.close()
        return None


def get_user_by_username(username):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT id, username, role, created_at FROM users WHERE username = ?", (username,))
    row = c.fetchone()
    conn.close()
    if row:
        return dict(row)
    return None


def authenticate_user(username, password):
    conn = get_connection()
    c = conn.cursor()
    password_hash = _hash_password(password)
    c.execute("SELECT id, username, role, created_at FROM users WHERE username = ? AND password_hash = ?",
              (username, password_hash))
    row = c.fetchone()
    conn.close()
    if row:
        return dict(row)
    return None
