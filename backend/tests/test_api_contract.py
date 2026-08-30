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
