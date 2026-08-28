"""Вьюха таблицы. Логики нет (§11) — выборка и сериализация."""

from django.db.models import QuerySet
from rest_framework import viewsets

from apps.matches import services
from apps.standings.models import Standing
from apps.standings.serializers import StandingSerializer


class StandingViewSet(viewsets.ReadOnlyModelViewSet[Standing]):
    serializer_class = StandingSerializer
    pagination_class = None  # 16 строк: пагинация только мешает клиенту

    def get_queryset(self) -> QuerySet[Standing]:
        queryset = Standing.objects.select_related("team").order_by("position")
        requested = self.request.query_params.get("season")
        # Сезон определяется по календарю матчей, а не по таблице: задачи ingest идут
        # независимо, и на границе сезона таблица иначе показывала бы прошлый сезон (§11).
        season = int(requested) if requested else services.current_season()
        if season is not None:
            queryset = queryset.filter(season=season)
        return queryset
