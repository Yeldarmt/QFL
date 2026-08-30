"""Разложить серию по турам: дедлайны и привязка матчей (§4.1).

Идемпотентна, как и `setup_scoring_rules`: повторный запуск обновляет дедлайны туров,
которые ещё впереди, и не трогает уже замороженные. Отдельной командой, а не шагом создания
серии, ровно поэтому — календарь переносят по ходу сезона, и раскладку приходится обновлять.

Вывод намеренно подробный: администратор обязан увидеть, какие туры в серию не вошли и
почему, и какие матчи играются внутри её окна, не принося очков никому (§11 — молчать о
таком нельзя).
"""

from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.fantasy.models import FantasySeries
from apps.fantasy.schedule import RoundPlan, setup_series_rounds


def _mark(plan: RoundPlan) -> str:
    """Что команда сделала с туром — три разных случая, а не «создан или нет».

    Администратор читает этот вывод, чтобы понять, сдвинулся ли дедлайн. Метка «обновлён»
    на туре, которого команда не касалась, читалась бы как сдвиг, которого не было.
    """
    if plan.created:
        return "создан"
    if plan.skipped:
        return plan.skipped
    if plan.deadline_moved:
        return "дедлайн сдвинут за календарём"
    return "без изменений"


class Command(BaseCommand):
    help = "Создать туры серии с дедлайнами и привязать к ним матчи (§4.1). Идемпотентно."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("series_id", type=int, help="Идентификатор серии")

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            series = FantasySeries.objects.get(pk=options["series_id"])
        except FantasySeries.DoesNotExist as error:
            raise CommandError(f"Серии {options['series_id']} нет.") from error

        schedule = setup_series_rounds(series)
        self.stdout.write(f"Серия «{series.name_ru}», туры {series.start_round}–{series.end_round}")

        for order, plan in enumerate(schedule.rounds, start=1):
            deadline = plan.deadline_at.astimezone() if plan.deadline_at else None
            self.stdout.write(
                f"  {order}. тур {plan.round}: дедлайн {deadline:%d.%m %H:%M}, "
                f"матчей {plan.matches} ({_mark(plan)})"
            )

        for plan in schedule.plans:
            if plan.skipped and plan.deadline_at is None:
                self.stdout.write(
                    self.style.WARNING(f"  тур {plan.round} пропущен — {plan.skipped}")
                )

        if schedule.foreign_matches:
            self.stdout.write(
                self.style.WARNING(
                    "\nМатчи внутри окна серии, которые очков не принесут "
                    "(тур не входит в серию — перенесите их в тур серии в админке, если нужно):"
                )
            )
            for match in schedule.foreign_matches:
                kickoff = match.kickoff_at.astimezone() if match.kickoff_at else None
                self.stdout.write(
                    f"  тур {match.round}, {kickoff:%d.%m %H:%M} — "
                    f"{match.home_team.name_ru} — {match.away_team.name_ru}"
                )

        played = len(schedule.rounds)
        self.stdout.write(
            self.style.SUCCESS(
                f"\nВ серии {played} туров из {series.end_round - series.start_round + 1}. "
                "Порядок игры — по дедлайну, а не по номеру тура."
            )
        )
