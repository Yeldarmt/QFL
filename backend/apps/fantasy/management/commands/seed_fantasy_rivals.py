"""Соперники, их составы и посчитанные туры в базе разработки (§4.4). Идемпотентно.

**Это инструмент разработки, а не механизм продукта.** Экраны лиг показывают то, чего в
свежей базе не бывает: таблицу длиннее страницы, изменение места за тур, полную мини-лигу и
клубную лигу с участниками. В базе разработки на момент этапа 7 недели 6 было две команды,
ноль мини-лиг, ноль участий и один посчитанный тур — то есть четыре критерия приёмки экрана
проверялись бы только тестами, а живьём не проверялись вовсе.

Правил игры команда не повторяет. Состав проверяется теми же константами и той же
проверкой схемы, что и `lineup.set_squad` (`SQUAD_SCHEME`, `MAX_PLAYERS_PER_CLUB`,
`formation_is_valid`), очки считает тот же `recalculate_round`, что и Celery, а место в
таблице — по-прежнему запрос `leagues.standings`. Ни одного числа, посчитанного здесь и
показанного пользователем как итог, не существует.

Почему составы пишутся строками, а не через `set_squad`: та единственная точка изменения
состава требует ОТКРЫТОГО тура (`FantasyRound.assert_open`), а посчитанный тур закрыт по
определению. Поэтому набор пятнадцати здесь собирается и проверяется до записи, и при
непроходе команда падает, а не пишет незаконный состав.

Что команда МЕНЯЕТ в базе, кроме добавленного:
- дедлайны туров, отданных под «уже сыграно» (`--scored-rounds` > 1). Возврат к расписанию —
  `python manage.py setup_fantasy_rounds <series_id>`;
- любимый клуб у пользователей, у которых он не выбран, — только у заведённых этой командой;
- под `--freeze-fans` — дату создания ВСЕХ команд серии, включая живой тестовый аккаунт
  (`_freeze_fans`): без этого продуктовая заморозка считает их отсутствовавшими на дедлайне.

Составы живых пользователей не пишутся никогда. Чужие команды не трогаются, кроме этой
единственной оговорки — состаривание даты создания под явным флагом, ничего в самом составе.

Именно из-за первого пункта команда **не работает вне `DEBUG`** (`_refuse_outside_debug`):
сдвинутый дедлайн и пересчёт по нему в боевой базе — это чужие очки, посчитанные не по тому
расписанию, и восстановить их нечем. Единственное исключение — стенд закрытого теста
(`replay_stand_refusal`): там боевые настройки, но база не боевая.
"""

from collections import Counter
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Count

from apps.accounts.models import User
from apps.catalog.models import Player
from apps.fantasy.battle import round_battle
from apps.fantasy.leagues import (
    MINI_LEAGUE_LIMIT,
    freeze_fan_clubs,
    generate_invite_code,
)
from apps.fantasy.lineup import (
    BENCH_SIZE,
    MAX_PLAYERS_PER_CLUB,
    SQUAD_SCHEME,
    SQUAD_SIZE,
    formation_is_valid,
)
from apps.fantasy.models import (
    FantasyLeague,
    FantasyLeagueEntry,
    FantasyRound,
    FantasyRoundMatch,
    FantasySeries,
    FantasySquad,
    FantasyTeam,
)
from apps.fantasy.recalculation import RoundRecalculation, recalculate_round
from apps.fantasy.schedule import DEADLINE_LEAD
from apps.fantasy.scoring import SeriesPlayer, series_players
from apps.matches.models import Match
from apps.providers.replay_stand import replay_stand_refusal
from apps.standings.models import Standing

# Телефоны соперников берутся из отдельного блока, который живым тестовым аккаунтам не
# принадлежит: +7 708 000 0NNN. По нему же они и находятся при повторном запуске — то есть
# идемпотентность держится ключом, а не порядком строк в таблице. Три знака под номер, чтобы
# сотый сосед (предел мини-лиги, §4.4) остался номером той же длины, а не стал длиннее всех.
RIVAL_PHONE_PREFIX = "+77080000"

# Сколько болельщиков достаётся клубу по его месту в таблице сезона — от лидера к аутсайдеру.
#
# Ровной раскладки (по кругу, всем поровну) битве клубов не хватает: тридцать соперников на
# шестнадцать клубов дают по два болельщика, а порог участия — пять (`min_fans_per_club`), и
# на стенде не состоялась бы НИ ОДНА встреча. На этапе 3 недели 12 порог из-за этого временно
# опускали до двух, то есть правили продукт под фикстуру.
#
# Убывание привязано к таблице, а не к номеру клуба: у лидера болельщиков больше — это
# единственная форма неравенства, которую человек на демо прочитает как правдоподобную, а не
# как случайность генератора.
#
# **Хвост таблицы порога не добирает намеренно.** Два последних клуба остаются ниже пяти,
# поэтому экран битвы показывает обе ветки сразу — встречу со счётом и встречу
# «не состоялась». Стенд, где все встречи посчитаны, спрятал бы половину механики.
FANS_BY_POSITION: tuple[int, ...] = (8, 7, 7, 6, 6, 6, 5, 5, 5, 5, 5, 5, 5, 5, 3, 2)

# Стартовая одиннадцатка соперника: 1-4-4-2 из пятнадцати. Схема проверяется
# `formation_is_valid`, здесь только порядок, в котором линии разбираются на старт и скамейку.
STARTING_LINES: dict[str, int] = {
    Player.Position.GOALKEEPER: 1,
    Player.Position.DEFENDER: 4,
    Player.Position.MIDFIELDER: 4,
    Player.Position.FORWARD: 2,
}

# Имена мини-лиг: одна открыта для вступления по коду, вторая — для отказа `league_full`.
JOINABLE_LEAGUE_NAME = "Достастық лигасы"
FULL_LEAGUE_NAME = "Толы лига"


@dataclass(frozen=True, slots=True)
class Squad:
    """Набор пятнадцати с повязками — то, что уходит строками `FantasySquad`."""

    starters: list[int]
    bench: list[int]
    captain_id: int
    vice_captain_id: int
    price: Decimal


class Command(BaseCommand):
    help = "Соперники, лиги и посчитанные туры для базы разработки (§4.4). Идемпотентно."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("series_id", type=int, help="Идентификатор серии")
        parser.add_argument(
            "--rivals",
            type=int,
            default=sum(FANS_BY_POSITION),
            help=(
                f"Сколько соперников держать в серии. По умолчанию {sum(FANS_BY_POSITION)} — "
                "столько нужно, чтобы клубы набрали порог участия во встрече "
                "(FANS_BY_POSITION); заодно таблица выходит длиннее страницы (20) и листание "
                f"видно. Для отказа league_full нужно {MINI_LEAGUE_LIMIT} вместе с "
                "--full-league. Меньшее число раздаётся сверху таблицы вниз: хвост останется "
                "без болельщиков, и его встречи не состоятся."
            ),
        )
        parser.add_argument(
            "--scored-rounds",
            type=int,
            default=2,
            help=(
                "Сколько туров серии показать посчитанными. Двух хватает: изменение места за "
                "тур существует только начиная со второго."
            ),
        )
        parser.add_argument(
            "--played-round",
            type=int,
            nargs="+",
            default=None,
            help=(
                "Календарные туры с сыгранными матчами, которые заводятся в серию как уже "
                "сыгранные. Без них посчитанным становится ПОСЛЕДНИЙ тур серии — то есть "
                "будущее съедается прошлым, и на стенде не остаётся ближайших матчей. На "
                "стенде недели 12 это туры 1 и 2: второй посчитанный тур нужен фазам и "
                "уровням — по одному туру не видно ни изменения места, ни движения по шкале."
            ),
        )
        parser.add_argument(
            "--squad-round",
            type=int,
            nargs="+",
            default=None,
            help=(
                "Открытые туры серии (номер календарного тура), на которые соперники получают "
                "составы без пересчёта, — как живые игроки до дедлайна. Стенд закрытого теста: "
                "соперники играют тур вместе с тестерами, а не показывают сыгранное."
            ),
        )
        parser.add_argument(
            "--freeze-fans",
            action="store_true",
            help=(
                "Записать снимок «за какой клуб человек болел в туре» по посчитанным турам — "
                "без него экран битвы пуст. Шаг отдельный и явный, потому что единственный "
                "трогает команды, которые эта команда не заводила (в том числе живой тестовый "
                "аккаунт): им состаривается дата создания до дедлайна."
            ),
        )
        parser.add_argument(
            "--full-league",
            action="store_true",
            help=f"Набить мини-лигу до предела в {MINI_LEAGUE_LIMIT} участников (§4.4)",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        self._refuse_outside_debug()
        series = self._series(options["series_id"])
        roster = series_players(series.pk)
        if not roster:
            raise CommandError(
                f"У серии {series.pk} нет ни одной цены — собирать составы не из кого. "
                f"Сначала: python manage.py seed_fantasy_prices {series.pk}"
            )

        wanted = options["rivals"]
        if options["full_league"] and wanted < MINI_LEAGUE_LIMIT:
            raise CommandError(
                f"Полная мини-лига — это {MINI_LEAGUE_LIMIT} участников, а соперников "
                f"заказано {wanted}. Запустите с --rivals {MINI_LEAGUE_LIMIT}."
            )

        with transaction.atomic():
            teams = self._rivals(series, wanted)
            self._favorites(series, teams)
            for number in options["played_round"] or []:
                self._adopt_played_round(series, number)
            rounds = self._scored_rounds(series, options["scored_rounds"])
            open_rounds = self._open_rounds(series, options["squad_round"] or [])
            written = self._squads(teams, rounds + open_rounds, roster, series.budget)
            if options["freeze_fans"]:
                self._freeze_fans(series, rounds)
            leagues = self._mini_leagues(series, teams, full=options["full_league"])

        # Пересчёт — вне транзакции соперников: он сам транзакционен по туру, и держать
        # открытой одну огромную было бы платой за ничто.
        for fantasy_round in rounds:
            outcome = self._recalculate(fantasy_round)
            self.stdout.write(
                f"  тур {fantasy_round.round}: начислений {outcome.entries}, "
                f"итог изменился у {len(outcome.changed)} команд, статус {outcome.status}"
            )

        if options["freeze_fans"]:
            self._battle_report(series, rounds)

        self._report(series, teams, rounds, written, leagues)

    def _adopt_played_round(self, series: FantasySeries, number: int) -> None:
        """Завести в серию календарный тур [number] как уже сыгранный.

        Рецептом, а не руками: на этапе 1 недели 11 такой тур заводили вручную ради базы
        сравнения трансферов — без прошлого состава любая замена читается как сбор команды и
        стоит ноль. Руками это переживало ровно до следующей пересборки стенда.

        Отдельным туром, а не донором из будущего: донор забирает ПОСЛЕДНИЙ тур серии, и
        вместе с ним у стенда пропадают ближайшие матчи — то самое, чем панель игрока
        показывает сложность соперника.
        """
        matches = list(
            Match.objects.filter(
                tournament=series.tournament,
                season=series.season,
                round=number,
                status=Match.Status.FINISHED,
            )
        )
        if not matches:
            raise CommandError(
                f"У календарного тура {number} нет сыгранных матчей — начисляться нечему. "
                "Загрузите календарь: make seed-mock."
            )

        # Дедлайн — за час до первого матча, как и у обычного тура (§4.1). Он в прошлом по
        # построению: матчи сыграны.
        deadline = min(match.kickoff_at for match in matches if match.kickoff_at) - DEADLINE_LEAD
        fantasy_round, created = FantasyRound.objects.update_or_create(
            series=series,
            round=number,
            defaults={"deadline_at": deadline},
        )
        # Статус не трогается у существующего тура: зафиксированный останется зафиксированным,
        # а пересчёт снимет фиксацию сам и вернёт её на место.
        if created:
            fantasy_round.status = FantasyRound.Status.PROVISIONAL
            fantasy_round.save(update_fields=["status", "updated_at"])

        FantasyRoundMatch.objects.filter(round=fantasy_round).delete()
        FantasyRoundMatch.objects.bulk_create(
            FantasyRoundMatch(series=series, round=fantasy_round, match=match) for match in matches
        )
        self.stdout.write(
            f"  тур {number} заведён в серию как сыгранный: {len(matches)} матчей, "
            f"дедлайн {deadline:%Y-%m-%d %H:%M}"
        )

    def _open_rounds(self, series: FantasySeries, numbers: list[int]) -> list[FantasyRound]:
        """Туры серии под составы без пересчёта — только ещё открытые.

        Закрытый тур отклоняется: состав, записанный после дедлайна, — это ровно то, от чего
        `FantasyRound.assert_open` защищает живых игроков.
        """
        rounds = []
        for number in numbers:
            fantasy_round = FantasyRound.objects.filter(
                series=series, round=number, status=FantasyRound.Status.UPCOMING
            ).first()
            if fantasy_round is None:
                raise CommandError(
                    f"У серии {series.pk} нет открытого тура {number} — составы ставить некуда. "
                    f"Сначала: python manage.py setup_fantasy_rounds {series.pk}"
                )
            rounds.append(fantasy_round)
        return rounds

    def _freeze_fans(self, series: FantasySeries, rounds: list[FantasyRound]) -> None:
        """Снимок принадлежности болельщиков по посчитанным турам — продуктовой заморозкой.

        Своей записи в `FantasyRoundFan` здесь нет намеренно: правило «кто считается
        болельщиком тура» живёт в `leagues.freeze_fan_clubs`, и второй его экземпляр в
        фикстуре разошёлся бы с боем при первой же правке. Команде остаётся убрать
        единственное, что мешает продуктовой заморозке отработать на стенде.

        Мешает дата создания: заморозка берёт команды, существовавшие НА ДЕДЛАЙНЕ
        (`created_at__lte`), а стенд заводит их сегодня при дедлайне посчитанного тура в
        прошлом — то есть снимок выходил пустым, и экран битвы не показывал ничего. На этапе 3
        недели 12 тридцать одну строку снимка из-за этого дописывали руками, и переживало это
        ровно до следующей пересборки.

        Состариваются команды ВСЕЙ серии, а не только заведённые этой командой, — иначе в
        битве не будет «моего клуба»: после дедлайна он берётся из снимка, а живой тестовый
        аккаунт свою команду завёл сегодня. Гарантия «чужие составы не трогаются» при этом
        держится: правится дата создания и пишется снимок, состав живой команды остаётся
        какой был. Ради этой единственной строчки шаг и сделан отдельным флагом.
        """
        if not rounds:
            raise CommandError(
                "Снимок болельщиков не по чему писать: посчитанных туров нет. "
                "Уберите --freeze-fans или увеличьте --scored-rounds."
            )
        earliest = min(fantasy_round.deadline_at for fantasy_round in rounds)
        born = earliest - timedelta(days=1)
        aged = FantasyTeam.objects.filter(series=series, created_at__gt=born).update(
            created_at=born
        )
        if aged:
            self.stdout.write(
                self.style.WARNING(
                    f"  командам серии состарена дата создания до {born:%Y-%m-%d %H:%M}: {aged} "
                    "шт. — без этого заморозка считает, что на дедлайне их ещё не было"
                )
            )
        for fantasy_round in rounds:
            self.stdout.write(
                f"  тур {fantasy_round.round}: снимок болельщиков — "
                f"{freeze_fan_clubs(fantasy_round)} команд"
            )

    def _recalculate(self, fantasy_round: FantasyRound) -> RoundRecalculation:
        """Пересчёт тура, в том числе зафиксированного.

        Зафиксированный тур пересчёт не трогает намеренно (`recalculation.py`): итог `final`
        — это обещание пользователю, что очки больше не поедут. На стенде обещание держать
        не перед кем, а грабля реальная: на этапе 2 недели 11 seed отдал «начислений 0»
        ровно потому, что тур стоял `final`, и это стоило получаса поисков в пересчёте,
        который был ни при чём. Фиксация снимается на время расчёта и возвращается обратно.
        """
        frozen = fantasy_round.status == FantasyRound.Status.FINAL
        if frozen:
            fantasy_round.status = FantasyRound.Status.PROVISIONAL
            fantasy_round.save(update_fields=["status", "updated_at"])

        outcome = recalculate_round(fantasy_round)

        if frozen:
            fantasy_round.status = FantasyRound.Status.FINAL
            fantasy_round.save(update_fields=["status", "updated_at"])
            self.stdout.write("    фиксация тура снималась на время пересчёта и возвращена")
        return outcome

    def _refuse_outside_debug(self) -> None:
        """Не дать команде отработать вне разработки.

        Единственная из дев-фикстур проекта, которая переписывает УЖЕ СУЩЕСТВУЮЩИЕ данные:
        сдвигает дедлайны туров под «уже сыграно» и запускает настоящий `recalculate_round`.
        В бою это означало бы чужие очки, посчитанные по сдвинутому расписанию, — а §1.3
        держит ноль расхождений в очках единственной метрикой доверия к продукту. Восстановить
        такое нечем: пересчёт идемпотентен относительно данных, но данные к этому моменту уже
        другие.

        Обхода флагом нет намеренно. Флаг «я знаю, что делаю» существует ровно для того, чтобы
        однажды быть скопированным из чужой инструкции в боевую консоль, а причин запускать
        соперников в бою не бывает: соперники там живые. Стенд закрытого теста — не флаг
        команды, а окружение (`QFL_DATA_PROVIDER=replay` и `QFL_REPLAY_STAND`): его не
        скопируешь в консоль одной строкой.

        `seed_fantasy_prices` и `seed_mock` такого гарда не получили — они добавляют, а не
        переписывают (цены боевые команда не трогает по своему `--overwrite`, фикстуры сезона
        идут через `ingest/mappers.py` идемпотентно), и цена запрета там выше цены ошибки:
        на бете (§10, неделя 8) `DEBUG` выключен, а наполнить 513 цен руками через админку —
        рабочий день. Исключение появилось на неделе 11: `seed_mock --fresh` переписывает
        время начала уже загруженных матчей, поэтому ЭТОТ флаг свой гард получил.
        """
        if not settings.DEBUG and replay_stand_refusal() is not None:
            raise CommandError(
                "seed_fantasy_rivals — инструмент разработки, а DEBUG выключен. Команда "
                "сдвигает дедлайны туров и пересчитывает очки: в боевой базе это перепишет "
                "очки живым пользователям (§1.3 — ноль расхождений). Запускать только на "
                "базе разработки."
            )

    def _series(self, series_id: int) -> FantasySeries:
        try:
            return FantasySeries.objects.get(pk=series_id)
        except FantasySeries.DoesNotExist as error:
            raise CommandError(f"Серии {series_id} нет.") from error

    def _rivals(self, series: FantasySeries, wanted: int) -> list[FantasyTeam]:
        """Соперники серии: ровно [wanted] штук, найденных по телефону или заведённых.

        Лишних не удаляет: повторный запуск с меньшим числом — это «мне хватит и десяти», а
        не «снеси двадцать команд с их очками и участиями».
        """
        teams = []
        for index in range(1, wanted + 1):
            phone = f"{RIVAL_PHONE_PREFIX}{index:03d}"
            user, _ = User.objects.get_or_create(
                phone=phone,
                defaults={"username": phone, "display_name": f"Қарсылас {index}"},
            )
            team, _ = FantasyTeam.objects.get_or_create(
                user=user,
                series=series,
                defaults={"name": f"Қарсылас {index}", "budget_left": series.budget},
            )
            teams.append(team)
        return teams

    def _favorites(self, series: FantasySeries, teams: list[FantasyTeam]) -> None:
        """Разложить любимые клубы по соперникам — неравномерно, по месту клуба в таблице.

        Клубы берутся из календаря серии, а не из справочника: `Team` переживает вылет из
        лиги, и фанат клуба, который в этом сезоне не играет, попал бы в клубную лигу, для
        которой `setup_fantasy_leagues` лиги не заводил.

        Раскладка идёт по норме `FANS_BY_POSITION` сверху таблицы вниз, а не по кругу: ровная
        оставляла клубам по два болельщика при пороге участия пять, и битва клубов на стенде
        была пуста целиком (этап 7 недели 12). Соперников меньше нормы — хвост таблицы
        остаётся без болельщиков, и это честный исход: встречи внизу не состоятся, что экран и
        обязан показать.

        Уже выбранный клуб не переписывается — иначе повторный запуск переселял бы
        болельщиков, а с ними и состав клубных лиг. Поэтому норма считается как НЕДОБОР: то,
        сколько клубу не хватает поверх уже объявленных за него болельщиков.
        """
        club_ids = _series_clubs(series)
        if not club_ids:
            return

        targets = _fan_targets(series, club_ids)
        assigned = Counter(
            team.user.favorite_team_id for team in teams if team.user.favorite_team_id is not None
        )
        queue = [
            club_id
            for club_id, target in targets.items()
            for _ in range(max(0, target - assigned[club_id]))
        ]

        homeless = (team for team in teams if team.user.favorite_team_id is None)
        for team, club_id in zip(homeless, queue, strict=False):
            team.user.favorite_team_id = club_id
            team.user.save(update_fields=["favorite_team"])

    def _scored_rounds(self, series: FantasySeries, wanted: int) -> list[FantasyRound]:
        """Туры серии, у которых есть сыгранные матчи, — [wanted] штук по порядку дедлайнов.

        Сыгранные матчи серии не совпадают с её календарём: серия — это будущие туры
        (23–30 сезона-2026), а очки бывают только у сыгранного. Поэтому тур, которому не
        хватает матчей, наводится на сыгранный календарный тур — тем же приёмом, каким это
        делалось руками на этапе 6, только воспроизводимо.

        Под «уже сыграно» отдаются ПОСЛЕДНИЕ по дедлайну туры серии: ближайшее будущее
        (текущий тур, обратный отсчёт, сбор состава) остаётся тем, чем было. Дедлайн
        сдвигается в прошлое — иначе тур не встал бы в порядок перед посчитанными.
        """
        rounds = list(FantasyRound.objects.filter(series=series).order_by("deadline_at", "round"))
        if not rounds:
            raise CommandError(
                f"У серии {series.pk} нет туров. Сначала: "
                f"python manage.py setup_fantasy_rounds {series.pk}"
            )

        # «Посчитанный» — это тур с СЫГРАННЫМИ матчами, а не с привязанными: привязаны они
        # почти у каждого тура серии (`setup_fantasy_rounds` вешает на тур его собственные
        # будущие матчи), и проверка на любую привязку объявила бы посчитанным открытый тур
        # 26 — очков в нём ноль, а «изменение места» считалось бы от пустоты.
        scored = [fantasy_round for fantasy_round in rounds if _has_played_matches(fantasy_round)]
        if len(scored) >= wanted:
            return scored[:wanted]

        # Календарные туры с сыгранными матчами — от последнего к первому, чтобы очки
        # считались по свежей части сезона.
        played = _played_calendar_rounds(series)
        taken = {
            row.match.round
            for row in FantasyRoundMatch.objects.filter(
                series=series, match__status=Match.Status.FINISHED
            ).select_related("match")
        }
        free_calendar = [number for number in played if number not in taken]
        donors = [
            fantasy_round for fantasy_round in reversed(rounds) if fantasy_round not in scored
        ]

        earliest = min(fantasy_round.deadline_at for fantasy_round in scored + rounds)
        for shift, (fantasy_round, calendar_round) in enumerate(
            zip(donors, free_calendar, strict=False), start=1
        ):
            if len(scored) >= wanted:
                break
            matches = list(
                Match.objects.filter(
                    tournament=series.tournament,
                    season=series.season,
                    round=calendar_round,
                    status=Match.Status.FINISHED,
                )
            )
            # Свои (будущие) матчи тура снимаются: тур, привязанный и к сыгранному
            # календарному туру, и к своему будущему, считал бы очки по двум турам сразу и
            # так и остался бы «живым» — матчи-то ещё не сыграны.
            FantasyRoundMatch.objects.filter(round=fantasy_round).delete()
            FantasyRoundMatch.objects.bulk_create(
                FantasyRoundMatch(series=series, round=fantasy_round, match=match)
                for match in matches
            )
            # Неделя на тур — тот же шаг, каким серия расставляет дедлайны.
            fantasy_round.deadline_at = earliest - timedelta(days=7 * shift)
            fantasy_round.status = FantasyRound.Status.PROVISIONAL
            fantasy_round.save(update_fields=["deadline_at", "status", "updated_at"])
            self.stdout.write(
                self.style.WARNING(
                    f"  тур {fantasy_round.round} отдан под «уже сыграно»: календарный тур "
                    f"{calendar_round}, {len(matches)} матчей, дедлайн сдвинут в прошлое"
                )
            )
            scored.insert(0, fantasy_round)

        if len(scored) < wanted:
            raise CommandError(
                f"Посчитанных туров получилось {len(scored)} из {wanted}: сыгранных "
                "календарных туров, не занятых другими турами серии, больше нет. "
                "Загрузите календарь (make seed-mock) или запросите меньше "
                "(--scored-rounds)."
            )
        return sorted(scored, key=lambda fantasy_round: fantasy_round.deadline_at)[:wanted]

    def _squads(
        self,
        teams: list[FantasyTeam],
        rounds: list[FantasyRound],
        roster: dict[int, SeriesPlayer],
        budget: Decimal,
    ) -> int:
        """Составы соперников на посчитанные туры; возвращает число заведённых наборов.

        Состав меняется от тура к туру, и это не украшение: место в таблице обязано
        двигаться, а при одинаковых составах все туры дали бы один и тот же порядок и
        изменение места было бы нулём у каждого.

        Уже заведённый состав не перезаписывается — иначе повторный запуск сдвигал бы очки
        соперников, и «два прогона подряд» перестало бы означать «то же состояние».
        """
        written = 0
        for offset, fantasy_round in enumerate(rounds):
            for index, team in enumerate(teams):
                if FantasySquad.objects.filter(team=team, round=fantasy_round).exists():
                    continue
                squad = _build_squad(roster, budget, seed=index * len(rounds) + offset)
                FantasySquad.objects.bulk_create(
                    [
                        FantasySquad(
                            team=team,
                            round=fantasy_round,
                            player_id=player_id,
                            is_starter=True,
                            is_captain=player_id == squad.captain_id,
                            is_vice_captain=player_id == squad.vice_captain_id,
                        )
                        for player_id in squad.starters
                    ]
                    + [
                        FantasySquad(
                            team=team,
                            round=fantasy_round,
                            player_id=player_id,
                            is_starter=False,
                            bench_order=order,
                        )
                        for order, player_id in enumerate(squad.bench, start=1)
                    ]
                )
                # Остаток бюджета приводится к составу тем же вычитанием, каким его считает
                # `_charge_budget`: соперник с полным бюджетом и полным составом — состояние,
                # которого у живой команды не бывает, и в базе разработки его быть не должно.
                team.budget_left = budget - squad.price
                team.save(update_fields=["budget_left", "updated_at"])
                written += 1
        return written

    def _mini_leagues(
        self, series: FantasySeries, teams: list[FantasyTeam], *, full: bool
    ) -> list[FantasyLeague]:
        """Мини-лиги соперников: одна с местом для вступления, вторая — полная.

        Полная заводится только по флагу: набить её значит занять сто мест, и делать это
        по умолчанию означало бы, что обычный прогон оставляет базу без лиги, в которую
        можно вступить.
        """
        leagues = [self._mini_league(series, teams, JOINABLE_LEAGUE_NAME, teams[:5])]
        if full:
            leagues.append(
                self._mini_league(series, teams, FULL_LEAGUE_NAME, teams[:MINI_LEAGUE_LIMIT])
            )
        return leagues

    def _mini_league(
        self,
        series: FantasySeries,
        teams: list[FantasyTeam],
        name: str,
        members: list[FantasyTeam],
    ) -> FantasyLeague:
        league, _ = FantasyLeague.objects.get_or_create(
            series=series,
            kind=FantasyLeague.Kind.MINI,
            name=name,
            defaults={"owner": teams[0].user, "invite_code": generate_invite_code()},
        )
        FantasyLeagueEntry.objects.bulk_create(
            (FantasyLeagueEntry(league=league, team=team) for team in members),
            ignore_conflicts=True,
        )
        return league

    def _battle_report(self, series: FantasySeries, rounds: list[FantasyRound]) -> None:
        """Что получилось у битвы клубов — тем же расчётом, каким её увидит экран.

        Считается ПОСЛЕ пересчёта и продуктовой `battle.round_battle`, а не собственной
        арифметикой по снимку: в порог идут только болельщики С ИТОГОМ тура, и своя оценка
        разошлась бы с экраном ровно там, где стенд и должен предупреждать. Раскладка
        болельщиков задаётся нормой, а сойдётся ли она с порогом — зависит от того, сколько
        соперников заказано, поэтому число встреч со счётом человек обязан увидеть в выводе,
        а не на экране через десять минут.
        """
        counted = 0
        for fantasy_round in rounds:
            meetings = round_battle(fantasy_round).meetings
            played = sum(1 for meeting in meetings if meeting.played)
            counted += played
            line = (
                f"  тур {fantasy_round.round}: встреч со счётом {played}, "
                f"не состоялось {len(meetings) - played} (порог {series.min_fans_per_club})"
            )
            self.stdout.write(line if played else self.style.WARNING(line))
        if not counted:
            self.stdout.write(
                self.style.WARNING(
                    "  экран битвы будет пуст: болельщиков не хватило ни одному клубу. "
                    f"Соперников нужно около {sum(FANS_BY_POSITION)} (--rivals) либо порог "
                    "ниже (FantasySeries.min_fans_per_club в админке)."
                )
            )

    def _report(
        self,
        series: FantasySeries,
        teams: list[FantasyTeam],
        rounds: list[FantasyRound],
        written: int,
        leagues: list[FantasyLeague],
    ) -> None:
        """Вывод подробный: коды приглашения — то, ради чего команду и запускают (§11)."""
        self.stdout.write(
            f"Серия «{series.name_ru}»: соперников {len(teams)}, посчитанных туров "
            f"{len(rounds)}, заведено составов {written}."
        )
        for league in leagues:
            members = FantasyLeagueEntry.objects.filter(league=league).count()
            self.stdout.write(
                f"  мини-лига «{league.name}»: код {league.invite_code}, "
                f"участников {members} из {MINI_LEAGUE_LIMIT}"
            )
        self.stdout.write(
            self.style.SUCCESS(
                "Готово. Общая лига теперь длиннее страницы, изменение места за тур считается "
                "от предыдущего посчитанного тура."
            )
        )
        self.stdout.write(
            self.style.WARNING(
                "⚠ Команда разработки. Дедлайны отданных под «уже сыграно» туров сдвинуты в "
                f"прошлое; расписание возвращает setup_fantasy_rounds {series.pk}."
            )
        )


def _series_clubs(series: FantasySeries) -> list[int]:
    """Клубы, играющие в турнире серии в этом сезоне, — по календарю, а не по справочнику."""
    matches = Match.objects.filter(tournament=series.tournament, season=series.season)
    home = set(matches.values_list("home_team_id", flat=True))
    away = set(matches.values_list("away_team_id", flat=True))
    return sorted(home | away)


def _fan_targets(series: FantasySeries, club_ids: list[int]) -> dict[int, int]:
    """Сколько болельщиков положено каждому клубу — в порядке мест в таблице сезона.

    Клуб без строки в таблице встаёт в хвост: таблица наполняется сыгранными турами, и на
    свежей базе её может не быть вовсе — тогда порядок вырождается в порядок календаря, а
    раскладка остаётся неравномерной, просто без смысла «лидер популярнее».
    """
    ranked = list(
        Standing.objects.filter(
            tournament=series.tournament, season=series.season, team_id__in=club_ids
        )
        .order_by("position")
        .values_list("team_id", flat=True)
    )
    tail = [club_id for club_id in club_ids if club_id not in set(ranked)]
    last = FANS_BY_POSITION[-1]
    return {
        club_id: FANS_BY_POSITION[index] if index < len(FANS_BY_POSITION) else last
        for index, club_id in enumerate(ranked + tail)
    }


def _has_played_matches(fantasy_round: FantasyRound) -> bool:
    """Есть ли у тура серии хоть один сыгранный матч — то есть чему в нём начисляться."""
    return FantasyRoundMatch.objects.filter(
        round=fantasy_round, match__status=Match.Status.FINISHED
    ).exists()


def _played_calendar_rounds(series: FantasySeries) -> list[int]:
    """Календарные туры с сыгранными матчами — сначала доигранные целиком, потом свежие.

    Порядок именно такой, а не «от последнего к первому»: сезон идёт, и последний тур с
    хоть одним сыгранным матчем бывает начатым — в базе разработки в календарном туре 25
    сыгран один матч из восьми. Первый прогон команды поэтому дал туру 41 начисление на
    тридцать соперников: у большинства ни один игрок в этот матч не попал, и таблица лиги
    вышла из одинаковых нулей вместо разброса, ради которого фикстура и нужна.
    """
    rows = (
        Match.objects.filter(
            tournament=series.tournament,
            season=series.season,
            status=Match.Status.FINISHED,
        )
        .values("round")
        .annotate(played=Count("pk"))
    )
    numbers = [(row["played"], row["round"]) for row in rows if row["round"] is not None]
    return [number for _, number in sorted(numbers, reverse=True)]


def _build_squad(roster: dict[int, SeriesPlayer], budget: Decimal, *, seed: int) -> Squad:
    """Набор пятнадцати из прайс-листа: законный по схеме, лимиту клубов и бюджету.

    Правила не переписаны: разбивка по линиям — `SQUAD_SCHEME`, лимит клуба —
    `MAX_PLAYERS_PER_CLUB`, схема старта — `formation_is_valid`, то есть ровно те, по
    которым состав проверяет `set_squad`. Здесь только выбор, кого из подходящих взять.

    [seed] разводит составы: соперники обязаны набрать разное, иначе таблица лиги будет
    состоять из одинаковых сумм, а место — из одного разделённого места на всех.

    Собирается в два прохода, и второй обязателен. Первый разбирает линии со сдвигом от
    [seed] — так у каждого соперника свои пятнадцать. Но сдвиг не знает про деньги и легко
    уводит набор за бюджет серии (первый же прогон: 102.9 при бюджете 100), поэтому второй
    проход меняет самых дорогих на самых дешёвых свободных той же линии, пока набор не
    влезет. Дорогих меняем первыми: так теряется меньше всего игроков, и составы остаются
    разными — заменяется хвост, а не весь набор.
    """
    by_line: dict[str, list[int]] = {}
    for position in SQUAD_SCHEME:
        line = sorted(
            (player_id for player_id, row in roster.items() if row.position == position),
            key=lambda player_id: (roster[player_id].price, player_id),
        )
        if not line:
            raise CommandError(f"В прайс-листе серии нет ни одного игрока линии {position}.")
        by_line[position] = line

    picked: list[int] = []
    clubs: Counter[int] = Counter()
    for position, needed in SQUAD_SCHEME.items():
        line = by_line[position]
        # Сдвиг по линии — то, чем составы соперников отличаются друг от друга. Начало
        # берётся от `seed`, дальше идём по кругу, пропуская тех, кто упирается в лимит клуба.
        start = (seed * needed) % len(line)
        taken = 0
        for step in range(len(line)):
            player_id = line[(start + step) % len(line)]
            club_id = roster[player_id].club_id
            if club_id is not None and clubs[club_id] >= MAX_PLAYERS_PER_CLUB:
                continue
            picked.append(player_id)
            if club_id is not None:
                clubs[club_id] += 1
            taken += 1
            if taken == needed:
                break
        if taken < needed:
            raise CommandError(
                f"Из прайс-листа не собрать линию {position}: подходящих игроков "
                f"{taken} из {needed} при лимите {MAX_PLAYERS_PER_CLUB} из одного клуба."
            )

    picked = _fit_budget(picked, by_line, roster, budget)

    starters: list[int] = []
    bench: list[int] = []
    for position, on_pitch in STARTING_LINES.items():
        line = [player_id for player_id in picked if roster[player_id].position == position]
        starters.extend(line[:on_pitch])
        bench.extend(line[on_pitch:])

    price = _price_of(picked, roster)
    _assert_legal(starters, bench, roster, price, budget)
    # Капитан — самый дорогой в старте: он и в жизни выбирается так, а очки капитана
    # удваиваются, то есть разброс сумм между соперниками от этого только честнее.
    #
    # Вице — следующий по цене, а НЕ первый в списке старта: первым бывает и сам капитан
    # (вратарь дороже всех — состояние редкое, но законное), и тогда одна строка состава
    # получала обе повязки, а констрейнт `fantasysquad_captain_is_not_vice` ронял всю
    # раскладку стенда. При тридцати соперниках это не встречалось ни разу, при восьмидесяти
    # пяти встретилось на третьем (этап 7 недели 12).
    by_price = sorted(starters, key=lambda player_id: (roster[player_id].price, player_id))
    captain_id = by_price[-1]
    vice_captain_id = by_price[-2]
    return Squad(
        starters=starters,
        bench=bench,
        captain_id=captain_id,
        vice_captain_id=vice_captain_id,
        price=price,
    )


def _clubs_of(squad: list[int], roster: dict[int, SeriesPlayer]) -> Counter[int]:
    """Сколько игроков набора приходится на каждый клуб.

    Игрок без клуба в счёт не идёт — тем же правилом, каким лимит §4.1 считает `set_squad`:
    иначе безклубные сошлись бы в один «клуб» и уперлись в лимит там, где клуба нет вовсе.
    """
    return Counter(
        club_id
        for club_id in (roster[player_id].club_id for player_id in squad)
        if club_id is not None
    )


def _club_has_room(player_id: int, roster: dict[int, SeriesPlayer], clubs: Counter[int]) -> bool:
    """Не упирается ли клуб игрока в лимит «три из одного» (§4.1)."""
    club_id = roster[player_id].club_id
    return club_id is None or clubs[club_id] < MAX_PLAYERS_PER_CLUB


def _price_of(squad: list[int], roster: dict[int, SeriesPlayer]) -> Decimal:
    """Цена набора — сумма замороженных серией цен."""
    return sum((roster[player_id].price for player_id in squad), Decimal("0"))


def _fit_budget(
    picked: list[int],
    by_line: dict[str, list[int]],
    roster: dict[int, SeriesPlayer],
    budget: Decimal,
) -> list[int]:
    """Уложить набор в бюджет серии, меняя дорогих на дешёвых свободных той же линии.

    Замена идёт строго внутри линии и с тем же лимитом клуба, поэтому набор остаётся
    законным по схеме §4.1 — второй раз эти правила здесь не записаны, меняется только
    цена. Терминируется тем, что самый дешёвый законный набор в бюджет влезает по
    построению прайс-листа (`seed_fantasy_prices` держит это тестом).
    """
    squad = list(picked)
    while _price_of(squad, roster) > budget:
        # Дорогие уходят первыми: одна такая замена приближает к бюджету сильнее любой
        # другой, то есть состав портится минимально.
        victim = max(squad, key=lambda player_id: (roster[player_id].price, player_id))
        clubs = _clubs_of([player_id for player_id in squad if player_id != victim], roster)
        line = by_line[roster[victim].position]
        replacement = next(
            (
                player_id
                for player_id in line
                if player_id not in squad and _club_has_room(player_id, roster, clubs)
            ),
            None,
        )
        if replacement is None or roster[replacement].price >= roster[victim].price:
            raise CommandError(
                f"Набор не уложить в бюджет {budget}: дешевле {roster[victim].price} на линии "
                f"{roster[victim].position} свободных игроков нет."
            )
        squad[squad.index(victim)] = replacement
    return squad


def _assert_legal(
    starters: list[int],
    bench: list[int],
    roster: dict[int, SeriesPlayer],
    price: Decimal,
    budget: Decimal,
) -> None:
    """Упасть, если собранный состав не прошёл бы проверки `set_squad`.

    Проверка здесь потому, что записи идут строками, минуя единственную точку изменения
    состава (докстрока модуля): незаконный состав в базе разработки — это экран, который
    ведёт себя не так, как у пользователя, то есть фикстура, прячущая дефект вместо того
    чтобы его показать.
    """
    squad = frozenset(starters) | frozenset(bench)
    if len(squad) != SQUAD_SIZE or len(bench) != BENCH_SIZE:
        raise CommandError(
            f"Собран состав из {len(squad)} игроков со скамейкой {len(bench)}: "
            f"ожидалось {SQUAD_SIZE} и {BENCH_SIZE}."
        )
    lines = Counter(roster[player_id].position for player_id in squad)
    if lines != Counter(SQUAD_SCHEME):
        raise CommandError(f"Собранный состав не проходит по линиям: {dict(lines)}.")
    positions = {player_id: roster[player_id].position for player_id in squad}
    if not formation_is_valid(frozenset(starters), positions):
        raise CommandError("Собранная стартовая одиннадцатка не проходит по схеме §4.1.")
    if price > budget:
        raise CommandError(f"Собранный состав стоит {price} при бюджете серии {budget}.")
