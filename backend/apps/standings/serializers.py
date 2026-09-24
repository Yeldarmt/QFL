"""Сериализаторы таблицы и статистики игрока."""

from rest_framework import serializers

from apps.catalog.models import Player
from apps.catalog.serializers import PlayerSerializer, TeamShortSerializer
from apps.standings.models import (
    FixtureDifficultyLevel,
    PlayerSeasonStats,
    Standing,
    StandingZone,
)


class StandingSerializer(serializers.ModelSerializer[Standing]):
    """Строка таблицы §2.2: М, В, Н, П, МЗ, МП, РМ, О плюс форма и зона.

    `zone` — код зоны; цвет и подпись клиент берёт из `/config/`, чтобы зоны менялись
    без релиза приложения (§2.2).
    """

    team = TeamShortSerializer(read_only=True)

    class Meta:
        model = Standing
        fields = (
            "id",
            "team",
            "season",
            "position",
            "position_change",
            "played",
            "wins",
            "draws",
            "losses",
            "goals_for",
            "goals_against",
            "goal_difference",
            "points",
            "form",
            "zone",
            "total_yellow_cards",
            "total_red_cards",
        )


class StandingZoneSerializer(serializers.ModelSerializer[StandingZone]):
    name = serializers.CharField(read_only=True)

    class Meta:
        model = StandingZone
        fields = (
            "code",
            "name",
            "name_kk",
            "name_ru",
            "name_en",
            "color",
            "position_from",
            "position_to",
        )


class FixtureDifficultyLevelSerializer(serializers.ModelSerializer[FixtureDifficultyLevel]):
    """Уровень шкалы сложности: число, цвет и подпись — то, чем клиент красит плашку.

    Диапазона мест в ответе нет намеренно: место в уровень переводит бэкенд (`difficulty.py`),
    и клиент, получивший пороги, мог бы посчитать сложность вторым способом — ровно то, от
    чего этап и уходил, сводя три экрана к одному источнику. Подпись отдаётся тремя языками,
    как везде: смена языка в офлайне иначе покажет старое слово (§3.4).
    """

    name = serializers.CharField(read_only=True)

    class Meta:
        model = FixtureDifficultyLevel
        fields = ("level", "name", "name_kk", "name_ru", "name_en", "color")


class PlayerSeasonStatsSerializer(serializers.ModelSerializer[PlayerSeasonStats]):
    """Статистика сезона для карточки игрока (§2.3).

    Минуты выведены из замен — источник их не отдаёт (docs/data-audit.md, поле 3).
    """

    class Meta:
        model = PlayerSeasonStats
        fields = (
            "season",
            "appearances",
            "starts",
            "minutes_played",
            "goals",
            "assists",
            "penalties_scored",
            "yellow_cards",
            "red_cards",
            "clean_sheets",
            "goals_conceded",
            "computed_at",
        )


class PlayerWithSeasonStatsSerializer(PlayerSerializer):
    """Карточка игрока §2.3: профиль плюс статистика сезона.

    Живёт здесь, а не рядом с `PlayerSerializer`: справочник о таблице ничего не знает,
    и обратный импорт замкнул бы приложения кольцом. Раньше статистику подмешивала вьюха
    руками, поэтому её не было ни в схеме, ни, значит, в сгенерированном клиенте —
    карточка игрока молча теряла бы то, ради чего её открывают.
    """

    season_stats = PlayerSeasonStatsSerializer(many=True, read_only=True)

    class Meta(PlayerSerializer.Meta):
        model = Player
        fields = (*PlayerSerializer.Meta.fields, "season_stats")
