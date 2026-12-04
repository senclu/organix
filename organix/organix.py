import reflex as rx

def home():
    return rx.center(rx.heading("Organix"), min_height="100dvh")

app = rx.App(
    html_lang="ru", style={"background": "#f7f6fc"},
    theme=rx.theme(accent_color="violet", 
                   gray_color="slate", 
                   radius="large", 
                   appearance="light")
)
app.add_page(home ,route="/", title="Organix")