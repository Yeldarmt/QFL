"""Доступ к API из окружения разработки мобильного клиента.

DoD недели 3 требует сборок на iOS-симуляторе и Android-эмуляторе, а рантайм-проверка
экранов идёт через web-сборку в браузере. Оба сценария упираются не в код приложения,
а в настройки бэкенда, и оба отказывают не там, где их чинят: эмулятор получает
`400 DisallowedHost`, браузер — молчаливую ошибку CORS в консоли.
"""

import pytest
from django.test import Client

ALLOWED_ORIGIN = "http://localhost:8080"


def test_android_emulator_host_is_allowed_by_default() -> None:
    """`10.0.2.2` — адрес хост-машины глазами Android-эмулятора.

    Проверяется именно значение по умолчанию: `DJANGO_ALLOWED_HOSTS` из локального `.env`
    перекрывает его, и тест, смотрящий на итоговые настройки, проходил бы или падал в
    зависимости от чужой машины.
    """
    from config.settings import dev

    assert "10.0.2.2" in dev.DEFAULT_ALLOWED_HOSTS


def test_cors_headers_are_dev_only() -> None:
    """В проде заголовков нет вовсе: мобильный клиент CORS не проверяет, а лендинг
    к API не обращается (§6.1). Middleware подключается только в dev-настройках."""
    from config.settings import prod

    assert "config.middleware.DevCorsMiddleware" not in getattr(prod, "MIDDLEWARE", [])


@pytest.mark.django_db
def test_browser_request_from_web_client_is_allowed() -> None:
    response = Client().get("/api/v1/config/", HTTP_ORIGIN=ALLOWED_ORIGIN)

    assert response["Access-Control-Allow-Origin"] == ALLOWED_ORIGIN


def test_preflight_is_answered_without_reaching_the_view() -> None:
    """Браузер спрашивает разрешение до самого запроса.

    Ответ целиком в заголовках, поэтому до вьюхи запрос доходить не должен: она сходила
    бы в базу и списала лимит троттлинга ради проверки разрешения.
    """
    response = Client().options("/api/v1/config/", HTTP_ORIGIN=ALLOWED_ORIGIN)

    assert response.status_code == 204
    assert "GET" in response["Access-Control-Allow-Methods"]
    assert "accept-language" in response["Access-Control-Allow-Headers"]


@pytest.mark.django_db
def test_retry_after_is_readable_by_the_web_client() -> None:
    """`Retry-After` не входит в безопасный перечень CORS, и без объявления браузер не даёт
    его прочитать — молча, без ошибки в консоли.

    Заголовок несёт паузу до повтора после 429, из которой клиент собирает строку «сколько
    ждать». На iOS и Android он читается и без этого (CORS там нет), поэтому пропуск не
    проявлялся в продукте — но Flutter web остаётся единственным каналом рантайм-проверки
    приложения, и на нём поведение по `Retry-After` было непроверяемым. Найдено
    devtools-verify этапа 1 недели 7.
    """
    response = Client().get("/api/v1/config/", HTTP_ORIGIN=ALLOWED_ORIGIN)

    assert "Retry-After" in response["Access-Control-Expose-Headers"]


@pytest.mark.django_db
def test_unknown_origin_gets_no_permission() -> None:
    """`*` недопустим даже в разработке: иначе любая открытая в браузере страница
    читает локальный API разработчика."""
    response = Client().get("/api/v1/config/", HTTP_ORIGIN="http://evil.example")

    assert "Access-Control-Allow-Origin" not in response


@pytest.mark.django_db
def test_cors_does_not_erase_language_from_vary() -> None:
    """`Vary` дополняется, а не переписывается.

    Ответы зависят от `Accept-Language` (`LocaleMiddleware`), и присваивание `Vary`
    стирало это: общий кеш мог отдать казахский ответ на русский запрос. Поймано живой
    проверкой заголовков, а не тестом — тест появился следом.
    """
    plain = Client().get("/api/v1/config/")
    cross_origin = Client().get("/api/v1/config/", HTTP_ORIGIN=ALLOWED_ORIGIN)

    varies_on = {value.strip().lower() for value in cross_origin["Vary"].split(",")}

    assert "origin" in varies_on
    assert {v.strip().lower() for v in plain["Vary"].split(",")} <= varies_on
