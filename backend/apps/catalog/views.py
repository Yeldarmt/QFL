"""Вьюхи справочника. Бизнес-логики здесь нет (§11) — выборка и сериализация."""

from typing import Any

from django.db.models import QuerySet
from django.utils.translation import get_language
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.catalog.models import Player, Team
from apps.catalog.serializers import PlayerSerializer, TeamSerializer
from apps.standings.serializers import PlayerSeasonStatsSerializer

NAME_FIELDS = {"kk": "name_kk", "ru": "name_ru", "en": "name_en"}


def _name_field() -> str:
    """Поле названия для сортировки — по языку запроса, с фолбэком на русский."""
    return NAME_FIELDS.get(get_language() or "kk", "name_ru")


class TeamViewSet(viewsets.ReadOnlyModelViewSet[Team]):
    serializer_class = TeamSerializer
    pagination_class = None  # 16 клубов — пагинация только мешает

    def get_queryset(self) -> QuerySet[Team]:
        # Сортировка по языку запроса: список на казахском, отсортированный по русскому
        # алфавиту, выглядит случайным.
        queryset = Team.objects.select_related("stadium").order_by(_name_field(), "pk")
        if self.action == "list":
            queryset = queryset.filter(is_active=True)
        return queryset

    @extend_schema(responses=PlayerSerializer(many=True))
    @action(detail=True, methods=["get"])
    def squad(self, request: Request, pk: str | None = None) -> Response:
        """Состав клуба (§2.3)."""
        team = self.get_object()
        players = (
            Player.objects.filter(team=team, is_active=True)
            .select_related("team")
            .order_by("position", "jersey_number")
        )
        return Response(PlayerSerializer(players, many=True).data)


class PlayerViewSet(viewsets.ReadOnlyModelViewSet[Player]):
    serializer_class = PlayerSerializer

    def get_queryset(self) -> QuerySet[Player]:
        return Player.objects.select_related("team")

    def retrieve(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        """Карточка игрока: профиль плюс статистика сезона (§2.3)."""
        player = self.get_object()
        data = dict(self.get_serializer(player).data)
        data["season_stats"] = PlayerSeasonStatsSerializer(
            player.season_stats.order_by("-season"), many=True
        ).data
        return Response(data)
