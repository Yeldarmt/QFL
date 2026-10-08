from typing import Any

from django.contrib import admin, messages
from django.forms import ModelForm
from django.http import HttpRequest
from django.utils import timezone

from apps.providers.models import ReplaySettings
from apps.providers.replay_stand import ReplayStandError, schedule_round_2


@admin.register(ReplaySettings)
class ReplaySettingsAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    """Пульт закрытого теста: старт туров повтора и скорость времени.

    Правка вступает в силу на следующем проходе синхронизации, без рестарта. Смена
    множителя посреди матча не переписывает уже сыгранное время (см. `speed_history`).
    Назначенный старт тура 2 сразу заводит тур серии 2 (`schedule_round_2`).
    """

    list_display = ("__str__", "round_1_start", "round_2_start", "speed", "slot_gap_minutes")
    readonly_fields = ("speed_history",)

    def has_add_permission(self, request: HttpRequest) -> bool:
        # Строка одна: проигрыватель читает `first()`, и вторая молча не действовала бы.
        return super().has_add_permission(request) and not ReplaySettings.objects.exists()

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def save_model(
        self,
        request: HttpRequest,
        obj: ReplaySettings,
        form: ModelForm,  # type: ignore[type-arg]
        change: bool,
    ) -> None:
        before = form.initial.get("round_2_start") if change else None
        super().save_model(request, obj, form, change)
        if obj.round_2_start is None or obj.round_2_start == before:
            return
        try:
            scheduled = schedule_round_2()
        except ReplayStandError as error:
            self.message_user(request, f"Тур серии 2 не заведён: {error}", messages.WARNING)
            return
        if not scheduled:
            self.message_user(
                request,
                "Тур серии 2 заводить некуда: нет идущей серии с туром 2.",
                messages.WARNING,
            )
        for item in scheduled:
            plan = item.plan
            if plan.deadline_at is None:
                self.message_user(
                    request,
                    f"Серия «{item.series.name_ru}», тур 2 не заведён: {plan.skipped}",
                    messages.WARNING,
                )
            else:
                self.message_user(
                    request,
                    f"Серия «{item.series.name_ru}», тур 2: дедлайн "
                    f"{timezone.localtime(plan.deadline_at):%d.%m %H:%M}, матчей {plan.matches}",
                )
