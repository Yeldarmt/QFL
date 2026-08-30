"""Админка фэнтези: правила начисления и цены игроков (§4.2, §4.1).

Первая админка в проекте, и заведена она не для удобства: §11 требует, чтобы правила
начисления менялись администратором **без релиза**, а §4.1 — чтобы цены выставлялись
вручную. Без этих двух экранов оба требования выполнить нечем.

Модели серии, туров и составов зарегистрированы для чтения и разбора спорных случаев:
на неделе 4 их наполняет код, а не человек.
"""

from typing import Any, ClassVar

from django.contrib import admin
from django.db.models import QuerySet
from django.http import HttpRequest

from apps.fantasy.models import (
    FantasyLeague,
    FantasyLeagueEntry,
    FantasyPointsEntry,
    FantasyRound,
    FantasyRoundMatch,
    FantasyRoundScore,
    FantasySeries,
    FantasySquad,
    FantasyTeam,
    FantasyTransfer,
    PlayerPrice,
    ScoringRules,
)


# Классы админки Django в рантайме не параметризуются: `ModelAdmin[Model]` — синтаксис
# django-stubs, существующий только для проверки типов, и в базовом классе он падает с
# `TypeError`. Поэтому модель указывается атрибутом, а параметр типа опускается.
class FantasyRoundInline(admin.TabularInline):  # type: ignore[type-arg]
    model = FantasyRound
    extra = 0
    fields = ("round", "deadline_at", "status")


@admin.register(FantasySeries)
class FantasySeriesAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("name_ru", "season", "start_round", "end_round", "status")
    list_filter = ("season", "status")
    search_fields = ("name_kk", "name_ru", "name_en")
    inlines: ClassVar[list[Any]] = [FantasyRoundInline]


@admin.register(ScoringRules)
class ScoringRulesAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    """Правки коэффициентов идут отсюда и вступают в силу без релиза (§11).

    Набор проверяется валидатором на сохранении (`ScoringRules.clean`): поле хранит
    JSON, и опечатка вида `"gk"` вместо `"GK"` иначе тихо изменила бы очки.
    """

    list_display = ("series", "updated_at")
    raw_id_fields = ("series",)


@admin.register(PlayerPrice)
class PlayerPriceAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    """Цены и фэнтези-позиции на старте серии выставляет администратор (§4.1).

    Позиция правится здесь же и списком: она заморожена на серию, и когда справочник
    ошибается в амплуа игрока, единственное место, где это чинится, — этот экран.
    """

    list_display = ("player", "series", "position", "price")
    list_filter = ("series", "position")
    list_editable = ("position", "price")
    search_fields = ("player__last_name", "player__first_name")
    raw_id_fields = ("player", "series")

    def get_queryset(self, request: HttpRequest) -> QuerySet[PlayerPrice]:
        return super().get_queryset(request).select_related("player", "series")


@admin.register(FantasyRoundMatch)
class FantasyRoundMatchAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    """Перепривязка матча к туру серии.

    Экран нужен именно администратору: перенесённый матч по умолчанию попадает в тур со
    своим календарным номером, и решение «этот матч приносит очки в туре 26» принимает
    человек, а не код (решение kickoff этапа 1).
    """

    list_display = ("round", "match")
    list_filter = ("round__series",)
    raw_id_fields = ("round", "match")


class ReadOnlyAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    """Только чтение: эти таблицы наполняет движок, и правка руками их рассогласует.

    Ручная корректировка очков (§4.3) появится отдельным экраном с обязательным
    комментарием и логом — она не то же самое, что правка строки в таблице.
    """

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False


@admin.register(FantasyTeam)
class FantasyTeamAdmin(ReadOnlyAdmin):
    list_display = ("name", "user", "series", "budget_left", "free_transfers")
    list_filter = ("series",)


@admin.register(FantasySquad)
class FantasySquadAdmin(ReadOnlyAdmin):
    list_display = ("team", "round", "player", "is_starter", "is_captain")
    list_filter = ("round",)


@admin.register(FantasyPointsEntry)
class FantasyPointsEntryAdmin(ReadOnlyAdmin):
    """Расшифровка начислений — то, чем разбирается спорный случай (§4.3)."""

    list_display = ("team", "round", "player", "rule_code", "points", "event")
    list_filter = ("round", "rule_code")


@admin.register(FantasyRoundScore)
class FantasyRoundScoreAdmin(ReadOnlyAdmin):
    list_display = ("team", "round", "points", "transfer_cost", "total", "rank")
    list_filter = ("round",)


@admin.register(FantasyTransfer)
class FantasyTransferAdmin(ReadOnlyAdmin):
    list_display = ("team", "round", "player_out", "player_in", "cost")
    list_filter = ("round",)


@admin.register(FantasyLeague)
class FantasyLeagueAdmin(ReadOnlyAdmin):
    list_display = ("name", "kind", "series", "owner")
    list_filter = ("series", "kind")


@admin.register(FantasyLeagueEntry)
class FantasyLeagueEntryAdmin(ReadOnlyAdmin):
    list_display = ("league", "team", "joined_at")
    list_filter = ("league",)
