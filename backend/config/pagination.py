"""Курсорная пагинация проекта (§6.3).

DRF по умолчанию сортирует курсор по полю `created`, которого в моделях нет — у нас
`created_at` (`apps/models_base.py`). Без явной сортировки любой список падал с
`FieldError`; настройка недели 1 не проявляла этого, потому что эндпоинтов ещё не было.

Курсор требует устойчивого порядка, поэтому в сортировку всегда входит `pk`: без него
записи с одинаковым значением поля могут повторяться или пропадать между страницами.
"""

from typing import Any

from rest_framework.pagination import CursorPagination, LimitOffsetPagination


class NullAwareSchemaMixin:
    """Схема страницы, в которой `null` выражен средствами OpenAPI 3.1.

    DRF описывает `next`/`previous` ключевым словом `nullable: true` — это синтаксис
    OpenAPI 3.0. Схема проекта объявлена версией 3.1 (§6.1), где такого ключевого слова
    нет вовсе и оно молча игнорируется: генератор Dart-клиента видел бы обязательную
    строку, а последняя страница списка приходит с `"next": null` — то есть клиент падал
    бы на разборе штатного ответа. Тип-объединение из JSON Schema описывает то же самое
    так, как эту версию читают инструменты.
    """

    def get_paginated_response_schema(self, schema: dict[str, Any]) -> dict[str, Any]:
        response_schema: dict[str, Any] = super().get_paginated_response_schema(schema)  # type: ignore[misc]
        for field in ("next", "previous"):
            description = response_schema["properties"].get(field)
            if description is None:
                continue
            description.pop("nullable", None)
            description["type"] = ["string", "null"]
        return response_schema


class CreatedAtCursorPagination(NullAwareSchemaMixin, CursorPagination):
    """Дефолт: свежие записи первыми."""

    ordering = ("-created_at", "-pk")
    page_size = 20


class KickoffCursorPagination(NullAwareSchemaMixin, CursorPagination):
    """Матчи листаются по календарю, а не по времени записи в базу."""

    ordering = ("kickoff_at", "pk")
    page_size = 20


class StandingsLimitOffsetPagination(NullAwareSchemaMixin, LimitOffsetPagination):
    """Таблица лиги: смещение вместо курсора (§6.3 объявляет курсор для списков).

    Расхождение осознанное и вынужденное сразу с двух сторон. Технически курсор требует
    сортировки по полям модели, а строка таблицы лиги — агрегат («очки за серию») с местом,
    посчитанным оконной функцией; курсор по такому полю не строится. По существу же таблица
    с местами листается именно смещением: человек открывает её, чтобы увидеть, кто на
    сороковом месте, а не «следующих после этой строки».

    Верхняя граница страницы обязательна: без неё `?limit=100000` отдал бы общую лигу
    целиком одним ответом.

    Смещение не делает страницу дешевле: место считается оконной функцией по всем участникам
    лиги, и база пропускает строки уже после сортировки. Во что это упирается и когда —
    в докстроке `apps/fantasy/leagues.standings`.
    """

    default_limit = 20
    max_limit = 100
