"""Загрузка фикстур сезона-2026 в базу.

Идёт исключительно через `ingest/mappers.py`: команда не пишет в модели напрямую, иначе
граница DTO → модели обходится с первого дня, а вместе с ней и резолв игрока по составу.

Идемпотентна: повторный прогон не создаёт дублей — то же требование стоит в DoD недели 2
для реального ingest, поэтому механика закладывается здесь.
"""

from datetime import timedelta
from typing import Any

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.catalog.models import Player, Team, Tournament
from apps.ingest.mappers import (
    IngestError,
    apply_match_details,
    upsert_match,
    upsert_player,
    upsert_standings,
    upsert_team,
)
from apps.matches.models import Lineup, Match, MatchEvent
from apps.providers.base import ProviderPageMissingError
from apps.providers.fixtures.loader import load_fixtures
from apps.providers.mock import MockProvider
from apps.providers.stand_calendar import (
    DEFAULT_LEAD,
    shift_delta,
    shift_details,
    shift_matches,
)
from apps.standings.models import Standing


class Command(BaseCommand):
    help = "Загрузить фикстуры реального сезона-2026 через MockProvider (идемпотентно)"

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--fresh",
            action="store_true",
            help=(
                "Сдвинуть календарь к «сейчас»: ближайший несыгранный матч станет через "
                "--lead-days. Для стенда, а не для тестов — тем и объясняется, что флаг не "
                "включён по умолчанию: тесты поднимают те же фикстуры и ждут от них "
                "воспроизводимых дат."
            ),
        )
        parser.add_argument(
            "--lead-days",
            type=int,
            default=DEFAULT_LEAD.days,
            help="Через сколько дней играется ближайший тур на стенде (с --fresh).",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        self._refuse_fresh_outside_debug(options)
        fixtures = load_fixtures()
        provider = self._provider(options)
        source = provider.source_key

        try:
            with transaction.atomic():
                tournament = self._ensure_tournament(fixtures)
                teams = self._load_teams(provider, fixtures, source)
                players = self._load_squads(provider, fixtures, source)
                matches, details = self._load_matches(provider, fixtures, source)
                standings = upsert_standings(
                    provider.get_standings(fixtures.tournament_slug, fixtures.season),
                    fixtures.tournament_slug,
                    fixtures.season,
                    source,
                )
        except IngestError as exc:
            raise CommandError(f"Фикстуры не загрузились: {exc}") from exc

        call_command("setup_standing_zones", season=fixtures.season)
        # Шкала сложности соперника — наши пороги, а не данные источника (§4.4): без них
        # соперник показывается без цвета, и стенд нечем было бы проверить глазами.
        call_command("setup_fixture_difficulty", season=fixtures.season)
        # Родительный падеж названий — не данные источника, а наши (§3.1): без них пуш о
        # голе обходится формулировкой без склонения, и локальная проверка этого не показала бы.
        call_command("setup_team_genitives")
        # Короткие имена — тоже наши данные, а не источника (§4.1): без них соперник на карточке
        # состава подписан названием целиком и ужимается многоточием на 360 px, то есть стенд
        # показывал бы дефект вёрстки там, где на самом деле не хватает данных.
        call_command("setup_team_short_names")
        # Цвета формы — тоже наши данные, а не источника (§4.1): без заготовки из протоколов
        # все шестнадцать клубов вышли бы на поле в одинаковой нейтральной футболке, и экран
        # команды нечем было бы проверить глазами.
        call_command("setup_team_kits", season=fixtures.season)

        self.stdout.write(
            self.style.SUCCESS(
                f"Загружено: турнир {tournament.name_ru}, клубов {teams}, игроков {players}, "
                f"матчей {matches} (протоколов {details}), строк таблицы {len(standings)}"
            )
        )
        self.stdout.write(
            f"Итого в базе: клубов {Team.objects.count()}, игроков {Player.objects.count()}, "
            f"матчей {Match.objects.count()}, заявок {Lineup.objects.count()}, "
            f"событий {MatchEvent.objects.count()}, строк таблицы {Standing.objects.count()}"
        )

    def _refuse_fresh_outside_debug(self, options: dict[str, Any]) -> None:
        """Не дать сдвигу календаря отработать вне разработки.

        Сама загрузка фикстур гарда не имеет намеренно: она добавляет, а не переписывает, и
        на бете (§10) `DEBUG` выключен. `--fresh` — другое дело: он переписывает время начала
        УЖЕ ЗАГРУЖЕННЫХ матчей, а от него считаются дедлайны туров, заморозка составов и
        напоминания (§4.1, §6.4). В боевой базе это сдвинуло бы живым пользователям окно
        правки состава.
        """
        if options["fresh"] and not settings.DEBUG:
            raise CommandError(
                "--fresh сдвигает календарь уже загруженных матчей, а DEBUG выключен. "
                "От времени начала матча считаются дедлайны туров и заморозка составов — "
                "в боевой базе это отберёт у людей окно правки. Флаг только для стенда."
            )

    def _provider(self, options: dict[str, Any]) -> MockProvider:
        """Провайдер стенда: с `--fresh` — со сдвинутым к «сейчас» календарём.

        Сдвиг живёт в провайдере, а не в базе после загрузки: календарь — это данные
        источника, и правка его уже загруженным означала бы, что ingest и стенд расходятся
        в том, какой сезон они видят.
        """
        if not options["fresh"]:
            return MockProvider()

        fixtures = load_fixtures()
        lead = timedelta(days=options["lead_days"])
        delta = shift_delta(fixtures.matches, timezone.now(), lead)
        self.stdout.write(f"Календарь сдвинут к «сейчас» на {delta.days} дн.")
        return MockProvider(
            matches=shift_matches(fixtures.matches, delta),
            details=shift_details(fixtures.details, delta),
        )

    def _ensure_tournament(self, fixtures: Any) -> Tournament:
        names = fixtures.tournament_names
        tournament, _ = Tournament.objects.update_or_create(
            slug=fixtures.tournament_slug,
            defaults={
                "name_kk": names["name_kk"],
                "name_ru": names["name_ru"],
                "name_en": names["name_en"],
                "kind": Tournament.Kind.LEAGUE,
            },
        )
        return tournament

    def _load_teams(self, provider: MockProvider, fixtures: Any, source: str) -> int:
        for team_external_id in fixtures.teams:
            upsert_team(provider.get_team(team_external_id), source)
        return len(fixtures.teams)

    def _load_squads(self, provider: MockProvider, fixtures: Any, source: str) -> int:
        loaded = 0
        for team_external_id in fixtures.teams:
            for dto in provider.get_squad(team_external_id):
                upsert_player(dto, source)
                loaded += 1
        return loaded

    def _load_matches(self, provider: MockProvider, fixtures: Any, source: str) -> tuple[int, int]:
        matches = provider.get_matches(fixtures.tournament_slug, fixtures.season)
        details = 0
        for match_dto in matches:
            # Протокол берётся У ПРОВАЙДЕРА, а не из сырых фикстур: он несёт свою копию матча,
            # и на `--fresh` она уже сдвинута. Чтение напрямую из `fixtures.details` оставляло
            # сыгранные туры на исходных датах, пока будущие уезжали, — то есть ломало то
            # самое «весь календарь одной дельтой», ради которого сдвиг и делался.
            try:
                apply_match_details(provider.get_match_details(match_dto.external_id), source)
            except ProviderPageMissingError:
                upsert_match(match_dto, source)
            else:
                details += 1
        return len(matches), details
