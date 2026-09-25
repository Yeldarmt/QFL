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
