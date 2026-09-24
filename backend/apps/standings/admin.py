"""Админка таблицы.

Пока здесь одна модель — шкала сложности соперника. Её критерий приёмки говорит буквально
«администратор поменял пороги», и без страницы в админке это означало бы поход в shell.
Цветовые зоны таблицы своей страницы не получили ещё с недели 2; исправлять это здесь —
менять чужой экран под предлогом соседней задачи, поэтому зоны остаются как были.
"""

from django.contrib import admin

from apps.standings.models import FixtureDifficultyLevel


@admin.register(FixtureDifficultyLevel)
class FixtureDifficultyLevelAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("level", "season", "position_from", "position_to", "color", "name_ru")
    list_filter = ("season", "tournament")
    ordering = ("-season", "level")
