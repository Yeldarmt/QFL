"""Вьюхи матчей. Логики нет (§11): фильтры, кеш и сериализация."""

from django.db.models import Q, QuerySet
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_page
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from apps.matches import services
from apps.matches.models import Match
from apps.matches.serializers import (
    MatchDetailSerializer,
    MatchListSerializer,
    RoundSerializer,
)
from config.exceptions import API_ERROR
from config.pagination import KickoffCursorPagination
from config.query_params import choice_param, int_param

# §6.3: кеш на 10 секунд именно для live — счёт меняется часто, а запросов много.
LIVE_CACHE_SEC = 10


# Параметры объявлены у `list`, а не у всего вьюсета: на классе они попадали и в
# `/matches/{id}/`, и в `/matches/live/`, и в `/matches/rounds/`, которые их не читают.
# Сгенерированный из схемы клиент получал аргументы, молча не делающие ничего.
@extend_schema_view(
    list=extend_schema(
        parameters=[
            OpenApiParameter("season", int, description="Сезон, по умолчанию текущий"),
            OpenApiParameter("round", int, description="Номер тура"),
            OpenApiParameter("team", int, description="Клуб (домашний или гостевой)"),
            OpenApiParameter(
                "status",
                str,
                description="Статус матча",
                enum=Match.Status.values,
            ),
        ],
        # Нечисловой `?season=` — ошибка клиента, а не наша авария
        # (`config/query_params.py`). Форма ошибки общая на весь API — значит и
        # в контракте она общая.
        responses={200: MatchListSerializer(many=True), 400: API_ERROR},
    )
)
class MatchViewSet(viewsets.ReadOnlyModelViewSet[Match]):
    # Модель объявлена атрибутом, а не только в `get_queryset()`: генерация схемы не
    # должна зависеть от доступной БД. `get_queryset()` подставляет текущий сезон и
    # потому ходит в базу — без этого атрибута `drf-spectacular` не выводил тип
    # параметра пути и выдавал разную схему в CI и на машине разработчика.
    queryset = Match.objects.select_related("home_team", "away_team", "stadium")
    pagination_class = KickoffCursorPagination

    def get_serializer_class(self) -> type[MatchListSerializer] | type[MatchDetailSerializer]:
        return MatchDetailSerializer if self.action == "retrieve" else MatchListSerializer

    def get_queryset(self) -> QuerySet[Match]:
        queryset = Match.objects.select_related("home_team", "away_team", "stadium").order_by(
            "kickoff_at", "pk"
        )
        if self.action == "retrieve":
            queryset = queryset.prefetch_related("events", "lineups")

        params = self.request.query_params
        # Схема обещает «по умолчанию текущий сезон» — код обязан это делать, иначе
        # сгенерированный из неё клиент получит не то, что описано в контракте.
        season = int_param(params, "season")
        if season is None and self.action == "list":
            season = services.current_season()
        if season is not None:
            queryset = queryset.filter(season=season)
        if (round_number := int_param(params, "round")) is not None:
            queryset = queryset.filter(round=round_number)
        if (team := int_param(params, "team")) is not None:
            queryset = queryset.filter(Q(home_team_id=team) | Q(away_team_id=team))
        if status := choice_param(params, "status", Match.Status.values):
            queryset = queryset.filter(status=status)
        return queryset

    @extend_schema(responses=MatchListSerializer(many=True))
    @method_decorator(cache_page(LIVE_CACHE_SEC))
    @action(detail=False, methods=["get"], pagination_class=None)
    def live(self, request: Request) -> Response:
        """Идущие матчи (§2.1: закреплены сверху). Кеш 10 секунд по §6.3."""
        matches = services.live_matches().select_related("home_team", "away_team", "stadium")
        return Response(MatchListSerializer(matches, many=True).data)

    @extend_schema(
        parameters=[OpenApiParameter("season", int, description="Сезон, по умолчанию текущий")],
        responses={200: RoundSerializer(many=True), 400: API_ERROR},
    )
    @action(detail=False, methods=["get"], pagination_class=None)
    def rounds(self, request: Request) -> Response:
        """Список туров (§2.1: по умолчанию текущий). Логика — в `services.py` (§11)."""
        season = int_param(request.query_params, "season") or services.current_season()
        rows = services.rounds_summary(season)
        # Стабы DRF не описывают, что `many=True` подменяет сериализатор на ListSerializer.
        return Response(RoundSerializer(instance=rows, many=True).data)  # type: ignore[arg-type]
