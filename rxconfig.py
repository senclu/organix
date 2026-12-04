import reflex as rx

config = rx.Config(
    app_name="organix",
    api_url="http://127.0.0.1:3000",
    deploy_url="http://127.0.0.1:3000",
    backend_host="127.0.0.1",
    cors_allowed_origins=["http://127.0.0.1:3000", "http://localhost:3000"],
    db_url=None,
    telemetry_enabled=False,
    state_auto_setters=True,
    show_built_with_reflex=False,
    disable_plugins=[rx.plugins.SitemapPlugin]
)