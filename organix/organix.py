import reflex as rx
from . import db
from .state import State

 
FIELD_LABEL = {"font_size": "0.875rem", "font_weight": "500"} #словарь с настройками внешнего вида подписей полей ввода 


def button(label, event, **props):
    return rx.button(label, on_click=event, type="button", **props) #label — текст кнопки. event — действие при нажатии.**props — дополнительные настройки кнопки, например цвет, размер и стиль.


def field(label, name, value="", *, multiline=False, kind="text", **props): #генерация полей ввода
    control = rx.text_area if multiline else rx.input
    if not multiline:
        props["type"] = kind
    return rx.vstack( #vstack - располагает элименты друг под другом, html_for=name - связывает подпись с полем ввода
        rx.el.label(label, html_for=name, style=FIELD_LABEL), #создает html-элемент <label> 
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
                justify="end", width="100%", margin_top="0.4rem", #justify="end" прижимаем кнопки к правому краю, margin_top="0.4rem" - отступ сверху
            ),
            width="100%", spacing="3",
        ),
        on_submit=event, width="100%", key=key,
    )


def logo():
    return rx.image(src="/organix-logo.png", alt="Organix", display="block", width="auto", height="2rem")


def auth(): #авторизация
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
                        field("Пароль", "password", kind="password", required=True, min_length=8), #required=True — поле обязательно для заполнения.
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
    return rx.center(rx.spinner(), min_height="50vh", role="status") #rx.spinner() — анимированный индикатор.


def home():
    return rx.cond(
        State.ready,
        rx.cond(
            State.username != "",
            rx.center(
                rx.vstack(rx.heading("Вы вошли"), button("Выйти", State.logout)),
                min_height="100dvh",
            ),
            auth(),
        ),
        loading(),
    )

app = rx.App(
    html_lang="ru", style={"background": "#f7f6fc"},
    theme=rx.theme(accent_color="violet", 
                   gray_color="slate", 
                   radius="large", 
                   appearance="light")
)
app.register_lifespan_task(db.initialize)
app.add_page(home, route="/", title="Вход — Organix", on_load=State.load)
