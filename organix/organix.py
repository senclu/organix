import reflex as rx
from . import db

def home():
    return rx.center(rx.heading("Organix"), min_height="100dvh")

app = rx.App(
    html_lang="ru", style={"background": "#f7f6fc"},
    theme=rx.theme(accent_color="violet", 
                   gray_color="slate", 
                   radius="large", 
                   appearance="light")
)
app.register_lifespan_task(db.initialize)
app.add_page(home ,route="/", title="Organix")