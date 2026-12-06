from urllib.parse import quote #библиотека кодирования символов

from starlette.applications import Starlette
from starlette.responses import PlainTextResponse, Response
from starlette.routing import Route

from . import db


def download(request):
    user = db.session_user(request.cookies.get(db.COOKIE, "")) #проверка авторизации пользователя
    if not user:
        return PlainTextResponse("Войдите, чтобы скачать документ.", status_code=401)
    try: ##получение докамента из БД
        row = db.document(user["id"], request.path_params["project"], request.path_params["doc"])
    except db.Error:
        return PlainTextResponse("Документ недоступен.", status_code=404)
    filename = quote(row["filename"], safe="")
    #формирует ответ для скачивания содержимого документа
    return Response(
        row["content"], media_type="application/octet-stream",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}",
                 "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


api = Starlette(routes=[Route("/_organix/documents/{project:int}/{doc:int}", download)]) #создание веб
