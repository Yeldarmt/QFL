"""Пути фэнтези внутри `/api/v1/fantasy/` (§6.3).

Дословно по §6.3, с двумя расхождениями, принятыми заказчиком на kickoff этапа 4 недели 5:
`POST /my-team/transfers/` не заводится вовсе (трансфер — дифф внутри записи состава, а не
своя точка записи), а создание команды и снятие фишки добавлены аддитивно — без них команду
не заводит никто, а ошибочный тап отбирал бы одну из трёх фишек до конца серии.
"""

from django.urls import path

from apps.fantasy.views import (
    ClubBattleStandingsView,
    LeagueJoinView,
    LeagueListCreateView,
    LeagueStandingsView,
    MyTeamChipView,
    MyTeamSquadView,
    MyTeamView,
    PlayerPriceListView,
    RoundClubBattleView,
    RoundPointsView,
    RoundSummaryView,
    SeriesCurrentView,
)

urlpatterns = [
    path("series/current/", SeriesCurrentView.as_view(), name="fantasy-series-current"),
    path("players/", PlayerPriceListView.as_view(), name="fantasy-players"),
    path("my-team/", MyTeamView.as_view(), name="fantasy-my-team"),
    path("my-team/squad/", MyTeamSquadView.as_view(), name="fantasy-my-team-squad"),
    path("my-team/chip/", MyTeamChipView.as_view(), name="fantasy-my-team-chip"),
    path("rounds/<int:round>/points/", RoundPointsView.as_view(), name="fantasy-round-points"),
    path(
        "rounds/<int:round>/summary/",
        RoundSummaryView.as_view(),
        name="fantasy-round-summary",
    ),
    path(
        "rounds/<int:round>/club-battle/",
        RoundClubBattleView.as_view(),
        name="fantasy-round-club-battle",
    ),
    path(
        "club-battle/standings/",
        ClubBattleStandingsView.as_view(),
        name="fantasy-club-battle-standings",
    ),
    path("leagues/", LeagueListCreateView.as_view(), name="fantasy-leagues"),
    path("leagues/join/", LeagueJoinView.as_view(), name="fantasy-leagues-join"),
    path(
        "leagues/<int:league>/standings/",
        LeagueStandingsView.as_view(),
        name="fantasy-league-standings",
    ),
]
