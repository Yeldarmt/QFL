"""Абстракция источника данных (§5.1).

Условие, при котором переход с парсинга на официальный API КФФ/SOTA не превращается
в переписывание: всё, что знает о конкретном источнике, живёт в его реализации, а
модели, API и клиент видят только этот интерфейс.
"""

from abc import ABC, abstractmethod

from apps.providers.capabilities import ProviderCapabilities
from apps.providers.dto import (
    MatchDetailsDTO,
    MatchDTO,
    PlayerDTO,
    PlayerStatsDTO,
    StandingDTO,
    TeamDTO,
)


class ProviderError(Exception):
    """Базовая ошибка источника."""


class NotSupportedByProviderError(ProviderError):
    """Источник не отдаёт эти данные.

    Поднимается вместо тихого пустого ответа: пустой список неотличим от «данных нет»
    и приводит к молчаливо неверным начислениям, а по §11 парсер обязан падать громко.
    """


class ProviderUnavailableError(ProviderError):
    """Источник недоступен: сеть, таймаут или 5xx после всех ретраев.

    Отличается от `RscFormatError`: там мы дошли до данных и не поняли их, здесь не дошли.
    Разные причины требуют разных алертов (§11).
    """


class DataProvider(ABC):
    """Контракт источника. Все методы работают с DTO, не с моделями Django."""

    code: str
    # Ключ в `external_ids` моделей. Отличается от `code`, потому что идентификаторы
    # принадлежат ИСТОЧНИКУ, а не реализации провайдера. Совпадут ли идентификаторы
    # официального API КФФ/SOTA с идентификаторами сайта — на момент этапа неизвестно;
    # если совпадут, `SotaProvider` возьмёт тот же `source_key` и сопоставление сущностей
    # сохранится без переливки данных, если нет — потребуется миграция ключей (§5.3).
    source_key: str
    capabilities: ProviderCapabilities

    @abstractmethod
    def get_matches(
        self, tournament: str, season: int, round: int | None = None
    ) -> list[MatchDTO]: ...

    @abstractmethod
    def get_match_details(self, external_id: str) -> MatchDetailsDTO: ...

    @abstractmethod
    def get_standings(self, tournament: str, season: int) -> list[StandingDTO]: ...

    @abstractmethod
    def get_team(self, external_id: str) -> TeamDTO: ...

    @abstractmethod
    def get_squad(self, external_id: str) -> list[PlayerDTO]: ...

    @abstractmethod
    def get_player_stats(self, season: int) -> list[PlayerStatsDTO]: ...
