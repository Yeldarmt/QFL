"""Цены и фэнтези-позиции игроков серии по статистике сезона (§4.1). Идемпотентно.

**Это инструмент разработки, а не механизм ценообразования.** Кто выставляет боевые цены —
открытый вопрос §12, и решением заказчика он не закрыт: команда существует ровно для того,
чтобы на свежей установке было во что играть. В базе разработки при 513 игроках справочника
цен ноль, а руками через админку это 513 строк — то есть без неё нечем наполнить ни поле, ни
прайс-лист, ни таблицу лиги. Боевые цены правит администратор в админке; повторный прогон
команды их не трогает (см. `--overwrite`).

Уровень игрока считается **тем же движком, что начисляет очки** (`scoring.match_awards`), а не
своей формулой. Это не экономия строк: своя копия правил §4.2 означала бы, что цена игрока и
его очки однажды разойдутся, и дорогой в прайс-листе оказался бы тот, кому эти же правила
очков не дают. Заодно цена наследует набор `ScoringRules` серии — отключи администратор
правило, и прайс-лист следующей серии посчитается уже без него.

Разброс внутри линии — по месту в ряду, а не пропорционально очкам. Пропорция прижала бы к
полу всех, кроме нескольких бомбардиров: распределение очков за сезон длиннохвостое, медиана
вчетверо ниже максимума, и прайс-лист из 500 игроков по 4.0 и десяти по 9.0 не давал бы выбора,
ради которого бюджет и существует. Цель seed'а — играбельный прайс-лист, а не точная оценка
игрока; точную даёт администратор.
"""

from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from itertools import groupby
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.catalog.models import Player
from apps.fantasy.models import FantasySeries, PlayerPrice
from apps.fantasy.scoring import match_awards
from apps.matches.models import Match

GK = Player.Position.GOALKEEPER
DEF = Player.Position.DEFENDER
MID = Player.Position.MIDFIELDER
FWD = Player.Position.FORWARD

# Границы цены по линиям. Числа подобраны так, чтобы бюджет §4.1 (100) действительно
# ограничивал выбор, а не служил украшением: самый дешёвый законный состав 2-5-5-3 стоит
# 64.0 и оставляет 36 на усиление, самый дорогой — 113.0 и не помещается. Оба свойства
# закреплены тестом: сдвинь границы так, чтобы поместился любой состав, — и игра
# превратится в «выбери пятнадцать лучших».
#
# Вратарь дешевле полевых по той же причине, по которой `setup_scoring_rules` дал ему
# сухой матч в 6: вратарей на линии всего два, выбор между ними узкий, и дорогой вратарь
# съедал бы бюджет там, где решения почти нет.
PRICE_BANDS: dict[str, tuple[Decimal, Decimal]] = {
    GK: (Decimal("4.0"), Decimal("5.5")),
    DEF: (Decimal("4.0"), Decimal("6.5")),
    MID: (Decimal("4.5"), Decimal("8.5")),
    FWD: (Decimal("4.5"), Decimal("9.0")),
}

PRICE_STEP = Decimal("0.1")


def season_points(series: FantasySeries, positions: dict[int, str]) -> dict[int, int]:
    """Сколько очков игрок набрал бы за сыгранную часть сезона по правилам этой серии.

    Считается по всему сезону турнира, а не по окну серии: серия — это будущие туры 23–30,
    в них ещё ничего не сыграно, и цены, выведенные из них, были бы одинаковым нулём у всех.

    Отменённые после VAR награды в сумму не входят — как и в итог тура (§4.3).
    """
    rules = series.scoring_rules.rules
    matches = (
        Match.objects.filter(
            tournament=series.tournament,
            season=series.season,
            status=Match.Status.FINISHED,
        )
        .prefetch_related("events", "lineups")
        .order_by("round", "pk")
    )

    points: dict[int, int] = defaultdict(int)
    for match in matches:
        for award in match_awards(match, rules, positions):
            if not award.is_voided:
                points[award.player_id] += award.points
    return points


def price_for(place: Decimal, of: int, position: str) -> Decimal:
    """Цена игрока, стоящего на [place]-м месте снизу в ряду из [of] сыгравших своей линии.

    Ряд считается снизу, а не сверху, чтобы дешевле стоил тот, кто меньше принёс: место 0 —
    дно линии, место `of - 1` — её потолок.

    Место дробное, потому что равные очки обязаны стоить одинаково: группа игроков с одной
    суммой занимает подряд несколько мест и получает их среднее — одно на всех. Целое место
    у каждого означало бы, что два игрока с одинаковой статистикой стоят по-разному, и
    порядок в прайс-листе решал бы идентификатор строки, а не игра.
    """
    floor, ceiling = PRICE_BANDS[position]
    if of < 2:
        return floor
    share = place / Decimal(of - 1)
    return (floor + (ceiling - floor) * share).quantize(PRICE_STEP, rounding=ROUND_HALF_UP)


def series_prices(series: FantasySeries, players: list[Player]) -> dict[int, Decimal]:
    """Цена каждого игрока прайс-листа.

    Позиция берётся из справочника: замораживает её как раз строка, которую мы создаём, и
    спросить её больше негде. Дальше она принадлежит серии и правится только администратором
    (докстрока `PlayerPrice`).
    """
    positions = {player.pk: player.position for player in players}
    points = season_points(series, positions)

    by_position: dict[str, list[int]] = defaultdict(list)
    for player in players:
        # Не выходившие на поле стоят по полу линии и в ряду не участвуют. Иначе место в ряду
        # получали бы и они, и цена сыгравшего зависела бы от того, скольких несыгравших
        # держит клуб в заявке.
        if points.get(player.pk):
            by_position[player.position].append(player.pk)

    prices: dict[int, Decimal] = {}
    for position, player_ids in by_position.items():
        ranked = sorted(player_ids, key=lambda pk: points[pk])
        taken = 0
        for _, group in groupby(ranked, key=lambda pk: points[pk]):
            tied = list(group)
            # Группа равных занимает места с `taken` по `taken + len(tied) - 1` и делит их
            # среднее. Отсюда же берётся устойчивость к перепрогону: цена — функция от очков,
            # а не от порядка, в котором база отдала строки.
            shared = Decimal(2 * taken + len(tied) - 1) / 2
            for player_id in tied:
                prices[player_id] = price_for(shared, len(ranked), position)
            taken += len(tied)

    for player in players:
        prices.setdefault(player.pk, PRICE_BANDS[player.position][0])
    return prices


class Command(BaseCommand):
    help = "Цены игроков серии по статистике сезона (§4.1). Инструмент разработки, идемпотентно."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("series_id", type=int, help="Идентификатор серии")
        parser.add_argument(
            "--overwrite",
            action="store_true",
            help="Пересчитать цены, уже заведённые в серии (в том числе правленные вручную)",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        series = self._series(options["series_id"])
        players = self._roster(series)

        prices = series_prices(series, players)
        stored = {
            price.player_id: price
            for price in PlayerPrice.objects.filter(series=series).only("player_id", "price")
        }

        created = updated = skipped = 0
        with transaction.atomic():
            for player in players:
                existing = stored.get(player.pk)
                if existing is None:
                    PlayerPrice.objects.create(
                        series=series,
                        player=player,
                        price=prices[player.pk],
                        position=player.position,
                    )
                    created += 1
                elif options["overwrite"]:
                    # Позиция и клуб не трогаются даже здесь: их замораживает серия, и правит
                    # их только администратор (докстрока `PlayerPrice`). Пересчёт цены на них
                    # не покушается — иначе снятый клуб вернулся бы игроку сам собой, а
                    # собранный состав получил бы `club_limit` без единого действия хозяина.
                    existing.price = prices[player.pk]
                    existing.save(update_fields=["price", "updated_at"])
                    updated += 1
                else:
                    skipped += 1

        self._report(series, players, prices, created, updated, skipped)

    def _series(self, series_id: int) -> FantasySeries:
        try:
            series = FantasySeries.objects.select_related("tournament").get(pk=series_id)
        except FantasySeries.DoesNotExist as error:
            raise CommandError(f"Серии {series_id} нет.") from error

        if not hasattr(series, "scoring_rules"):
            raise CommandError(
                f"У серии {series_id} нет правил начисления — цены считать не по чему. "
                "Сначала: python manage.py setup_scoring_rules --series "
                f"{series_id}"
            )
        return series

    def _roster(self, series: FantasySeries) -> list[Player]:
        """Игроки клубов, играющих в турнире серии в этом сезоне.

        Клубы выводятся из календаря, а не берутся из справочника целиком: `Team` переживает
        вылет из лиги, и прайс-лист иначе получил бы игроков клуба, который в этом сезоне не
        играет ни одного матча.
        """
        team_ids = set(
            Match.objects.filter(tournament=series.tournament, season=series.season).values_list(
                "home_team_id", flat=True
            )
        ) | set(
            Match.objects.filter(tournament=series.tournament, season=series.season).values_list(
                "away_team_id", flat=True
            )
        )
        players = list(Player.objects.filter(team_id__in=team_ids, is_active=True).order_by("pk"))
        if not players:
            # §11: пустота обязана быть громкой. Прайс-лист без игроков — это экран выбора,
            # пустой у каждого пользователя, и узнать об этом надо здесь.
            raise CommandError(
                f"В турнире «{series.tournament.name_ru}» сезона {series.season} нет ни клубов "
                "с игроками, ни матчей. Сначала загрузите справочник: make seed-mock."
            )
        return players

    def _report(
        self,
        series: FantasySeries,
        players: list[Player],
        prices: dict[int, Decimal],
        created: int,
        updated: int,
        skipped: int,
    ) -> None:
        """Вывод подробный намеренно: цены — то, что видит каждый игрок, и молчать нельзя (§11)."""
        self.stdout.write(
            f"Серия «{series.name_ru}», сезон {series.season}, туры "
            f"{series.start_round}–{series.end_round}, бюджет {series.budget}"
        )

        by_position: dict[str, list[Decimal]] = defaultdict(list)
        for player in players:
            by_position[player.position].append(prices[player.pk])
        for position in (GK, DEF, MID, FWD):
            line = by_position.get(position)
            if not line:
                self.stdout.write(self.style.WARNING(f"  {position}: игроков нет"))
                continue
            self.stdout.write(f"  {position:<3} {len(line):>3} игроков: {min(line)} – {max(line)}")

        floor_only = sum(
            1 for player in players if prices[player.pk] == PRICE_BANDS[player.position][0]
        )
        if floor_only:
            self.stdout.write(
                f"  {floor_only} игроков по полу линии — за сыгранную часть сезона очков не набрали"
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Цены: создано {created}, обновлено {updated}, оставлено без изменений {skipped}."
            )
        )
        if skipped:
            self.stdout.write(
                "Уже заведённые цены не тронуты. Пересчитать их: --overwrite "
                "(перезапишет и правленные вручную)."
            )
        self.stdout.write(
            self.style.WARNING(
                "⚠ Команда разработки. Боевые цены выставляет администратор в админке (§12)."
            )
        )
