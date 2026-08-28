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

# Единственный турнир, который умеет отдавать любой из провайдеров сегодня. Живёт в
# контракте, а не в парсере и не в задачах: это допустимое значение параметра `tournament`,
# и раньше константа была объявлена дважды независимо — в generic-слое и в kff-парсере.
PREMIER_LEAGUE_SLUG = "premier-league"


class ProviderError(Exception):
    """Базовая ошибка источника."""


class NotSupportedByProviderError(ProviderError):
    """Источник не отдаёт эти данные.

    Поднимается вместо тихого пустого ответа: пустой список неотличим от «данных нет»
    и приводит к молчаливо неверным начислениям, а по §11 парсер обязан падать громко.
    """


class ProviderFormatError(ProviderError):
    """Мы дошли до данных, но не поняли их структуру.

    Тип объявлен в контракте, а не у конкретного источника: `ingest` различает алерты
    §11 по причине сбоя и не должен для этого импортировать модули `kff`. Разбор RSC
    поднимает свой `RscFormatError`, унаследованный отсюда.
    """


class ProviderPageMissingError(ProviderError):
    """Запрошенной сущности у источника нет (для скрапера — 404).

    Отдельный тип нужен обходу по диапазону идентификаторов: «дыра» в нумерации —
    штатная ситуация, а не сбой.
    """


class ProviderUnavailableError(ProviderError):
    """Источник недоступен: сеть, таймаут или 5xx после всех ретраев.

    Отличается от `ProviderFormatError`: там мы дошли до данных и не поняли их, здесь
    не дошли. Разные причины требуют разных алертов (§11).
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

    # --- Необязательная часть контракта -------------------------------------------------
    # Методы сверх §5.1: нужны ingest'у, но не каждый источник их поддерживает. Живут в
    # контракте, а не в конкретном провайдере, чтобы задачи ingest типизировались на
    # абстракцию: иначе им пришлось бы знать про `ScraperProvider` через `isinstance`,
    # ради чего абстракция и заводилась (§5.1).

    def get_teams(self, season: int) -> list[TeamDTO]:
        """Клубы сезона целиком.

        У kffleague.kz это единственный способ получить казахские и английские названия
        клубов: на странице клуба их нет (docs/data-audit.md, раздел 6).
        """
        raise NotSupportedByProviderError(f"{type(self).__name__} не отдаёт список клубов")

    def get_match_ids(self) -> list[int]:
        """Идентификаторы всех матчей источника — вход для бэкфилла календаря.

        Нужен там, где списки матчей отдают лишь часть сезона.
        """
        raise NotSupportedByProviderError(
            f"{type(self).__name__} не отдаёт перечень идентификаторов матчей"
        )

    def get_live_match_details(self, external_id: str) -> MatchDetailsDTO:
        """Детали матча мимо кеша — для синка идущих матчей (§6.4)."""
        return self.get_match_details(external_id)

    def slow_requests(self) -> int:
        """Сколько ответов источника были медленнее порога с прошлой проверки.

        §11 требует алерт на рост времени ответа. Мерить время задачи бессмысленно: оно
        почти целиком состоит из обязательных пауз между запросами (§5.2).
        """
        return 0
