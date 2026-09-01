"""Критерии приёмки этапа 2 недели 5: состав из пятнадцати, бюджет и лимит по клубам (§4.1).

Проверяется точка записи состава, а не HTTP: `set_squad` объявлена единственным местом, где
состав меняется, и §11 требует, чтобы валидация жила на бэкенде. Ни один тест здесь не делает
запроса — эндпоинт появится этапом 4 и добавит к этим правилам только конверт ответа.

Отказы сверяются по машинному коду, а не по типу исключения: код — это то, что уезжает
клиенту в `{code, detail, fields}` и по чему он выбирает подпись из локалей. Тип же у них один
общий, и тест на тип не отличил бы перерасход бюджета от лишнего вратаря.
"""

from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.catalog.models import Player, Team
from apps.fantasy.lineup import MAX_PLAYERS_PER_CLUB, set_squad
from apps.fantasy.models import (
    FantasyRound,
    FantasySeries,
    FantasySquad,
    FantasyTeam,
    FantasyTransfer,
    ForeignSeriesError,
    PlayerPrice,
)
from apps.fantasy.transfers import Chip, cancel_chip, play_chip
from tests.conftest import Squad

# Разбивка пятнадцати по §4.1: 2 вратаря, 5 защитников, 5 полузащитников, 3 нападающих.
# Первые одиннадцать — законный старт (1 ВР, 4 ЗАЩ, 4 ПЗ, 2 НАП), последние четыре — скамейка
# по одному на линию. Порядок важен: тесты режут этот список на старт и скамейку срезами.
SQUAD_SCHEME = (
    Player.Position.GOALKEEPER,
    *(Player.Position.DEFENDER,) * 4,
    *(Player.Position.MIDFIELDER,) * 4,
    *(Player.Position.FORWARD,) * 2,
    Player.Position.GOALKEEPER,
    Player.Position.DEFENDER,
    Player.Position.MIDFIELDER,
    Player.Position.FORWARD,
)


@pytest.fixture
def open_round(fantasy_round: FantasyRound) -> FantasyRound:
    """Тур с дедлайном впереди: иначе `set_squad` откажет заморозкой, а не проверкой состава."""
    fantasy_round.deadline_at = timezone.now() + timedelta(hours=1)
    fantasy_round.save(update_fields=["deadline_at"])
    return fantasy_round


@pytest.fixture
def team(series: FantasySeries) -> FantasyTeam:
    """Команда без составов: состав выставляет сам тест, через проверяемую точку записи."""
    user = get_user_model().objects.create_user(username="fan", password="x")
    return FantasyTeam.objects.create(user=user, series=series, name="Менің құрамым")


def _fifteen(
    squad: Squad, side: Team, *, clubs: tuple[Team, ...] = ()
) -> tuple[list[Player], list[Player]]:
    """Пятнадцать игроков по схеме §4.1: одиннадцать в старт, четыре на скамейку.

    [clubs] раздаёт клубы по кругу — так собирается состав, который лимит по клубам обязан
    отклонить. По умолчанию у каждого игрока клуб свой (`Squad`), то есть лимит не мешает.
    """
    players = [
        squad.add(side, position, club=clubs[index % len(clubs)] if clubs else None)
        for index, position in enumerate(SQUAD_SCHEME)
    ]
    return players[:11], players[11:]


def _picks(starters: list[Player], bench: list[Player]) -> dict[str, Any]:
    return {
        "starters": [player.pk for player in starters],
        "bench": [player.pk for player in bench],
        "captain_id": starters[5].pk,
        "vice_captain_id": starters[6].pk,
    }


def _code_of(excinfo: Any) -> str:
    return str(excinfo.value.code)


@pytest.mark.django_db
def test_valid_fifteen_is_written_and_leaves_the_budget(
    squad: Squad,
    home_team: Team,
    open_round: FantasyRound,
    team: FantasyTeam,
) -> None:
    """База остальных тестов: законный состав проходит, и остаток бюджета появляется числом."""
    starters, bench = _fifteen(squad, home_team)

    set_squad(team, open_round, **_picks(starters, bench))

    assert FantasySquad.objects.filter(team=team, round=open_round).count() == 15
    # Пятнадцать по 5.0 из бюджета 100.0 — остаток 25.0. До этапа 2 поле не писал никто.
    team.refresh_from_db()
    assert team.budget_left == Decimal("25.0")


@pytest.mark.django_db
@pytest.mark.parametrize("dropped", [0, 14])
def test_fourteen_players_are_rejected_before_anything_is_written(
    squad: Squad,
    home_team: Team,
    open_round: FantasyRound,
    team: FantasyTeam,
    dropped: int,
) -> None:
    """§10 DoD: неполный состав отклоняется до записи — в БД не остаётся половины состава."""
    starters, bench = _fifteen(squad, home_team)
    kept = [player for index, player in enumerate(starters + bench) if index != dropped]

    with pytest.raises(Exception) as excinfo:
        set_squad(
            team,
            open_round,
            starters=[player.pk for player in kept[:10]],
            bench=[player.pk for player in kept[10:]],
            captain_id=kept[5].pk,
            vice_captain_id=kept[6].pk,
        )

    assert _code_of(excinfo) == "squad_size"
    assert not FantasySquad.objects.filter(team=team).exists()


@pytest.mark.django_db
def test_sixteenth_player_is_rejected(
    squad: Squad, home_team: Team, open_round: FantasyRound, team: FantasyTeam
) -> None:
    """Шестнадцатый на скамейке — тот же отказ, что и четырнадцатый: состав ровно пятнадцать."""
    starters, bench = _fifteen(squad, home_team)
    extra = squad.add(home_team, Player.Position.DEFENDER)

    with pytest.raises(Exception) as excinfo:
        set_squad(
            team,
            open_round,
            starters=[player.pk for player in starters],
            bench=[player.pk for player in [*bench, extra]],
            captain_id=starters[5].pk,
            vice_captain_id=starters[6].pk,
        )

    assert _code_of(excinfo) == "squad_bench"
    assert not FantasySquad.objects.filter(team=team).exists()


@pytest.mark.django_db
def test_bench_of_three_is_rejected(
    squad: Squad, home_team: Team, open_round: FantasyRound, team: FantasyTeam
) -> None:
    """Скамейка ровно четыре: на трёх автозамена осталась бы без игрока одной из линий."""
    starters, bench = _fifteen(squad, home_team)

    with pytest.raises(Exception) as excinfo:
        set_squad(
            team,
            open_round,
            starters=[player.pk for player in starters],
            bench=[player.pk for player in bench[:3]],
            captain_id=starters[5].pk,
            vice_captain_id=starters[6].pk,
        )

    assert _code_of(excinfo) == "squad_bench"


@pytest.mark.django_db
def test_starter_on_the_bench_is_rejected(
    squad: Squad, home_team: Team, open_round: FantasyRound, team: FantasyTeam
) -> None:
    """Игрок на двух местах разом: со «скамейкой в дело» его очки шли бы в зачёт дважды."""
    starters, bench = _fifteen(squad, home_team)

    with pytest.raises(Exception) as excinfo:
        set_squad(
            team,
            open_round,
            starters=[player.pk for player in starters],
            bench=[starters[0].pk, *[player.pk for player in bench[1:]]],
            captain_id=starters[5].pk,
            vice_captain_id=starters[6].pk,
        )

    assert _code_of(excinfo) == "squad_duplicate"


@pytest.mark.django_db
def test_bench_of_the_whole_series_is_rejected(
    squad: Squad, home_team: Team, open_round: FantasyRound, team: FantasyTeam
) -> None:
    """Дыра до этапа 2: скамейка из всех игроков серии плюс «скамейка в дело» — очки лиги.

    Длина скамейки не проверялась вовсе, а `bench_boost` расширяет зачёт до всего состава.
    Состав, собранный так, теперь не записывается — фишку играть не на что.
    """
    starters, bench = _fifteen(squad, home_team)
    everyone = [player.pk for player in starters + bench]

    with pytest.raises(Exception) as excinfo:
        set_squad(
            team,
            open_round,
            starters=[player.pk for player in starters],
            bench=everyone,
            captain_id=starters[5].pk,
            vice_captain_id=starters[6].pk,
        )

    assert _code_of(excinfo) == "squad_bench"
    assert not FantasySquad.objects.filter(team=team).exists()


@pytest.mark.django_db
def test_scheme_of_the_fifteen_is_enforced(
    squad: Squad, home_team: Team, open_round: FantasyRound, team: FantasyTeam
) -> None:
    """Разбивка 2/5/5/3 — не рекомендация: третий вратарь вместо нападающего не проходит.

    Старт при этом законен (1 ВР, 4 ЗАЩ, 4 ПЗ, 2 НАП), то есть отказ даёт именно проверка
    пятнадцати, а не схема одиннадцатки.
    """
    starters, bench = _fifteen(squad, home_team)
    third_keeper = squad.add(home_team, Player.Position.GOALKEEPER)

    with pytest.raises(Exception) as excinfo:
        set_squad(
            team,
            open_round,
            starters=[player.pk for player in starters],
            # Уходит нападающий скамейки, приходит вратарь: вратарей трое, нападающих двое.
            bench=[*[player.pk for player in bench[:3]], third_keeper.pk],
            captain_id=starters[5].pk,
            vice_captain_id=starters[6].pk,
        )

    assert _code_of(excinfo) == "squad_scheme"


@pytest.mark.django_db
def test_player_without_a_price_in_the_series_is_rejected(
    squad: Squad, home_team: Team, open_round: FantasyRound, team: FantasyTeam
) -> None:
    """Игрок без цены серии — отказ, а не молчаливое исключение из схемы (инвариант 7).

    До этапа 2 такой игрок просто не попадал в словарь позиций: схема считалась по
    четырнадцати, состав записывался целиком, а очков этот игрок не приносил никогда.
    """
    starters, bench = _fifteen(squad, home_team)
    PlayerPrice.objects.filter(series=open_round.series, player=bench[0]).delete()

    with pytest.raises(Exception) as excinfo:
        set_squad(team, open_round, **_picks(starters, bench))

    assert _code_of(excinfo) == "player_not_in_series"


@pytest.mark.django_db
def test_four_players_from_one_club_are_rejected(
    squad: Squad, home_team: Team, open_round: FantasyRound, team: FantasyTeam
) -> None:
    """§4.1: не больше трёх из одного клуба. Четыре клуба на пятнадцать — уже четверо."""
    clubs = tuple(Squad.own_club(index) for index in range(100, 104))
    starters, bench = _fifteen(squad, home_team, clubs=clubs)

    with pytest.raises(Exception) as excinfo:
        set_squad(team, open_round, **_picks(starters, bench))

    assert _code_of(excinfo) == "club_limit"
    assert not FantasySquad.objects.filter(team=team).exists()


@pytest.mark.django_db
def test_exactly_three_from_one_club_is_allowed(
    squad: Squad, home_team: Team, open_round: FantasyRound, team: FantasyTeam
) -> None:
    """Граница включительная: пять клубов по три — законный состав, а не отказ."""
    clubs = tuple(Squad.own_club(index) for index in range(200, 205))
    starters, bench = _fifteen(squad, home_team, clubs=clubs)

    set_squad(team, open_round, **_picks(starters, bench))

    assert FantasySquad.objects.filter(team=team, round=open_round).count() == 15


@pytest.mark.django_db
def test_club_limit_reads_the_frozen_snapshot_not_the_catalog(
    squad: Squad, home_team: Team, open_round: FantasyRound, team: FantasyTeam
) -> None:
    """Решение kickoff: лимит стоит на снимке `PlayerPrice.club`, а не на `Player.team`.

    Парсер вправе поправить клуб игрока посреди серии. Читай лимит из справочника — и состав,
    законный при выставлении, становился бы незаконным сам собой: правка повязки получала бы
    отказ за трансфер, которого пользователь не делал.
    """
    clubs = tuple(Squad.own_club(index) for index in range(300, 305))
    starters, bench = _fifteen(squad, home_team, clubs=clubs)
    set_squad(team, open_round, **_picks(starters, bench))

    # Справочник «переводит» четвёртого игрока в клуб, где уже трое: снимок не двигается.
    Player.objects.filter(pk=bench[3].pk).update(team=clubs[0])

    set_squad(team, open_round, **{**_picks(starters, bench), "captain_id": starters[7].pk})

    assert FantasySquad.objects.get(team=team, round=open_round, is_captain=True).player_id == (
        starters[7].pk
    )


@pytest.mark.django_db
def test_club_snapshot_survives_a_later_price_edit(
    squad: Squad, home_team: Team, open_round: FantasyRound, team: FantasyTeam
) -> None:
    """Снимок клуба замораживается на вставке, а не «пока пуст» (pro-review этапа 2, major).

    Самый опасный случай — игрок, которого справочник оставил без клуба: снимок у него пустой
    законно. Заполняй снимок при каждом сохранении — и обычная правка цены в админке молча
    подтянула бы клуб, появившийся в справочнике позже. Лимит по клубам проверяется при каждой
    записи состава, поэтому уже собранный состав получил бы `club_limit` без единого действия
    пользователя — ровно то, от чего снимок и заводился.
    """
    clubs = tuple(Squad.own_club(index) for index in range(400, 405))
    starters, bench = _fifteen(squad, home_team, clubs=clubs)
    homeless = starters[1]
    PlayerPrice.objects.filter(series=open_round.series, player=homeless).update(club=None)
    set_squad(team, open_round, **_picks(starters, bench))

    # Справочник узнаёт клуб игрока — тот, где по снимку уже трое. Администратор правит цену.
    Player.objects.filter(pk=homeless.pk).update(team=clubs[1])
    price = PlayerPrice.objects.get(series=open_round.series, player=homeless)
    price.price = Decimal("6.0")
    price.save(update_fields=["price", "updated_at"])

    assert price.club_id is None, "правка цены подтянула клуб из справочника"
    set_squad(team, open_round, **{**_picks(starters, bench), "captain_id": starters[7].pk})


@pytest.mark.django_db
def test_squad_over_the_budget_is_rejected_without_an_integrity_error(
    squad: Squad,
    home_team: Team,
    open_round: FantasyRound,
    team: FantasyTeam,
    series: FantasySeries,
) -> None:
    """R4: перерасход обязан быть отказом 400, а не `IntegrityError` от `CheckConstraint`.

    Остаток пишется до состава, и без порядка «сначала проверить, потом писать» отрицательный
    остаток упёрся бы в `fantasyteam_budget_not_negative` — то есть в ответ 500 на ошибку
    пользователя.
    """
    starters, bench = _fifteen(squad, home_team)
    series.budget = Decimal("70.0")
    series.save(update_fields=["budget"])

    with pytest.raises(Exception) as excinfo:
        set_squad(team, open_round, **_picks(starters, bench))

    assert _code_of(excinfo) == "budget_exceeded"
    team.refresh_from_db()
    assert team.budget_left == Decimal("0")


@pytest.mark.django_db
def test_price_raised_mid_series_does_not_lock_the_captain(
    squad: Squad,
    home_team: Team,
    open_round: FantasyRound,
    team: FantasyTeam,
    series: FantasySeries,
) -> None:
    """Решение kickoff: бюджет перепроверяется только при смене набора пятнадцати.

    Администратор поднял цену, и записанный состав стал дороже бюджета. Смена повязки к
    деньгам отношения не имеет и проходит; покупка — нет.
    """
    starters, bench = _fifteen(squad, home_team)
    set_squad(team, open_round, **_picks(starters, bench))
    PlayerPrice.objects.filter(series=series, player=starters[1]).update(price=Decimal("40.0"))

    set_squad(team, open_round, **{**_picks(starters, bench), "captain_id": starters[7].pk})

    # Тот же перерасход, но теперь набор меняется: приходит защитник вместо защитника.
    # Меняется НЕ подорожавший игрок — иначе состав подешевел бы и уложился в бюджет.
    replacement = squad.add(home_team, Player.Position.DEFENDER)
    with pytest.raises(Exception) as excinfo:
        set_squad(
            team,
            open_round,
            starters=[
                starters[0].pk,
                starters[1].pk,
                replacement.pk,
                *[player.pk for player in starters[3:]],
            ],
            bench=[player.pk for player in bench],
            captain_id=starters[5].pk,
            vice_captain_id=starters[6].pk,
        )

    assert _code_of(excinfo) == "budget_exceeded"


@pytest.mark.django_db
def test_price_raised_mid_series_does_not_lock_the_next_round_either(
    squad: Squad,
    home_team: Team,
    series: FantasySeries,
    team: FantasyTeam,
) -> None:
    """То же правило в туре, куда состав ещё не перенесён заморозкой.

    Составы правятся у любого открытого тура, и своих строк у следующего тура ещё нет. Считай
    базу сравнения по строкам этого тура — и первая же правка повязки в нём читалась бы как
    смена всех пятнадцати, то есть возвращала бы блокировку, от которой условие и заведено.
    База поэтому одна с трансферами: `transfers.last_squad_before`.
    """
    first, second = (
        FantasyRound.objects.create(
            series=series, round=number, deadline_at=timezone.now() + timedelta(days=index + 1)
        )
        for index, number in enumerate((23, 24))
    )
    starters, bench = _fifteen(squad, home_team)
    set_squad(team, first, **_picks(starters, bench))
    PlayerPrice.objects.filter(series=series, player=starters[1]).update(price=Decimal("40.0"))

    outcome = set_squad(team, second, **{**_picks(starters, bench), "captain_id": starters[7].pk})

    assert outcome.transfers == 0
    assert FantasySquad.objects.get(team=team, round=second, is_captain=True).player_id == (
        starters[7].pk
    )


@pytest.mark.django_db
def test_budget_left_follows_the_new_set(
    squad: Squad,
    home_team: Team,
    open_round: FantasyRound,
    team: FantasyTeam,
    series: FantasySeries,
) -> None:
    """Смена набора пересчитывает остаток: дороже игрок — меньше остаток."""
    starters, bench = _fifteen(squad, home_team)
    replacement = squad.add(home_team, Player.Position.DEFENDER)
    PlayerPrice.objects.filter(series=series, player=replacement).update(price=Decimal("9.0"))
    set_squad(team, open_round, **_picks(starters, bench))

    set_squad(
        team,
        open_round,
        starters=[starters[0].pk, replacement.pk, *[p.pk for p in starters[2:]]],
        bench=[player.pk for player in bench],
        captain_id=starters[5].pk,
        vice_captain_id=starters[6].pk,
    )

    team.refresh_from_db()
    # Ушёл защитник за 5.0, пришёл за 9.0: состав стоит 79.0 из 100.0.
    assert team.budget_left == Decimal("21.0")


@pytest.mark.django_db
def test_same_squad_twice_does_not_double_transfers_or_the_penalty(
    squad: Squad, home_team: Team, series: FantasySeries, team: FantasyTeam
) -> None:
    """Двойной тап по «сохранить»: второй вызов не создаёт вторых трансферов и не удваивает штраф.

    Составы двух туров подряд: первый — сбор команды, второй — три трансфера. Повтор второго
    обязан дать те же три и тот же штраф, потому что строки трансферов тура переписываются.
    """
    first, second = (
        FantasyRound.objects.create(
            series=series, round=number, deadline_at=timezone.now() + timedelta(days=index + 1)
        )
        for index, number in enumerate((23, 24))
    )
    starters, bench = _fifteen(squad, home_team)
    spare = [squad.add(home_team, Player.Position.DEFENDER) for _ in range(3)]
    set_squad(team, first, **_picks(starters, bench))

    # Три защитника старта уходят, три приходят: набор пятнадцати меняется на три игрока.
    picks: dict[str, Any] = {
        "starters": [
            starters[0].pk,
            *[player.pk for player in spare],
            starters[4].pk,
            *[player.pk for player in starters[5:11]],
        ],
        "bench": [player.pk for player in bench],
        "captain_id": starters[5].pk,
        "vice_captain_id": starters[6].pk,
    }
    outcome = set_squad(team, second, **picks)
    again = set_squad(team, second, **picks)

    assert (outcome.transfers, outcome.cost) == (again.transfers, again.cost) == (3, 8)
    assert FantasyTransfer.objects.filter(team=team, round=second).count() == 3


@pytest.mark.django_db
def test_chip_of_a_round_from_another_series_is_rejected(
    series: FantasySeries, team: FantasyTeam, tournament: Any
) -> None:
    """Остаток инварианта 2: фишка играется только в туре своей серии.

    В `set_squad` серия тура проверялась с недели 4, в фишках — нет: фишка серии сгорала бы в
    туре, за который эта команда очков не получает вовсе.
    """
    other = FantasySeries.objects.create(
        tournament=tournament,
        name_kk="Басқа",
        name_ru="Другая",
        name_en="Other",
        season=2026,
        start_round=1,
        end_round=8,
        budget=Decimal("100.0"),
    )
    alien = FantasyRound.objects.create(
        series=other, round=1, deadline_at=timezone.now() + timedelta(hours=2)
    )

    with pytest.raises(ForeignSeriesError):
        play_chip(team, alien, Chip.TRIPLE_CAPTAIN)
    with pytest.raises(ForeignSeriesError):
        cancel_chip(team, alien)

    team.refresh_from_db()
    assert team.chips_used == {}


@pytest.mark.django_db
def test_set_squad_takes_the_team_under_lock(
    squad: Squad, home_team: Team, open_round: FantasyRound, team: FantasyTeam
) -> None:
    """Инвариант 5: команда читается под блокировкой, иначе двойной тап даёт две гонки.

    Двойной тап в приложении даёт две транзакции на одну команду. Без блокировки обе прочитали
    бы один и тот же прошлый состав — то есть посчитали бы трансферы и остаток бюджета от
    одного исходного состояния, и вторая записала бы свой результат поверх первой.

    Проверяется сам запрос, а не гонка: два соединения из одного теста означали бы поток,
    сравнимый по хрупкости с тем, что он проверяет, — а `FOR UPDATE` на строке команды либо в
    транзакции есть, либо нет.
    """
    starters, bench = _fifteen(squad, home_team)

    with CaptureQueriesContext(connection) as queries:
        set_squad(team, open_round, **_picks(starters, bench))

    locking = [
        query["sql"]
        for query in queries.captured_queries
        if "fantasy_fantasyteam" in query["sql"] and "FOR UPDATE" in query["sql"]
    ]
    assert locking, "состав пишется без блокировки строки команды"


@pytest.mark.django_db
def test_club_limit_ignores_players_without_a_club(
    squad: Squad, home_team: Team, open_round: FantasyRound, team: FantasyTeam
) -> None:
    """Игрок без клуба лимит не наполняет: четверо безклубных — не «четверо из одного клуба».

    Клуба у них нет вовсе, и группировать их вместе значило бы отклонять состав по признаку,
    которого в данных не существует — дефект справочника вместо правила §4.1.
    """
    starters, bench = _fifteen(squad, home_team)
    homeless = [starters[0], starters[1], bench[0], bench[1]]
    PlayerPrice.objects.filter(series=open_round.series, player__in=homeless).update(club=None)

    set_squad(team, open_round, **_picks(starters, bench))

    assert FantasySquad.objects.filter(team=team, round=open_round).count() == 15
    assert MAX_PLAYERS_PER_CLUB == 3


@pytest.mark.django_db
def test_the_first_failed_check_is_the_one_reported_not_the_worst(
    squad: Squad, home_team: Team, open_round: FantasyRound, team: FantasyTeam
) -> None:
    """Критерий приёмки: состав, нарушающий сразу несколько правил, отвечает ОДНИМ кодом.

    Порядок проверок — договорённость с клиентом, а не деталь реализации: сводного списка
    нарушений сервер не собирает (решение kickoff этапа 2), поэтому клиент обязан знать, что
    отказ приезжает по первой непройденной проверке, и показывать остальные сам. Здесь состав
    нарушает скамейку И лимит по клубам разом — приезжает скамейка, как более ранняя проверка.
    """
    clubs = tuple(Squad.own_club(index) for index in range(300, 304))
    starters, bench = _fifteen(squad, home_team, clubs=clubs)

    with pytest.raises(Exception) as excinfo:
        set_squad(
            team,
            open_round,
            starters=[player.pk for player in starters],
            bench=[player.pk for player in bench[:3]],
            captain_id=starters[5].pk,
            vice_captain_id=starters[6].pk,
        )

    assert _code_of(excinfo) == "squad_bench"
    assert not FantasySquad.objects.filter(team=team).exists()


@pytest.mark.django_db
def test_duplicate_is_reported_before_the_missing_price(
    squad: Squad, home_team: Team, open_round: FantasyRound, team: FantasyTeam
) -> None:
    """Вторая пара из того же порядка: повтор игрока виден раньше, чем отсутствие цены.

    Обе проверки идут по одному набору, и обратный порядок значил бы, что состав с повтором
    отвечает то `squad_duplicate`, то `player_not_in_series` — в зависимости от того, чего
    ещё не хватает. Клиент выбирает подпись по коду, и такая нестабильность видна пользователю.
    """
    starters, bench = _fifteen(squad, home_team)
    PlayerPrice.objects.filter(series=open_round.series, player=bench[3]).delete()

    with pytest.raises(Exception) as excinfo:
        set_squad(
            team,
            open_round,
            starters=[player.pk for player in starters],
            bench=[starters[0].pk, *[player.pk for player in bench[1:]]],
            captain_id=starters[5].pk,
            vice_captain_id=starters[6].pk,
        )

    assert _code_of(excinfo) == "squad_duplicate"
