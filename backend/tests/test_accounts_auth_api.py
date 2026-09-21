"""Вход по телефону через HTTP: `/auth/phone/…`, `/auth/refresh/`, `/me/` (§6.3).

Проверяются критерии приёмки этапа целиком по контракту, а не по внутренностям сервиса:
клиент недели 6 увидит именно эти коды ответов и именно этот конверт ошибки.

Два лимита разведены намеренно двумя тестами. Ставка `sms_code` считает АДРЕС, счётчик
номера — сам НОМЕР, и проверить их одним сценарием нельзя: шесть запросов на один телефон
упрутся в лимит номера раньше, чем в ставку, — то есть тест на ставку молча проверял бы
не ставку.
"""

from typing import Any

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client
from pytest_django.fixtures import SettingsWrapper

REQUEST_CODE = "/api/v1/auth/phone/request-code/"
VERIFY = "/api/v1/auth/phone/verify/"
REFRESH = "/api/v1/auth/refresh/"
ME = "/api/v1/me/"
PHONE = "+77012345678"


@pytest.fixture
def api() -> Client:
    return Client()


def post(client: Client, path: str, body: dict[str, str], **extra: Any) -> Any:
    return client.post(path, data=body, content_type="application/json", **extra)


@pytest.mark.django_db
def test_sign_in_creates_the_account_and_returns_a_token_pair(api: Client) -> None:
    """Верный код — пара токенов и заведённый аккаунт.

    Аккаунт до верного кода не существует: иначе перебор номеров наполнял бы базу пустыми
    записями, а `unique=True` на телефоне превращал бы это в захват чужих номеров.
    """
    assert post(api, REQUEST_CODE, {"phone": "8 701 234 56 78"}).status_code == 202
    assert not get_user_model().objects.filter(phone=PHONE).exists()

    response = post(api, VERIFY, {"phone": PHONE, "code": _issued_code(PHONE)})

    assert response.status_code == 200, response.content
    assert set(response.json()) == {"access", "refresh"}
    assert get_user_model().objects.filter(phone=PHONE).count() == 1


@pytest.mark.django_db
def test_the_same_number_in_two_formats_is_one_user(api: Client) -> None:
    """Критерий приёмки: `+7…` и `87…` — один пользователь, а не два.

    Второй вход идёт другим написанием того же номера и обязан найти прежний аккаунт, а не
    завести второй — иначе у человека две команды в одной серии и два места в лиге.
    """
    post(api, REQUEST_CODE, {"phone": "+77012345678"})
    first = post(api, VERIFY, {"phone": "+77012345678", "code": _issued_code(PHONE)})

    post(api, REQUEST_CODE, {"phone": "87012345678"})
    second = post(api, VERIFY, {"phone": "8 701 234 56 78", "code": _issued_code(PHONE)})

    assert first.status_code == second.status_code == 200
    assert get_user_model().objects.count() == 1


@pytest.mark.django_db
def test_refusals_arrive_in_the_common_envelope(api: Client) -> None:
    """Отказы входа идут конвертом `{code, detail, fields}` этапа 1.

    Клиент недели 6 разбирает ошибку одним способом на весь API — ради этого конверт и
    заводился; вход, отвечающий по-своему, вернул бы вторую ветку разбора.
    """
    bad_phone = post(api, REQUEST_CODE, {"phone": "+79991112233"})
    assert bad_phone.status_code == 400
    # Сам номер в `detail` не возвращается: текст уезжает в логи и в Sentry, где номер —
    # персональные данные, а клиент всё равно рисует свою строку по `code`
    # (`error_labels.dart`). Убрано перед PR недели 7 по находке security-review.
    assert bad_phone.json() == {
        "code": "phone_invalid",
        "detail": "Не похоже на казахстанский номер.",
        "fields": None,
    }

    # Отсутствующее поле — отказ уровня поля: у него заполнен `fields`, а не только `detail`.
    empty = post(api, VERIFY, {})
    assert empty.status_code == 400
    assert set(empty.json()["fields"]) == {"phone", "code"}


@pytest.mark.django_db
def test_expired_code_is_told_apart_from_a_wrong_one(api: Client) -> None:
    """Критерий приёмки: у просроченного кода свой код отказа."""
    post(api, REQUEST_CODE, {"phone": PHONE})
    wrong = post(api, VERIFY, {"phone": PHONE, "code": "000000"})
    assert wrong.json()["code"] == "code_invalid"

    cache.clear()
    expired = post(api, VERIFY, {"phone": PHONE, "code": "000000"})
    assert expired.json()["code"] == "code_expired"


@pytest.mark.django_db
def test_rate_is_counted_by_address(api: Client, settings: SettingsWrapper) -> None:
    """Критерий приёмки: шестой код за час с одного адреса отклонён ставкой `sms_code`.

    Каждый запрос идёт на СВОЙ номер: иначе первым сработал бы лимит номера, и тест на
    ставку по адресу проверял бы другой механизм.
    """
    settings.QFL_SMS_PER_PHONE_HOUR = 100
    statuses = [
        post(api, REQUEST_CODE, {"phone": f"+7770000000{index}"}).status_code for index in range(6)
    ]

    assert statuses[:5] == [202] * 5
    assert statuses[5] == 429


@pytest.mark.django_db
def test_quota_is_counted_by_number_across_addresses(api: Client) -> None:
    """Критерий приёмки: четвёртый код на ОДИН номер с разных адресов отклонён.

    Дыра, которую этап закрывает: ставка DRF считает адрес, поэтому бомбинг чужого телефона
    из ботнета проходил бы сквозь неё целиком — это и деньги (§6.3), и травля человека,
    который приложением не пользуется.
    """
    statuses = [
        post(api, REQUEST_CODE, {"phone": PHONE}, REMOTE_ADDR=f"10.0.0.{index}").status_code
        for index in range(4)
    ]

    assert statuses[:3] == [202] * 3
    assert statuses[3] == 400
    assert post(api, REQUEST_CODE, {"phone": PHONE}, REMOTE_ADDR="10.0.0.9").json()["code"] == (
        "sms_quota_exceeded"
    )


@pytest.mark.django_db
def test_rate_survives_a_forged_forwarded_for_header(
    api: Client, settings: SettingsWrapper
) -> None:
    """Ставку по адресу нельзя снять подстановкой `X-Forwarded-For`.

    Дыра, из-за которой заведён `NUM_PROXIES`. Без него DRF берёт идентификатором отправителя
    ВСЮ строку `X-Forwarded-For` — заголовок, который присылает клиент, — то есть каждый
    запрос со случайным значением попадает в свой личный счётчик, и ставка `sms_code` (пять в
    час) снимается с одной машины полностью. Для запроса SMS это прямые деньги (§6.3): лимит
    по номеру ограничивает трату на ОДИН телефон, а перебор номеров ограничивала как раз
    ставка по адресу.
    """
    settings.QFL_SMS_PER_PHONE_HOUR = 100
    statuses = [
        post(
            api,
            REQUEST_CODE,
            {"phone": f"+7770000000{index}"},
            HTTP_X_FORWARDED_FOR=f"10.1.1.{index}",
        ).status_code
        for index in range(6)
    ]

    assert statuses[:5] == [202] * 5
    assert statuses[5] == 429, "подставленный заголовок дал шестой код — ставка обходится"


@pytest.mark.django_db
def test_request_code_does_not_reveal_who_is_registered(api: Client) -> None:
    """Знакомый и незнакомый номер отвечают одинаково.

    Иначе эндпоинт становится справочником «кто пользуется приложением» для любого, кто
    переберёт диапазон, — а это те же телефоны, которые потом продаются списком.
    """
    post(api, REQUEST_CODE, {"phone": PHONE})
    post(api, VERIFY, {"phone": PHONE, "code": _issued_code(PHONE)})
    cache.clear()

    known = post(api, REQUEST_CODE, {"phone": PHONE})
    unknown = post(api, REQUEST_CODE, {"phone": "+77770000009"})

    assert known.status_code == unknown.status_code == 202
    assert known.content == unknown.content == b""


@pytest.mark.django_db
def test_profile_is_always_ones_own(api: Client) -> None:
    """`/me/` без токена — 401, с токеном — свой профиль, и его можно править (§4.5).

    Идентификатора в пути нет вовсе, поэтому подставить чужой нечем: владение берётся из
    `request.user` (инвариант входа 1).
    """
    assert api.get(ME).status_code == 401

    post(api, REQUEST_CODE, {"phone": PHONE})
    tokens = post(api, VERIFY, {"phone": PHONE, "code": _issued_code(PHONE)}).json()
    auth = {"Authorization": f"Bearer {tokens['access']}"}

    profile = api.get(ME, headers=auth)
    assert profile.status_code == 200
    assert profile.json()["phone"] == PHONE

    patched = api.patch(
        ME,
        data={"display_name": "Ерасыл", "language": "ru", "phone": "+77770000001"},
        content_type="application/json",
        headers=auth,
    )
    assert patched.status_code == 200
    assert patched.json()["display_name"] == "Ерасыл"
    assert patched.json()["language"] == "ru"
    # Телефон правкой профиля не меняется: он способ входа, а не поле анкеты, и владение
    # новым номером здесь никто не проверял.
    assert patched.json()["phone"] == PHONE


@pytest.mark.django_db
def test_refresh_returns_a_new_pair_and_refuses_garbage(api: Client) -> None:
    """`auth/refresh/` выдаёт новую пару; негодный токен — отказ в общем конверте."""
    post(api, REQUEST_CODE, {"phone": PHONE})
    tokens = post(api, VERIFY, {"phone": PHONE, "code": _issued_code(PHONE)}).json()

    rotated = post(api, REFRESH, {"refresh": tokens["refresh"]})
    assert rotated.status_code == 200
    # Ротация включена: в ответе не только access, но и новый refresh.
    assert set(rotated.json()) == {"access", "refresh"}
    assert rotated.json()["refresh"] != tokens["refresh"]

    garbage = post(api, REFRESH, {"refresh": "не.токен.вовсе"})
    assert garbage.status_code == 401
    assert garbage.json()["code"] == "token_not_valid"


@pytest.mark.django_db
def test_refresh_of_a_deleted_user_is_refused_not_broken(api: Client) -> None:
    """Пользователя за токеном больше нет — это 401, а не авария.

    `simplejwt` читает пользователя из базы и падает `DoesNotExist`, то есть отдавал 500.
    Разница не в коде: по 401 приложение гасит сессию и показывает вход, а на 500 остаётся
    с мёртвым токеном и повторяет запрос по кругу. Ловится на удалении аккаунта, а найдено
    прогоном на iOS-симуляторе (этап 7 недели 9): Keychain переживает переустановку
    приложения, и токен от прежней базы стенда приехал на новую.
    """
    post(api, REQUEST_CODE, {"phone": PHONE})
    tokens = post(api, VERIFY, {"phone": PHONE, "code": _issued_code(PHONE)}).json()
    get_user_model().objects.filter(phone=PHONE).delete()

    response = post(api, REFRESH, {"refresh": tokens["refresh"]})

    assert response.status_code == 401
    assert response.json()["code"] == "token_not_valid"


@pytest.mark.django_db
def test_reference_endpoints_still_work_without_a_token(seeded_api: Client) -> None:
    """Критерий приёмки: справочная часть отвечает 200 без аккаунта (§4.5).

    Главный риск недели: `JWTAuthentication` уже стоит в дефолтных классах, и достаточно
    одного `IsAuthenticated` не на своём месте, чтобы расписание и таблица закрылись за
    входом — а они, по §4.5, работают до регистрации.
    """
    for path in ("/api/v1/config/", "/api/v1/teams/", "/api/v1/matches/", "/api/v1/standings/"):
        assert seeded_api.get(path).status_code == 200, path


def _issued_code(phone: str) -> str:
    """Код, который сервис только что положил в кеш.

    Читается из хранилища, а не из лога консольного поставщика: тест проверяет вход, а не
    формат строки в `make logs`, и разбор лога сломался бы от правки текста сообщения.
    """
    issued = cache.get(f"auth:code:{phone}")
    assert issued is not None, "код не заведён"
    return str(issued)
