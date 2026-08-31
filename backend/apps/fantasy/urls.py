"""Пути фэнтези внутри `/api/v1/fantasy/` (§6.3)."""

from django.urls import path

from apps.fantasy.views import SeriesCurrentView

urlpatterns = [
    path("series/current/", SeriesCurrentView.as_view(), name="fantasy-series-current"),
]
