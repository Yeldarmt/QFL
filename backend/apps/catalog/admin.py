"""Админка справочника: готовность игрока.

Заведена по той же причине, что и админка фэнтези, — требованием, а не удобством: травму и
срок дисквалификации ставит человек, потому что источник КФФ первого не отдаёт вовсе, а у
второго знает только факт удаления, но не решение КДК (решение kickoff этапа 4 недели 8).

Сам справочник (клубы, игроки, стадионы) сюда не выведен намеренно: его наполняет ingest, и
ручная правка разошлась бы со следующей синхронизацией молча.
"""

from django.contrib import admin

from apps.catalog.models import PlayerAvailability


# Параметр типа у `ModelAdmin` опущен по той же причине, что и в админке фэнтези: в рантайме
# класс не параметризуется, `ModelAdmin[Model]` — синтаксис django-stubs.
@admin.register(PlayerAvailability)
class PlayerAvailabilityAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("player", "manual_status", "manual_until", "source_status", "source_synced_at")
    list_filter = ("manual_status", "source_status")
    search_fields = ("player__first_name", "player__last_name", "player__name_kk")
    # Игрок выбирается обычным списком: автодополнение потребовало бы админки самого
    # справочника, а её здесь нет намеренно (см. докстроку модуля). Игроков в лиге сотни —
    # список такого размера выпадающий виджет держит.
    # Поля источника видны, но не правятся: их пишет синхронизация, и ручная правка была бы
    # затёрта следующим же приёмом данных — а на витрине выглядела бы как сведения источника.
    readonly_fields = ("source_status", "source_note", "source_synced_at")
    fields = (
        "player",
        ("manual_status", "manual_until"),
        "manual_note",
        ("source_status", "source_note", "source_synced_at"),
    )
