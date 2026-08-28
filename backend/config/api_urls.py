"""Корень `/api/v1/` (§6.3). Ломающее изменение контракта — это `/api/v2`, не правка v1."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.catalog.views import PlayerViewSet, TeamViewSet
from apps.matches.views import MatchViewSet
from apps.standings.views import StandingViewSet
from config.api_views import ConfigView

router = DefaultRouter()
router.register("matches", MatchViewSet, basename="match")
router.register("standings", StandingViewSet, basename="standing")
router.register("teams", TeamViewSet, basename="team")
router.register("players", PlayerViewSet, basename="player")

urlpatterns = [
    path("config/", ConfigView.as_view(), name="config"),
    path("", include(router.urls)),
]
