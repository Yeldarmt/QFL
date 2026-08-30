"""Middleware окружения разработки.

В прод не подключается: см. `settings/dev.py`.
"""

from collections.abc import Callable

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.utils.cache import patch_vary_headers

# Заголовки, которые запрашивает браузер перед кросс-доменным запросом клиента.
_ALLOWED_HEADERS = "accept, accept-language, authorization, content-type, x-requested-with"
_ALLOWED_METHODS = "GET, POST, PUT, PATCH, DELETE, OPTIONS"


class DevCorsMiddleware:
    """CORS для локальной разработки Flutter web.

    Мобильные сборки CORS не проверяют, а лендинг по §6.1 к API не обращается вовсе —
    значит в проде заголовки не нужны никому, и пакет ради одного сценария локальной
    разработки не оправдан (§11: не добавлять зависимость, если хватает двадцати строк).
    Список источников задаётся `DJANGO_DEV_CORS_ORIGINS`: `*` здесь недопустим даже в dev,
    иначе любая открытая в браузере страница сможет читать локальный API разработчика.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        origin = request.headers.get("Origin", "")
        allowed = bool(origin) and origin in settings.DEV_CORS_ORIGINS

        if allowed and request.method == "OPTIONS":
            # Предварительный запрос браузера до самого обращения. Вьюха на него ответила
            # бы и сама (DRF отдаёт метаданные эндпоинта с кодом 200), но незачем: это
            # поход в базу и расход лимита троттлинга ради разрешения, ответ на которое
            # целиком в заголовках, плюс описание API любому источнику, который спросит.
            response = HttpResponse(status=204)
        else:
            response = self.get_response(request)

        if allowed:
            response["Access-Control-Allow-Origin"] = origin
            response["Access-Control-Allow-Methods"] = _ALLOWED_METHODS
            response["Access-Control-Allow-Headers"] = _ALLOWED_HEADERS
            response["Access-Control-Max-Age"] = "3600"
            # Ответ зависит от источника запроса — без этого прокси отдаст одному
            # источнику заголовки, выписанные другому. Заголовок именно дополняется:
            # присваивание затирало `Accept-Language`, который ставит `LocaleMiddleware`,
            # и кеш мог отдать казахский ответ на русский запрос.
            patch_vary_headers(response, ["Origin"])
        return response
