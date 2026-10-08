"""Загрузка календаря провайдера целиком — для команд стенда (`seed_mock`, `setup_replay_stand`).

Боевой ingest идёт окнами и поштучно (`tasks.py`), а стенду нужен весь сезон за один проход.
Через `mappers.py`, как и всё остальное: граница DTO → модели одна.
"""

from apps.ingest.mappers import apply_match_details, upsert_match
from apps.providers.base import DataProvider, ProviderPageMissingError


def load_matches(
    provider: DataProvider, tournament: str, season: int, round: int | None = None
) -> tuple[int, int]:
    """Записать матчи провайдера; вернуть, сколько матчей и сколько из них с протоколом."""
    matches = provider.get_matches(tournament, season, round)
    details = 0
    for match_dto in matches:
        # Протокол берётся У ПРОВАЙДЕРА, а не из сырых фикстур: он несёт свою копию матча,
        # и у стенда она уже сдвинута по времени (`seed_mock --fresh`) или проиграна до
        # текущей минуты (`replay`). Чтение напрямую из фикстур оставляло сыгранные туры на
        # исходных датах, пока будущие уезжали.
        try:
            details_dto = provider.get_match_details(match_dto.external_id)
        except ProviderPageMissingError:
            upsert_match(match_dto, provider.source_key)
        else:
            apply_match_details(details_dto, provider.source_key)
            details += 1
    return len(matches), details
