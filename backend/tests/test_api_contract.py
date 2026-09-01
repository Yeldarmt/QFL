"""Схема описывает то, что API действительно отдаёт.

Из схемы генерируется Dart-клиент (CLAUDE.md: OpenAPI — источник правды контракта), и
расхождение здесь не заметит никто: клиент соберётся, а данные молча потеряются или
разбор упадёт на штатном ответе. Поэтому каждое расхождение, найденное картой недели 3,
закрыто отдельной проверкой самой схемы, а не только поведения.
"""

from typing import Any

import pytest
from django.test import Client
from django.urls import reverse


@pytest.fixture
def schema() -> dict[str, Any]:
    """Схема так, как её скачивает генератор клиента, — через эндпоинт, а не в обход."""
    response = Client().get(reverse("schema"), {"format": "json"})
    assert response.status_code == 200
    payload: dict[str, Any] = response.json()
    return payload


def _query_params(operation: dict[str, Any]) -> set[str]:
    return {p["name"] for p in operation.get("parameters", []) if p["in"] == "query"}


def test_pagination_null_is_expressed_in_the_declared_oas_version(schema: dict[str, Any]) -> None:
    """`nullable: true` — синтаксис OpenAPI 3.0, а схема объявлена версией 3.1.

    DRF пишет его в описание страницы жёстко. В 3.1 такого ключевого слова нет, оно
    игнорируется — и клиент, сгенерированный по контракту, считает `next` обязательной
    строкой. Последняя страница любого списка приходит с `"next": null`, то есть разбор
    падал бы на совершенно штатном ответе.
    """
    assert schema["openapi"].startswith("3.1")
    for component in ("PaginatedMatchListList", "PaginatedPlayerList"):
        properties = schema["components"]["schemas"][component]["properties"]
        for field in ("next", "previous"):
            assert properties[field]["type"] == ["string", "null"], component
            assert "nullable" not in properties[field], component


def test_player_card_declares_season_statistics(schema: dict[str, Any]) -> None:
    """Статистику сезона вьюха подмешивала в ответ руками, мимо сериализатора.

    В схему она из-за этого не попадала, и сгенерированная модель игрока выбрасывала бы
    ровно то, ради чего карточку открывают (§2.3).
    """
    response = schema["paths"]["/api/v1/players/{id}/"]["get"]["responses"]["200"]
    name = response["content"]["application/json"]["schema"]["$ref"].rsplit("/", 1)[-1]

    assert "season_stats" in schema["components"]["schemas"][name]["properties"]


def test_match_detail_declares_its_participants(schema: dict[str, Any]) -> None:
    """События и заявки ссылаются на игрока идентификатором — имена нужны отдельно."""
    players = schema["components"]["schemas"]["MatchDetail"]["properties"]["players"]
    short = players["items"]["$ref"].rsplit("/", 1)[-1]

    assert players["type"] == "array"
    assert {"id", "name", "name_kk", "name_en"} <= set(
        schema["components"]["schemas"][short]["properties"]
    )


def test_standings_declare_the_season_parameter_they_read(schema: dict[str, Any]) -> None:
    """Вьюха читала `?season=`, а схема о нём молчала: по контракту прошлый сезон
    запросить было нельзя."""
    assert "season" in _query_params(schema["paths"]["/api/v1/standings/"]["get"])


@pytest.mark.parametrize(
    ("path", "allowed"),
    [
        ("/api/v1/matches/", {"cursor", "season", "round", "team", "status"}),
        ("/api/v1/matches/{id}/", set()),
        ("/api/v1/matches/live/", set()),
        ("/api/v1/matches/rounds/", {"season"}),
        # Фэнтези недели 5: прайс-лист читает четыре параметра и не пагинируется
        # (порядок выбирает клиент, а курсор требует одного устойчивого), расшифровка
        # очков — только чужую команду, остальные пути не читают ничего.
        ("/api/v1/fantasy/players/", {"position", "team", "max_price", "sort"}),
        ("/api/v1/fantasy/series/current/", set()),
        ("/api/v1/fantasy/my-team/", set()),
        ("/api/v1/fantasy/rounds/{round}/points/", {"team"}),
    ],
)
def test_operations_declare_only_parameters_they_read(
    schema: dict[str, Any], path: str, allowed: set[str]
) -> None:
    """`@extend_schema` на классе вьюсета раздавал фильтры списка всем его действиям.

    Клиент получал у `/live/` и `/rounds/` аргументы, которые молча ничего не делают.
    """
    assert _query_params(schema["paths"][path]["get"]) == allowed


def test_enum_of_match_status_is_closed(schema: dict[str, Any]) -> None:
    """Статус — перечисление, а не свободная строка: клиенту нужен типизированный фильтр."""
    status = next(
        p for p in schema["paths"]["/api/v1/matches/"]["get"]["parameters"] if p["name"] == "status"
    )

    assert status["schema"]["enum"], "фильтр по статусу остался нетипизированной строкой"


def test_blank_string_is_not_a_value_of_any_enum(schema: dict[str, Any]) -> None:
    """Пустая строка — это «значение неизвестно», а не член перечисления.

    `drf-spectacular` описывал такое поле объединением настоящего перечисления и
    служебного `BlankEnum` из одной пустой строки — состояния, которого в предметной
    области нет. Теперь неизвестное приходит как `null` (`BlankAsNullChoiceField`).
    """
    assert "BlankEnum" not in schema["components"]["schemas"]
    field_type = schema["components"]["schemas"]["Stadium"]["properties"]["field_type"]
    variants = {ref["$ref"].rsplit("/", 1)[-1] for ref in field_type["oneOf"]}

    assert variants == {"FieldTypeEnum", "NullEnum"}
    assert schema["components"]["schemas"]["NullEnum"] == {"type": "null"}


def test_error_shape_is_part_of_the_contract(schema: dict[str, Any]) -> None:
    """Ошибка, которую клиент обязан обработать, описана компонентом, а не устно.

    До недели 5 ошибочных ответов в схеме не было ни одного, и форму тела клиент знал
    только из чужой памяти. Теперь `ApiError` — такая же часть контракта, как успешный
    ответ: из него генерируется модель, а не разбор `Map` руками.
    """
    api_error = schema["components"]["schemas"]["ApiError"]

    assert set(api_error["properties"]) == {"code", "detail", "fields"}
    assert set(api_error["required"]) == {"code", "detail", "fields"}


def test_error_fields_are_nullable_in_the_declared_oas_version(schema: dict[str, Any]) -> None:
    """`fields` пуст у отказов, не относящихся к полям, — и это выражено средствами 3.1.

    Та же ловушка, что с `next`/`previous` у страницы: `nullable: true` в 3.1 молча
    игнорируется, и сгенерированный клиент считал бы поле обязательным объектом, падая на
    разборе штатного отказа вроде `round_locked`.
    """
    fields = schema["components"]["schemas"]["ApiError"]["properties"]["fields"]

    assert fields["type"] == ["object", "null"]
    assert "nullable" not in fields


@pytest.mark.parametrize(
    ("path", "code"),
    [
        ("/api/v1/matches/", "400"),
        ("/api/v1/matches/rounds/", "400"),
        ("/api/v1/standings/", "400"),
        ("/api/v1/fantasy/series/current/", "404"),
    ],
)
def test_operations_declare_the_error_they_can_return(
    schema: dict[str, Any], path: str, code: str
) -> None:
    """Отказ, который эндпоинт действительно отдаёт, объявлен у него в схеме.

    Объявляется ровно то, что происходит: список матчей отвечает 400 на нечисловой
    `?season=`, а серия — 404, пока ни одна не запущена. Приписывать 400 эндпоинту без
    параметров значило бы описать в контракте отказ, которого не бывает.
    """
    response = schema["paths"][path]["get"]["responses"][code]
    ref = response["content"]["application/json"]["schema"]["$ref"]

    assert ref.rsplit("/", 1)[-1] == "ApiError"


def test_match_status_enum_keeps_its_name(schema: dict[str, Any]) -> None:
    """Имя перечисления — часть контракта: по нему назван класс в Dart-клиенте.

    `drf-spectacular` выводит имя из имени поля, и появление статуса у тура серии и у самой
    серии развело три набора хешем — `StatusEnum` матча стал `Status6ddEnum`. Сборка
    приложения упала бы на переименованном классе, а схема при этом осталась бы валидной.
    Имена закреплены в `ENUM_NAME_OVERRIDES` (`config/schema.py`), и тест сторожит их.
    """
    schemas = schema["components"]["schemas"]

    assert "StatusEnum" in schemas, "перечисление статусов матча переименовалось"
    assert {"FantasyRoundStatusEnum", "FantasySeriesStatusEnum"} <= set(schemas)
    assert not [name for name in schemas if name.startswith("Status") and name != "StatusEnum"]
