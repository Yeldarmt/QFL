"""`/config/` — то, что клиент обязан получить с бэкенда, а не зашивать у себя.

§2.2 требует, чтобы цветовые зоны таблицы настраивались на бэкенде; §7 — force-update
по минимальной версии клиента; §5.2 — возможность отключить показ логотипов клубов
перед публикацией в сторах без релиза приложения.
"""

from django.conf import settings
from django.db.models import QuerySet
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, views
from rest_framework.request import Request
from rest_framework.response import Response

from apps.catalog.models import Tournament
from apps.catalog.serializers import TournamentSerializer
from apps.matches import services
from apps.standings.models import StandingZone
from apps.standings.serializers import StandingZoneSerializer


class ConfigView(views.APIView):
    @extend_schema(
        responses=inline_serializer(
            name="Config",
            fields={
                "min_app_version": serializers.CharField(),
                "club_logos_enabled": serializers.BooleanField(),
                "languages": serializers.ListField(child=serializers.CharField()),
                "default_language": serializers.CharField(),
                "timezone": serializers.CharField(),
                "tournament": TournamentSerializer(allow_null=True),
                "current_season": serializers.IntegerField(allow_null=True),
                "current_round": serializers.IntegerField(allow_null=True),
                "rounds_total": serializers.IntegerField(allow_null=True),
                "standing_zones": StandingZoneSerializer(many=True),
            },
        )
    )
    def get(self, request: Request) -> Response:
        season = services.current_season()
        tournament = Tournament.objects.filter(is_active=True).order_by("pk").first()
        return Response(
            {
                "min_app_version": settings.QFL_MIN_APP_VERSION,
                # Логотипы клубов гасятся флагом: файлы мы не храним, но их показ —
                # предмет договорённости с КФФ (§5.2).
                "club_logos_enabled": settings.QFL_CLUB_LOGOS_ENABLED,
                "languages": [code for code, _ in settings.LANGUAGES],
                "default_language": settings.LANGUAGE_CODE,
                "timezone": settings.TIME_ZONE,
                # Название лиги клиенту больше негде взять: §3.1 требует казахский
                # интерфейс, а турнир до этого нигде не сериализовался.
                "tournament": TournamentSerializer(tournament).data if tournament else None,
                "current_season": season,
                "current_round": services.current_round(season),
                "rounds_total": services.rounds_total(season),
                "standing_zones": StandingZoneSerializer(
                    self._zones(season),
                    many=True,
                ).data,
            }
        )

    def _zones(self, season: int | None) -> QuerySet[StandingZone]:
        if season is None:
            return StandingZone.objects.none()
        return StandingZone.objects.filter(season=season).order_by("position_from")
