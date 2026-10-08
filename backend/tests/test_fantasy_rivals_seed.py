"""Критерии приёмки этапа 7 недели 6: дев-фикстура соперников, лиг и посчитанных туров.

Отдельным файлом по той же причине, что и у `seed_fantasy_prices`: команда — инструмент
разработки, и проверяется её поведение (идемпотентность, законность собранного состава,
громкий отказ), а не арифметика §4.2, которую она у движка только заимствует.

Главное свойство здесь — **состав, который команда пишет строками, законен**. Записи идут
мимо `lineup.set_squad` (посчитанный тур закрыт, а та точка требует открытого), и незаконный
состав в базе разработки означал бы экран, который ведёт себя не так, как у пользователя, —
то есть фикстуру, прячущую дефект вместо того, чтобы его показать.
"""

from collections import Counter
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone
from pytest_django.fixtures import SettingsWrapper

from apps.accounts.models import User
from apps.catalog.models import Player, Team, Tournament
from apps.fantasy.leagues import MINI_LEAGUE_LIMIT
from apps.fantasy.lineup import BENCH_SIZE, MAX_PLAYERS_PER_CLUB, SQUAD_SCHEME, SQUAD_SIZE
from apps.fantasy.management.commands.seed_fantasy_rivals import (
    FANS_BY_POSITION,
    RIVAL_PHONE_PREFIX,
)
from apps.fantasy.models import (
    FantasyLeague,
    FantasyLeagueEntry,
    FantasyPointsEntry,
    FantasyRound,
    FantasyRoundFan,
    FantasyRoundMatch,
    FantasyRoundScore,
    FantasySeries,
    FantasySquad,
    FantasyTeam,
    PlayerPrice,
)
from apps.matches.models import Lineup, Match
from apps.standings.models import Standing

# Прайс-лист фикстуры шире схемы: линии с запасом нужны, чтобы у соперников получались
# РАЗНЫЕ пятнадцать. При линии ровно по схеме выбор один, все составы совпали бы, и тест
# на разброс сумм в таблице лиги проверял бы совпадение, а не разброс.
ROSTER: dict[str, int] = {
    Player.Position.GOALKEEPER: 3,
    Player.Position.DEFENDER: 7,
    Player.Position.MIDFIELDER: 7,
    Player.Position.FORWARD: 5,
}


@pytest.fixture(autouse=True)
def debug_mode(settings: SettingsWrapper) -> None:
    """Команда работает только при `DEBUG` (`_refuse_outside_debug`), а тесты идут без него.

    `DEBUG=False` под тестами ставит не наша настройка, а pytest-django — как это делает и
    тест-раннер Django, чтобы поведение, зависящее от отладочного режима, не проскочило мимо
    проверки. Поэтому режим включается здесь явно, а тест самого гарда выключает его обратно.
    """
    settings.DEBUG = True


@pytest.fixture
def priced_series(series: FantasySeries, match: Match, home_team: Team) -> FantasySeries:
    """Серия с прайс-листом шире схемы §4.1 и одним сыгранным матчем в календаре."""
    number = 0
    for position, count in ROSTER.items():
        for _ in range(count):
            number += 1
            # Свой клуб на игрока: лимит «три из одного» (§4.1) иначе отклонял бы наборы по
            # причине, к фикстуре отношения не имеющей.
            club = Team.objects.create(
                name_kk=f"Клуб {number}", name_ru=f"Клуб {number}", name_en=f"Club {number}"
            )
            player = Player.objects.create(
                first_name="Ойыншы",
                last_name=f"Нөмір{number}",
                position=position,
                jersey_number=number,
                team=club,
            )
            PlayerPrice.objects.create(
                series=series,
                player=player,
                price=Decimal("5.0") + Decimal("0.1") * number,
                position=position,
                club=club,
            )
            Lineup.objects.create(
                match=match,
                team=home_team,
                player=player,
                jersey_number=number,
                position=position,
                is_starter=number <= 11,
            )
    return series


def played_round(series: FantasySeries, match: Match, number: int, days: int) -> FantasyRound:
    """Тур серии, которому уже отданы сыгранные матчи, — то, с чего команда начинает."""
    fantasy_round = FantasyRound.objects.create(
        series=series,
        round=number,
        deadline_at=timezone.now() - timedelta(days=days),
        status=FantasyRound.Status.PROVISIONAL,
    )
    FantasyRoundMatch.objects.create(series=series, round=fantasy_round, match=match)
    return fantasy_round


def rivals_of(series: FantasySeries) -> list[FantasyTeam]:
    return list(
        FantasyTeam.objects.filter(
            series=series, user__phone__startswith=RIVAL_PHONE_PREFIX
        ).order_by("pk")
    )


@pytest.mark.django_db
def test_seeded_squads_are_legal_and_scored(priced_series: FantasySeries, match: Match) -> None:
    """Критерий: соперники заведены, их составы законны, очки посчитаны движком.

    Законность проверяется теми же правилами §4.1, что и у `set_squad`: пятнадцать
    игроков, скамейка из четырёх, точная разбивка по линиям, лимит клуба и бюджет серии.
    """
    fantasy_round = played_round(priced_series, match, number=23, days=2)

    call_command("seed_fantasy_rivals", priced_series.pk, rivals=3, scored_rounds=1)

    teams = rivals_of(priced_series)
    assert len(teams) == 3
    for team in teams:
        rows = list(FantasySquad.objects.filter(team=team, round=fantasy_round))
        assert len(rows) == SQUAD_SIZE
        assert len([row for row in rows if not row.is_starter]) == BENCH_SIZE
        assert len([row for row in rows if row.is_captain]) == 1
        prices = {
            price.player_id: price for price in PlayerPrice.objects.filter(series=priced_series)
        }
        assert Counter(prices[row.player_id].position for row in rows) == Counter(SQUAD_SCHEME)
        clubs = Counter(prices[row.player_id].club_id for row in rows)
        assert max(clubs.values()) <= MAX_PLAYERS_PER_CLUB
        assert sum((prices[row.player_id].price for row in rows), Decimal("0")) <= (
            priced_series.budget
        )
        # Остаток бюджета приведён к составу — как это делает `_charge_budget`.
        assert team.budget_left < priced_series.budget

    # Очки посчитаны пересчётом, а не выписаны фикстурой.
    assert FantasyRoundScore.objects.filter(round=fantasy_round, team__in=teams).count() == 3


@pytest.mark.django_db
def test_second_run_adds_neither_teams_nor_squads_nor_entries(
    priced_series: FantasySeries, match: Match
) -> None:
    """Идемпотентность — то же требование, что у `seed_fantasy_prices` и `setup_*`."""
    played_round(priced_series, match, number=23, days=2)
    call_command("seed_fantasy_rivals", priced_series.pk, rivals=3, scored_rounds=1)

    before = (
        FantasyTeam.objects.count(),
        FantasySquad.objects.count(),
        FantasyLeagueEntry.objects.count(),
        FantasyLeague.objects.count(),
    )
    call_command("seed_fantasy_rivals", priced_series.pk, rivals=3, scored_rounds=1)

    assert (
        FantasyTeam.objects.count(),
        FantasySquad.objects.count(),
        FantasyLeagueEntry.objects.count(),
        FantasyLeague.objects.count(),
    ) == before


@pytest.mark.django_db
def test_rivals_get_different_squads_so_the_table_has_an_order(
    priced_series: FantasySeries, match: Match
) -> None:
    """Критерий фикстуры: суммы соперников расходятся, иначе таблица — одно место на всех.

    Проверяется не «очки разные» (их даёт движок и данные матча), а то, ради чего фикстура
    и разводит наборы: пятнадцать у соперников не совпадают.
    """
    fantasy_round = played_round(priced_series, match, number=23, days=2)

    call_command("seed_fantasy_rivals", priced_series.pk, rivals=3, scored_rounds=1)

    squads = {
        team.pk: frozenset(
            FantasySquad.objects.filter(team=team, round=fantasy_round).values_list(
                "player_id", flat=True
            )
        )
        for team in rivals_of(priced_series)
    }
    assert len(set(squads.values())) == 3


@pytest.mark.django_db
def test_second_scored_round_comes_from_a_played_calendar_round(
    priced_series: FantasySeries, match: Match, tournament: Tournament, home_team: Team
) -> None:
    """Критерий: второй посчитанный тур наводится на сыгранный календарный, а не на открытый.

    Изменение места за тур существует только начиная со второго посчитанного тура, и взять
    его в серии будущих туров больше негде. Открытый тур при этом остаётся открытым: очков
    в нём нет, и объявить его посчитанным значило бы показать в таблице ноль у всех.
    """
    played_round(priced_series, match, number=23, days=2)
    donor = FantasyRound.objects.create(
        series=priced_series,
        round=24,
        deadline_at=timezone.now() + timedelta(days=5),
    )
    # Второй сыгранный календарный тур — то, чем донору и наполняться.
    second = Match.objects.create(
        tournament=tournament,
        season=priced_series.season,
        round=21,
        home_team=home_team,
        away_team=Team.objects.create(name_kk="Тобыл", name_ru="Тобол", name_en="Tobol"),
        kickoff_at=timezone.now() - timedelta(days=30),
        status=Match.Status.FINISHED,
        home_score=1,
        away_score=0,
    )

    call_command("seed_fantasy_rivals", priced_series.pk, rivals=2, scored_rounds=2)

    donor.refresh_from_db()
    assert donor.status == FantasyRound.Status.PROVISIONAL
    assert donor.deadline_at < timezone.now()
    assert list(
        FantasyRoundMatch.objects.filter(round=donor).values_list("match_id", flat=True)
    ) == [second.pk]


@pytest.mark.django_db
def test_full_league_without_enough_rivals_is_a_loud_refusal(
    priced_series: FantasySeries, match: Match
) -> None:
    """§11: пустота обязана быть громкой. Полупустая «полная» лига проверяла бы не тот отказ."""
    played_round(priced_series, match, number=23, days=2)

    with pytest.raises(CommandError, match=str(MINI_LEAGUE_LIMIT)):
        call_command(
            "seed_fantasy_rivals", priced_series.pk, rivals=3, scored_rounds=1, full_league=True
        )


@pytest.mark.django_db
def test_command_refuses_to_run_outside_debug(
    priced_series: FantasySeries, match: Match, settings: SettingsWrapper
) -> None:
    """Долг недели 6: без гарда запуск в бою переписал бы очки живым пользователям.

    Проверяется не только отказ, но и то, что до записи дело не дошло: гард стоит раньше
    разбора аргументов, поэтому ни соперника, ни сдвинутого дедлайна не появляется.
    """
    played_round(priced_series, match, number=23, days=2)
    deadline_before = FantasyRound.objects.get(series=priced_series, round=23).deadline_at
    settings.DEBUG = False

    with pytest.raises(CommandError, match="DEBUG"):
        call_command("seed_fantasy_rivals", priced_series.pk, rivals=3, scored_rounds=1)

    assert not FantasyTeam.objects.filter(user__phone__startswith=RIVAL_PHONE_PREFIX).exists()
    assert FantasyRound.objects.get(series=priced_series, round=23).deadline_at == deadline_before


@pytest.mark.django_db
def test_played_round_is_adopted_instead_of_eating_the_future(
    priced_series: FantasySeries, match: Match
) -> None:
    """Критерий этапа 5 недели 11: прошедший тур заводится рецептом, а будущее остаётся.

    Без `--played-round` посчитанным становится ПОСЛЕДНИЙ тур серии — и вместе с ним у стенда
    пропадают ближайшие матчи, то есть то место, где панель игрока показывает сложность
    соперника. Раньше такой тур заводили руками, и он переживал ровно до следующей пересборки.
    """
    upcoming = FantasyRound.objects.create(
        series=priced_series,
        round=24,
        deadline_at=timezone.now() + timedelta(days=5),
    )

    call_command(
        "seed_fantasy_rivals",
        priced_series.pk,
        rivals=2,
        scored_rounds=1,
        played_round=[match.round],
    )

    adopted = FantasyRound.objects.get(series=priced_series, round=match.round)
    assert adopted.deadline_at < timezone.now()
    assert list(
        FantasyRoundMatch.objects.filter(round=adopted).values_list("match_id", flat=True)
    ) == [match.pk]
    assert FantasyRoundScore.objects.filter(round=adopted).exists(), "тур посчитан"

    upcoming.refresh_from_db()
    assert upcoming.deadline_at > timezone.now(), "будущий тур остался будущим"
    assert not FantasyRoundMatch.objects.filter(round=upcoming).exists()


@pytest.mark.django_db
def test_frozen_round_is_recalculated_and_refrozen(
    priced_series: FantasySeries, match: Match
) -> None:
    """Зафиксированный тур на стенде пересчитывается, а фиксация возвращается на место.

    Грабля этапа 2 недели 11: seed отдал «начислений 0», потому что тур стоял `final`, а
    зафиксированный тур пересчёт не трогает намеренно. Полчаса ушло на поиски в пересчёте,
    который был ни при чём.
    """
    frozen = played_round(priced_series, match, number=match.round, days=2)
    frozen.status = FantasyRound.Status.FINAL
    frozen.save(update_fields=["status"])

    call_command("seed_fantasy_rivals", priced_series.pk, rivals=2, scored_rounds=1)

    frozen.refresh_from_db()
    assert frozen.status == FantasyRound.Status.FINAL, "фиксация вернулась"
    assert FantasyRoundScore.objects.filter(round=frozen).exists(), "и тур всё же посчитан"


@pytest.mark.django_db
def test_played_round_without_finished_matches_is_a_loud_refusal(
    priced_series: FantasySeries, match: Match
) -> None:
    """§11: начислять нечему — сказать об этом, а не завести пустой тур."""
    played_round(priced_series, match, number=23, days=2)

    with pytest.raises(CommandError, match="нет сыгранных матчей"):
        call_command(
            "seed_fantasy_rivals", priced_series.pk, rivals=2, scored_rounds=1, played_round=[99]
        )


@pytest.mark.django_db
def test_two_played_rounds_are_adopted_each_with_its_own_deadline(
    priced_series: FantasySeries, match: Match, home_team: Team, away_team: Team
) -> None:
    """Критерий этапа 7 недели 12: посчитанных туров на стенде два, и оба — настоящие.

    Одного тура механикам недели не хватает: изменение места в таблице существует только
    начиная со второго, а движение по шкале уровней по одному туру не отличить от стартовой
    ступени. Донор из будущего (`_scored_rounds`) второй тур тоже даст, но с ВЫДУМАННЫМ
    дедлайном «неделей раньше» — а фазы рейтинга группируют туры по месяцу дедлайна, то есть
    выдуманная дата поехала бы в название фазы.
    """
    assert match.kickoff_at is not None
    earlier = Match.objects.create(
        tournament=priced_series.tournament,
        season=priced_series.season,
        round=22,
        home_team=away_team,
        away_team=home_team,
        kickoff_at=match.kickoff_at - timedelta(days=40),
        status=Match.Status.FINISHED,
        home_score=1,
        away_score=1,
    )
    # Протоколы раннего тура: без них начислять нечего, и «посчитан» значило бы «пуст».
    for lineup in Lineup.objects.filter(match=match):
        Lineup.objects.create(
            match=earlier,
            team=away_team,
            player=lineup.player,
            jersey_number=lineup.jersey_number,
            position=lineup.position,
            is_starter=lineup.is_starter,
        )

    call_command(
        "seed_fantasy_rivals",
        priced_series.pk,
        rivals=2,
        scored_rounds=2,
        played_round=[earlier.round, match.round],
    )

    adopted = {
        fantasy_round.round: fantasy_round
        for fantasy_round in FantasyRound.objects.filter(
            series=priced_series, round__in=[earlier.round, match.round]
        )
    }
    assert set(adopted) == {earlier.round, match.round}
    for number, source in ((earlier.round, earlier), (match.round, match)):
        kickoff = source.kickoff_at
        assert kickoff is not None
        assert adopted[number].deadline_at < kickoff, "дедлайн до первого матча тура"
        assert adopted[number].deadline_at > kickoff - timedelta(days=1), (
            "и он взят у САМОГО тура, а не придуман сдвигом на неделю назад"
        )
        assert FantasyRoundScore.objects.filter(round=adopted[number]).exists(), "тур посчитан"


@pytest.mark.django_db
def test_fans_are_spread_by_table_place_and_not_evenly(
    priced_series: FantasySeries, match: Match, home_team: Team, away_team: Team
) -> None:
    """Критерий этапа 7 недели 12: у клубов РАЗНЫЕ болельщики, и разница идёт от таблицы.

    Ровная раскладка (по кругу) давала каждому клубу поровну, и при пороге участия пять на
    стенде не состоялась бы ни одна встреча — на этапе 3 недели 12 из-за этого временно
    правили сам порог. Неравенство привязано к месту в таблице: у лидера болельщиков больше.
    """
    Standing.objects.create(
        tournament=priced_series.tournament, season=priced_series.season, team=away_team, position=1
    )
    Standing.objects.create(
        tournament=priced_series.tournament, season=priced_series.season, team=home_team, position=2
    )
    played_round(priced_series, match, number=23, days=2)

    call_command("seed_fantasy_rivals", priced_series.pk, rivals=15, scored_rounds=1)

    fans = Counter(team.user.favorite_team_id for team in rivals_of(priced_series))
    assert fans[away_team.pk] == FANS_BY_POSITION[0]
    assert fans[home_team.pk] == FANS_BY_POSITION[1]
    assert fans[away_team.pk] > fans[home_team.pk], "лидер таблицы популярнее"


def test_the_tail_of_the_table_stays_under_the_threshold() -> None:
    """Норма раскладки обязана оставить хвост без порога — иначе экран прячет половину себя.

    Встреча, не состоявшаяся по нехватке болельщиков, — законный исход механики и отдельная
    строка на экране (`Outcome.SKIPPED`). Стенд, где порог берут все, показал бы только
    встречи со счётом, и второй ветки никто бы не увидел до боя.
    """
    threshold = FantasySeries._meta.get_field("min_fans_per_club").default
    assert FANS_BY_POSITION[-1] < threshold and FANS_BY_POSITION[-2] < threshold
    assert all(count >= threshold for count in FANS_BY_POSITION[:-2]), (
        "а все остальные клубы порог берут: большинство встреч обязано состояться"
    )


@pytest.mark.django_db
def test_freeze_fans_snapshots_even_teams_created_after_the_deadline(
    priced_series: FantasySeries, match: Match, home_team: Team
) -> None:
    """Критерий этапа 7 недели 12: снимок болельщиков пишется, иначе экран битвы пуст.

    Заморозка берёт команды, существовавшие НА ДЕДЛАЙНЕ, а стенд заводит их сегодня при
    дедлайне посчитанного тура в прошлом — снимок выходил пустым, и на этапе 3 недели 12 его
    дописывали руками. Живая команда тестового аккаунта проверяется отдельно от соперников:
    без её строки в битве не будет «моего клуба».
    """
    fantasy_round = played_round(priced_series, match, number=23, days=2)
    owner = User.objects.create(
        phone="+77010000001", username="+77010000001", favorite_team=home_team
    )
    mine = FantasyTeam.objects.create(user=owner, series=priced_series, name="Менің командам")
    assert mine.created_at > fantasy_round.deadline_at, "заведена уже после дедлайна"

    call_command("seed_fantasy_rivals", priced_series.pk, rivals=2, scored_rounds=1)
    assert not FantasyRoundFan.objects.filter(round=fantasy_round).exists(), (
        "без флага команда чужих команд не трогает"
    )

    call_command(
        "seed_fantasy_rivals", priced_series.pk, rivals=2, scored_rounds=1, freeze_fans=True
    )

    assert FantasyRoundFan.objects.filter(round=fantasy_round, team=mine).get().club_id == (
        home_team.pk
    )
    assert FantasyRoundFan.objects.filter(round=fantasy_round).count() == 3, "соперники и моя"


@pytest.mark.django_db
def test_the_most_expensive_goalkeeper_does_not_get_both_armbands(
    priced_series: FantasySeries, match: Match
) -> None:
    """Капитан и вице — разные игроки, даже когда самый дорогой в старте стоит первым.

    Вице раньше брался позицией в списке (`starters[0]`), а первым в старте идёт вратарь.
    Стоит вратарю оказаться дороже всех — и одна строка состава получает обе повязки, а
    `fantasysquad_captain_is_not_vice` роняет раскладку стенда целиком. При тридцати
    соперниках такой прайс-лист не попадался, при восьмидесяти пяти попался (этап 7 недели 12).
    """
    keeper = PlayerPrice.objects.filter(
        series=priced_series, position=Player.Position.GOALKEEPER
    ).first()
    assert keeper is not None
    keeper.price = Decimal("12.0")
    keeper.save(update_fields=["price"])
    played_round(priced_series, match, number=23, days=2)

    call_command("seed_fantasy_rivals", priced_series.pk, rivals=2, scored_rounds=1)

    assert not FantasySquad.objects.filter(is_captain=True, is_vice_captain=True).exists()
    assert FantasySquad.objects.filter(is_captain=True).count() == 2, "по капитану на команду"
    assert FantasySquad.objects.filter(is_vice_captain=True).count() == 2


@pytest.mark.django_db
def test_squad_round_gets_squads_without_points(priced_series: FantasySeries) -> None:
    """Стенд повтора: соперники собирают состав на открытый тур, очков до матчей нет."""
    open_round = FantasyRound.objects.create(
        series=priced_series, round=1, deadline_at=timezone.now() + timedelta(hours=2)
    )

    call_command(
        "seed_fantasy_rivals", priced_series.pk, rivals=2, scored_rounds=0, squad_round=[1]
    )

    assert FantasySquad.objects.filter(round=open_round).count() == 2 * 15
    open_round.refresh_from_db()
    assert open_round.status == FantasyRound.Status.UPCOMING
    assert not FantasyPointsEntry.objects.filter(round=open_round).exists()


@pytest.mark.django_db
def test_squad_round_that_is_already_closed_is_a_loud_refusal(
    priced_series: FantasySeries, match: Match
) -> None:
    played_round(priced_series, match, number=1, days=1)

    with pytest.raises(CommandError, match="нет открытого тура 1"):
        call_command(
            "seed_fantasy_rivals", priced_series.pk, rivals=2, scored_rounds=0, squad_round=[1]
        )

    assert not FantasySquad.objects.exists()


@pytest.mark.django_db
def test_replay_stand_lets_the_command_run_without_debug(
    priced_series: FantasySeries, settings: SettingsWrapper
) -> None:
    """Стенд закрытого теста на VPS — боевые настройки, но не боевая база."""
    FantasyRound.objects.create(
        series=priced_series, round=1, deadline_at=timezone.now() + timedelta(hours=2)
    )
    settings.DEBUG = False
    settings.QFL_DATA_PROVIDER = "replay"
    settings.QFL_REPLAY_STAND = True

    call_command(
        "seed_fantasy_rivals", priced_series.pk, rivals=2, scored_rounds=0, squad_round=[1]
    )

    assert len(rivals_of(priced_series)) == 2
