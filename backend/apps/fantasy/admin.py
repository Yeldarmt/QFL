"""Админка фэнтези: правила начисления и цены игроков (§4.2, §4.1).

Первая админка в проекте, и заведена она не для удобства: §11 требует, чтобы правила
начисления менялись администратором **без релиза**, а §4.1 — чтобы цены выставлялись
вручную. Без этих двух экранов оба требования выполнить нечем.

Модели серии, туров и составов зарегистрированы для чтения и разбора спорных случаев:
их наполняет код, а не человек. Единственное исключение — ручная корректировка очков
(§4.3): её человек как раз вносит, и экран для неё устроен так, чтобы след правки нельзя
было ни потерять, ни переписать.
"""

from typing import Any, ClassVar

from django.contrib import admin
from django.db import transaction
from django.db.models import QuerySet
from django.forms import ModelForm
from django.http import HttpRequest
from django.utils import timezone

from apps.fantasy.models import (
    FantasyLeague,
    FantasyLeagueEntry,
    FantasyLevel,
    FantasyPhase,
    FantasyPointsAdjustment,
    FantasyPointsEntry,
    FantasyRound,
    FantasyRoundFan,
    FantasyRoundMatch,
    FantasyRoundScore,
    FantasySeries,
    FantasySquad,
    FantasyTeam,
    FantasyTransfer,
    PlayerPrice,
    ScoringRules,
)
from apps.fantasy.recalculation import SETTLED_STATUSES, apply_adjustments, recalculate_round
from apps.fantasy.tasks import recalculate_round_points


# Классы админки Django в рантайме не параметризуются: `ModelAdmin[Model]` — синтаксис
# django-stubs, существующий только для проверки типов, и в базовом классе он падает с
# `TypeError`. Поэтому модель указывается атрибутом, а параметр типа опускается.
class FantasyRoundInline(admin.TabularInline):  # type: ignore[type-arg]
    model = FantasyRound
    extra = 0
    fields = ("round", "deadline_at", "status")
    show_change_link = True


@admin.register(FantasySeries)
class FantasySeriesAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("name_ru", "season", "start_round", "end_round", "status")
    list_filter = ("season", "status")
    search_fields = ("name_kk", "name_ru", "name_en")
    inlines: ClassVar[list[Any]] = [FantasyRoundInline]


@admin.register(ScoringRules)
class ScoringRulesAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    """Правки коэффициентов идут отсюда и вступают в силу без релиза (§11).

    Набор проверяется валидатором на сохранении (`ScoringRules.clean`): поле хранит
    JSON, и опечатка вида `"gk"` вместо `"GK"` иначе тихо изменила бы очки.
    """

    list_display = ("series", "updated_at")
    raw_id_fields = ("series",)


@admin.register(PlayerPrice)
class PlayerPriceAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    """Цены, фэнтези-позиции и клубы на старте серии выставляет администратор (§4.1).

    Позиция правится здесь же и списком: она заморожена на серию, и когда справочник
    ошибается в амплуа игрока, единственное место, где это чинится, — этот экран.

    Клуб — такой же снимок, и он на экране по той же причине, плюс одна своя: заполняется он
    сам, из справочника, но на нём стоит лимит «не больше трёх из одного клуба» (§4.1). Игрок,
    перешедший в другой клуб КПЛ посреди серии, остаётся здесь в прежнем — и решение, менять
    ли снимок (то есть переписывать ли лимит уже собранным составам), принимает человек.
    """

    list_display = ("player", "series", "position", "club", "price")
    list_filter = ("series", "position", "club")
    list_editable = ("position", "price")
    search_fields = ("player__last_name", "player__first_name")
    raw_id_fields = ("player", "series", "club")

    def get_queryset(self, request: HttpRequest) -> QuerySet[PlayerPrice]:
        return super().get_queryset(request).select_related("player", "series", "club")


@admin.register(FantasyRound)
class FantasyRoundAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    """Фиксация очков тура — единственный переход статуса, который делает человек (§4.3).

    Остальные (`live`, `provisional`) пересчёт выводит из состояния матчей сам. `final`
    вывести из данных нельзя в принципе: он означает не «матчи кончились», а «мы больше не
    ждём правок от источника», и ТЗ отводит на это ожидание примерно сутки.

    После фиксации пересчёт тур не трогает: поздняя правка протокола не перепишет очки,
    на которых уже построена таблица лиги.
    """

    list_display = ("series", "round", "deadline_at", "status")
    list_filter = ("series", "status")
    actions = ("recalculate_rounds", "finalize_rounds")

    @admin.action(description="Пересчитать очки тура", permissions=("change",))
    def recalculate_rounds(self, request: HttpRequest, queryset: QuerySet[FantasyRound]) -> None:
        """Внеочередной пересчёт — то, чем администратор пользуется после правки протокола.

        Регулярная задача и так ходит по незафиксированным турам, но отметив событие
        отменённым, человек хочет увидеть результат сразу, а не через пять минут.
        """
        queued = [fantasy_round.pk for fantasy_round in queryset]
        for round_id in queued:
            recalculate_round_points.delay(round_id)
        self.message_user(request, f"Поставлено в очередь пересчётов: {len(queued)}.")

    @admin.action(
        description="Пересчитать и зафиксировать очки тура (final)", permissions=("change",)
    )
    def finalize_rounds(self, request: HttpRequest, queryset: QuerySet[FantasyRound]) -> None:
        """Фиксация всегда идёт поверх свежего пересчёта, и в одной транзакции с ним.

        Отдельной кнопкой она была ловушкой: `recalculate_rounds` рядом ставит пересчёт в
        очередь, а не считает на месте, поэтому администратор, отметивший событие
        отменённым и нажавший две кнопки подряд, успевал зафиксировать тур раньше, чем
        задача из очереди до него доходила. Дальше `recalculate_round` видит `final` и
        молча ничего не делает — устаревший счёт замерзал навсегда, и метрика §1.3 «ноль
        расхождений с ручным расчётом» ломалась именно там, где человек старался её
        соблюсти.

        Тур, в котором ещё не всё доиграно, фиксируется, но называется отдельно: право
        закрыть тур §4.3 оставляет человеку, а вот молчать о том, что он закрывает
        незаконченное, нельзя (§11).
        """
        finalized: list[str] = []
        unsettled: list[str] = []
        for fantasy_round in queryset.exclude(status=FantasyRound.Status.FINAL):
            with transaction.atomic():
                result = recalculate_round(fantasy_round)
                if result.status not in SETTLED_STATUSES:
                    unsettled.append(str(fantasy_round))
                FantasyRound.objects.filter(pk=fantasy_round.pk).update(
                    status=FantasyRound.Status.FINAL
                )
                finalized.append(str(fantasy_round))

        message = (
            f"Пересчитано и зафиксировано туров: {len(finalized)}. Пересчёт их больше не тронет."
        )
        if unsettled:
            message += " Не доиграны на момент фиксации: " + ", ".join(unsettled) + "."
        self.message_user(request, message)


@admin.register(FantasyPhase)
class FantasyPhaseAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    """Границы фаз рейтинга — то, ради чего фазы вообще правятся вручную (неделя 12).

    Единственный экран, где границы двигают: наполняющая команда раскладывает фазы по
    месяцам один раз, а дальше календарь переносят, и фазу приходится подтягивать за ним.
    Таблица лиги считается запросом, поэтому правка действует сразу и без релиза.

    Проверку границ (своя серия, не переставлены местами) делает `FantasyPhase.clean` —
    админка зовёт его формой сама.
    """

    list_display = ("name_ru", "series", "first_round", "last_round")
    list_filter = ("series",)
    search_fields = ("name_kk", "name_ru", "name_en")


@admin.register(FantasyRoundMatch)
class FantasyRoundMatchAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    """Перепривязка матча к туру серии.

    Экран нужен именно администратору: перенесённый матч по умолчанию попадает в тур со
    своим календарным номером, и решение «этот матч приносит очки в туре 26» принимает
    человек, а не код (решение kickoff этапа 1).
    """

    list_display = ("round", "match")
    list_filter = ("round__series",)
    raw_id_fields = ("round", "match")


@admin.register(FantasyPointsAdjustment)
class FantasyPointsAdjustmentAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    """Ручная корректировка очков — единственный экран, где человек меняет чужой счёт (§4.3).

    Экран устроен вокруг одного требования: правку нельзя потерять и нельзя переписать.
    Отсюда три запрета. **Изменить строку нельзя** — иначе «дельта −3, комментарий: ошибка
    протокола» через месяц превращалась бы в «+3, комментарий: уточнение» без следа, и лог
    переставал бы быть логом. **Удалить строку нельзя** — по той же причине. **Отменить
    можно** действием: сумма перестаёт учитываться, запись остаётся с автором и временем
    отмены. Благодаря этому сама таблица и есть требуемый §4.3 лог; штатный `LogEntry`
    админка пишет сверху и остаётся вторым, независимым следом.

    Автор не спрашивается формой, а берётся из сессии: поле, которое можно заполнить руками,
    в логе не стоит ничего.

    После каждой правки итоги тура применяются сразу (`apply_adjustments`), а не ждут
    регулярного пересчёта. Ждать нечего в прямом смысле: зафиксированный тур пересчёт не
    трогает вовсе, а именно он и есть главный случай корректировки.
    """

    list_display = (
        "created_at",
        "round",
        "team",
        "delta",
        "comment",
        "author",
        "cancelled_at",
        "cancelled_by",
    )
    list_filter = (
        "round__series",
        "round",
        ("cancelled_at", admin.EmptyFieldListFilter),
        # `RelatedOnly`, а не обычный фильтр по автору: обычный собирает выпадающий список из
        # ВСЕХ пользователей, а `User` здесь — это игроки, которых десятки тысяч. Авторов
        # корректировок при этом единицы, и список должен состоять из них.
        ("author", admin.RelatedOnlyFieldListFilter),
    )
    search_fields = ("team__name", "comment")
    raw_id_fields = ("team", "round")
    # Автор и отмена в форму не попадают: первое ставит сессия, второе — действие.
    fields = ("round", "team", "delta", "comment")
    actions = ("cancel_adjustments",)

    def get_queryset(self, request: HttpRequest) -> QuerySet[FantasyPointsAdjustment]:
        return (
            super().get_queryset(request).select_related("round", "team", "author", "cancelled_by")
        )

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def save_model(
        self,
        request: HttpRequest,
        obj: FantasyPointsAdjustment,
        form: ModelForm,  # type: ignore[type-arg]
        change: bool,
    ) -> None:
        with transaction.atomic():
            obj.author = request.user  # type: ignore[assignment]
            super().save_model(request, obj, form, change)
            changed = apply_adjustments(obj.round)
        self.message_user(
            request,
            f"Корректировка внесена. Итог тура пересчитан у команд: {len(changed)}.",
        )

    def has_cancel_permission(self, request: HttpRequest) -> bool:
        """Право на отмену — это право менять корректировки, а не право их видеть.

        Своё право, а не `change`, потому что `has_change_permission` здесь запрещён всем:
        строка неизменяема по замыслу. Без этого метода действие осталось бы доступно
        каждому, кто открыл список, — то есть роли «только смотреть лог», как только она
        появится, хватило бы, чтобы переписать итоги тура.
        """
        return request.user.has_perm("fantasy.change_fantasypointsadjustment")

    @admin.action(
        description="Отменить корректировку (запись останется в логе)",
        permissions=("cancel",),
    )
    def cancel_adjustments(
        self, request: HttpRequest, queryset: QuerySet[FantasyPointsAdjustment]
    ) -> None:
        """Отменить выбранные корректировки: итог возвращается к расчётному, след остаётся.

        Уже отменённые пропускаются молча, а не отменяются повторно: второй отменивший
        затёр бы в логе имя первого.
        """
        cancelled = 0
        rounds: dict[int, FantasyRound] = {}
        with transaction.atomic():
            for adjustment in queryset.filter(cancelled_at__isnull=True):
                adjustment.cancelled_at = timezone.now()
                adjustment.cancelled_by = request.user  # type: ignore[assignment]
                adjustment.save(update_fields=["cancelled_at", "cancelled_by", "updated_at"])
                rounds[adjustment.round_id] = adjustment.round
                cancelled += 1
            for fantasy_round in rounds.values():
                apply_adjustments(fantasy_round)
        self.message_user(
            request,
            f"Отменено корректировок: {cancelled}. Итоги затронутых туров: {len(rounds)}.",
        )


class ReadOnlyAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    """Только чтение: эти таблицы наполняет движок, и правка руками их рассогласует.

    Ручная корректировка очков (§4.3) идёт отдельным экраном
    (`FantasyPointsAdjustmentAdmin`) с обязательным комментарием и логом — она не то же
    самое, что правка строки в таблице, и правкой строки быть не может: пересчёт считает
    начисления заново каждые пять минут и стёр бы её молча.
    """

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False


@admin.register(FantasyTeam)
class FantasyTeamAdmin(ReadOnlyAdmin):
    """Команда пользователя. `free_transfers` — снимок для показа, а не источник правды.

    Остаток бесплатных трансферов выводится проходом по турам серии
    (`transfers.free_transfers_for`); поле обновляется заморозкой и нужно экрану «Моя
    команда» (§8). Разойдись оно с расчётом — врёт поле, а не расчёт.
    """

    list_display = ("name", "user", "series", "budget_left", "free_transfers", "chips_used")
    list_filter = ("series",)


@admin.register(FantasySquad)
class FantasySquadAdmin(ReadOnlyAdmin):
    list_display = ("team", "round", "player", "is_starter", "is_captain")
    list_filter = ("round",)


@admin.register(FantasyPointsEntry)
class FantasyPointsEntryAdmin(ReadOnlyAdmin):
    """Расшифровка начислений — то, чем разбирается спорный случай (§4.3)."""

    list_display = ("team", "round", "player", "rule_code", "points", "event", "is_voided")
    list_filter = ("round", "rule_code", "is_voided")


@admin.register(FantasyRoundScore)
class FantasyRoundScoreAdmin(ReadOnlyAdmin):
    list_display = ("team", "round", "points", "transfer_cost", "adjustment", "total", "rank")
    list_filter = ("round",)


@admin.register(FantasyRoundFan)
class FantasyRoundFanAdmin(ReadOnlyAdmin):
    """Снимок «кто за какой клуб болел в туре» — то, на чём стоит битва клубов."""

    list_display = ("team", "round", "club")
    list_filter = ("round", "club")


@admin.register(FantasyTransfer)
class FantasyTransferAdmin(ReadOnlyAdmin):
    list_display = ("team", "round", "player_out", "player_in", "cost")
    list_filter = ("round",)


@admin.register(FantasyLeague)
class FantasyLeagueAdmin(ReadOnlyAdmin):
    # `__str__`, а не `name`: имя есть только у мини-лиги, у общей и клубной подпись
    # собирается из вида и клуба (`FantasyLeague.__str__`), и колонка `name` была бы у них
    # пустой.
    list_display = ("__str__", "kind", "series", "owner", "invite_code")
    list_filter = ("series", "kind")
    search_fields = ("name", "invite_code")


@admin.register(FantasyLeagueEntry)
class FantasyLeagueEntryAdmin(ReadOnlyAdmin):
    list_display = ("league", "team", "joined_at")
    list_filter = ("league",)


@admin.register(FantasyLevel)
class FantasyLevelAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    """Шкала уровней аккаунта — единственный способ поменять пороги без релиза.

    Правится, а не только читается: критерий приёмки этапа говорит буквально «администратор
    поменял пороги — уровни пересчитались». Правка действует со следующего ответа `/me/`,
    потому что уровень нигде не хранится (`levels.py`).
    """

    list_display = ("level", "points_from", "name_kk", "name_ru", "name_en")
    ordering = ("points_from",)
