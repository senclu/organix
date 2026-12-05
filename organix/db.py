import os
import sqlite3
import unicodedata
from contextlib import closing, contextmanager
from pathlib import Path
import hashlib
import hmac
import secrets
import time
import re

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / Path(os.getenv("ORGANIX_DB_PATH") or "data/organix.sqlite3").expanduser()
COOKIE = "organix_projects_session"
SESSION_TIME = 14 * 86400

class Error(Exception):
    """Сообщение, показываемое пользователю"""

def row_dict(cursor, row):
    return {column[0]: value for column, value in zip(cursor.description, row)}

@contextmanager
def connection(write=False):
    with closing(sqlite3.connect(DATABASE, timeout=15)) as conn, conn:
        conn.row_factory = row_dict
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield conn

def initialize():
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    schema = (ROOT / "organix" / "scheme.sql").read_text(encoding="utf-8")
    with closing(sqlite3.connect(DATABASE, timeout=15)) as conn:
        conn.executescript("BEGIN IMMEDIATE;\n" + schema + "\nCOMMIT;")

def clean(value, label, limit, required=False):
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise Error(f"Проверьте поле «{label}».")
    value = unicodedata.normalize("NFC", value.strip())
    if (required and not value) or ("\0" in value) or (len(value) > limit):
        raise Error(f"Проверьте поле «{label}» (до {limit} символов).")
    return value

def key(value):
    return unicodedata.normalize("NFC", value.casefold())

def password_digest(password, salt):
    return hashlib.scrypt(
        password.encode(), salt=salt, n=2**15, r=8, p=3, maxmem=64 * 1024 * 1024,
    ).hex()


def register(form):
    username = clean(form.get("username", ""), "Ник", 40)
    email = clean(form.get("email", ""), "Почта", 254)
    password = form.get("password", "")
    if not (username or email):
        raise Error("Укажите ник или электронную почту.")
    if username and not re.fullmatch(r"[\w.-]{2,40}", username):
        raise Error("Ник должен содержать от 2 до 40 букв, цифр, точек, дефисов или подчёркиваний.")
    if email and not re.fullmatch(r"[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+", email):
        raise Error("Укажите действительный адрес электронной почты.")
    if not isinstance(password, str) or not 8 <= len(password) <= 256:
        raise Error("Пароль должен содержать от 8 до 256 символов.")
    username = username or "user-" + secrets.token_hex(8)
    salt = secrets.token_bytes(16)
    password_hash = f"{salt.hex()}${password_digest(password, salt)}"
    try:
        with connection(write=True) as conn:
            conn.execute(
                "INSERT INTO users (username, username_key, email, email_key, password_hash) "
                "VALUES (?, ?, ?, ?, ?)",
                (username, key(username), email or None, key(email) or None, password_hash),
            )
    except sqlite3.IntegrityError as exc:
        raise Error("Этот ник или адрес почты уже используется.") from exc
    return username


def login(identifier, password):
    identity = key(clean(identifier, "Ник или почта", 254, required=True))
    with connection() as conn:
        user = conn.execute(
            "SELECT id, password_hash FROM users WHERE username_key = ? OR email_key = ?",
            (identity, identity),
        ).fetchone()
    salt, expected = user["password_hash"].split("$") if user else ("00" * 16, "")
    if not isinstance(password, str) or not 1 <= len(password) <= 256 or not hmac.compare_digest(
        expected, password_digest(password, bytes.fromhex(salt)),
    ):
        raise Error("Неверный ник, адрес почты или пароль.")
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    with connection(write=True) as conn:
        conn.execute("DELETE FROM user_sessions WHERE expires_at <= ?", (now,))
        conn.execute("INSERT INTO user_sessions VALUES (?, ?, ?)",
                     (token_digest(token), user["id"], now + SESSION_TIME))
    return token


def token_digest(token):
    return hashlib.sha256(token.encode()).digest()


def session_user(token):
    if not token:
        return None
    with connection() as conn:
        return conn.execute(
            "SELECT u.id, u.username FROM users u JOIN user_sessions s ON s.user_id = u.id "
            "WHERE s.token_hash = ? AND s.expires_at > ?", (token_digest(token), int(time.time())),
        ).fetchone()


def logout(token):
    with connection(write=True) as conn:
        conn.execute("DELETE FROM user_sessions WHERE token_hash = ?", (token_digest(token),))
