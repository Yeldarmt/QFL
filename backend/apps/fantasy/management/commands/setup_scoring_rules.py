"""Стартовый набор правил начисления для серии (§4.2). Идемпотентно.

Числа здесь — **данные, а не код**: команда лишь кладёт в БД разумный старт, чтобы серия
не осталась без правил на свежей установке. Дальше их правит администратор из админки без
релиза (§11), и повторный запуск команды приводит набор к заявленным значениям, не
создавая дублей.

Почему командой, а не миграцией данных: миграция выполняется на пустой базе, где серии
ещё нет, — то есть ровно в том случае, для которого написана, она ничего не сделала бы.
Та же причина, что у `setup_standing_zones`.
"""

from typing import Any

from django.core.management.base import BaseCommand

from apps.catalog.models import Player
from apps.fantasy.models import FantasySeries, ScoringRules
from apps.fantasy.rules import required_rules, validate_rules
from apps.providers.capabilities import RuleCode

GK = Player.Position.GOALKEEPER
DEF = Player.Position.DEFENDER
MID = Player.Position.MIDFIELDER
FWD = Player.Position.FORWARD


def starting_rules() -> dict[str, Any]:
    """Стартовые значения, отфильтрованные по возможностям источника.

    Значения перечислены ниже, а состав набора решает провайдер: правило, для которого
    источник не отдаёт данных, в базу не попадает — иначе администратор увидел бы
    коэффициент, который никогда не сработает.
    """
    allowed = set(required_rules())
    return {code: points for code, points in DEFAULT_RULES.items() if code in allowed}


# Таблица §4.2 с двумя отличиями, принятыми заказчиком 2026-08-30:
#   • сейвов и отражённых пенальти в наборе нет — источник не отдаёт их ни в одном из
#     172 сыгранных матчей сезона;
#   • сухой матч вратаря стоит 6 вместо 4 — это компенсация за убранные сейвы, которыми
#     вратарь в FPL добирает 1–2 очка сверх четвёрки. Защитнику по-прежнему 4: подними
#     обоим — вратарь снова сравняется с защитником, и выбор вратаря обесценится.
# Вторая жёлтая приравнена к красной (−3), но своим кодом: решение может измениться.
DEFAULT_RULES: dict[str, Any] = {
    RuleCode.APPEARANCE: 1,
    RuleCode.PLAYED_60: 2,
    RuleCode.GOAL: {GK: 6, DEF: 6, MID: 5, FWD: 4},
    RuleCode.ASSIST: 3,
    RuleCode.CLEAN_SHEET: {GK: 6, DEF: 4, MID: 1, FWD: 0},
    # Снимается за каждые два пропущенных мяча; полевых игроков вне обороны не касается.
    RuleCode.GOALS_CONCEDED: {GK: -1, DEF: -1, MID: 0, FWD: 0},
    RuleCode.PENALTY_MISSED: -2,
    RuleCode.YELLOW_CARD: -1,
    RuleCode.SECOND_YELLOW: -3,
    RuleCode.RED_CARD: -3,
    RuleCode.OWN_GOAL: -2,
}


class Command(BaseCommand):
    help = "Создать или обновить правила начисления серии (§4.2). Идемпотентно."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--series",
            type=int,
            help="Идентификатор серии; по умолчанию — все серии без правил",
        )
        parser.add_argument(
            "--overwrite",
            action="store_true",
            help="Перезаписать уже настроенные правила стартовым набором",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        # Набор проверяется до записи: команда не должна быть способна положить в базу
        # то, что админка потом откажется сохранять. Заодно это проверка согласия
        # стартовых значений с возможностями источника: если провайдер объявит сейвы,
        # валидатор потребует и коэффициент для них.
        rules = starting_rules()
        validate_rules(rules)

        series = FantasySeries.objects.all()
        if options["series"] is not None:
            series = series.filter(pk=options["series"])
        if not series.exists():
            self.stderr.write(
                "Серий не найдено — правила не созданы. Сначала заведите серию "
                "в админке или командой seed."
            )
            return

        created = updated = skipped = 0
        for one in series:
            stored = ScoringRules.objects.filter(series=one).first()
            if stored is None:
                ScoringRules.objects.create(series=one, rules=dict(rules))
                created += 1
            elif options["overwrite"]:
                stored.rules = dict(rules)
                stored.save(update_fields=["rules", "updated_at"])
                updated += 1
            else:
                skipped += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Правила начисления: создано {created}, обновлено {updated}, "
                f"оставлено без изменений {skipped}. "
                "Коэффициенты правятся в админке без релиза."
            )
        )
