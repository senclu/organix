import sqlite3
import unicodedata
from contextlib import closing, contextmanager
from pathlib import Path, PurePath
import hashlib
import hmac
import secrets
import time
import re
from datetime import date


ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data"
COOKIE = "organix_projects_session"
SESSION_TIME = 14 * 86400
FILE_LIMIT = 10 * 1024 * 1024
EXTENSIONS = ".md .markdown .txt .pdf .doc .docx .odt .rtf .xls .xlsx .csv .ppt .pptx".split()
STATUSES = {"todo": "Нужно сделать", "in_progress": "В работе", "done": "Готово"}
PRIORITIES = {"low": "Низкий", "mid": "Средний", "high": "Высокий"}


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
        user = conn.execute("""
            SELECT id, password_hash 
            FROM users 
            WHERE username_key = ? OR email_key = ?
            """,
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
        conn.execute("""
                    DELETE FROM user_sessions 
                     WHERE expires_at <= ?
                     """, 
                     (now,))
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
            """
            SELECT u.id, u.username FROM users u JOIN user_sessions s ON s.user_id = u.id
            WHERE s.token_hash = ? AND s.expires_at > ?
            """, 
            (token_digest(token), int(time.time())),
        ).fetchone()

def logout(token):
    with connection(write=True) as conn:
        conn.execute("DELETE FROM user_sessions WHERE token_hash = ?", (token_digest(token),))

def membership(conn, user, project, admin=False):
    row = conn.execute(
        """
        SELECT m.role, p.owner_id 
        FROM project_members m 
        JOIN projects p ON p.id = m.project_id
        WHERE m.user_id = ? AND m.project_id = ?
        """, 
        (user, project),
    ).fetchone()
    if not row:
        raise Error("Проект не найден или доступ к нему закрыт.")
    if admin and row["role"] != "admin":
        raise Error("Действие доступно администратору проекта.")
    return row


PROJECTS = """
    SELECT p.id, p.title, p.description, m.role, count(t.id) AS total, 
    count(CASE WHEN t.status = 'done' THEN 1 END) AS done
    FROM projects p JOIN project_members m ON m.project_id = p.id
    LEFT JOIN tasks t ON t.project_id = p.id
    WHERE m.user_id = ?
    """

def projects(user):
    with connection() as conn:
        return conn.execute(PROJECTS + " GROUP BY p.id ORDER BY p.id DESC",(user,)).fetchall()

def project_data(user, project):
    with connection() as conn:
        membership(conn, user, project)
        item = conn.execute(PROJECTS + " AND p.id = ? GROUP BY p.id",(user, project)). fetchone()
        tasks = conn.execute(
            """
            SELECT t.*, u.username AS assignee
            FROM tasks t
            LEFT JOIN users u ON u.id = t.assignee_id
            WHERE t.project_id = ?
            ORDER BY t.id
            """, 
            (project,),    
        ).fetchall()
        members = conn.execute(
            """
            SELECT u.id, u.username, u.name, u.bio, u.qualifications, m.role, u.id = p.owner_id AS owner 
            FROM project_members m 
            JOIN users u ON u.id = m.user_id
            JOIN projects p ON p.id = m.project_id WHERE p.id = ? ORDER BY owner DESC, u.id
            """,
            (project,),
        ).fetchall()
        documents = conn.execute(
            """
            SELECT id, filename, size, uploader_id 
            FROM project_documents
            WHERE project_id = ? ORDER BY id DESC
            """, 
            (project,),
        ).fetchall()
    return item, tasks, members, documents

def save_project(user, project, form):
    title = clean(form.get("title", ""), "Название", 120, required=True)
    description = clean(form.get("description", ""), "Описание", 3000)
    with connection(write=True) as conn:
        if project:
            membership(conn, user, project, admin=True)
            conn.execute("UPDATE projects SET title = ?, description = ? WHERE id = ?",
                         (title, description, project))
            return project
        project = conn.execute(
            "INSERT INTO projects (owner_id, title, description) VALUES (?, ?, ?)",
            (user, title, description),
        ).lastrowid
        conn.execute("INSERT INTO project_members (project_id, user_id, role) VALUES (?, ?, 'admin')",
                     (project, user))
        return project

def delete_project(user, project):
    with connection(write=True) as conn:
        membership(conn, user, project, admin=True)
        conn.execute("DELETE FROM projects WHERE id = ?", (project,))

def add_member(user, project, identifier):
    identity = key(clean(identifier, "Ник или почта", 254, required=True))
    with connection(write=True) as conn:
        membership(conn, user, project, admin=True)
        member = conn.execute("SELECT id FROM users WHERE username_key = ? OR email_key = ?",
                              (identity, identity)).fetchone()
        if not member:
            raise Error("Пользователь не найден.")
        added = conn.execute(
            "INSERT INTO project_members (project_id, user_id) VALUES (?, ?) ON CONFLICT DO NOTHING",
            (project, member["id"]),
        )
        if not added.rowcount:
            raise Error("Этот пользователь уже участвует в проекте.")

def change_member(user, project, member, role):
    with connection(write=True) as conn:
        actor = membership(conn, user, project, admin=True)
        if member == actor["owner_id"]:
            raise Error("Роль создателя проекта изменить нельзя.")
        if role == "remove":
            conn.execute("DELETE FROM project_members WHERE project_id = ? AND user_id = ?",
                         (project, member))
        elif role in {"admin", "member"}:
            conn.execute("UPDATE project_members SET role = ? WHERE project_id = ? AND user_id = ?",
                         (role, project, member))

def checked_task(conn, project, task, revision):
    row = conn.execute("""
        SELECT * 
        FROM tasks 
        WHERE project_id = ? AND id = ?
        """, 
        (project, task)).fetchone()
    if not row or row["revision"] != revision:
        raise Error("Задача изменилась. Откройте её заново.")
    return row    

def save_task(user, project, task, revision, form):
    title = clean(form.get("title", ""), "Название", 150, required=True)
    description = clean(form.get("description", ""), "Описание", 6000)
    tag = clean(form.get("tag", ""), "Тег", 40)
    priority = clean(form.get("priority") or "mid", "Приоритет", 8)
    status = clean(form.get("status") or "todo", "Статус", 12)
    if priority not in PRIORITIES or status not in STATUSES:
        raise Error("Укажите допустимые статус и приоритет.")
    try:
        deadline = clean(form.get("deadline", ""), "Срок", 10)
        deadline = date.fromisoformat(deadline).isoformat() if deadline else None
        assignee = int(form.get("assignee") or "0") or None
    except (ValueError, TypeError) as exc:
        raise Error("Проверьте срок и исполнителя.") from exc
    fields = (title, description, tag, priority, deadline)
    with connection(write=True) as conn:
        actor = membership(conn, user, project, admin=bool(task))
        if assignee:
            if actor["role"] != "admin" and assignee != user:
                raise Error("Назначить другого исполнителя может администратор проекта.")
            membership(conn, assignee, project)
        if task:
            current = checked_task(conn, project, task, revision)
            if status != "todo" and assignee is None:
                assignee = current["assignee_id"] or user
            conn.execute("""
                UPDATE tasks 
                SET title = ?, description = ?, tag = ?, priority = ?, deadline = ?,
                assignee_id = ?, status = ?, revision = revision + 1 
                WHERE id = ?
                """,
                (*fields, assignee, status, task),
            )
        else:
            conn.execute(
                "INSERT INTO tasks (title, description, tag, priority, deadline, assignee_id, "
                "project_id, author_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (*fields, assignee, project, user),
            )

def move_task(user, project, task, revision, status):
    if status not in STATUSES:
        raise Error("Выберите допустимый статус.")
    with connection(write=True) as conn:
        admin = membership(conn, user, project)["role"] == "admin"
        row = checked_task(conn, project, task, revision)
        assignee = row["assignee_id"]
        if not admin and assignee not in (None, user):
            raise Error("У задачи уже есть другой исполнитель.")
        if row["status"] != status:
            if status != "todo":
                assignee = assignee or user
            elif not admin:
                assignee = None
            conn.execute("""
                UPDATE tasks 
                SET status = ?, assignee_id = ?, revision = revision + 1 
                WHERE id = ?
                """,
                         (status, assignee, task))

def delete_task(user, project, task, revision):
    with connection(write=True) as conn:
        membership(conn, user, project, admin=True)
        checked_task(conn, project, task, revision)
        conn.execute("DELETE FROM tasks WHERE id = ?", (task,))   


def add_document(user, project, filename, content):
    filename = clean(filename, "Имя файла", 180, required=True)
    extension = PurePath(filename).suffix.lower()
    if any(char in "/\\" or ord(char) < 32 or ord(char) == 127 for char in filename):
        raise Error("Имя файла содержит недопустимые символы.")
    if extension not in EXTENSIONS or not 1 <= len(content) <= FILE_LIMIT:
        raise Error("Выберите непустой текстовый, PDF или офисный файл размером до 10 МБ.")
    if extension in {".md", ".markdown"}:
        try:
            content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise Error("Сохраните Markdown в кодировке UTF-8.") from exc
    with connection(write=True) as conn:
        membership(conn, user, project, admin=True)
        conn.execute(
            "INSERT INTO project_documents (project_id, uploader_id, filename, content) VALUES (?, ?, ?, ?)",
            (project, user, filename, content),
        )


def document(user, project, doc, delete=False):
    with connection(write=delete) as conn:
        actor = membership(conn, user, project)
        fields = "uploader_id" if delete else "filename, content"
        row = conn.execute(
            f"SELECT {fields} FROM project_documents WHERE project_id = ? AND id = ?", (project, doc),
        ).fetchone()
        if not row:
            raise Error("Документ не найден.")
        if delete:
            if actor["role"] != "admin" and row["uploader_id"] != user:
                raise Error("Удалить документ может администратор или автор загрузки.")
            conn.execute("DELETE FROM project_documents WHERE id = ?", (doc,))
        return row
