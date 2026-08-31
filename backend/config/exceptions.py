"""Единая форма ошибки API: `{code, detail, fields}`.

Клиенту нужно ровно две вещи: машинный код, по которому он выбирает подпись из ARB, и —
для ошибок уровня поля — что именно не так с каждым полем. Ответ DRF по умолчанию даёт
то одно, то другое и в разной форме: `{"detail": "..."}` у одних исключений,
`{"поле": ["..."]}` у других. Разбирать это на клиенте значит держать ветку на каждую форму
и гадать, какая придёт, — поэтому форма здесь одна на весь API, а не только на фэнтези
(решение kickoff этапа 1 недели 5).

Конверт описан в схеме компонентом `ApiError` (`ApiErrorSerializer` ниже): ошибка, которую
клиент обязан обработать, — часть контракта, а не устная договорённость. До недели 5
ошибочные ответы в `docs/openapi.yaml` не были описаны вовсе.

Две границы, которые обработчик держит осознанно:

1. **Доменные исключения переводятся, любые другие — нет.** `DomainError` — это
   отказ по правилам предметной области, то есть ошибка пользователя; всякий иной
   `django.core.exceptions.ValidationError` (например, из `Model.full_clean()`) означает, что
   в код пришли данные, которых он не ждал, и превращать это в 400 значило бы прятать
   собственный дефект под видом ошибки ввода.
2. **Необработанное остаётся необработанным.** Когда `exception_handler` DRF возвращает
   `None`, возвращаем `None` и мы: пусть Django поднимает 500 и Sentry видит трейсбек.
   Молча проглоченная авария — то, что §11 запрещает парсеру, и API здесь не исключение.
"""

from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import inline_serializer
from rest_framework import serializers
from rest_framework.exceptions import ErrorDetail
from rest_framework.exceptions import ValidationError as DrfValidationError
from rest_framework.response import Response
from rest_framework.settings import api_settings
from rest_framework.views import exception_handler as drf_exception_handler

# Код на случай, когда исключение не назвало своего. `APIException` всегда несёт
# `default_code`, поэтому сюда попадает только то, что обработчик DRF вернул без класса.
FALLBACK_CODE = "error"


class DomainError(DjangoValidationError):
    """Отказ по правилам предметной области, который обязан доехать до клиента кодом 400.

    Живёт здесь, а не в приложении, по двум причинам. Обработчик ниже — вещь общая, и знать
    про конкретное приложение он не должен; а сам базовый класс нужен не одному фэнтези —
    аккаунты недели 3 бросают такие же отказы из своего сервиса, которому про HTTP знать
    неоткуда.

    `default_code`, а не голый атрибут `code`: Django выставляет `self.code` в `__init__` и
    затёр бы атрибут класса значением `None` у любого исключения с текстовым сообщением. Имя
    повторяет `APIException.default_code` из DRF — один словарь понятий на оба слоя.
    """

    default_code = "domain_error"

    def __init__(self, message: str, code: str | None = None, params: Any = None) -> None:
        super().__init__(message, code or self.default_code, params)


# Форма ошибки в контракте — компонент `ApiError`.
#
# Описана `inline_serializer`, а не классом-наследником `Serializer`, из-за одного из трёх
# ключей: `fields` — зарезервированное имя, под которым сам `Serializer` держит свои поля
# (`BindingDict`). Метакласс DRF выносит объявленные поля в `_declared_fields`, и в рантайме
# конфликта не возникает, но объявление читается как переопределение внутреннего атрибута
# фреймворка. Тот же приём уже применён в `config/api_views.py` для `/config/`.
#
# Одним экземпляром на процесс, а не фабрикой: `inline_serializer` создаёт НОВЫЙ класс на
# каждый вызов, и `drf-spectacular` видит два разных класса под одним именем — предупреждает
# «identical names and different identities» и не обещает верную схему. Экземпляр здесь
# лишь описывает форму и никогда не связывается с данными, поэтому общий он безопасен.
API_ERROR = inline_serializer(
    name="ApiError",
    fields={
        "code": serializers.CharField(
            help_text="Машинный код отказа: по нему клиент выбирает подпись из локалей."
        ),
        "detail": serializers.CharField(
            help_text="Пояснение для разработчика и админки. Пользователю не "
            "показывается: текст русский, а интерфейс по умолчанию казахский."
        ),
        "fields": serializers.DictField(
            child=serializers.ListField(child=serializers.CharField()),
            allow_null=True,
            help_text="Сообщения по полям, если отказ относится к полям запроса.",
        ),
    },
)


def qfl_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """Привести любой обработанный отказ к форме `{code, detail, fields}`."""
    domain_code = exc.code if isinstance(exc, DomainError) else None
    if isinstance(exc, DomainError):
        # `ValidationError` DRF заворачивает текстовое сообщение в список — отсюда и код
        # ответа 400, и разложенное тело. Пользоваться этим как транспортом можно, но
        # считать доменный отказ ошибкой поля нельзя: см. `fields` ниже.
        exc = DrfValidationError(detail=_first_message(exc))

    response = drf_exception_handler(exc, context)
    if response is None:
        # Не наша ошибка ввода, а авария: 500 и трейсбек в Sentry.
        return None

    response.data = {
        "code": domain_code or _code_of(exc, response.data),
        "detail": _detail_of(exc, response.data),
        # Доменный отказ говорит о состоянии, а не о поле: тур заморожен, фишка потрачена.
        # Его сообщение целиком в `detail`, и копия под `non_field_errors` была бы шумом.
        "fields": None if domain_code else _fields_of(exc, response.data),
    }
    return response


def _code_of(exc: Exception, data: Any) -> str:
    """Машинный код отказа.

    Спрашивается сначала у готового ответа, а не у исключения, и это не мелочь: `Http404` и
    `PermissionDenied` из Django обработчик DRF подменяет своими классами **у себя внутри**,
    и снаружи `exc` остаётся исходным Django-исключением, у которого никакого кода нет. А
    подменённый уже разложен в `data` как `ErrorDetail`, который свой код несёт. Заодно так
    подхватывается код, переданный в конкретном месте броска, а не только объявленный
    классом.

    Словарь с ключом `detail` — форма одиночного отказа (`NotFound`, `Throttled`,
    `NotAuthenticated`). У `ValidationError` под тем же ключом лежал бы список сообщений
    поля с именем `detail`, поэтому проверяется именно тип значения.
    """
    if isinstance(data, dict):
        detail = data.get("detail")
        if isinstance(detail, ErrorDetail):
            return str(detail.code)
    return str(getattr(exc, "default_code", None) or FALLBACK_CODE)


def _first_message(exc: DjangoValidationError) -> str:
    """Первое сообщение доменного исключения.

    Доменные отказы бросаются одной строкой, но `ValidationError` умеет и список: берём
    первое, чтобы `detail` оставался строкой при любом способе вызова.
    """
    messages = exc.messages
    return messages[0] if messages else ""


def _detail_of(exc: Exception, data: Any) -> str:
    """Человекочитаемое пояснение отказа.

    У ошибок уровня поля единого сообщения нет — там берётся описание самого класса
    исключения, а подробности уходят в `fields`.
    """
    if isinstance(data, dict) and not isinstance(exc, DrfValidationError):
        return str(data.get("detail", ""))
    if isinstance(data, list) and data:
        return str(data[0])
    if isinstance(data, str):
        return data
    return str(getattr(exc, "default_detail", ""))


def _fields_of(exc: Exception, data: Any) -> dict[str, list[str]] | None:
    """Сообщения по полям — только у `ValidationError`.

    У прочих исключений словарь в ответе DRF означает не поля, а единственный ключ `detail`
    (так устроены `NotAuthenticated`, `Throttled`, `NotFound`), и раскладывать его по полям
    значило бы придумать поле с именем `detail`.

    Отказ без привязки к полю (`ValidationError(["одно", "другое"])`) приходит списком, а не
    словарём. Он кладётся под ключ `non_field_errors` — имя, которым DRF называет то же
    самое в своём формате, — иначе в ответ попало бы только первое сообщение, а остальные
    исчезли бы молча.
    """
    if not isinstance(exc, DrfValidationError):
        return None
    if isinstance(data, dict):
        return {name: _messages(value) for name, value in data.items()}
    if isinstance(data, list):
        return {api_settings.NON_FIELD_ERRORS_KEY: _messages(data)}
    return None


def _messages(value: Any) -> list[str]:
    """Все сообщения одной ветки — плоским списком строк.

    Вложенность у DRF бывает произвольной: `ListField` отдаёт словарь, ключами которого
    служат ИНДЕКСЫ неверных элементов (`{"starters": {1: ["нужно целое"]}}`), а вложенный
    сериализатор — словарь по своим полям. Без разбора такая ветка попадала бы в ответ
    результатом `str()` от питоновского словаря — то есть `ErrorDetail(string=...)` прямо в
    теле API.

    Структура схлопывается до плоского списка под именем поля ВЕРХНЕГО уровня, и это
    осознанная потеря: контракт объявляет `fields` как «имя поля → сообщения»
    (`Map<String, List<String>>` в Dart-клиенте), а форму ввода пользователь видит целиком —
    ему адресовано «в составе есть нецелый идентификатор», а не «элемент 1». Теряется
    позиция, но ни одно сообщение не пропадает.
    """
    if isinstance(value, dict):
        return [message for nested in value.values() for message in _messages(nested)]
    if isinstance(value, list):
        return [message for nested in value for message in _messages(nested)]
    return [str(value)]
