"""Вьюхи справочника. Бизнес-логики здесь нет (§11) — выборка и сериализация."""

from django.db.models import Prefetch, QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.catalog.models import Player, Team
from apps.catalog.serializers import PlayerSerializer, TeamSerializer
from apps.models_base import localized_name_order
from apps.standings.models import PlayerSeasonStats
from apps.standings.serializers import PlayerWithSeasonStatsSerializer


class TeamViewSet(viewsets.ReadOnlyModelViewSet[Team]):
    queryset = Team.objects.select_related("stadium")
    serializer_class = TeamSerializer
    pagination_class = None  # 16 клубов — пагинация только мешает

    def get_queryset(self) -> QuerySet[Team]:
        # Сортировка по языку запроса: список на казахском, отсортированный по русскому
        # алфавиту, выглядит случайным.
        queryset = Team.objects.select_related("stadium").order_by(localized_name_order(), "pk")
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
    queryset = Player.objects.select_related("team")
    serializer_class = PlayerSerializer

    def get_serializer_class(self) -> type[PlayerSerializer]:
        """Карточка игрока (§2.3) отдаёт статистику сезона, список — нет.

        Статистика раньше подмешивалась в ответ прямо во вьюхе, мимо сериализатора: схема
        о ней не знала, и клиент, сгенерированный по контракту, её терял.
        """
        return PlayerWithSeasonStatsSerializer if self.action == "retrieve" else PlayerSerializer

    def get_queryset(self) -> QuerySet[Player]:
        queryset = Player.objects.select_related("team")
        if self.action == "retrieve":
            # Свежий сезон первым: порядок задаётся выборкой, а не сериализатором,
            # иначе он зависел бы от порядка вставки строк в таблицу.
            queryset = queryset.prefetch_related(
                Prefetch(
                    "season_stats",
                    queryset=PlayerSeasonStats.objects.order_by("-season"),
                )
            )
        return queryset
