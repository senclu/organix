import logging
import sqlite3
from typing import Any, TypedDict
import reflex as rx
from . import db

UPLOAD = "project_document"
log = logging.getLogger(__name__)

class Project(TypedDict):
    id: int
    title: str
    description: str
    progress: int
    total: int
    done: int    


class Member(TypedDict):
    id: int
    value: str
    username: str
    name: str
    bio: str
    qualifications: str
    admin: bool
    owner: bool


class Task(TypedDict):
    id: int
    title: str
    description: str
    tag: str
    priority: str
    priority_label: str
    status: str
    deadline: str
    assignee: str
    assignee_value: str
    revision: int
    movable: bool   

class Document(TypedDict):
    id: int
    filename: str
    size: str
    href: str
    removable: bool



EMPTY_TASK = Task(id=0, title="", description="", tag="", priority="mid", priority_label="Средний",
                  status="todo", deadline="", assignee="", assignee_value="0", revision=0, movable=False)
EMPTY_PROJECT = Project(id=0, title="", description="", progress=0, total=0, done=0)


def project_view(row):
    total, done = row["total"], row["done"]
    return Project(id=row["id"], title=row["title"], description=row["description"],
                   progress=round(100 * done / total) if total else 0, total=total, done=done)

class State(rx.State):
    token: str = rx.Cookie(name=db.COOKIE, max_age=db.SESSION_TIME, same_site="strict")
    ready: bool = False
    username: str = ""
    user_id: int = 0
    registering: bool = False
    projects: list[Project] = []
    project: Project = EMPTY_PROJECT
    members: list[Member] = []
    admin: bool = False
    dialog: str = ""
    panel: str = "board"
    task: Task = EMPTY_TASK
    tasks: dict[str, list[Task]] = {status: [] for status in db.STATUSES}
    _drag: tuple[int, int] = (0, 0)
    _project_id: int = 0
    documents: list[Document] = []

    def _attempt(self, action):
        try:
            return action()
        except db.Error as exc:
            return rx.toast.error(str(exc))
        except (sqlite3.Error, OSError):
            log.exception("Ошибка доступа к данным Organix")
            return rx.toast.error("Не удалось открыть или сохранить данные.")

    def _reload(self, user_id):
        if not self._project_id:
            self.projects = [project_view(row) for row in db.projects(user_id)]
            return
        project, tasks, members, documents = db.project_data(user_id, self._project_id)
        self.project = project_view(project)
        self.admin = project["role"] == "admin"
        board = {status: [] for status in db.STATUSES}
        for row in tasks:
            board[row["status"]].append(Task(
                id=row["id"], title=row["title"], description=row["description"], tag=row["tag"],
                priority=row["priority"], priority_label=db.PRIORITIES[row["priority"]],
                status=row["status"], deadline=row["deadline"] or "", assignee=row["assignee"] or "",
                assignee_value=str(row["assignee_id"] or 0), revision=row["revision"],
                movable=self.admin or row["assignee_id"] in (None, user_id),
            ))
        self.tasks = board
        self.members = [
            Member(id=row["id"], value=str(row["id"]), username=row["username"], name=row["name"],
                   bio=row["bio"], qualifications=row["qualifications"],
                   admin=row["role"] == "admin", owner=bool(row["owner"]))
            for row in members
        ]
        self.documents = [
            Document(id=row["id"], filename=row["filename"], size=f'{row["size"] / 1024:.1f} КБ',
                     href=f'/_organix/documents/{project["id"]}/{row["id"]}',
                     removable=self.admin or row["uploader_id"] == user_id
                     )
            for row in documents
        ]

    def _change(self, action, *, redirect=False):
        def run():
            user = db.session_user(self.token)
            if not user:
                self.token = self.username = ""
                return rx.redirect("/")
            result = action(user["id"])
            self.dialog = ""
            if redirect:
                return rx.redirect(f"/projects/{result}" if result else "/projects")
            self._reload(user["id"])
        return self._attempt(run)

    @rx.event
    def load(self):
        path = (self.router.url.path or "/").rstrip("/") or "/"
        self.ready = False
        self.project = EMPTY_PROJECT
        self.task = EMPTY_TASK
        self._project_id = 0
        self.panel, self.dialog = "board", ""
        self.admin = False
        self._drag = (0, 0)
        self.projects, self.members = [], []
        self.tasks = {status: [] for status in db.STATUSES}
       
        def run():
            user = db.session_user(self.token)
            self.username = user["username"] if user else ""
            self.user_id = user["id"] if user else 0
            if not user:
                return rx.redirect("/") if path != "/" else None
            if path == "/":
                return rx.redirect("/projects")
            if path.startswith("/projects/"):
                segment = path.rsplit("/", 1)[-1]
                if not segment.isascii() or not segment.isdigit() or len(segment) > 18:
                    raise db.Error("Проект не найден.")
                self._project_id = int(segment)
                if self._project_id == 0:
                    raise db.Error("Проект не найден.")
            self._reload(user["id"])

        result = self._attempt(run)
        self.ready = True
        return result

    @rx.event
    def authenticate(self, form: dict[str, Any]):
        def run():
            password = form.get("password", "")
            identifier = db.register(form) if self.registering else form.get("identifier", "")
            self.token = db.login(identifier, password)
            return rx.redirect("/projects")
        return self._attempt(run)

    @rx.event
    def logout(self):
        def run():
            db.logout(self.token)
            self.token = self.username = ""
            self.registering = False
            return rx.redirect("/")
        return self._attempt(run)

    @rx.event
    def close_dialog(self, opened: bool):
        if not opened:
            self.dialog = ""

    @rx.event
    def save_project(self, form: dict[str, Any]):
        return self._change(lambda user: db.save_project(user, self._project_id, form), redirect=True)

    @rx.event
    def delete_project(self):
        return self._change(lambda user: db.delete_project(user, self._project_id), redirect=True)

    @rx.event
    def add_member(self, form: dict[str, Any]):
        return self._change(lambda user: db.add_member(user, self._project_id, form.get("identifier", "")))

    @rx.event
    def change_member(self, member: int, role: str):
        return self._change(lambda user: db.change_member(user, self._project_id, member, role))

    @rx.event
    def new_task(self):
        self.task = EMPTY_TASK
        self.dialog = "task-form"

    @rx.event
    def open_task(self, task: Task):
        self.task = task
        self.dialog = "task"

    @rx.event
    def save_task(self, form: dict[str, Any]):
        return self._change(
            lambda user: db.save_task(user, self._project_id, self.task["id"], self.task["revision"], form),
        )

    @rx.event
    def delete_task(self):
        return self._change(
            lambda user: db.delete_task(user, self._project_id, self.task["id"], self.task["revision"]),
        )

    @rx.event
    def move_task(self, task: int, revision: int, status: str):
        return self._change(lambda user: db.move_task(user, self._project_id, task, revision, status))

    @rx.event
    def start_drag(self, task: int, revision: int):
        self._drag = (task, revision)

    @rx.event
    def end_drag(self):
        self._drag = (0, 0)

    @rx.event
    def drop_task(self, status: str):
        task, revision = self._drag
        self._drag = (0, 0)
        if task:
            return self.move_task(task, revision, status) 

    @rx.event
    async def upload(self, files: list[rx.UploadFile]):
        try:
            if len(files) != 1:
                return rx.toast.error("Выберите один документ.")
            file = files[0]
            content = await file.read(db.FILE_LIMIT + 1)
            result = self._change(lambda user: db.add_document(
                user, self._project_id, file.filename or "", content,
            ))
            return result or rx.clear_selected_files(UPLOAD)
        finally:
            for file in files:
                await file.close()

    @rx.event
    def delete_document(self, document: int):
        return self._change(lambda user: db.document(user, self._project_id, document, delete=True))

