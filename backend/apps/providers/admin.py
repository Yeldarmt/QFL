from typing import Any

from django.contrib import admin
from django.http import HttpRequest

from apps.providers.models import ReplaySettings


@admin.register(ReplaySettings)
class ReplaySettingsAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    """Пульт закрытого теста: старт туров повтора и скорость времени.

    Правка вступает в силу на следующем проходе синхронизации, без рестарта. Смена
    множителя посреди матча не переписывает уже сыгранное время (см. `speed_history`).
    """

    list_display = ("__str__", "round_1_start", "round_2_start", "speed", "slot_gap_minutes")
    readonly_fields = ("speed_history",)

    def has_add_permission(self, request: HttpRequest) -> bool:
        # Строка одна: проигрыватель читает `first()`, и вторая молча не действовала бы.
        return super().has_add_permission(request) and not ReplaySettings.objects.exists()

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False
