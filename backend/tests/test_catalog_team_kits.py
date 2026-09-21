"""Форма клуба: разрешение цветов и заготовка `setup_team_kits` (§4.1).

Три вещи, ради которых тесты написаны, и все три — про данные, а не про оформление.

1. **Контракт не отдаёт пустоту.** Клиент, получивший пустой цвет, нарисовал бы что-то своё,
   и раскладка FPL в приложении разошлась бы с карточкой шеринга и с лендингом.
2. **Ingest не затирает форму.** Источник отдаёт цвет клуба `#000000` у семи клубов из
   шестнадцати, а `_apply_updates` не пропускает только ПУСТОЕ значение — поле формы,
   заведённое в общем потоке, чернело бы каждым ночным `sync_catalog`.
3. **Заготовка не пересиливает человека.** Команда идёт из `seed_mock` при каждом наполнении,
   и перезапись означала бы, что ручная правка администратора живёт до следующего прогона.
"""

from datetime import UTC, datetime
from io import StringIO

import pytest
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.management import call_command
from django.test import Client

from apps.catalog.kits import NEUTRAL_KIT_PRIMARY, NEUTRAL_KIT_SECONDARY, resolve_kit
from apps.catalog.models import Team, Tournament
from apps.ingest.mappers import upsert_team
from apps.matches.models import Match
from apps.providers.dto import TeamDTO


def _team(**fields: str) -> Team:
    return Team(name_kk="Қайрат", name_ru="Кайрат", **fields)


def test_the_kit_wins_over_the_brand_color() -> None:
    kit = resolve_kit(_team(kit_primary_color="#FFD500", primary_color="#000000"))

    assert kit.primary == "#FFD500"


def test_the_brand_color_is_used_until_the_kit_is_known() -> None:
    """Цепочка «форма → фирменный цвет → нейтральный» считается на сервере, а не на клиенте.

    Платформ три, и цепочка, размноженная по ним, разошлась бы на первом же клубе без формы.
    """
    assert resolve_kit(_team(primary_color="#0463BB")).primary == "#0463BB"
    assert resolve_kit(_team()).primary == NEUTRAL_KIT_PRIMARY
    assert resolve_kit(_team()).secondary == NEUTRAL_KIT_SECONDARY


def test_the_trim_never_equals_the_shirt() -> None:
    """Отделка, совпавшая с заливкой, на карточке 96 px исчезает.

    Случай не выдуманный: у семи клубов из шестнадцати источник отдаёт все три фирменных
    цвета одним и тем же `#000000` — клуб тогда выглядел бы одноцветным прямоугольником,
    то есть неотличимо от клуба вообще без формы.
    """
    same = resolve_kit(_team(primary_color="#000000", secondary_color="#000000"))
    assert same.primary == "#000000"
    assert same.secondary == NEUTRAL_KIT_SECONDARY

    # Регистр записи цвета — не различие: `#ffd500` и `#FFD500` это один цвет.
    case = resolve_kit(_team(kit_primary_color="#ffd500", kit_secondary_color="#FFD500"))
    assert case.secondary == NEUTRAL_KIT_SECONDARY

    # Белая форма — единственный случай, когда белой отделкой не отделаться.
    white = resolve_kit(_team(kit_primary_color=NEUTRAL_KIT_SECONDARY))
    assert white.secondary == NEUTRAL_KIT_PRIMARY


@pytest.mark.django_db
def test_ingest_does_not_repaint_the_kit() -> None:
    """Критерий приёмки: `sync_catalog` поверх заполненной формы её не меняет.

    Проверяется именно тем значением, которое отдаёт источник живьём: `#000000` непустое, и
    поле формы, заведённое в общем потоке `_apply_updates`, чернело бы каждую ночь.
    """
    team = Team.objects.create(
        name_kk="Қайрат",
        name_ru="Кайрат",
        external_ids={"kff": "13"},
        kit_primary_color="#FFD500",
        kit_secondary_color="#000000",
    )

    upsert_team(
        TeamDTO(
            external_id="13",
            name_kk="Қайрат",
            name_ru="Кайрат",
            primary_color="#000000",
            secondary_color="#000000",
            accent_color="#000000",
        ),
        "kff",
    )

    team.refresh_from_db()
    assert (team.kit_primary_color, team.kit_secondary_color) == ("#FFD500", "#000000")
    # Фирменный цвет источника при этом записался: форма отделена от него, а не заменяет его.
    assert team.primary_color == "#000000"


@pytest.fixture
def league(db: None) -> tuple[Tournament, Team, Team]:
    tournament = Tournament.objects.create(
        slug="premier-league",
        name_kk="Қазақстан Премьер-Лигасы",
        name_ru="Премьер-Лига",
        name_en="Kazakhstan Premier League",
    )
    kairat = Team.objects.create(name_kk="Қайрат", name_ru="Кайрат")
    astana = Team.objects.create(name_kk="Астана", name_ru="Астана")
    return tournament, kairat, astana


def _match(
    tournament: Tournament,
    home: Team,
    away: Team,
    *,
    round_: int,
    home_kit: str,
    away_kit: str,
    season: int = 2026,
) -> Match:
    return Match.objects.create(
        tournament=tournament,
        season=season,
        round=round_,
        home_team=home,
        away_team=away,
        kickoff_at=datetime(2026, 8, 29, 13, 0, tzinfo=UTC),
        home_kit_color=home_kit,
        away_kit_color=away_kit,
    )


@pytest.mark.django_db
def test_the_draft_takes_the_most_frequent_kit_of_the_club(
    league: tuple[Tournament, Team, Team],
) -> None:
    """Заливка — самый частый ДОМАШНИЙ цвет клуба, отделка — самый частый гостевой.

    Один матч не годится: цвет комплекта описывает матч, а не клуб — постоянен он ровно у
    одного клуба из шестнадцати (`checks/stage-1-media-audit.md` §4).
    """
    tournament, kairat, astana = league
    _match(tournament, kairat, astana, round_=1, home_kit="#FFD500", away_kit="#FFFFFF")
    _match(tournament, kairat, astana, round_=2, home_kit="#FFD500", away_kit="#17285C")
    _match(tournament, kairat, astana, round_=3, home_kit="#000000", away_kit="#FFFFFF")
    _match(tournament, astana, kairat, round_=4, home_kit="#0463BB", away_kit="#DDDCE1")

    call_command("setup_team_kits", stdout=StringIO(), stderr=StringIO())

    kairat.refresh_from_db()
    assert kairat.kit_primary_color == "#FFD500"
    assert kairat.kit_secondary_color == "#DDDCE1"


@pytest.mark.django_db
def test_the_draft_skips_a_color_the_source_mangled(
    league: tuple[Tournament, Team, Team],
) -> None:
    """Негодная строка из протокола не доезжает до контракта.

    Поле формы заполняет наша команда, но ЗНАЧЕНИЕ у неё родом от источника: самый частый
    цвет комплекта из протоколов. Формат ему никто не гарантировал, а клиент разбирает цвет
    молча и на мусоре берёт цвет темы — кривое значение доехало бы до экрана незамеченным
    (находка финального security review недели 9).
    """
    tournament, kairat, astana = league
    # Строка помещается в поле матча (семь символов), но цветом не является — ровно то,
    # что придёт, если источник однажды отдаст форму словом или обрежет код.
    _match(tournament, kairat, astana, round_=1, home_kit="красный", away_kit="#FFFFFF")
    _match(tournament, kairat, astana, round_=2, home_kit="#12345", away_kit="#FFFFFF")
    _match(tournament, kairat, astana, round_=3, home_kit="#FFD500", away_kit="#FFFFFF")

    call_command("setup_team_kits", stdout=StringIO(), stderr=StringIO())

    kairat.refresh_from_db()
    assert kairat.kit_primary_color == "#FFD500", (
        "негодные значения встречались чаще, но взять их нельзя"
    )


@pytest.mark.django_db
def test_the_kit_field_refuses_a_value_that_is_not_a_color(
    league: tuple[Tournament, Team, Team],
) -> None:
    """Проверка формата стоит на самом поле, а не только в команде."""
    _, kairat, _ = league
    kairat.kit_primary_color = "не цвет"

    with pytest.raises(DjangoValidationError, match="#RRGGBB"):
        kairat.full_clean()


@pytest.mark.django_db
def test_the_draft_keeps_what_a_human_wrote(league: tuple[Tournament, Team, Team]) -> None:
    """Критерий приёмки: второй прогон не меняет ничего, включая поправленное админкой.

    Команда идёт из `seed_mock` при каждом наполнении — перезапись означала бы, что работа
    администратора живёт до следующей загрузки фикстур.
    """
    tournament, kairat, astana = league
    _match(tournament, kairat, astana, round_=1, home_kit="#FFD500", away_kit="#FFFFFF")

    call_command("setup_team_kits", stdout=StringIO(), stderr=StringIO())
    kairat.refresh_from_db()
    assert kairat.kit_primary_color == "#FFD500"

    kairat.kit_primary_color = "#E4B200"
    kairat.save(update_fields=["kit_primary_color"])

    call_command("setup_team_kits", stdout=StringIO(), stderr=StringIO())

    kairat.refresh_from_db()
    assert kairat.kit_primary_color == "#E4B200"


@pytest.mark.django_db
def test_a_club_without_home_protocols_is_named_out_loud(
    league: tuple[Tournament, Team, Team],
) -> None:
    """Клуб без домашних протоколов останется нейтральным на поле — молчать об этом нельзя.

    Заметить это иначе можно было бы только глазами на экране команды, то есть на демо.
    """
    tournament, kairat, astana = league
    _match(tournament, kairat, astana, round_=1, home_kit="#FFD500", away_kit="")
    errors = StringIO()

    call_command("setup_team_kits", stdout=StringIO(), stderr=errors)

    astana.refresh_from_db()
    assert astana.kit_primary_color == ""
    assert "Астана" in errors.getvalue()
    # Пустая отделка законна: контракт разрешит её сам, а не оставит клиенту.
    assert resolve_kit(astana).secondary == NEUTRAL_KIT_SECONDARY


@pytest.mark.django_db
def test_the_draft_looks_at_the_last_season_only(league: tuple[Tournament, Team, Team]) -> None:
    """Форма меняется от сезона к сезону: прошлогодние протоколы дали бы прошлогодний комплект."""
    tournament, kairat, astana = league
    _match(tournament, kairat, astana, round_=1, home_kit="#0463BB", away_kit="", season=2025)
    _match(tournament, kairat, astana, round_=2, home_kit="#0463BB", away_kit="", season=2025)
    _match(tournament, kairat, astana, round_=3, home_kit="#FFD500", away_kit="", season=2026)

    call_command("setup_team_kits", stdout=StringIO(), stderr=StringIO())

    kairat.refresh_from_db()
    assert kairat.kit_primary_color == "#FFD500"


@pytest.mark.django_db
def test_the_contract_never_hands_out_an_empty_kit(seeded_api: Client) -> None:
    """Критерий приёмки: цвета формы видны в ответе API и непусты у каждого клуба.

    По сеянной базе целиком, а не по одному клубу: заготовка идёт из `seed_mock`, и клуб,
    которому она не досталась, обязан приехать нейтральным, а не пустым.
    """
    response = seeded_api.get("/api/v1/teams/")

    assert response.status_code == 200
    teams = response.json()
    assert len(teams) == 16
    for team in teams:
        assert team["kit_primary_color"], team["name"]
        assert team["kit_secondary_color"], team["name"]
        assert team["kit_primary_color"] != team["kit_secondary_color"], team["name"]
