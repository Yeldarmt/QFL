"""Критерии приёмки этапа 3 по границе DTO → модели.

Главное здесь — резолв игрока события через состав матча: источник оставляет
идентификатор пустым в 22% событий (docs/data-audit.md §5).
"""

import dataclasses
from datetime import UTC, datetime

import pytest
from django.db import IntegrityError, connection
from django.test.utils import CaptureQueriesContext

from apps.catalog.models import Player, Team, Tournament
from apps.ingest import mappers
from apps.ingest.alerts import AlertKind
from apps.ingest.mappers import (
    IngestError,
    UnknownTournamentError,
    UnresolvedEventPlayerError,
    apply_match_details,
    upsert_match,
    upsert_player,
    upsert_standings,
    upsert_team,
)
from apps.matches.models import Lineup, Match, MatchEvent
from apps.matches.var import void_event
from apps.providers.dto import (
    LineupSlotDTO,
    MatchDetailsDTO,
    MatchDTO,
    MatchEventDTO,
    PlayerDTO,
    StadiumDTO,
    StandingDTO,
    TeamDTO,
)

SOURCE = "kff"


@pytest.fixture
def home_dto() -> TeamDTO:
    return TeamDTO(
        external_id="92",
        name_ru="Женис",
        name_kk="Женіс",
        name_en="Zhenis",
        city="Астана",
        stadium=StadiumDTO(external_id="3", name_ru="Астана Арена", city="Астана", capacity=30_000),
    )


@pytest.fixture
def away_dto() -> TeamDTO:
    return TeamDTO(external_id="51", name_ru="Актобе", name_kk="Ақтөбе", city="Актобе")


@pytest.fixture
def teams(home_dto: TeamDTO, away_dto: TeamDTO) -> tuple[Team, Team]:
    return upsert_team(home_dto, SOURCE), upsert_team(away_dto, SOURCE)


def _player_dto(external_id: str, number: int, team: str, position: str = "MID") -> PlayerDTO:
    return PlayerDTO(
        external_id=external_id,
        first_name="Игрок",
        last_name=f"Номер{number}",
        position=position,
        team_external_id=team,
        jersey_number=number,
        country_code="KZ",
    )


def _team_dto_with_urls() -> TeamDTO:
    """Клуб с заполненными ссылками — для проверок белого списка схем."""
    return TeamDTO(
        external_id="92",
        name_kk="Қайрат",
        name_ru="Кайрат",
        name_en="Kairat",
    )


def _match_dto() -> MatchDTO:
    return MatchDTO(
        external_id="932",
        tournament_slug="premier-league",
        season=2026,
        round=6,
        home_team_external_id="92",
        away_team_external_id="51",
        status="finished",
        kickoff_at=datetime(2026, 4, 19, 16, 0, tzinfo=UTC),
        home_score=1,
        away_score=0,
        attendance=11_400,
    )


@pytest.fixture
def alerts(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    """Перехваченные алерты ingest: из тестов в Telegram ничего не уходит."""
    recorded: list[tuple[str, str]] = []

    def record(kind: str, message: str, *, context: dict[str, object] | None = None) -> bool:
        recorded.append((kind, message))
        return True

    monkeypatch.setattr(mappers, "send_alert", record)
    return recorded


def _slot(team: str, player: str, number: int) -> LineupSlotDTO:
    """Место в заявке с именем игрока: справочник его может ещё не знать."""
    return LineupSlotDTO(
        team_external_id=team,
        player_external_id=player,
        jersey_number=number,
        position="DEF",
        is_starter=True,
        first_name="Игрок",
        last_name=f"Номер{number}",
    )


def _goal_with_assist(
    *,
    assist_player_external_id: str | None = None,
    assist_player_number: int | None = None,
    assist_player_name: str = "",
) -> MatchEventDTO:
    """Гол №13, ассистент которого описан так, как его отдал источник."""
    return MatchEventDTO(
        team_external_id="92",
        event_type="goal",
        minute=10,
        player_number=13,
        player_external_id="886",
        assist_player_external_id=assist_player_external_id,
        assist_player_number=assist_player_number,
        assist_player_name=assist_player_name,
    )


@pytest.mark.django_db
def test_upsert_team_is_idempotent(home_dto: TeamDTO) -> None:
    first = upsert_team(home_dto, SOURCE)
    second = upsert_team(home_dto, SOURCE)
    assert first.pk == second.pk
    assert Team.objects.count() == 1
    assert first.external_ids == {SOURCE: "92"}


@pytest.mark.django_db
def test_upsert_player_leaves_kazakh_name_empty(teams: tuple[Team, Team]) -> None:
    player = upsert_player(_player_dto("886", 13, "92"), SOURCE)
    assert player.name_kk == ""
    assert player.team is not None


@pytest.mark.django_db
def test_event_resolves_by_number_when_source_omits_player_id(
    tournament: Tournament, teams: tuple[Team, Team]
) -> None:
    """Событие без player_id привязывается к игроку через состав по паре (клуб, номер)."""
    upsert_player(_player_dto("886", 13, "92"), SOURCE)
    details = MatchDetailsDTO(
        match=_match_dto(),
        lineups=(
            LineupSlotDTO(
                team_external_id="92",
                player_external_id="886",
                jersey_number=13,
                position="DEF",
                is_starter=True,
            ),
        ),
        events=(
            MatchEventDTO(
                team_external_id="92",
                event_type="goal",
                minute=10,
                player_number=13,
                player_external_id=None,
                player_name="Сағадат Тұрсынбай",
            ),
        ),
    )
    match = apply_match_details(details, SOURCE).match
    event = MatchEvent.objects.get(match=match)
    assert event.player.external_ids == {SOURCE: "886"}
    # Сырой номер и имя сохранены для разбора спорных начислений (§4.3).
    assert event.source_player_number == 13
    assert event.source_player_name == "Сағадат Тұрсынбай"


@pytest.mark.django_db
def test_repeated_pass_keeps_the_var_void(tournament: Tournament, teams: tuple[Team, Team]) -> None:
    """Повторная запись события источником не снимает отмену по VAR (AC-3.3 закрытого теста).

    Флаг ставит человек (`apps/matches/var.py`), источник его не отдаёт; если бы
    `update_or_create` писал `is_voided` в `defaults`, отмена слетала бы на следующем тике.
    """
    upsert_player(_player_dto("886", 13, "92"), SOURCE)
    details = MatchDetailsDTO(
        match=_match_dto(), lineups=(_slot("92", "886", 13),), events=(_goal_with_assist(),)
    )
    match = apply_match_details(details, SOURCE).match
    void_event(MatchEvent.objects.get(match=match), "офсайд по VAR")

    apply_match_details(details, SOURCE)

    event = MatchEvent.objects.get(match=match)
    assert event.is_voided
    assert event.voided_reason == "офсайд по VAR"


@pytest.mark.django_db
def test_two_indistinguishable_events_raise_an_alert(
    tournament: Tournament, teams: tuple[Team, Team], alerts: list[tuple[str, str]]
) -> None:
    """Две жёлтые одного игрока в одну минуту неразличимы — молчать об этом нельзя.

    События дедуплицируются набором (матч, тип, минута, игрок), поэтому второе такое
    событие затирает первое вместо того, чтобы добавиться, и пользователь недосчитывается
    очков. Ключ не расширяется сознательно (решение kickoff этапа 3: за сезон таких
    случаев ноль), но случиться он обязан громко — §11.
    """
    upsert_player(_player_dto("886", 13, "92"), SOURCE)
    same_minute = MatchEventDTO(
        team_external_id="92",
        event_type="yellow_card",
        minute=45,
        player_number=13,
        player_external_id="886",
    )
    details = MatchDetailsDTO(
        match=_match_dto(),
        lineups=(
            LineupSlotDTO(
                team_external_id="92",
                player_external_id="886",
                jersey_number=13,
                position="DEF",
                is_starter=True,
            ),
        ),
        events=(same_minute, same_minute),
    )

    match = apply_match_details(details, SOURCE).match

    assert MatchEvent.objects.filter(match=match).count() == 1
    assert [kind for kind, _ in alerts] == [AlertKind.DUPLICATE_EVENT]
    assert "45-й минуте" in alerts[0][1]


@pytest.mark.django_db
@pytest.mark.parametrize(
    "given_name",
    [
        "Асхат Тағыберген",
        "Тағыберген Асхат",  # источник пишет то прямым порядком, то фамилией вперёд
        "  асхат   тағыберген  ",  # регистр и лишние пробелы не должны решать судьбу паса
    ],
)
def test_assist_resolves_by_name_when_source_gives_neither_id_nor_number(
    tournament: Tournament, teams: tuple[Team, Team], given_name: str
) -> None:
    """Четверть голов приходит с именем ассистента и без идентификатора (замер этапа 1).

    До этапа 2 имя терялось на границе `ingest/`, и такой пас не начислялся вовсе.
    """
    upsert_player(_player_dto("886", 13, "92"), SOURCE)
    upsert_player(
        dataclasses.replace(
            _player_dto("887", 7, "92"), first_name="Асхат", last_name="Тағыберген"
        ),
        SOURCE,
    )
    details = MatchDetailsDTO(
        match=_match_dto(),
        lineups=(_slot("92", "886", 13), _slot("92", "887", 7)),
        events=(_goal_with_assist(assist_player_name=given_name),),
    )

    match = apply_match_details(details, SOURCE).match

    event = MatchEvent.objects.get(match=match)
    assert event.assist_player is not None
    assert event.assist_player.external_ids == {SOURCE: "887"}
    assert event.source_assist_name == given_name


@pytest.mark.django_db
def test_assist_resolves_across_kazakh_and_russian_spelling(
    tournament: Tournament, teams: tuple[Team, Team]
) -> None:
    """Источник пишет одного человека двумя графиками: в заявке «Тагыберген», в голе «Тағыберген».

    Без складывания казахских букв к русским точное сравнение не возвращает ни одного из 54
    потерянных пасов сезона-2026 — замерено на кеше страниц источника, а не на локальной базе.
    """
    upsert_player(_player_dto("886", 13, "92"), SOURCE)
    upsert_player(
        dataclasses.replace(
            _player_dto("887", 7, "92"), first_name="Асхат", last_name="Тагыберген"
        ),
        SOURCE,
    )
    details = MatchDetailsDTO(
        match=_match_dto(),
        lineups=(_slot("92", "886", 13), _slot("92", "887", 7)),
        events=(_goal_with_assist(assist_player_name="Асхат Тағыберген"),),
    )

    match = apply_match_details(details, SOURCE).match

    event = MatchEvent.objects.get(match=match)
    assert event.assist_player is not None
    assert event.assist_player.external_ids == {SOURCE: "887"}


@pytest.mark.django_db
def test_assist_resolves_when_source_omits_middle_names(
    tournament: Tournament, teams: tuple[Team, Team]
) -> None:
    """«Ойва Юккола» в строке гола против «Ойва Альфонс Армандо Юккола» в заявке.

    Второй проход требует, чтобы все части имени из источника нашлись у игрока, и чтобы
    такой игрок был один: это разбор сокращения, а не подгонка похожего.
    """
    upsert_player(_player_dto("886", 13, "92"), SOURCE)
    upsert_player(
        dataclasses.replace(
            _player_dto("887", 7, "92"), first_name="Ойва", last_name="Альфонс Армандо Юккола"
        ),
        SOURCE,
    )
    details = MatchDetailsDTO(
        match=_match_dto(),
        lineups=(_slot("92", "886", 13), _slot("92", "887", 7)),
        events=(_goal_with_assist(assist_player_name="Ойва Юккола"),),
    )

    match = apply_match_details(details, SOURCE).match

    event = MatchEvent.objects.get(match=match)
    assert event.assist_player is not None
    assert event.assist_player.external_ids == {SOURCE: "887"}


@pytest.mark.django_db
def test_shortened_assist_name_fitting_two_players_is_not_guessed(
    tournament: Tournament, teams: tuple[Team, Team], alerts: list[tuple[str, str]]
) -> None:
    """Сокращённое имя подошло двоим — пас не начисляется никому.

    Второй проход мягче первого, поэтому и цена ошибки в нём выше: требование
    единственности здесь не формальность, а единственное, что отделяет разбор от угадывания.
    """
    upsert_player(_player_dto("886", 13, "92"), SOURCE)
    for external_id, number, middle in (("887", 7, "Альфонс"), ("888", 21, "Мартин")):
        upsert_player(
            dataclasses.replace(
                _player_dto(external_id, number, "92"),
                first_name="Ойва",
                last_name=f"{middle} Юккола",
            ),
            SOURCE,
        )
    details = MatchDetailsDTO(
        match=_match_dto(),
        lineups=(_slot("92", "886", 13), _slot("92", "887", 7), _slot("92", "888", 21)),
        events=(_goal_with_assist(assist_player_name="Ойва Юккола"),),
    )

    match = apply_match_details(details, SOURCE).match

    assert MatchEvent.objects.get(match=match).assist_player is None
    assert [kind for kind, _ in alerts] == [AlertKind.UNRESOLVED_ASSIST]


@pytest.mark.django_db
def test_assist_name_shared_by_two_players_is_not_guessed(
    tournament: Tournament, teams: tuple[Team, Team], alerts: list[tuple[str, str]]
) -> None:
    """Два однофамильца в составе — пас не достаётся «первому попавшемуся».

    Ошибочная привязка тише пропуска и потому опаснее: очки уедут не тому человеку, а §4.3
    ставит метрикой доверия ноль расхождений с протоколом.
    """
    upsert_player(_player_dto("886", 13, "92"), SOURCE)
    for external_id, number in (("887", 7), ("888", 21)):
        upsert_player(
            dataclasses.replace(
                _player_dto(external_id, number, "92"), first_name="Асхат", last_name="Тағыберген"
            ),
            SOURCE,
        )
    details = MatchDetailsDTO(
        match=_match_dto(),
        lineups=(_slot("92", "886", 13), _slot("92", "887", 7), _slot("92", "888", 21)),
        events=(_goal_with_assist(assist_player_name="Асхат Тағыберген"),),
    )

    match = apply_match_details(details, SOURCE).match

    event = MatchEvent.objects.get(match=match)
    assert event.assist_player is None
    assert [kind for kind, _ in alerts] == [AlertKind.UNRESOLVED_ASSIST]


@pytest.mark.django_db
def test_unresolved_assist_keeps_raw_values_and_alerts(
    tournament: Tournament, teams: tuple[Team, Team], alerts: list[tuple[str, str]]
) -> None:
    """Ассистента не нашли — сырьё сохранено, алерт ушёл, ingest не упал.

    Не ошибка, в отличие от главного игрока события: гол начисляется верно, и ронять из-за
    паса весь тур значило бы обменять одну потерю на большую (§11 — но громко).
    """
    upsert_player(_player_dto("886", 13, "92"), SOURCE)
    details = MatchDetailsDTO(
        match=_match_dto(),
        lineups=(_slot("92", "886", 13),),
        events=(_goal_with_assist(assist_player_number=99, assist_player_name="Ерлан Кенжебек"),),
    )

    match = apply_match_details(details, SOURCE).match

    event = MatchEvent.objects.get(match=match)
    assert event.assist_player is None
    assert event.source_assist_number == 99
    assert event.source_assist_name == "Ерлан Кенжебек"
    assert [kind for kind, _ in alerts] == [AlertKind.UNRESOLVED_ASSIST]
    assert "Ерлан Кенжебек" in alerts[0][1]


@pytest.mark.django_db
def test_goal_without_assist_in_source_stays_silent(
    tournament: Tournament, teams: tuple[Team, Team], alerts: list[tuple[str, str]]
) -> None:
    """У пенальти и сольного прохода ассистента не бывает — это не повод для алерта.

    Замер этапа 1: 93 гола пришли без ассистента вовсе. Алерт на каждый такой гол сделал бы
    канал нечитаемым, и настоящая потеря утонула бы среди шума.
    """
    upsert_player(_player_dto("886", 13, "92"), SOURCE)
    details = MatchDetailsDTO(
        match=_match_dto(),
        lineups=(_slot("92", "886", 13),),
        events=(_goal_with_assist(),),
    )

    match = apply_match_details(details, SOURCE).match

    event = MatchEvent.objects.get(match=match)
    assert event.assist_player is None
    assert event.source_assist_name == ""
    assert alerts == []


@pytest.mark.django_db
def test_repeat_ingest_does_not_duplicate_event_resolved_by_assist_name(
    tournament: Tournament, teams: tuple[Team, Team]
) -> None:
    """Повторный прогон того же тура не плодит событий — резолв по имени это не меняет."""
    upsert_player(_player_dto("886", 13, "92"), SOURCE)
    upsert_player(
        dataclasses.replace(
            _player_dto("887", 7, "92"), first_name="Асхат", last_name="Тағыберген"
        ),
        SOURCE,
    )
    details = MatchDetailsDTO(
        match=_match_dto(),
        lineups=(_slot("92", "886", 13), _slot("92", "887", 7)),
        events=(_goal_with_assist(assist_player_name="Асхат Тағыберген"),),
    )

    apply_match_details(details, SOURCE)
    match = apply_match_details(details, SOURCE).match

    assert MatchEvent.objects.filter(match=match).count() == 1


@pytest.mark.django_db
def test_event_without_lineup_raises_instead_of_silent_skip(
    tournament: Tournament, teams: tuple[Team, Team]
) -> None:
    """Пропустить событие молча нельзя: пользователь не получит очки, которые видел в матче."""
    details = MatchDetailsDTO(
        match=_match_dto(),
        events=(
            MatchEventDTO(team_external_id="92", event_type="goal", minute=10, player_number=99),
        ),
    )
    with pytest.raises(UnresolvedEventPlayerError) as exc:
        apply_match_details(details, SOURCE)
    assert "№99" in str(exc.value)


@pytest.mark.django_db
def test_apply_match_details_is_idempotent(
    tournament: Tournament, teams: tuple[Team, Team]
) -> None:
    """Тройной прогон на тех же данных не меняет результат — требование §4.3."""
    upsert_player(_player_dto("886", 13, "92"), SOURCE)
    upsert_player(_player_dto("2590", 17, "51"), SOURCE)
    details = MatchDetailsDTO(
        match=_match_dto(),
        lineups=(
            LineupSlotDTO(
                team_external_id="92",
                player_external_id="886",
                jersey_number=13,
                position="DEF",
                is_starter=True,
            ),
            LineupSlotDTO(
                team_external_id="51",
                player_external_id="2590",
                jersey_number=17,
                position="MID",
                is_starter=True,
            ),
        ),
        events=(
            MatchEventDTO(team_external_id="92", event_type="goal", minute=10, player_number=13),
            MatchEventDTO(
                team_external_id="51", event_type="yellow_card", minute=44, player_number=17
            ),
        ),
    )
    for _ in range(3):
        apply_match_details(details, SOURCE)

    assert Match.objects.count() == 1
    assert Lineup.objects.count() == 2
    assert MatchEvent.objects.count() == 2


@pytest.mark.django_db
def test_unknown_tournament_is_not_created_on_the_fly(teams: tuple[Team, Team]) -> None:
    with pytest.raises(UnknownTournamentError):
        apply_match_details(MatchDetailsDTO(match=_match_dto()), SOURCE)


@pytest.mark.django_db
def test_empty_standings_raise_instead_of_wiping_table(
    tournament: Tournament, teams: tuple[Team, Team]
) -> None:
    """Пустая таблица — признак сломанного парсера, а не пустой лиги (§11)."""
    with pytest.raises(Exception, match="пустой"):
        upsert_standings([], "premier-league", 2026, SOURCE)


@pytest.mark.django_db
def test_standings_upsert_is_idempotent(tournament: Tournament, teams: tuple[Team, Team]) -> None:
    rows = [
        StandingDTO(
            team_external_id="92",
            position=9,
            played=21,
            wins=6,
            draws=8,
            losses=7,
            goals_for=21,
            goals_against=24,
            points=26,
            goal_difference=-3,
            form="WDLWW",
            zone="",
        )
    ]
    upsert_standings(rows, "premier-league", 2026, SOURCE)
    upsert_standings(rows, "premier-league", 2026, SOURCE)
    from apps.standings.models import Standing

    assert Standing.objects.count() == 1
    assert Standing.objects.get().points == 26


@pytest.mark.django_db
def test_unknown_position_is_rejected(teams: tuple[Team, Team]) -> None:
    with pytest.raises(Exception, match="амплуа"):
        upsert_player(_player_dto("1", 7, "92", position="СТРАЙКЕР"), SOURCE)


@pytest.mark.django_db
def test_player_position_choices_match_fantasy_positions() -> None:
    """Четыре амплуа фэнтези (§4.1) должны совпадать с тем, что отдаёт источник."""
    assert set(Player.Position.values) == {"GK", "DEF", "MID", "FWD"}


@pytest.mark.django_db
def test_team_without_kazakh_name_fails_instead_of_substituting_russian() -> None:
    """Регрессия: маппер подставлял русское название в name_kk.

    Источник казахские названия клубов отдаёт, поэтому их пропажа — признак изменившейся
    структуры. Подмена скрыла бы и поломку парсера, и незаполненный перевод.
    """
    dto = TeamDTO(external_id="99", name_ru="Кайрат", name_kk="", city="Алматы")
    with pytest.raises(IngestError, match="казахское название"):
        upsert_team(dto, SOURCE)
    assert Team.objects.count() == 0


@pytest.mark.django_db
def test_partial_match_update_does_not_clear_known_stadium(
    tournament: Tournament, teams: tuple[Team, Team]
) -> None:
    """Регрессия: лёгкий live-апдейт без стадиона обнулял уже известное место проведения."""
    with_stadium = MatchDTO(
        external_id="932",
        tournament_slug="premier-league",
        season=2026,
        round=6,
        home_team_external_id="92",
        away_team_external_id="51",
        status="scheduled",
        stadium_external_id="3",
    )
    match = upsert_match(with_stadium, SOURCE)
    assert match.stadium is not None

    live_update = dataclasses.replace(
        with_stadium, status="live", minute=37, stadium_external_id=None
    )
    updated = upsert_match(live_update, SOURCE)
    updated.refresh_from_db()
    assert updated.status == "live"
    assert updated.minute == 37
    assert updated.stadium is not None, "стадион не должен обнуляться частичным апдейтом"


@pytest.mark.django_db
def test_team_update_without_kazakh_name_keeps_stored_one() -> None:
    """Критерий приёмки этапа 2 недели 2.

    Казахские названия клубов источник отдаёт только в списке матчей; на странице клуба
    их нет вовсе. Значит обновление данными со страницы клуба обязано сохранить уже
    известное название, а не затереть его пустотой.
    """
    created = upsert_team(
        TeamDTO(external_id="92", name_ru="Женис", name_kk="Жеңіс", name_en="Jenis"), SOURCE
    )
    assert created.name_kk == "Жеңіс"

    # Ровно то, что отдаёт `/ru/team/92`: город и сайт есть, казахского названия нет.
    updated = upsert_team(
        TeamDTO(
            external_id="92",
            name_ru="Женис",
            name_kk="",
            city="Астана",
            website="https://jenisfk.kz",
        ),
        SOURCE,
    )
    updated.refresh_from_db()
    assert updated.pk == created.pk
    assert updated.name_kk == "Жеңіс", "казахское название затёрто пустотой"
    assert updated.name_en == "Jenis", "английское название затёрто пустотой"
    assert (updated.city, updated.website) == ("Астана", "https://jenisfk.kz")


@pytest.mark.django_db
def test_player_update_does_not_wipe_known_fields() -> None:
    """Тот же инвариант для игрока: частичный срез источника не стирает известное."""
    dto = PlayerDTO(
        external_id="886",
        first_name="Сагадат",
        last_name="Турсынбай",
        position="DEF",
        jersey_number=13,
        country_code="KZ",
        country_name="Казахстан",
    )
    upsert_player(dto, SOURCE)
    upsert_player(dataclasses.replace(dto, country_code="", country_name=""), SOURCE)

    player = Player.objects.get(external_ids__kff="886")
    assert (player.country_code, player.country_name) == ("KZ", "Казахстан")


@pytest.mark.django_db
def test_standings_survive_position_swap(tournament: Tournament, teams: tuple[Team, Team]) -> None:
    """Перестановка клубов в таблице не должна ломать запись.

    Позиции обновляются построчно, и промежуточное состояние нарушает уникальность:
    клуб занимает второе место, пока прежний второй его ещё не освободил. Констрейнт
    объявлен отложенным, а запись идёт одной транзакцией — иначе синхронизация таблицы
    падала бы после первого же тура с перестановкой.
    """
    first_round = [
        StandingDTO(
            team_external_id="92",
            position=1,
            played=1,
            wins=1,
            draws=0,
            losses=0,
            goals_for=2,
            goals_against=0,
            points=3,
        ),
        StandingDTO(
            team_external_id="51",
            position=2,
            played=1,
            wins=0,
            draws=0,
            losses=1,
            goals_for=0,
            goals_against=2,
            points=0,
        ),
    ]
    upsert_standings(first_round, "premier-league", 2026, SOURCE)

    swapped = [
        dataclasses.replace(first_round[0], position=2, points=3),
        dataclasses.replace(first_round[1], position=1, points=6),
    ]
    upsert_standings(swapped, "premier-league", 2026, SOURCE)

    from apps.standings.models import Standing

    positions = dict(Standing.objects.values_list("team__external_ids__kff", "position"))
    assert positions == {"92": 2, "51": 1}


@pytest.mark.django_db
def test_photo_comes_from_squad_pass_and_lineup_pass_never_touches_it(
    tournament: Tournament, teams: tuple[Team, Team]
) -> None:
    """Фото игрока пишет только состав клуба; заявка матча его не приносит и не меняет.

    Источник называет поле `photo_url` и в составе клуба, и в заявке, но кладёт в него
    РАЗНЫЕ картинки: `_main.webp` против `_leaderboard_<hash>.png`. Протяни его в игрока
    из обоих путей — и портрет менялся бы при каждом прогоне ingest, а расследовать это
    пришлось бы по жалобе пользователя.

    Сторожит тест именно этот протяг. Сегодня заявка не приносит фото вовсе (у
    `LineupSlotDTO` такого поля нет), и первая проверка — про игрока, СОЗДАННОГО заявкой:
    появится поле там — он приедет с чужим вариантом картинки, и тест упадёт. Вторая
    проверка о том, что повторный прогон заявок уже заполненное фото не трогает.
    """
    lineup_created = MatchDetailsDTO(match=_match_dto(), lineups=(_slot("92", "886", 13),))
    apply_match_details(lineup_created, SOURCE)

    player = Player.objects.get(external_ids__kff="886")
    assert (player.photo_url_avatar, player.photo_url_large) == ("", ""), (
        "заявка матча принесла фото — это другой вариант картинки, чем у состава клуба"
    )

    upsert_player(
        PlayerDTO(
            external_id="886",
            first_name="Сагадат",
            last_name="Турсынбай",
            position="DEF",
            team_external_id="92",
            photo_url_avatar="https://kffleague.kz/storage/qfl-files/p/886_avatar.png",
            photo_url_large="https://kffleague.kz/storage/qfl-files/p/886_player_page_91da.png",
        ),
        SOURCE,
    )
    apply_match_details(lineup_created, SOURCE)

    player.refresh_from_db()
    assert player.photo_url_avatar.endswith("886_avatar.png"), "заявка затёрла фото игрока"
    assert player.photo_url_large.endswith("886_player_page_91da.png")


@pytest.mark.django_db
def test_player_missing_from_catalog_is_created_from_lineup(
    tournament: Tournament, teams: tuple[Team, Team]
) -> None:
    """Заявка прошедшего тура может содержать игрока, которого уже нет в клубе.

    Справочник берётся из ТЕКУЩИХ составов, поэтому ушедший игрок в нём отсутствует.
    Раньше это роняло загрузку целиком: сверка тура 22 показала, что два матча из восьми
    не грузятся вовсе. То же случится при любом трансфере в середине сезона.
    """
    details = MatchDetailsDTO(
        match=_match_dto(),
        lineups=(
            LineupSlotDTO(
                team_external_id="92",
                player_external_id="9999",
                jersey_number=77,
                position="FWD",
                is_starter=True,
                first_name="Ушедший",
                last_name="Игрок",
                country_code="BR",
                country_name="Бразилия",
            ),
        ),
    )

    apply_match_details(details, SOURCE)

    created = Player.objects.get(external_ids__kff="9999")
    assert (created.last_name, created.position, created.country_code) == ("Игрок", "FWD", "BR")
    assert created.team is not None


@pytest.mark.django_db
def test_lineup_without_player_name_still_fails_loudly(
    tournament: Tournament, teams: tuple[Team, Team]
) -> None:
    """Если заявка не содержит имени, завести игрока нечем — падаем, а не пишем пустого."""
    details = MatchDetailsDTO(
        match=_match_dto(),
        lineups=(
            LineupSlotDTO(
                team_external_id="92",
                player_external_id="8888",
                jersey_number=88,
                position="MID",
                is_starter=False,
            ),
        ),
    )

    with pytest.raises(IngestError, match="не содержит его имени"):
        apply_match_details(details, SOURCE)


@pytest.mark.django_db
def test_stadium_is_created_from_match_details(
    tournament: Tournament, teams: tuple[Team, Team]
) -> None:
    """Туры вне окна источника грузятся через детали матча, и стадиона в базе ещё нет.

    Сверка тура 22 нашла ровно это: восемь матчей из восьми остались без стадиона,
    потому что маппер только искал его в справочнике.
    """
    match_dto = dataclasses.replace(
        _match_dto(),
        stadium_external_id="7",
        stadium=StadiumDTO(
            external_id="7",
            name_ru="Туркестан Арена",
            name_en="Turkistan Arena",
            city="Туркестан",
            field_type="natural",
        ),
    )

    match = upsert_match(match_dto, SOURCE)

    assert match.stadium is not None
    assert match.stadium.name_ru == "Туркестан Арена"
    assert match.stadium.external_ids == {SOURCE: "7"}


@pytest.mark.django_db
def test_leaner_stadium_payload_does_not_wipe_known_attributes(
    tournament: Tournament, teams: tuple[Team, Team]
) -> None:
    """Связка список↔детали: скудный payload не обедняет уже сохранённый стадион.

    Матч приходит из двух мест — список тура и страница матча, — и порядок не
    гарантирован. Класс бага уже случался на полях самого матча
    (`test_partial_match_update_does_not_clear_known_stadium`), а стадион стал
    полноценной сущностью только сейчас, поэтому проверяем и его.
    """
    detailed = dataclasses.replace(
        _match_dto(),
        stadium_external_id="7",
        stadium=StadiumDTO(
            external_id="7",
            name_ru="Туркестан Арена",
            name_en="Turkistan Arena",
            city="Туркестан",
            capacity=15000,
            field_type="natural",
            address="проспект Тәуке хана, 1",
        ),
    )
    upsert_match(detailed, SOURCE)

    from_list = dataclasses.replace(
        detailed, stadium=StadiumDTO(external_id="7", name_ru="Туркестан Арена")
    )
    match = upsert_match(from_list, SOURCE)

    assert match.stadium is not None
    match.stadium.refresh_from_db()
    assert match.stadium.city == "Туркестан"
    assert match.stadium.capacity == 15000
    assert match.stadium.address == "проспект Тәуке хана, 1"
    assert match.stadium.name_en == "Turkistan Arena"


@pytest.mark.django_db
def test_dangerous_url_from_source_is_not_stored() -> None:
    """`URLField` проверяет значение только в `full_clean()`, которого в ingest нет.

    Находка security-review W2: `javascript:`-ссылка из подменённого ответа источника
    доехала бы до клиента как есть.
    """
    dto = dataclasses.replace(
        _team_dto_with_urls(),
        website="javascript:alert(1)",
        logo_url="data:text/html;base64,PHNjcmlwdD4=",
    )

    team = upsert_team(dto, SOURCE)

    assert team.website == ""
    assert team.logo_url == ""


@pytest.mark.django_db
def test_dangerous_photo_url_from_source_is_not_stored() -> None:
    """Фото игрока — такая же ссылка из чужого payload, что и логотип клуба.

    Отдельным тестом от логотипа, потому что путь другой: фото приезжает составом клуба
    через `upsert_player`, и защита логотипа в `upsert_team` о нём ничего не знает.
    """
    dto = PlayerDTO(
        external_id="886",
        first_name="Сагадат",
        last_name="Турсынбай",
        position="DEF",
        photo_url_avatar="javascript:alert(1)",
        photo_url_large="data:text/html;base64,PHNjcmlwdD4=",
    )

    player = upsert_player(dto, SOURCE)

    assert (player.photo_url_avatar, player.photo_url_large) == ("", "")


@pytest.mark.django_db
def test_normal_photo_url_from_source_is_kept() -> None:
    """Обратная сторона: обычная ссылка на фото не должна пропадать."""
    dto = PlayerDTO(
        external_id="886",
        first_name="Сагадат",
        last_name="Турсынбай",
        position="DEF",
        photo_url_avatar="https://kffleague.kz/storage/qfl-files/p/886_avatar.png",
        photo_url_large="https://kffleague.kz/storage/qfl-files/p/886_player_page.png",
    )

    player = upsert_player(dto, SOURCE)

    assert player.photo_url_avatar.endswith("886_avatar.png")
    assert player.photo_url_large.endswith("886_player_page.png")


@pytest.mark.django_db
def test_normal_url_from_source_is_kept() -> None:
    """Обратная сторона проверки: обычные ссылки не должны пропадать."""
    dto = dataclasses.replace(
        _team_dto_with_urls(),
        website="https://fckairat.com",
        logo_url="https://kffleague.kz/storage/logo.png",
    )

    team = upsert_team(dto, SOURCE)

    assert team.website == "https://fckairat.com"
    assert team.logo_url == "https://kffleague.kz/storage/logo.png"


@pytest.mark.django_db
class TestMatchChanges:
    """Шов «что изменилось в матче» (R1) — вход всех трёх категорий пушей §2.4 этапа 5.

    Отчёт несёт ровно то, что теряется при записи: статус до неё и число клубов с заявкой.
    Голов в отчёте нет намеренно — они выводятся из сохранённых событий в любой момент.
    """

    def test_first_load_reports_no_previous_status(
        self, tournament: Tournament, teams: tuple[Team, Team]
    ) -> None:
        """Первая загрузка — не переход: матч из перепарса сезона мог идти второй час."""
        changes = mappers.upsert_match_with_changes(_match_dto(), SOURCE)

        assert changes.status_before is None
        assert changes.kicked_off is False
        assert changes.finished is False

    def test_kick_off_is_reported_by_the_calendar_pass(
        self, tournament: Tournament, teams: tuple[Team, Team]
    ) -> None:
        """Статус ведёт `sync_matches`, поэтому границу видит именно `upsert_match`."""
        scheduled = dataclasses.replace(_match_dto(), status="scheduled")
        mappers.upsert_match_with_changes(scheduled, SOURCE)

        changes = mappers.upsert_match_with_changes(
            dataclasses.replace(scheduled, status="live"), SOURCE
        )

        assert changes.status_before == Match.Status.SCHEDULED
        assert changes.kicked_off is True
        assert changes.finished is False

    def test_halftime_is_not_a_new_kick_off(
        self, tournament: Tournament, teams: tuple[Team, Team]
    ) -> None:
        live = dataclasses.replace(_match_dto(), status="live")
        mappers.upsert_match_with_changes(live, SOURCE)

        changes = mappers.upsert_match_with_changes(
            dataclasses.replace(live, status="halftime"), SOURCE
        )

        assert changes.kicked_off is False

    def test_full_time_is_reported_once(
        self, tournament: Tournament, teams: tuple[Team, Team]
    ) -> None:
        live = dataclasses.replace(_match_dto(), status="live")
        mappers.upsert_match_with_changes(live, SOURCE)
        finished = dataclasses.replace(live, status="finished")

        first = mappers.upsert_match_with_changes(finished, SOURCE)
        second = mappers.upsert_match_with_changes(finished, SOURCE)

        assert first.finished is True
        assert second.finished is False

    def test_calendar_pass_does_not_claim_to_have_seen_details(
        self, tournament: Tournament, teams: tuple[Team, Team]
    ) -> None:
        """Без этого признака проход календаря объявлял бы голы доигранного тура."""
        changes = mappers.upsert_match_with_changes(_match_dto(), SOURCE)

        assert changes.details_applied is False

    def test_details_pass_reports_both_lineups_appearing(
        self, tournament: Tournament, teams: tuple[Team, Team]
    ) -> None:
        details = MatchDetailsDTO(
            match=_match_dto(),
            lineups=(_slot("92", "886", 13), _slot("51", "901", 7)),
        )

        changes = apply_match_details(details, SOURCE)

        assert changes.details_applied is True
        assert (changes.lineup_teams_before, changes.lineup_teams_after) == (0, 2)
        assert changes.lineups_published is True

    def test_one_club_alone_is_not_a_publication(
        self, tournament: Tournament, teams: tuple[Team, Team]
    ) -> None:
        """Источник вправе отдать заявку одного клуба; второй достраивает объявление."""
        home_only = MatchDetailsDTO(match=_match_dto(), lineups=(_slot("92", "886", 13),))

        first = apply_match_details(home_only, SOURCE)
        second = apply_match_details(
            MatchDetailsDTO(
                match=_match_dto(),
                lineups=(_slot("92", "886", 13), _slot("51", "901", 7)),
            ),
            SOURCE,
        )

        assert (first.lineup_teams_after, first.lineups_published) == (1, False)
        assert (second.lineup_teams_before, second.lineups_published) == (1, True)

    def test_repeat_details_pass_does_not_republish_lineups(
        self, tournament: Tournament, teams: tuple[Team, Team]
    ) -> None:
        details = MatchDetailsDTO(
            match=_match_dto(),
            lineups=(_slot("92", "886", 13), _slot("51", "901", 7)),
        )
        apply_match_details(details, SOURCE)

        changes = apply_match_details(details, SOURCE)

        assert (changes.lineup_teams_before, changes.lineup_teams_after) == (2, 2)
        assert changes.lineups_published is False

    def test_details_without_lineups_leave_the_counters_alone(
        self, tournament: Tournament, teams: tuple[Team, Team]
    ) -> None:
        """Лёгкий live-апдейт заявки не несёт — и объявлять составы по нему нельзя."""
        changes = apply_match_details(MatchDetailsDTO(match=_match_dto()), SOURCE)

        assert (changes.lineup_teams_before, changes.lineup_teams_after) == (0, 0)
        assert changes.lineups_published is False

    def test_upsert_match_still_hands_back_the_match(
        self, tournament: Tournament, teams: tuple[Team, Team]
    ) -> None:
        """Четырём вызывающим отчёт не нужен, и `.match` был бы у них шумом."""
        match = upsert_match(_match_dto(), SOURCE)

        assert isinstance(match, Match)
        assert match.external_ids == {SOURCE: "932"}


def _lineup_details(size: int, *, captain: str | None = None) -> MatchDetailsDTO:
    """Заявка из `size` игроков на каждый клуб; `captain` — внешний id капитана хозяев."""
    slots = [
        dataclasses.replace(
            _slot(team, f"{team}-{number}", number), is_captain=f"{team}-{number}" == captain
        )
        for team in ("92", "51")
        for number in range(1, size + 1)
    ]
    return MatchDetailsDTO(match=_match_dto(), lineups=tuple(slots))


def _lineup_pass_queries(details: MatchDetailsDTO) -> int:
    with CaptureQueriesContext(connection) as queries:
        apply_match_details(details, SOURCE)
    return len(queries)


@pytest.mark.django_db
def test_repeated_lineup_pass_costs_the_same_for_any_lineup_size(
    tournament: Tournament, teams: tuple[Team, Team]
) -> None:
    """Повторный проход заявки не зависит от её размера и ничего не переписывает.

    Построчный `update_or_create` стоил ~9 запросов на строку: протокол завершённого матча
    без единого изменения — ~400 запросов на каждом проходе. На стенде закрытого теста это
    съедало процессор e2-micro целиком (сухой прогон 2026-10-09).
    """
    small, full = _lineup_details(1), _lineup_details(11)
    apply_match_details(small, SOURCE)
    small_cost = _lineup_pass_queries(small)
    apply_match_details(full, SOURCE)
    written_at = dict(Lineup.objects.values_list("pk", "updated_at"))

    full_cost = _lineup_pass_queries(full)

    assert full_cost == small_cost
    assert dict(Lineup.objects.values_list("pk", "updated_at")) == written_at


@pytest.mark.django_db
def test_changed_lineup_slot_is_written_and_others_are_not(
    tournament: Tournament, teams: tuple[Team, Team]
) -> None:
    apply_match_details(_lineup_details(11), SOURCE)
    written_at = dict(Lineup.objects.values_list("pk", "updated_at"))

    apply_match_details(_lineup_details(11, captain="92-7"), SOURCE)

    captain = Lineup.objects.get(is_captain=True)
    assert captain.player.external_ids[SOURCE] == "92-7"
    rewritten = {
        pk for pk, at in Lineup.objects.values_list("pk", "updated_at") if at != written_at[pk]
    }
    assert rewritten == {captain.pk}


@pytest.mark.django_db
def test_lineup_row_created_by_a_parallel_pass_is_updated_not_failed(
    tournament: Tournament, teams: tuple[Team, Team]
) -> None:
    """Два прохода по одному матчу (`sync_live_matches` и `sync_matches`) видят пустую заявку
    и оба создают строку — второй обязан обновить её, как `update_or_create`, а не упасть."""
    apply_match_details(_lineup_details(1), SOURCE)
    match = Match.objects.get()
    slot = dataclasses.replace(_lineup_details(1).lineups[0], is_captain=True)
    team_lookup = {team.external_ids[SOURCE]: team for team in teams}
    player_lookup = {p.external_ids[SOURCE]: p for p in Player.objects.all()}

    # Снимок «до» пуст: строку будто создал параллельный проход после чтения.
    mappers._write_lineup_slot(match, slot, SOURCE, team_lookup, player_lookup, existing={})

    assert Lineup.objects.filter(match=match).count() == 2
    assert Lineup.objects.get(player__external_ids__kff=slot.player_external_id).is_captain


@pytest.mark.django_db
def test_failed_lineup_is_not_left_half_written(
    tournament: Tournament, teams: tuple[Team, Team]
) -> None:
    """Первая строка заявки меняется успешно, вторая упирается в `lineup_unique_number`:
    падение громкое, и первая правка тоже не записана — наполовину обновлённый состав хуже
    прежнего."""
    apply_match_details(_lineup_details(2), SOURCE)
    before = list(Lineup.objects.order_by("pk").values_list("pk", "is_captain", "jersey_number"))
    first, second, *rest = _lineup_details(2).lineups
    broken = dataclasses.replace(
        _lineup_details(2),
        lineups=(
            dataclasses.replace(first, is_captain=True),
            dataclasses.replace(second, jersey_number=first.jersey_number),
            *rest,
        ),
    )

    with pytest.raises(IntegrityError):
        apply_match_details(broken, SOURCE)

    after = list(Lineup.objects.order_by("pk").values_list("pk", "is_captain", "jersey_number"))
    assert after == before
