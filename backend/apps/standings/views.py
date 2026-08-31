"""Вьюха таблицы. Логики нет (§11) — выборка и сериализация."""

from django.db.models import QuerySet
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import viewsets

from apps.matches import services
from apps.standings.models import Standing
from apps.standings.serializers import StandingSerializer
from config.exceptions import API_ERROR
from config.query_params import int_param


# Параметр читался вьюхой, но в схеме объявлен не был: клиент, сгенерированный по
# контракту, не мог запросить прошлый сезон — расхождение того же рода, что схема
# обещает поведение, которого нет в коде.
@extend_schema_view(
    list=extend_schema(
        parameters=[OpenApiParameter("season", int, description="Сезон, по умолчанию текущий")],
        responses={200: StandingSerializer(many=True), 400: API_ERROR},
    )
)
class StandingViewSet(viewsets.ReadOnlyModelViewSet[Standing]):
    # Модель объявлена атрибутом, а не только в `get_queryset()`: генерация схемы не
    # должна зависеть от доступной БД. `get_queryset()` подставляет текущий сезон и
    # потому ходит в базу — без этого атрибута `drf-spectacular` не выводил тип
    # параметра пути и выдавал разную схему в CI и на машине разработчика.
    queryset = Standing.objects.select_related("team")
    serializer_class = StandingSerializer
    pagination_class = None  # 16 строк: пагинация только мешает клиенту

    def get_queryset(self) -> QuerySet[Standing]:
        queryset = Standing.objects.select_related("team").order_by("position")
        # Сезон определяется по календарю матчей, а не по таблице: задачи ingest идут
        # независимо, и на границе сезона таблица иначе показывала бы прошлый сезон (§11).
        season = int_param(self.request.query_params, "season") or services.current_season()
        if season is not None:
            queryset = queryset.filter(season=season)
        return queryset
