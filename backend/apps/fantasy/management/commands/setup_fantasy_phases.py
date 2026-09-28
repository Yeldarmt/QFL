"""Разложить серию по фазам рейтинга — по месяцам, в которые играются туры (неделя 12).

Командой, а не миграцией данных, по той же причине, что у шкалы сложности и зон таблицы:
миграция выполняется на пустой базе, где ни серии, ни туров ещё нет, — то есть ровно тогда,
когда ей нечего делать.

Месяц берётся у ДЕДЛАЙНА тура, а не у его номера: туры играются не по порядку (тур 23
сезона-2026 — между 28-м и 29-м), и фаза, собранная по номерам, назвала бы сентябрём тур,
сыгранный в ноябре. Границы фазы при этом остаются турами, а не датами, — месяц только даёт
имя (`FantasyPhase`, `PROPOSALS.md` §2).

Идемпотентна, но не всевластна: начавшуюся фазу команда не трогает НИКОГДА — по её таблице
уже смотрели рейтинг, и сдвиг границ задним числом переписал бы то, что человек видел. Не
начавшаяся приводится к расчёту, потому что ради этого её и перезапускают: календарь
переносят, туры уезжают в соседний месяц.

Вывод подробный намеренно: администратор обязан увидеть, какая фаза осталась нетронутой и
почему, и какие фазы в расчёт не попали вовсе (§11 — молчать о таком нельзя).
"""

from collections import OrderedDict
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.fantasy.leagues import phases_of
from apps.fantasy.models import FantasyPhase, FantasyRound, FantasySeries
from apps.fantasy.series import rounds_of

# Имена месяцев на трёх языках (§3.1, казахский по умолчанию). Таблицей в коде, а не через
# `django.utils.formats`: локаль процесса к языку интерфейса приложения отношения не имеет,
# а казахских имён месяцев в Django нет вовсе.
MONTH_NAMES: tuple[tuple[str, str, str], ...] = (
    ("Қаңтар", "Январь", "January"),
    ("Ақпан", "Февраль", "February"),
    ("Наурыз", "Март", "March"),
    ("Сәуір", "Апрель", "April"),
    ("Мамыр", "Май", "May"),
    ("Маусым", "Июнь", "June"),
    ("Шілде", "Июль", "July"),
    ("Тамыз", "Август", "August"),
    ("Қыркүйек", "Сентябрь", "September"),
    ("Қазан", "Октябрь", "October"),
    ("Қараша", "Ноябрь", "November"),
    ("Желтоқсан", "Декабрь", "December"),
)


def planned_phases(series: FantasySeries) -> list[tuple[tuple[int, int], list[FantasyRound]]]:
    """Туры серии, сгруппированные по месяцу дедлайна, в порядке проведения.

    Время местное (`Asia/Almaty`, §3.1): дедлайн 1 октября 00:50 по Алматы приходится на
    30 сентября по UTC, и фаза, собранная по UTC, назвала бы октябрьский тур сентябрьским.
    """
    groups: OrderedDict[tuple[int, int], list[FantasyRound]] = OrderedDict()
    for fantasy_round in rounds_of(series):
        local = timezone.localtime(fantasy_round.deadline_at)
        groups.setdefault((local.year, local.month), []).append(fantasy_round)
    return list(groups.items())


class Command(BaseCommand):
    help = "Разложить серию по фазам рейтинга помесячно (неделя 12). Идемпотентно."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("series_id", type=int, help="Идентификатор серии")

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            series = FantasySeries.objects.get(pk=options["series_id"])
        except FantasySeries.DoesNotExist as error:
            raise CommandError(f"Серии {options['series_id']} нет.") from error

        started = {phase.pk for phase in phases_of(series)}
        planned = planned_phases(series)
        self.stdout.write(f"Серия «{series.name_ru}», туров {sum(len(r) for _, r in planned)}")
        if not planned:
            self.stdout.write(
                self.style.WARNING("  туров нет — сначала разложите серию (setup_fantasy_rounds)")
            )
            return

        self._assert_no_manual_overlap(series, planned, started)

        touched: set[int] = set()
        for (year, month), rounds in planned:
            name_kk, name_ru, name_en = MONTH_NAMES[month - 1]
            first, last = rounds[0], rounds[-1]
            numbers = f"тур {first.round}" if first == last else f"туры {first.round}–{last.round}"
            existing = FantasyPhase.objects.filter(series=series, first_round=first).first()

            if existing is not None and existing.pk in started:
                touched.add(existing.pk)
                self.stdout.write(f"  {name_ru} {year}, {numbers}: началась — не трогаю")
                continue

            phase, created = FantasyPhase.objects.update_or_create(
                series=series,
                first_round=first,
                defaults={
                    "last_round": last,
                    "name_kk": name_kk,
                    "name_ru": name_ru,
                    "name_en": name_en,
                },
            )
            touched.add(phase.pk)
            self.stdout.write(
                f"  {name_ru} {year}, {numbers}: {'создана' if created else 'обновлена'}"
            )

        # Фазы, которых в расчёте нет: границы подвинули руками или календарь уехал так, что
        # месяц теперь начинается с другого тура. Удалять их нельзя — человек мог завести их
        # намеренно, — но и промолчать нельзя: переключатель покажет обе.
        for phase in FantasyPhase.objects.filter(series=series).exclude(pk__in=touched):
            self.stdout.write(
                self.style.WARNING(
                    f"  «{phase.name_ru}» ({phase.first_round.round}–{phase.last_round.round}) "
                    "в расчёт не попала — границы правили вручную, проверьте её сами"
                )
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Фаз у серии: {FantasyPhase.objects.filter(series=series).count()}. "
                "Дальше границы правятся в админке без релиза."
            )
        )

    def _assert_no_manual_overlap(
        self,
        series: FantasySeries,
        planned: list[tuple[tuple[int, int], list[FantasyRound]]],
        started: set[int],
    ) -> None:
        """Не дать расчёту лечь поверх фазы, заведённой руками, — до первой записи.

        Наложения окон запрещены (`FantasyPhase._assert_no_overlap`): тур, попавший в две
        фазы, считается дважды, и отличить это от замысла не может никто. Но проверка живёт в
        `clean()`, а команда пишет `update_or_create`, то есть мимо неё — на стенде недели 12
        так и вышло: поверх ручной «Апрель (2–2)» легла расчётная «Апрель (1–2)», и
        переключатель показал два апреля подряд.

        Проверка идёт ПЕРЕД циклом, а не внутри: отказ на третьем месяце оставил бы два
        первых уже записанными, то есть серию в состоянии, которого не хотел никто.

        Отказ, а не тихая правка чужих границ: фазу, заведённую руками, человек заводил
        зачем-то, и снести её молча команда не вправе (§11).

        **«Манёвр»** — не любая существующая фаза, а только та, которую этот прогон не
        перепишет сам. Не начавшаяся фаза, чей `first_round` совпал с первым туром КАКОЙ-ТО
        из запланированных групп, будет переписана циклом ниже (`update_or_create` ключуется
        по нему) — и не важно, в какой группе она сейчас пересекается: к концу прогона её
        окно станет ровно окном этой группы. Считать её конфликтом означало бы, что перенос
        матча в соседний месяц — «календарь переносят, туры уезжают в соседний месяц» — не
        может пересчитаться, потому что фаза перенесённого тура конфликтует САМА С СОБОЙ
        вчерашней. Найдено ревью этапа 7: авто-фаза «Апрель» (туры 1–2), созданная прошлым
        прогоном, при переносе тура 2 в май раскладывается на «Апрель» [1] и «Май» [2] —
        старое `exclude(first_round=first)` исключало её только из проверки «Апрель», и
        группа «Май» падала на пересечении со своим же прошлым состоянием, называя его
        «заведённым отдельно».
        """
        recalculated = set(
            FantasyPhase.objects.filter(
                series=series,
                first_round_id__in=[rounds[0].pk for _, rounds in planned],
            )
            .exclude(pk__in=started)
            .values_list("pk", flat=True)
        )
        for _, rounds in planned:
            first, last = rounds[0], rounds[-1]
            existing = FantasyPhase.objects.filter(series=series, first_round=first).first()
            if existing is not None and existing.pk in started:
                continue
            overlapping = (
                FantasyPhase.objects.filter(series=series)
                .exclude(pk__in=recalculated)
                .filter(
                    first_round__deadline_at__lte=last.deadline_at,
                    last_round__deadline_at__gte=first.deadline_at,
                )
                .select_related("first_round", "last_round")
                .first()
            )
            if overlapping is not None:
                raise CommandError(
                    f"Расчётная фаза туров {first.round}–{last.round} накрывает фазу "
                    f"«{overlapping.name_ru}» (туры {overlapping.first_round.round}–"
                    f"{overlapping.last_round.round}), заведённую отдельно. Тур в двух фазах "
                    "считается дважды. Поправьте её границы в админке или удалите — и "
                    "запустите команду снова."
                )
