"""Выбор реализации источника по `QFL_DATA_PROVIDER` (§5.1).

Переключение провайдера — это env-переменная, а не правка кода: при переходе на
официальный API КФФ/SOTA меняется только она (§5.3).
"""

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from apps.providers.base import DataProvider
from apps.providers.kff.provider import ScraperProvider
from apps.providers.mock import MockProvider
from apps.providers.replay import ReplayProvider

PROVIDERS: dict[str, type[DataProvider]] = {
    MockProvider.code: MockProvider,
    # Повтор туров 1–2 с множителем скорости — только для закрытого теста на устройствах.
    ReplayProvider.code: ReplayProvider,
    ScraperProvider.code: ScraperProvider,
    # "sota": SotaProvider — этап 1 источника, после договорённости с КФФ (§5.3)
}


def available_provider_codes() -> tuple[str, ...]:
    return tuple(sorted(PROVIDERS))


def get_provider_class(code: str | None = None) -> type[DataProvider]:
    """Класс провайдера по коду.

    Неизвестное значение — громкая ошибка, а не тихий фолбэк на мок: иначе продакшен
    незаметно работал бы на фикстурах, а пользователи видели бы несуществующие матчи.
    """
    resolved = code or settings.QFL_DATA_PROVIDER
    try:
        return PROVIDERS[resolved]
    except KeyError:
        raise ImproperlyConfigured(
            f"QFL_DATA_PROVIDER={resolved!r} — неизвестный источник данных. "
            f"Доступны: {', '.join(available_provider_codes())}"
        ) from None


def get_provider(code: str | None = None) -> DataProvider:
    return get_provider_class(code)()
