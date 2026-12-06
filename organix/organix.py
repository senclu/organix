import reflex as rx
from reflex.components.el.elements.typography import Div
from reflex.event import no_args_event_spec

from . import db
from .document_api import api
from .state import State, UPLOAD


CONTAINER_WIDTH = "min(100% - 2rem, 75rem)"
NARROW_SCREEN = "@media (max-width: 48rem)"
FOCUS_OUTLINE = {"outline": "2px solid var(--accent-9)"}
FIELD_LABEL = {"font_size": "0.875rem", "font_weight": "500"}
EXCERPT = {
    "display": "-webkit-box",
    "WebkitBoxOrient": "vertical",
    "WebkitLineClamp": "2", #ограничивает количество строк текста до 2
    "overflow": "hidden", #скрывает текст, который не помещается в блок
}
COLUMN_BACKGROUNDS = {"todo": "#eeebf7", "in_progress": "#eee9ff", "done": "#e7f2eb"}


class DragSurface(Div): #компонент для перетаскивания задач на доске
    on_drag_start: rx.EventHandler[no_args_event_spec]
    on_drag_end: rx.EventHandler[no_args_event_spec]
    on_drag_over: rx.EventHandler[no_args_event_spec] # обработчик события перетаскивания над другой областью
    on_drop: rx.EventHandler[no_args_event_spec]


def button(label, event, **props):
    return rx.button(label, on_click=event, type="button", **props)


def field(label, name, value="", *, multiline=False, kind="text", **props):
    control = rx.text_area if multiline else rx.input #однострочное/многострочное поле
    if not multiline:
        props["type"] = kind
    return rx.vstack( #вертикальный контейнер
        rx.el.label(label, html_for=name, style=FIELD_LABEL), #html_for=name — связывает подпись с полем, у которого такой же id
        control(id=name, name=name, default_value=value, width="100%", **props),
        spacing="1", width="100%",
    )


def option_field(label, name, value, *options): #создание выпадающего списка
    return rx.vstack(
        rx.el.label(label, html_for=name, style=FIELD_LABEL),
        rx.el.select(
            *options, id=name, name=name, default_value=value,
            width="100%", padding="0.45rem 0.65rem", border="1px solid var(--gray-7)",
            border_radius="0.4rem", background="white", color="inherit", font="inherit",
            style={"_focus_visible": FOCUS_OUTLINE},
        ),
        spacing="1", width="100%",
    )


def form(event, submit, *fields, cancel=True, key=None):
    return rx.form(
        rx.vstack(
            *fields,
            rx.hstack(
                button("Отмена", State.set_dialog(""), variant="soft", color_scheme="gray") if cancel else rx.fragment(),
                rx.button(submit, type="submit"),
                justify="end", width="100%", margin_top="0.4rem", #justify="end" — прижимаем кнопки к правому краю;
            ),
            width="100%", spacing="3",
        ),
        on_submit=event, width="100%", key=key,
    )


def modal(name, title, *content):
    active = State.dialog == name
    return rx.dialog.root( #корневой компонент диалогового окна.
        rx.dialog.content(
            rx.dialog.title(title),
            rx.cond(active, rx.vstack(*content, width="100%", spacing="3")),
            aria_describedby=None, max_width="36rem", #отключаем автоматическую привязку описания окна через соответствующий ARIA-атрибут(HTML-атрибут)
        ),
        open=active, on_open_change=State.close_dialog,
    )


def confirm(name, title, message, event): #окно подтверждения действия
    return modal(
        name, title,
        rx.text(message),
        rx.hstack(
            button("Отмена", State.set_dialog(""), variant="soft", color_scheme="gray"),
            button("Удалить", event, color_scheme="red"),
            justify="end", width="100%",
        ),
    )


def logo():
    return rx.image(src="/organix-logo.png", alt="Organix", display="block", width="auto", height="2rem")


def auth(): #экран входа и регистрация
    return rx.center(
        rx.card(
            rx.vstack(
                logo(),
                rx.heading(rx.cond(State.registering, "Создать аккаунт", "Войти в Organix")),
                rx.cond(
                    State.registering,
                    form(
                        State.authenticate, "Зарегистрироваться",
                        field("Ник", "username", max_length=40),
                        field("Электронная почта", "email", kind="email", max_length=254),
                        field("Пароль", "password", kind="password", required=True, min_length=8),
                        cancel=False, key="registration",
                    ),
                    form(
                        State.authenticate, "Войти",
                        field("Ник или почта", "identifier", required=True),
                        field("Пароль", "password", kind="password", required=True),
                        cancel=False, key="login",
                    ),
                ),
                button(rx.cond(State.registering, "Уже есть аккаунт", "Создать аккаунт"),
                       State.set_registering(~State.registering), variant="ghost"), #При нажатии переключаем состояние регистрации
                width="100%", spacing="4",
            ),
            width="min(100%, 28rem)", size="4",
        ),
        min_height="100dvh", padding="1rem",
    )


def loading():
    return rx.center(rx.spinner(), min_height="50vh", role="status")


def shell(content): #общий каркас интерфейса приложения.
    return rx.cond(
        State.ready & (State.username != ""),
        rx.box(
            rx.el.header(
                rx.hstack(
                    rx.link(logo(), href="/projects", aria_label="Organix — Проекты"),
                    rx.link("Проекты", href="/projects", weight="medium"),
                    rx.spacer(),
                    rx.text("@" + State.username, overflow="hidden",
                            text_overflow="ellipsis", white_space="nowrap"),
                    button("Выйти", State.logout, variant="soft", color_scheme="gray"),
                    align="center", width=CONTAINER_WIDTH, margin_inline="auto", min_height="4.5rem",
                ),
                background="white", border_bottom="1px solid #e8e4f2",
            ),
            rx.el.main(
                content, width=CONTAINER_WIDTH, margin_inline="auto", padding_block="2rem 3rem",
                overflow_wrap="anywhere", style={NARROW_SCREEN: {"padding_top": "1.25rem"}},
            ),
        ),
        loading(),
    )


def progress(project): #прогресс проекта
    return rx.vstack(
        rx.text(f"Выполнено {project['done']} из {project['total']}", size="2", color_scheme="gray"),
        rx.progress(value=project["progress"], aria_label="Прогресс проекта", width="100%"),
        width="100%", spacing="2",
    )


def project_card(project): #создание карточки проекта на странице проектов
    return rx.link(
        rx.card(
            rx.vstack(
                rx.icon("folder-kanban", color="var(--accent-10)", size=24),
                rx.heading(project["title"], as_="h2", size="5"),
                rx.text(project["description"], size="2", style=EXCERPT),
                progress(project),
                width="100%", spacing="3",
            ),
            height="100%", style={"_hover": {"box_shadow": "0 0 0 1px var(--accent-7)"}},
        ),
        href=f"/projects/{project['id']}", color="inherit", underline="none",
    )


def project_form(editing):
    return form(
        State.save_project, "Сохранить" if editing else "Создать",
        field("Название", "title", State.project["title"] if editing else "", required=True, max_length=120),
        field("Описание", "description", State.project["description"] if editing else "",
              multiline=True, max_length=3000),
    )


def projects(): #формируем страницу со всеми проектами пользователя.
    return shell(rx.vstack(
        rx.hstack(
            rx.heading("Проекты", size="8"),
            button("Новый проект", State.set_dialog("new-project")),
            justify="between", align="center", wrap="wrap", width="100%",
        ),
        rx.cond( #есть ли у пользователя проекты
            State.projects.length() > 0,
            rx.box(
                rx.foreach(State.projects, project_card),
                display="grid", gap="1rem", width="100%",
                grid_template_columns="repeat(auto-fit, minmax(min(100%, 17rem), 1fr))",
            ),
            rx.card(rx.text("У вас пока нет проектов."), width="100%"),
        ),
        modal("new-project", "Новый проект", project_form(False)),
        width="100%", spacing="5",
    ))


def task_card(task):
    return DragSurface.create(
        rx.el.button(
            rx.text(task["title"], weight="bold", size="4"),
            rx.text(task["description"], size="2", style=EXCERPT),
            rx.hstack(
                rx.badge(task["priority_label"], variant="soft"), #Добавляем значок с приоритетом задачи.
                rx.cond(task["tag"], rx.badge(task["tag"], color_scheme="gray")),
                rx.cond(task["deadline"], rx.text(task["deadline"], size="2")),
                wrap="wrap", align="center",
            ),
            rx.cond(task["assignee"], rx.text("@" + task["assignee"], size="2", color_scheme="gray")), #показываем ник исполнителя, если он есть
            on_click=State.open_task(task), type="button",
            display="grid", gap="0.5rem", min_width="0", width="100%", padding="0.85rem",
            text_align="left", color="inherit", border="1px solid #e2def0",
            border_radius="0.75rem", background="white",
            cursor=rx.cond(task["movable"], "grab", "pointer"),
            style={"_focus_visible": FOCUS_OUTLINE},
        ),
        draggable=task["movable"], on_drag_start=State.start_drag(task["id"], task["revision"]), #перетаскивания
        on_drag_end=State.end_drag,
    )


def column(status, label): #status - тех название
    tasks = State.tasks[status]
    return DragSurface.create(
        rx.hstack(rx.heading(label, as_="h2", size="4"), rx.badge(tasks.length()), align="center"),
        rx.cond(tasks.length() == 0, rx.text("Нет задач", size="2", color_scheme="gray")),
        rx.foreach(tasks, task_card),
        on_drag_over=rx.prevent_default, on_drop=State.drop_task(status).prevent_default, #1 - отменяет стандартное поведение браузера при наведении перетаскиваемого элемента.
        display="grid", gap="0.75rem", min_width="0", min_height="10rem", padding="1rem",
        border_radius="0.9rem", background=COLUMN_BACKGROUNDS[status],
    )


def board(): #формируем доску задач с колонками для каждого статуса.
    return rx.vstack(
        button("Новая задача", State.new_task, variant="soft"),
        rx.box(
            *(column(status, label) for status, label in db.STATUSES.items()), #генераторное выражение с распаковкой через *
            display="grid", gap="1rem", width="100%", align_items="start",
            grid_template_columns="repeat(3, minmax(0, 1fr))",
            style={NARROW_SCREEN: {"grid_template_columns": "1fr"}},
        ),
        width="100%", spacing="4",
    )


def member_row(member): #формируем карточку участника проекта
    return rx.card(
        rx.hstack(
            rx.vstack(
                rx.text("@" + member["username"], weight="medium"),
                rx.cond(member["name"], rx.text(member["name"], size="2")),
                rx.cond(member["bio"], rx.text(member["bio"], size="2", white_space="pre-wrap")),
                rx.cond(member["qualifications"], rx.text(member["qualifications"], size="2")),
                spacing="1", min_width="0",
            ),
            rx.spacer(),
            rx.badge(rx.cond(member["owner"], "Создатель",
                             rx.cond(member["admin"], "Администратор", "Участник"))),
            rx.cond(
                State.admin & ~member["owner"],
                rx.hstack(
                    button(rx.cond(member["admin"], "Сделать участником", "Сделать администратором"),
                           State.change_member(member["id"], rx.cond(member["admin"], "member", "admin")),
                           variant="soft"),
                    button("Убрать", State.change_member(member["id"], "remove"),
                           variant="soft", color_scheme="red"),
                    wrap="wrap",
                ),
            ),
            wrap="wrap", align="center",
        ),
        width="100%",
    )


def member_panel(): #формируем панель участников проекта
    return rx.vstack(
        rx.cond(State.admin, button("Добавить участника", State.set_dialog("member"), variant="soft")),
        rx.foreach(State.members, member_row),
        modal("member", "Добавить участника", form(
            State.add_member, "Добавить", field("Ник или почта", "identifier", required=True),
        )),
        width="100%", spacing="3",
    )


def document_row(doc): #формируем карточку документа
    return rx.card(
        rx.hstack(
            rx.el.a(rx.icon("download", size=16), doc["filename"], href=doc["href"],
                    download=doc["filename"], display="flex", align_items="center",
                    gap="0.5rem", color="var(--accent-11)"),
            rx.spacer(), rx.text(doc["size"], size="2", color_scheme="gray"),
            rx.cond(doc["removable"],
                    button("Удалить", State.delete_document(doc["id"]), variant="soft", color_scheme="red")),
            align="center", wrap="wrap",
        ),
        width="100%",
    )


def document_panel(): #формируем панель документов проекта
    return rx.vstack(
        rx.cond(
            State.admin,
            rx.vstack(
                rx.upload(
                    "Выберите или перетащите файл (до 10 МБ)", id=UPLOAD,
                    multiple=False, max_files=1, max_size=db.FILE_LIMIT,
                    width="100%", padding="1rem", border="1px dashed var(--accent-8)",
                    border_radius="0.75rem", cursor="pointer",
                ),
                rx.cond(rx.selected_files(UPLOAD).length() > 0, rx.hstack(
                    rx.foreach(rx.selected_files(UPLOAD), lambda name: rx.text(name, size="2")),
                    button("Загрузить", State.upload(rx.upload_files(upload_id=UPLOAD))),
                    button("Отмена", rx.clear_selected_files(UPLOAD), variant="soft"),
                    wrap="wrap", align="center",
                )),
                width="100%",
            ),
        ),
        rx.cond(State.documents.length() == 0, rx.text("Документов пока нет.", color_scheme="gray")),
        rx.foreach(State.documents, document_row),
        width="100%", spacing="3",
    )


def task_form(): #формируем форму создания/редактирования задачи
    task = State.task
    options = [
        rx.el.option("Без исполнителя", value="0"),
        rx.cond(
            State.admin,
            rx.foreach(State.members, lambda member: rx.el.option("@" + member["username"], value=member["value"])),
            rx.el.option("Я", value=State.user_id.to_string()),
        ),
    ]
    return form(
        State.save_task, "Сохранить",
        field("Название", "title", task["title"], required=True, max_length=150),
        field("Описание", "description", task["description"], multiline=True, max_length=6000),
        field("Тег", "tag", task["tag"], max_length=40),
        option_field("Приоритет", "priority", task["priority"],
                     *(rx.el.option(label, value=key) for key, label in db.PRIORITIES.items())),
        field("Срок", "deadline", task["deadline"], kind="date"),
        option_field("Исполнитель", "assignee", task["assignee_value"], *options),
        rx.cond(task["id"] > 0, option_field(
            "Статус", "status", task["status"],
            *(rx.el.option(label, value=key) for key, label in db.STATUSES.items()),
        )),
    )


def task_dialogs(): #формируем диалоговые окна для задач
    task = State.task
    return rx.fragment(
        modal(
            "task", task["title"],
            rx.badge(rx.match(task["status"], *db.STATUSES.items(), "")),
            rx.cond(task["description"], rx.text(task["description"], white_space="pre-wrap")),
            rx.text("Приоритет: " + task["priority_label"]),
            rx.cond(task["tag"], rx.text("Тег: " + task["tag"])),
            rx.cond(task["deadline"], rx.text("Срок: " + task["deadline"])),
            rx.cond(task["assignee"], rx.text("Исполнитель: @" + task["assignee"])),
            rx.cond(task["movable"], rx.hstack(
                *(rx.cond(task["status"] != status, button(
                    label, State.move_task(task["id"], task["revision"], status), variant="soft",
                )) for status, label in db.STATUSES.items()),
                wrap="wrap",
            )),
            rx.cond(State.admin, rx.hstack(
                button("Редактировать", State.set_dialog("task-form")),
                button("Удалить", State.set_dialog("delete-task"), color_scheme="red", variant="soft"),
            )),
        ),
        modal("task-form", rx.cond(task["id"] > 0, "Редактировать задачу", "Новая задача"), task_form()),
        confirm("delete-task", "Удалить задачу?", "Карточка будет удалена с доски.", State.delete_task),
    )


def workspace(): #формируем рабочее пространство проекта
    project = State.project
    return shell(rx.cond(
        project["id"] > 0,
        rx.vstack(
            rx.link("← Все проекты", href="/projects", size="2"),
            rx.hstack(
                rx.heading(project["title"], size="8"),
                rx.cond(State.admin, button("Настройки проекта", State.set_dialog("settings"), variant="soft")),
                justify="between", align="center", wrap="wrap", width="100%",
            ),
            rx.cond(project["description"], rx.text(project["description"], white_space="pre-wrap")),
            progress(project),
            rx.hstack(
                *(button(label, State.set_panel(key),
                         variant=rx.cond(State.panel == key, "solid", "soft"),
                         aria_pressed=State.panel == key)
                  for key, label in (("board", "Доска"), ("members", "Участники"), ("docs", "Документы"))),
                wrap="wrap",
            ),
            rx.match(State.panel, ("members", member_panel()), ("docs", document_panel()), board()),
            modal("settings", "Настройки проекта", project_form(True), button(
                "Удалить проект", State.set_dialog("delete-project"), color_scheme="red", variant="soft",
            )),
            confirm("delete-project", "Удалить проект?", "Задачи, участники и документы будут удалены.",
                    State.delete_project),
            task_dialogs(),
            width="100%", spacing="4",
        ),
        rx.vstack(rx.heading("Проект недоступен"), rx.link("Все проекты", href="/projects")),
    ))


def home():
    return rx.cond(State.ready & (State.username == ""), auth(), loading())


app = rx.App( #инициализируем приложение
    api_transformer=api, html_lang="ru", style={"background": "#f7f6fc"},
    theme=rx.theme(accent_color="violet", gray_color="slate", radius="large", appearance="light"),
)
app.register_lifespan_task(db.initialize)
app.add_page(home, route="/", title="Вход — Organix", on_load=State.load)
app.add_page(projects, route="/projects", title="Проекты — Organix", on_load=State.load)
app.add_page(workspace, route="/projects/[project_id]", title="Проект — Organix", on_load=State.load)
