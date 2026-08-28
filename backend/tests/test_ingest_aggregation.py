"""Сезонная статистика: минуты на поле выводятся из замен.

Источник минуты не отдаёт вовсе (docs/data-audit.md, поле 3), и это единственное место
в проекте, где число минут появляется расчётом. Ошибка здесь тихо исказит цены игроков
(§4.1) и очки за «60+ минут» (§4.2), поэтому случаи разобраны по одному.
"""

from datetime import UTC, datetime

import pytest

from apps.catalog.models import Player, Team, Tournament
from apps.ingest.aggregation import (
    FULL_TIME_MINUTE,
    on_pitch_intervals,
    rebuild_player_season_stats,
)
from apps.matches.models import Lineup, Match, MatchEvent
from apps.standings.models import PlayerSeasonStats


@pytest.fixture
def match(tournament: Tournament, home_team: Team, away_team: Team) -> Match:
    return Match.objects.create(
        tournament=tournament,
        season=2026,
        round=23,
        home_team=home_team,
        away_team=away_team,
        kickoff_at=datetime(2026, 8, 29, 13, 0, tzinfo=UTC),
        status=Match.Status.FINISHED,
        home_score=1,
        away_score=0,
    )


def _player(team: Team, number: int, position: str = "MID") -> Player:
    return Player.objects.create(
        first_name="Игрок",
        last_name=f"Номер{number}",
        position=position,
        jersey_number=number,
        team=team,
        external_ids={"kff": f"p{number}"},
    )


def _slot(match: Match, team: Team, player: Player, *, starter: bool) -> Lineup:
    return Lineup.objects.create(
        match=match,
        team=team,
        player=player,
        jersey_number=player.jersey_number or 0,
        position=player.position,
        is_starter=starter,
    )


@pytest.mark.django_db
def test_starter_without_substitution_plays_full_match(match: Match, home_team: Team) -> None:
    player = _player(home_team, 10)
    _slot(match, home_team, player, starter=True)

    intervals = on_pitch_intervals(match)
    assert intervals[player.pk].minutes == FULL_TIME_MINUTE


@pytest.mark.django_db
def test_substituted_starter_plays_until_his_minute(match: Match, home_team: Team) -> None:
    player = _player(home_team, 10)
    replacement = _player(home_team, 22)
    _slot(match, home_team, player, starter=True)
    _slot(match, home_team, replacement, starter=False)
    MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=player,
        related_player=replacement,
        event_type=MatchEvent.EventType.SUBSTITUTION,
        minute=63,
    )

    intervals = on_pitch_intervals(match)
    assert intervals[player.pk].minutes == 63
    assert intervals[replacement.pk].minutes == FULL_TIME_MINUTE - 63


@pytest.mark.django_db
def test_unused_substitute_is_absent_from_intervals(match: Match, home_team: Team) -> None:
    """Не вышедший на поле не участвовал: ноль минут не должен выглядеть как участие."""
    bench = _player(home_team, 33)
    _slot(match, home_team, bench, starter=False)

    assert bench.pk not in on_pitch_intervals(match)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "event_type",
    [MatchEvent.EventType.RED_CARD, MatchEvent.EventType.SECOND_YELLOW],
)
def test_dismissal_ends_time_on_pitch(match: Match, home_team: Team, event_type: str) -> None:
    """Вторая жёлтая — тоже удаление, и после неё игрок на поле не находится."""
    player = _player(home_team, 5, position="DEF")
    _slot(match, home_team, player, starter=True)
    MatchEvent.objects.create(
        match=match, team=home_team, player=player, event_type=event_type, minute=37
    )

    assert on_pitch_intervals(match)[player.pk].minutes == 37


@pytest.mark.django_db
def test_voided_substitution_does_not_shorten_time(match: Match, home_team: Team) -> None:
    """Отменённое после VAR событие не влияет на расчёт (§4.3)."""
    player = _player(home_team, 10)
    _slot(match, home_team, player, starter=True)
    MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=player,
        event_type=MatchEvent.EventType.RED_CARD,
        minute=20,
        is_voided=True,
    )

    assert on_pitch_intervals(match)[player.pk].minutes == FULL_TIME_MINUTE


@pytest.mark.django_db
def test_stats_count_goals_assists_and_cards(
    match: Match, tournament: Tournament, home_team: Team
) -> None:
    scorer = _player(home_team, 9, position="FWD")
    assistant = _player(home_team, 8)
    _slot(match, home_team, scorer, starter=True)
    _slot(match, home_team, assistant, starter=True)
    MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=scorer,
        assist_player=assistant,
        event_type=MatchEvent.EventType.GOAL,
        minute=24,
    )
    MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=scorer,
        event_type=MatchEvent.EventType.PENALTY_GOAL,
        minute=70,
    )
    MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=assistant,
        event_type=MatchEvent.EventType.YELLOW_CARD,
        minute=80,
    )

    rebuild_player_season_stats(tournament.pk, 2026)

    scorer_stats = PlayerSeasonStats.objects.get(player=scorer)
    assistant_stats = PlayerSeasonStats.objects.get(player=assistant)
    assert (scorer_stats.goals, scorer_stats.penalties_scored) == (2, 1)
    assert (assistant_stats.assists, assistant_stats.yellow_cards) == (1, 1)
    assert scorer_stats.minutes_played == FULL_TIME_MINUTE


@pytest.mark.django_db
def test_clean_sheet_needs_sixty_minutes_and_zero_conceded(
    match: Match, tournament: Tournament, home_team: Team, away_team: Team
) -> None:
    """Сухой матч по §4.2 — только при 60+ минутах и нуле пропущенных."""
    keeper = _player(home_team, 1, position="GK")
    early_defender = _player(home_team, 4, position="DEF")
    _slot(match, home_team, keeper, starter=True)
    _slot(match, home_team, early_defender, starter=True)
    MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=early_defender,
        event_type=MatchEvent.EventType.RED_CARD,
        minute=30,
    )

    rebuild_player_season_stats(tournament.pk, 2026)

    assert PlayerSeasonStats.objects.get(player=keeper).clean_sheets == 1
    assert PlayerSeasonStats.objects.get(player=early_defender).clean_sheets == 0


@pytest.mark.django_db
def test_conceded_goals_counted_only_while_on_pitch(
    match: Match, tournament: Tournament, home_team: Team, away_team: Team
) -> None:
    keeper = _player(home_team, 1, position="GK")
    replacement = _player(home_team, 12, position="GK")
    _slot(match, home_team, keeper, starter=True)
    _slot(match, home_team, replacement, starter=False)
    MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=keeper,
        related_player=replacement,
        event_type=MatchEvent.EventType.SUBSTITUTION,
        minute=45,
    )
    away_scorer = _player(away_team, 7, position="FWD")
    _slot(match, away_team, away_scorer, starter=True)
    MatchEvent.objects.create(
        match=match,
        team=away_team,
        player=away_scorer,
        event_type=MatchEvent.EventType.GOAL,
        minute=70,
    )

    rebuild_player_season_stats(tournament.pk, 2026)

    assert PlayerSeasonStats.objects.get(player=keeper).goals_conceded == 0
    assert PlayerSeasonStats.objects.get(player=replacement).goals_conceded == 1


@pytest.mark.django_db
def test_rebuild_is_idempotent(match: Match, tournament: Tournament, home_team: Team) -> None:
    """Пересчёт считается заново из событий, поэтому тройной прогон даёт то же самое."""
    player = _player(home_team, 10)
    _slot(match, home_team, player, starter=True)
    MatchEvent.objects.create(
        match=match, team=home_team, player=player, event_type=MatchEvent.EventType.GOAL, minute=10
    )

    for _ in range(3):
        rebuild_player_season_stats(tournament.pk, 2026)

    assert PlayerSeasonStats.objects.count() == 1
    assert PlayerSeasonStats.objects.get(player=player).goals == 1


@pytest.mark.django_db
def test_goal_in_substitution_minute_counts_once(
    match: Match, tournament: Tournament, home_team: Team, away_team: Team
) -> None:
    """Гол в минуту замены принадлежит вышедшему, а не обоим сразу.

    Интервал полуоткрытый: раньше такой гол попадал в пропущенные и уходящему вратарю,
    и вышедшему — то есть один мяч превращался в два в статистике, на которой стоят
    цены игроков (§4.1).
    """
    keeper = _player(home_team, 1, position="GK")
    replacement = _player(home_team, 12, position="GK")
    _slot(match, home_team, keeper, starter=True)
    _slot(match, home_team, replacement, starter=False)
    MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=keeper,
        related_player=replacement,
        event_type=MatchEvent.EventType.SUBSTITUTION,
        minute=45,
    )
    striker = _player(away_team, 9, position="FWD")
    _slot(match, away_team, striker, starter=True)
    MatchEvent.objects.create(
        match=match,
        team=away_team,
        player=striker,
        event_type=MatchEvent.EventType.GOAL,
        minute=45,
    )

    rebuild_player_season_stats(tournament.pk, 2026)

    assert PlayerSeasonStats.objects.get(player=keeper).goals_conceded == 0
    assert PlayerSeasonStats.objects.get(player=replacement).goals_conceded == 1


@pytest.mark.django_db
def test_stoppage_time_goal_counts_for_player_who_finished_match(
    match: Match, tournament: Tournament, home_team: Team, away_team: Team
) -> None:
    """Добавленное время источник отдаёт как 90+ — видели 97-ю минуту в реальных данных."""
    keeper = _player(home_team, 1, position="GK")
    _slot(match, home_team, keeper, starter=True)
    striker = _player(away_team, 9, position="FWD")
    _slot(match, away_team, striker, starter=True)
    MatchEvent.objects.create(
        match=match,
        team=away_team,
        player=striker,
        event_type=MatchEvent.EventType.GOAL,
        minute=94,
    )

    rebuild_player_season_stats(tournament.pk, 2026)

    assert PlayerSeasonStats.objects.get(player=keeper).goals_conceded == 1
