"""Сериализаторы матчей.

Статусы и типы событий отдаются **кодами**, не подписями: подпись собирает клиент из ARB,
иначе русские `get_*_display()` попадут в казахский интерфейс (§6.1, §3.1).
"""

from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.catalog.serializers import PlayerShortSerializer, StadiumSerializer, TeamShortSerializer
from apps.matches import services
from apps.matches.models import Lineup, Match, MatchEvent


class MatchEventSerializer(serializers.ModelSerializer[MatchEvent]):
    """Событие матча.

    `is_voided` отдаётся клиенту намеренно: отменённое после VAR событие не удаляется,
    и приложение должно уметь показать, что гол отменён (§4.3).
    """

    class Meta:
        model = MatchEvent
        fields = (
            "id",
            "event_type",
            "minute",
            "half",
            "team",
            "player",
            "assist_player",
            "related_player",
            "is_voided",
        )


class LineupSlotSerializer(serializers.ModelSerializer[Lineup]):
    class Meta:
        model = Lineup
        fields = (
            "id",
            "team",
            "player",
            "jersey_number",
            "position",
            "field_position",
            "is_starter",
            "is_captain",
        )


class MatchListSerializer(serializers.ModelSerializer[Match]):
    """Матч в списке: всё для карточки §2.1 без вложенных составов."""

    home_team = TeamShortSerializer(read_only=True)
    away_team = TeamShortSerializer(read_only=True)
    is_live = serializers.BooleanField(read_only=True)

    class Meta:
        model = Match
        fields = (
            "id",
            "tournament",
            "season",
            "round",
            "stage_name",
            "home_team",
            "away_team",
            "kickoff_at",
            "is_schedule_tentative",
            "status",
            "is_live",
            "minute",
            "half",
            "live_phase",
            "home_score",
            "away_score",
            "home_penalty_score",
            "away_penalty_score",
            "attendance",
        )


class MatchDetailSerializer(serializers.ModelSerializer[Match]):
    """Экран матча §2.1: таймлайн событий, составы, стадион, посещаемость.

    `players` — справочник участников матча: события и заявки ссылаются на игрока
    идентификатором, а имя отдаётся один раз на игрока. Вложить имя в само событие значило
    бы прислать автора трёх голов трижды (на матч приходится порядка 17 событий при 14
    уникальных игроках и 44 заявках), а дозапрашивать имена поимённо — сорок запросов,
    ни один из которых не работает в офлайне (§3.4).
    """

    home_team = TeamShortSerializer(read_only=True)
    away_team = TeamShortSerializer(read_only=True)
    stadium = StadiumSerializer(read_only=True)
    events = MatchEventSerializer(many=True, read_only=True)
    lineups = LineupSlotSerializer(many=True, read_only=True)
    players = serializers.SerializerMethodField()
    is_live = serializers.BooleanField(read_only=True)

    @extend_schema_field(PlayerShortSerializer(many=True))
    def get_players(self, obj: Match) -> Any:
        return PlayerShortSerializer(services.match_participants(obj), many=True).data

    class Meta:
        model = Match
        fields = (
            "id",
            "tournament",
            "season",
            "round",
            "stage_name",
            "home_team",
            "away_team",
            "kickoff_at",
            "is_schedule_tentative",
            "status",
            "is_live",
            "minute",
            "half",
            "live_phase",
            "home_score",
            "away_score",
            "home_penalty_score",
            "away_penalty_score",
            "stadium",
            "attendance",
            "referee",
            "protocol_url",
            "ticket_url",
            "is_free_entry",
            "home_formation",
            "away_formation",
            "home_coach",
            "away_coach",
            "home_kit_color",
            "away_kit_color",
            "events",
            "lineups",
            "players",
        )


class RoundSerializer(serializers.Serializer[dict[str, object]]):
    """Тур: §2.1 требует список туров с текущим по умолчанию."""

    round = serializers.IntegerField()
    matches = serializers.IntegerField()
    first_kickoff_at = serializers.DateTimeField(allow_null=True)
    last_kickoff_at = serializers.DateTimeField(allow_null=True)
    finished = serializers.IntegerField()
    is_current = serializers.BooleanField()
