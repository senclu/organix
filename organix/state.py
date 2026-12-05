"""Действия интерфейса и данные открытой страницы."""

import logging
import sqlite3
from typing import Any

import reflex as rx

from . import db

log = logging.getLogger(__name__)


class State(rx.State):
    token: str = rx.Cookie(name=db.COOKIE, max_age=db.SESSION_TIME, same_site="strict")
    ready: bool = False
    username: str = ""
    user_id: int = 0
    registering: bool = False

    def _attempt(self, action):
        try:
            return action()
        except db.Error as exc:
            return rx.toast.error(str(exc))
        except (sqlite3.Error, OSError):
            log.exception("Ошибка доступа к данным Organix")
            return rx.toast.error("Не удалось открыть или сохранить данные.")

    @rx.event
    def load(self):
        def run():
            user = db.session_user(self.token)
            self.username = user["username"] if user else ""
            self.user_id = user["id"] if user else 0

        result = self._attempt(run)
        self.ready = True
        return result

    @rx.event
    def authenticate(self, form: dict[str, Any]):
        def run():
            password = form.get("password", "")
            identifier = db.register(form) if self.registering else form.get("identifier", "")
            self.token = db.login(identifier, password)
            return self.load()
        return self._attempt(run)

    @rx.event
    def logout(self):
        def run():
            db.logout(self.token)
            self.token = self.username = ""
            self.registering = False
            self.user_id = 0
        return self._attempt(run)
