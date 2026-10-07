"""Общие фикстуры тестов.

Фикстура турнира была побайтово продублирована в двух файлах — здесь она одна. По той же
причине здесь живёт обвязка фэнтези (серия, тур, матч, хелпер состава): её просят и тесты
начисления очков, и тесты пересчёта, а различаться подготовка данных у них не должна —
иначе расхождение между двумя копиями читалось бы как расхождение в поведении движка.
"""

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.test import Client
from pytest_django.fixtures import SettingsWrapper

from apps.catalog.models import Player, Team, Tournament
from apps.devices.push.base import PushMessage, PushSender
from apps.fantasy.management.commands.setup_scoring_rules import starting_rules
from apps.fantasy.models import (
    FantasyRound,
    FantasySeries,
    FantasySquad,
    FantasyTeam,
    PlayerPrice,
    ScoringRules,
)
from apps.matches.models import Lineup, Match
from config.settings import base as base_settings


@pytest.fixture(autouse=True)
def isolated_cache(settings: SettingsWrapper) -> None:
    """Тесты не должны писать в Redis рабочего окружения.

    Клиент источника кеширует страницы в общем кеше, и тестовые строки уже один раз
    подменили реальный ответ при ручной проверке: `/ru/matches` вернул `«ок»` из теста.
    Локальный кеш на процесс убирает и это, и зависимость тестов друг от друга.
    """
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "qfl-tests",
        }
    }
    cache.clear()


@pytest.fixture
def production_storage(monkeypatch: pytest.MonkeyPatch) -> None:
    """Заполнить хранилища, без которых боевые настройки не поднимаются.

    С недели 13 `config/settings/prod.py` отказывается стартовать без медиа-хранилища
    (`refuse_missing_media_storage`) и хранилища бэкапов (`refuse_missing_backup_storage`).
    Тесты старта про SMS и пуши этих гейтов не касаются — им нужно, чтобы те просто не мешали.
    """
    for prefix, bucket in (("QFL_MEDIA_S3", "qfl-media"), ("QFL_BACKUP_S3", "qfl-backups")):
        monkeypatch.setattr(base_settings, f"{prefix}_ENDPOINT_URL", "http://seaweedfs:8333")
        monkeypatch.setattr(base_settings, f"{prefix}_ACCESS_KEY", "key")
        monkeypatch.setattr(base_settings, f"{prefix}_SECRET_KEY", "secret")
        monkeypatch.setattr(base_settings, f"{prefix}_BUCKET", bucket)


@pytest.fixture
def seeded_api(db: None) -> Client:
    """Клиент к API с загруженными фикстурами сезона: сеть не трогается.

    Живёт здесь, а не в файле тестов справочной части: с недели 5 те же данные нужны
    тестам ошибок и эндпоинтов фэнтези, а вторая копия фикстуры разошлась бы с первой.
    """
    call_command("seed_mock")
    return Client()


class RecordingSender(PushSender):
    """Канал доставки, который ничего не отправляет, но помнит, о чём его просили.

    Живёт здесь, а не в файле тестов рассылки: тот же канал подставляют тесты пушей фэнтези
    (этап 4 недели 7), а вторая копия означала бы, что «пуш ушёл» проверяется двумя разными
    способами.
    """

    code = "recording"

    def __init__(self, error: Exception | None = None) -> None:
        self.sent: list[PushMessage] = []
        self._error = error

    def send(self, message: PushMessage) -> None:
        self.sent.append(message)
        if self._error is not None:
            raise self._error


@pytest.fixture
def tournament() -> Tournament:
    return Tournament.objects.create(
        slug="premier-league",
        name_kk="Қазақстан Премьер-Лигасы",
        name_ru="Премьер-Лига",
        name_en="Kazakhstan Premier League",
    )


@pytest.fixture
def home_team() -> Team:
    return Team.objects.create(name_kk="Жеңіс", name_ru="Женис", name_en="Zhenis", city="Астана")


@pytest.fixture
def away_team() -> Team:
    return Team.objects.create(name_kk="Ақтөбе", name_ru="Актобе", name_en="Aktobe", city="Актобе")


@pytest.fixture
def series(tournament: Tournament) -> FantasySeries:
    series = FantasySeries.objects.create(
        tournament=tournament,
        name_kk="Күзгі сериясы",
        name_ru="Осенняя серия",
        name_en="Autumn series",
        season=2026,
        start_round=23,
        end_round=30,
        budget=Decimal("100.0"),
    )
    ScoringRules.objects.create(series=series, rules=starting_rules())
    return series


@pytest.fixture
def fantasy_round(series: FantasySeries) -> FantasyRound:
    return FantasyRound.objects.create(
        series=series, round=23, deadline_at=datetime(2026, 8, 29, 12, 0, tzinfo=UTC)
    )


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
        home_score=0,
        away_score=0,
    )


class Squad:
    """Хелпер: заводит игрока сразу с ценой, позицией серии и местом в заявке на матч.

    Без него каждый тест повторял бы четыре создания подряд, и разница между «позицией в
    серии» и «позицией в заявке» — то, ради чего половина этих тестов написана — тонула бы
    в подготовке.

    **Клуб игрока и сторона в заявке здесь расходятся намеренно.** `team` — сторона матча:
    от неё зависят сухой матч, пропущенные и всё, что считает `scoring`. Клуб по умолчанию
    свой у каждого игрока, потому что лимит §4.1 «не больше трёх из одного клуба» иначе
    отклонял бы любой состав фикстуры, и тест про капитана падал бы по причине, к капитану
    отношения не имеющей. Тесты, которые про лимит, задают `club` явно.
    """

    def __init__(self, series: FantasySeries, match: Match) -> None:
        self.series = series
        self.match = match
        self.positions: dict[int, str] = {}
        self._number = 0

    def add(
        self,
        team: Team,
        series_position: str,
        *,
        club: Team | None = None,
        lineup_position: str | None = None,
        starter: bool = True,
    ) -> Player:
        self._number += 1
        club = club or self.own_club(self._number)
        player = Player.objects.create(
            first_name="Игрок",
            last_name=f"Номер{self._number}",
            position=series_position,
            jersey_number=self._number,
            team=club,
        )
        PlayerPrice.objects.create(
            series=self.series, player=player, price=Decimal("5.0"), position=series_position
        )
        Lineup.objects.create(
            match=self.match,
            team=team,
            player=player,
            jersey_number=self._number,
            position=lineup_position or series_position,
            is_starter=starter,
        )
        self.positions[player.pk] = series_position
        return player

    def eleven(self, team: Team) -> list[Player]:
        """Законная стартовая одиннадцатка по схеме §4.1: 1-4-4-2.

        Живёт здесь, а не в файле тестов: полный старт нужен и пересчёту, и расшифровке —
        автозамены §4.1 не делаются вовсе, если одиннадцатка сама по себе схеме не
        соответствует, и тест на автозамену с укороченным составом молча проверял бы не то.
        """
        lines = (
            [Player.Position.GOALKEEPER],
            [Player.Position.DEFENDER] * 4,
            [Player.Position.MIDFIELDER] * 4,
            [Player.Position.FORWARD] * 2,
        )
        return [self.add(team, position) for line in lines for position in line]

    @staticmethod
    def own_club(number: int) -> Team:
        """Отдельный клуб под одного игрока — нейтральный фон для лимита по клубам."""
        return Team.objects.create(
            name_kk=f"Клуб {number}",
            name_ru=f"Клуб {number}",
            name_en=f"Club {number}",
            city="Алматы",
        )


@pytest.fixture
def squad(series: FantasySeries, match: Match) -> Squad:
    return Squad(series, match)


@pytest.fixture
def series_roster(series: FantasySeries) -> dict[str, list[Player]]:
    """Прайс-лист серии с запасом на каждой линии — то, из чего собирается состав.

    Живёт здесь, а не в файле тестов эндпоинтов: тот же набор просят тесты прайс-листа,
    записи состава и расшифровки очков, а разойдись копии — «состав из пятнадцати» в одном
    файле значил бы не то же самое, что в другом.

    Запас сверх схемы (§4.1: 2-5-5-3) нужен трансферам: без лишних игроков на линии замена
    одного на другого невыразима. Клуб у каждого свой — лимит «три из одного» иначе отклонял
    бы фикстуру, и тест про бюджет падал бы по причине, к бюджету отношения не имеющей.
    """
    counts = {
        Player.Position.GOALKEEPER: 3,
        Player.Position.DEFENDER: 7,
        Player.Position.MIDFIELDER: 7,
        Player.Position.FORWARD: 5,
    }
    roster: dict[str, list[Player]] = {}
    number = 0
    for position, count in counts.items():
        roster[position] = []
        for _ in range(count):
            number += 1
            player = Player.objects.create(
                first_name="Игрок",
                last_name=f"Прайс{number:02d}",
                position=position,
                jersey_number=number,
                team=Squad.own_club(number),
            )
            PlayerPrice.objects.create(
                series=series, player=player, price=Decimal("5.0"), position=position
            )
            roster[position].append(player)
    return roster


@pytest.fixture
def fantasy_team_factory(series: FantasySeries):  # type: ignore[no-untyped-def]
    """Команда пользователя со своим составом на тур.

    Пользователь заводится свой на каждую команду: `FantasyTeam` уникален по паре
    (пользователь, серия), и вторая команда того же пользователя упёрлась бы в констрейнт.
    """
    created = 0

    def make(
        fantasy_round: FantasyRound,
        starters: tuple[Player, ...],
        bench: tuple[Player, ...] = (),
        name: str = "Құрам",
        captain: Player | None = None,
        vice_captain: Player | None = None,
    ) -> FantasyTeam:
        nonlocal created
        created += 1
        team = FantasyTeam.objects.create(
            user=get_user_model().objects.create_user(username=f"fan{created}", password="x"),
            series=series,
            name=f"{name}-{created}",
        )
        for player in starters:
            FantasySquad.objects.create(
                team=team,
                round=fantasy_round,
                player=player,
                is_starter=True,
                is_captain=player == captain,
                is_vice_captain=player == vice_captain,
            )
        for order, player in enumerate(bench, start=1):
            FantasySquad.objects.create(
                team=team,
                round=fantasy_round,
                player=player,
                is_starter=False,
                bench_order=order,
            )
        return team

    return make
