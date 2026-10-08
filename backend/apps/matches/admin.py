"""Админка матчей: отмена события по VAR (§4.3).

Матчи, заявки и события наполняет ingest, и ручная правка их полей была бы затёрта
следующей синхронизацией молча (см. докстроку `apps/catalog/admin.py`). Поэтому выведены
только события, и правится в них ровно то, чего источник не пишет: флаг отмены и причина.
Логика — в `apps/matches/var.py`, админка только зовёт её и пересказывает результат.
"""

from typing import Any

from django import forms
from django.contrib import admin, messages
from django.db.models import QuerySet
from django.forms import ModelForm
from django.http import HttpRequest

from apps.matches.models import MatchEvent
from apps.matches.var import VarOutcome, restore_event, void_event

SOURCE_FIELDS = (
    "match",
    "team",
    "player",
    "event_type",
    "minute",
    "half",
    "assist_player",
    "related_player",
    "source_player_number",
    "source_player_name",
    "source_assist_number",
    "source_assist_name",
)


class MatchEventForm(forms.ModelForm):  # type: ignore[type-arg]
    class Meta:
        model = MatchEvent
        fields = ("is_voided", "voided_reason")

    def clean(self) -> dict[str, Any]:
        cleaned: dict[str, Any] = super().clean() or {}
        if cleaned.get("is_voided") and not (cleaned.get("voided_reason") or "").strip():
            self.add_error("voided_reason", "Укажите причину отмены — её увидит пользователь.")
        return cleaned


# Параметр типа у `ModelAdmin` опущен по той же причине, что и в админке фэнтези: в рантайме
# класс не параметризуется, `ModelAdmin[Model]` — синтаксис django-stubs.
@admin.register(MatchEvent)
class MatchEventAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    """События матча: поля источника заперты, отмена по VAR — флагом с причиной.

    Отмена ставится правкой события, а снимается и правкой, и действием над списком. Ни
    добавить, ни удалить событие нельзя: их заводит ingest, а удалённое вернулось бы
    следующим же проходом — отменённое остаётся в ленте зачёркнутым (§4.3).
    """

    form = MatchEventForm
    list_display = ("match", "minute", "event_type", "player", "team", "is_voided")
    list_filter = ("is_voided", "event_type", "match__round")
    search_fields = ("player__last_name", "player__name_kk", "source_player_name")
    list_select_related = ("match", "player", "team")
    readonly_fields = SOURCE_FIELDS
    fields = (*SOURCE_FIELDS, "is_voided", "voided_reason")
    actions = ("restore_events",)

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def save_model(
        self,
        request: HttpRequest,
        obj: MatchEvent,
        form: ModelForm,  # type: ignore[type-arg]
        change: bool,
    ) -> None:
        # Запись идёт через сервис, а не `super().save_model`: флаг без пересчёта оставил бы
        # очки старыми до следующего тика расписания.
        if obj.is_voided:
            self._report(request, void_event(obj, obj.voided_reason), "Отмена по VAR записана")
        else:
            self._report(request, restore_event(obj), "Отмена снята")

    @admin.action(description="Снять отмену по VAR", permissions=("change",))
    def restore_events(self, request: HttpRequest, queryset: QuerySet[MatchEvent]) -> None:
        for event in queryset.filter(is_voided=True):
            self._report(request, restore_event(event), f"Отмена снята: {event}")

    def _report(self, request: HttpRequest, outcome: VarOutcome, done: str) -> None:
        if not outcome.changed:
            self.message_user(request, "Без изменений.")
            return
        self.message_user(
            request,
            f"{done}. Пересчитано туров: {len(outcome.recalculated)}, "
            f"очки изменились у команд: {outcome.teams_changed}.",
        )
        if outcome.frozen:
            self.message_user(
                request,
                "Очки тура зафиксированы — правьте корректировкой: "
                + ", ".join(str(r) for r in outcome.frozen)
                + ".",
                level=messages.WARNING,
            )
