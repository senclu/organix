import os
import sqlite3
import unicodedata
from contextlib import closing, contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / Path(os.getenv("ORGANIX_DB_PATH") or "data")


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