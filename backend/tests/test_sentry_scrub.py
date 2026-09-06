"""Политика персональных данных в Sentry (§7, §11).

Телефон гражданина РК — персональные данные, ради локализации которых проект стоит на VPS в
Казахстане (§7); Sentry — сервис за пределами страны. Утечка события с телефоном или
одноразовым кодом обесценила бы эту конструкцию целиком, поэтому проверяется она тестами, а не
доверием к умолчаниям SDK.

Функции чистые и вызываются напрямую: ни сети, ни поднятого клиента Sentry. Проверять это через
`sentry_sdk.init` значило бы либо стучаться наружу, либо тестировать транспорт SDK вместо своей
политики.
"""

import inspect
from typing import Any, cast

from apps.accounts.services import request_phone_code, sign_in_by_phone, sign_in_with_apple
from config.sentry import MASK, drop_secret_logs, init_sentry, is_secret_key, scrub_event


def scrub(event: dict[str, Any]) -> dict[str, Any]:
    """Обёртка над `scrub_event`: типы Sentry — `TypedDict`, а в тестах удобнее обычный словарь."""
    return cast(dict[str, Any], scrub_event(cast(Any, event), cast(Any, {})))


def crumb(category: str, message: str) -> dict[str, Any] | None:
    return drop_secret_logs(cast(Any, {"category": category, "message": message}), cast(Any, {}))


def test_the_request_body_loses_the_phone_and_the_code() -> None:
    """Критерий приёмки: в событии нет ни номера телефона, ни кода из SMS."""
    event = scrub({"request": {"data": {"phone": "+77012345678", "code": "1234"}}})

    assert event["request"]["data"] == {"phone": MASK, "code": MASK}


def test_the_authorization_header_is_masked() -> None:
    """Заголовок с токеном доступа — вход в аккаунт, а не примета запроса."""
    event = scrub({"request": {"headers": {"Authorization": "Bearer abc.def.ghi"}}})

    assert event["request"]["headers"]["Authorization"] == MASK


def test_local_variables_of_a_frame_lose_the_code() -> None:
    """Главная дыра, которую не закрывает `send_default_pii=False`.

    Локальные переменные SDK собирает по умолчанию, и в кадре `sign_in_by_phone(raw_phone, code)`
    одноразовый код лежит прямо в них. Ни один флаг «не слать PII» его оттуда не убирает —
    только обход события.
    """
    event = scrub(
        {
            "exception": {
                "values": [
                    {
                        "stacktrace": {
                            "frames": [
                                {
                                    "function": "sign_in_by_phone",
                                    "vars": {"phone": "+77012345678", "code": "1234", "attempt": 2},
                                }
                            ]
                        }
                    }
                ]
            }
        }
    )

    frame = event["exception"]["values"][0]["stacktrace"]["frames"][0]
    assert frame["vars"] == {"phone": MASK, "code": MASK, "attempt": 2}


def test_tokens_are_masked_wherever_they_lie() -> None:
    """Пара JWT, identity-токен Apple и push-токен устройства — все входы от нашего имени."""
    event = scrub(
        {
            "extra": {
                "access": "a.b.c",
                "refresh": "d.e.f",
                "identity_token": "g.h.i",
                "push_token": "fcm-token-aaa",
            }
        }
    )

    assert set(event["extra"].values()) == {MASK}


def test_harmless_context_survives() -> None:
    """Чистка не должна съедать то, ради чего событие и заводят.

    Тест не косметический: маска по всему событию без разбора превратила бы Sentry в бесполезный
    список «что-то упало», и им перестали бы пользоваться — то есть §7 остался бы невыполненным
    при формально включённом мониторинге.
    """
    event = scrub(
        {
            "request": {"url": "/api/v1/devices/", "method": "POST"},
            "extra": {"device_id": 17, "platform": "android"},
        }
    )

    assert event["request"] == {"url": "/api/v1/devices/", "method": "POST"}
    assert event["extra"] == {"device_id": 17, "platform": "android"}


def test_the_key_is_matched_regardless_of_case() -> None:
    """Заголовок приезжает как `Authorization`, поле тела — как `phone`; список один на оба."""
    event = scrub({"extra": {"PHONE": "+77012345678", "Push_Token": "fcm"}})

    assert set(event["extra"].values()) == {MASK}


def test_the_real_parameter_names_of_the_sign_in_entry_points_are_covered() -> None:
    """Имена берутся из САМИХ функций входа, а не переписываются в тест руками.

    Это регрессия на найденную pro-review дыру: точный список содержал `phone`, а параметр обеих
    точек входа называется `raw_phone` — то есть настоящий номер уезжал бы в Sentry
    немаскированным. Прежний тест этого не поймал именно потому, что подавал в скраб придуманный
    ключ `phone` вместо реального имени, то есть проверял список против себя же.

    Позиции, а не имена: переименование параметра ломает дыру, а не тест, — новое имя приезжает
    сюда из `inspect.signature` и обязано маскироваться так же.
    """
    secret_positions = (
        (request_phone_code, (0,)),  # телефон
        (sign_in_by_phone, (0, 1)),  # телефон и одноразовый код
        (sign_in_with_apple, (0,)),  # identity-токен Apple
    )

    for function, positions in secret_positions:
        names = list(inspect.signature(function).parameters)
        for position in positions:
            key = names[position]
            assert is_secret_key(key), f"{function.__name__}({key}) не считается секретом"
            assert scrub({"extra": {key: "секрет"}})["extra"][key] == MASK


def test_a_secret_root_covers_names_that_do_not_exist_yet() -> None:
    """Корень закрывает класс имён, а не перечисленные слова.

    Смысл перехода от точного списка к корням: список требует угадать будущие имена наперёд, и
    забытое слово — это молчаливая утечка, а не падающий тест.
    """
    event = scrub({"extra": {"phone_number": "+7", "access_token": "a", "user_password": "p"}})

    assert set(event["extra"].values()) == {MASK}


def test_a_code_suffix_is_not_mistaken_for_a_secret() -> None:
    """`code` — точное имя, а не корень: `status_code` обязан доехать до Sentry.

    Обратная сторона предыдущего теста. Если бы `code` был корнем, он съел бы `status_code`,
    `error_code` и `country_code` — то есть самое полезное, что бывает в событии.
    """
    event = scrub({"extra": {"status_code": 500, "error_code": "device_not_found", "code": "1234"}})

    assert event["extra"]["status_code"] == 500
    assert event["extra"]["error_code"] == "device_not_found"
    assert event["extra"]["code"] == MASK


def test_a_breadcrumb_from_the_sms_logger_is_dropped() -> None:
    """Критерий приёмки: одноразового кода нет и в хлебных крошках.

    Консольный поставщик пишет в лог `«SMS +7…: QFL коды: 1234»` — номер и код в одной свободной
    строке (`apps/accounts/sms/console.py:20`). Разобрать её регулярным выражением нельзя, а
    `LoggingIntegration` подписан на корневой логгер, поэтому крошка отбрасывается целиком.
    """
    assert crumb("apps.accounts.sms.console", "SMS +77012345678: QFL коды: 1234") is None


def test_a_breadcrumb_from_the_push_console_is_dropped() -> None:
    """Токен устройства печатается в текст строки, а не в значение ключа.

    Скраб чистит значения по ИМЕНАМ ключей, и здесь ему не за что зацепиться: канал выводит
    токен прямо в сообщение (`apps/devices/push/console.py`). Канал существует ради разработки
    и в бою не выбирается, но крошка уезжает в Sentry и со стенда — найдено security-review
    перед PR недели 7.
    """
    assert crumb("apps.devices.push.console", "PUSH → fcm-token-abcdef\n  Тур 25") is None


def test_a_breadcrumb_from_a_new_module_in_sms_is_dropped_too() -> None:
    """Отбор по префиксу, а не по полному имени логгера.

    Боевой поставщик SMS появится своим модулем в том же пакете (§12), и полное имя пришлось бы
    вносить в список руками — то есть однажды забыть.
    """
    assert crumb("apps.accounts.sms.mobizon", "отправлено") is None


def test_an_ordinary_breadcrumb_survives() -> None:
    """Крошки остального кода нужны: без них событие теряет предысторию."""
    assert crumb("apps.ingest.tasks", "синхронизация тура 23") is not None


def test_an_empty_dsn_does_not_start_sentry() -> None:
    """Пустой DSN — тихий выход, а не авария.

    Боевого проекта Sentry у задачи ещё нет (§12), и падение здесь не дало бы поднять окружение
    вовсе. О слепоте предупреждает `manage.py check` (`apps/devices/checks.py`), а не исключение.
    """
    assert init_sentry("", "local", 0.0) is False
