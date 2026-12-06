import reflex as rx

from . import db
from .state import State
from .document_api import api


CONTAINER_WIDTH = "min(100% - 2rem, 75rem)"
NARROW_SCREEN = "@media (max-width: 48rem)"
FIELD_LABEL = {"font_size": "0.875rem", "font_weight": "500"}
EXCERPT = {
    "display": "-webkit-box",
    "WebkitBoxOrient": "vertical",
    "WebkitLineClamp": "2",
    "overflow": "hidden",
}


def button(label, event, **props):
    return rx.button(label, on_click=event, type="button", **props)


def field(label, name, value="", *, multiline=False, kind="text", **props):
    control = rx.text_area if multiline else rx.input
    if not multiline:
        props["type"] = kind
    return rx.vstack(
        rx.el.label(label, html_for=name, style=FIELD_LABEL),
        control(id=name, name=name, default_value=value, width="100%", **props),
        spacing="1", width="100%",
    )


def form(event, submit, *fields, cancel=True, key=None):
    return rx.form(
        rx.vstack(
            *fields,
            rx.hstack(
                button("Отмена", State.set_dialog(""), variant="soft", color_scheme="gray") if cancel else rx.fragment(),
                rx.button(submit, type="submit"),
                justify="end", width="100%", margin_top="0.4rem",
            ),
            width="100%", spacing="3",
        ),
        on_submit=event, width="100%", key=key,
    )


def modal(name, title, *content):
    active = State.dialog == name
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title(title),
            rx.cond(active, rx.vstack(*content, width="100%", spacing="3")),
            aria_describedby=None, max_width="36rem",
        ),
        open=active, on_open_change=State.close_dialog,
    )


def confirm(name, title, message, event):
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


def auth():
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
                       State.set_registering(~State.registering), variant="ghost"),
                width="100%", spacing="4",
            ),
            width="min(100%, 28rem)", size="4",
        ),
        min_height="100dvh", padding="1rem",
    )


def loading():
    return rx.center(rx.spinner(), min_height="50vh", role="status")


def shell(content):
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


def progress(project):
    return rx.vstack(
        rx.text(f"Выполнено {project['done']} из {project['total']}", size="2", color_scheme="gray"),
        rx.progress(value=project["progress"], aria_label="Прогресс проекта", width="100%"),
        width="100%", spacing="2",
    )


def project_card(project):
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


def projects():
    return shell(rx.vstack(
        rx.hstack(
            rx.heading("Проекты", size="8"),
            button("Новый проект", State.set_dialog("new-project")),
            justify="between", align="center", wrap="wrap", width="100%",
        ),
        rx.cond(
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


def member_row(member):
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


def member_panel():
    return rx.vstack(
        rx.cond(State.admin, button("Добавить участника", State.set_dialog("member"), variant="soft")),
        rx.foreach(State.members, member_row),
        modal("member", "Добавить участника", form(
            State.add_member, "Добавить", field("Ник или почта", "identifier", required=True),
        )),
        width="100%", spacing="3",
    )


def workspace():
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
            member_panel(),
            modal("settings", "Настройки проекта", project_form(True), button(
                "Удалить проект", State.set_dialog("delete-project"), color_scheme="red", variant="soft",
            )),
            confirm("delete-project", "Удалить проект?", "Задачи, участники и документы будут удалены.",
                    State.delete_project),
            width="100%", spacing="4",
        ),
        rx.vstack(rx.heading("Проект недоступен"), rx.link("Все проекты", href="/projects")),
    ))


def home():
    return rx.cond(State.ready & (State.username == ""), auth(), loading())


app = rx.App(
    api_transformer=api, html_lang="ru", style={"background": "#f7f6fc"},
    theme=rx.theme(accent_color="violet", gray_color="slate", radius="large", appearance="light"),
)
app.register_lifespan_task(db.initialize)
app.add_page(home, route="/", title="Вход — Organix", on_load=State.load)
app.add_page(projects, route="/projects", title="Проекты — Organix", on_load=State.load)
app.add_page(workspace, route="/projects/[project_id]", title="Проект — Organix", on_load=State.load)
