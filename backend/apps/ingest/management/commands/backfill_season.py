"""Разовый обход сезона: матчи, составы и события целиком.

Списки у источника отдают только первые 50 матчей сезона, поэтому полный календарь
собирается перебором идентификаторов из sitemap. Это ~240 страниц при ограничении
«не чаще 1 запроса в 2 секунды» — порядка восьми минут (§5.2, docs/data-audit.md §9).

Регулярная синхронизация этого не делает: задача каждые 5 минут не может стоить
восьми минут и 240 запросов.
"""

from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.ingest.mappers import IngestError, apply_match_details
from apps.providers.base import ProviderError
from apps.providers.factory import get_provider
from apps.providers.kff.client import PageNotFoundError


class Command(BaseCommand):
    help = "Загрузить все матчи сезона поштучно (сезон целиком, ~8 минут)"

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--season", type=int, default=2026)
        parser.add_argument("--first-id", type=int, default=None, help="начать с идентификатора")
        parser.add_argument("--last-id", type=int, default=None, help="закончить идентификатором")

    def handle(self, *args: Any, **options: Any) -> None:
        provider = get_provider()
        source = provider.source_key
        season: int = options["season"]

        try:
            match_ids = provider.get_match_ids()
        except ProviderError as exc:
            raise CommandError(f"не удалось получить перечень матчей: {exc}") from exc

        first, last = options["first_id"], options["last_id"]
        if first is not None:
            match_ids = [match_id for match_id in match_ids if match_id >= first]
        if last is not None:
            match_ids = [match_id for match_id in match_ids if match_id <= last]

        loaded = skipped = failed = 0
        for match_id in match_ids:
            try:
                details = provider.get_match_details(str(match_id))
            except PageNotFoundError:
                skipped += 1  # «дыра» в нумерации — штатная ситуация
                continue
            except ProviderError as exc:
                # Матч другого сезона или сломанная страница: продолжаем, но считаем.
                failed += 1
                self.stderr.write(f"матч {match_id}: {exc}")
                continue

            if details.match.season != season:
                skipped += 1
                continue

            try:
                apply_match_details(details, source)
            except IngestError as exc:
                failed += 1
                self.stderr.write(f"матч {match_id}: {exc}")
                continue
            loaded += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Бэкфилл сезона {season}: загружено {loaded}, пропущено {skipped}, "
                f"с ошибками {failed}"
            )
        )
