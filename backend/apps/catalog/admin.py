"""Админка справочника: готовность игрока.

Заведена по той же причине, что и админка фэнтези, — требованием, а не удобством: травму и
срок дисквалификации ставит человек, потому что источник КФФ первого не отдаёт вовсе, а у
второго знает только факт удаления, но не решение КДК (решение kickoff этапа 4 недели 8).

Сам справочник (клубы, игроки, стадионы) сюда не выведен намеренно: его наполняет ingest, и
ручная правка разошлась бы со следующей синхронизацией молча. Исключение — цвета формы клуба
ниже: ingest их не пишет вовсе, и без админки их было бы негде поправить (§4.1).
"""

from typing import Any

from django.contrib import admin
from django.db.models import QuerySet
from django.http import HttpRequest

from apps.catalog.models import PlayerAvailability, Team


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


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    """Клуб — только ради формы: цветов и картинки (§4.1).

    Единственная часть справочника, которую человек вправе править: источник цвет формы не
    отдаёт, `setup_team_kits` даёт лишь заготовку из протоколов, а ingest сюда не заглядывает
    (`catalog/models.py`, `kit_primary_color`). Всё остальное показано и заперто — клуб на
    экране правки нужен, чтобы понять, какому клубу красишь футболку, но правка названия или
    логотипа была бы затёрта следующей синхронизацией молча, ровно как предупреждает докстрока
    модуля.

    Клубы не создаются и не удаляются руками по той же причине: их заводит ingest по
    идентификатору источника (§5.3), а клуб, созданный в обход, остался бы без `external_ids`
    и следующая синхронизация завела бы его второй раз.
    """

    list_display = ("name_ru", "name_kk", "kit_primary_color", "kit_secondary_color")
    search_fields = ("name_ru", "name_kk", "name_en", "short_name")
    readonly_fields = ("name_ru", "name_kk", "primary_color", "secondary_color")
    fields = (
        ("name_ru", "name_kk"),
        ("kit_primary_color", "kit_secondary_color"),
        # Ссылка на картинку формы правится здесь по той же причине, что и цвета: источник её
        # не отдаёт, ingest в поле не заглядывает, а менять форму приходится без релиза —
        # клуб перешивает комплект посреди сезона чаще, чем мы выпускаем версию.
        "kit_image_url",
        ("primary_color", "secondary_color"),
    )

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def get_queryset(self, request: HttpRequest) -> QuerySet[Team]:
        return super().get_queryset(request).order_by("name_ru")
