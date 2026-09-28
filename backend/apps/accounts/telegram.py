"""Проверка ID-токена Telegram Login (§4.5, механика недели 12).

Устроено вторым экземпляром входа через Apple, и это не совпадение: сегодняшний Telegram
Login — обычный OIDC. Telegram подписывает ID-токен, публикует публичные ключи набором JWKS
(`oauth.telegram.org/.well-known/jwks.json`), кладёт в токен `iss`, `aud` и `exp`. Значит и
проверка та же: подпись публичным ключом плюс три claim'а, а общая работа с набором ключей
живёт в `jwks.py`.

Секрета бота серверу не нужно — и это стоит объяснить, потому что документация Telegram
требует его в другом месте. Обмен кода авторизации на токен идёт с Basic-авторизацией
`client_id:client_secret`, но выполняет этот обмен нативный SDK внутри приложения, а нам
приезжает уже готовый ID-токен. Отсюда же довод в пользу плагина `telegram_login` против
самодельного потока через браузер: самодельный положил бы секрет бота в клиент.

Алгоритм подписи пинится RS256 — он у Telegram по умолчанию и переключается в BotFather
(Login Widget → Advanced). Переключение сломает не только эту проверку: EdDSA и ES256K у
Telegram ограничены скоупом `openid` и отклоняют `profile` и `phone`, то есть вместе с
алгоритмом пропал бы номер телефона, по которому склеиваются аккаунты (`services.py`).
"""

from dataclasses import dataclass
from typing import Any

import jwt
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from apps.accounts.errors import TelegramTokenInvalidError
from apps.accounts.jwks import JwksSource, public_key_for

_ALGORITHMS = ["RS256"]


def _source() -> JwksSource:
    """Набор ключей Telegram. Собирается на вызов: настройки подменяются в тестах."""
    return JwksSource(
        name="telegram",
        url=settings.QFL_TELEGRAM_JWKS_URL,
        ttl_sec=settings.QFL_TELEGRAM_JWKS_TTL_SEC,
        refresh_cooldown_sec=settings.QFL_TELEGRAM_JWKS_REFRESH_COOLDOWN_SEC,
    )


@dataclass(frozen=True)
class TelegramIdentity:
    """То, что мы узнали из токена и готовы записать в аккаунт."""

    # `sub` — идентификатор пользователя у Telegram. Единственный ключ аккаунта, который
    # никуда не денется: номер человек меняет, имя и `@username` тоже.
    subject: str
    # Номер из скоупа `phone`: приезжает только с согласия человека, поэтому пустой — это
    # законный вход, а не ошибка. Форма у Telegram своя (`971577777777`), к нашему канону
    # приводит `phone.normalize_phone` в сервисе.
    phone: str
    # Telegram подтверждает, что номер проверен им самим. Непроверенному номеру верить
    # нельзя ВООБЩЕ: по нему мы пускаем в существующий аккаунт, заведённый по SMS.
    phone_verified: bool
    # Имя из скоупа `profile`. Нужно ровно затем, чтобы аккаунт, заведённый Telegram'ом, не
    # остался безымянным: своего экрана ввода имени при таком входе нет.
    name: str


def verify_id_token(token: str) -> TelegramIdentity:
    """Разобрать ID-токен Telegram или поднять `TelegramTokenInvalidError`."""
    if not settings.QFL_TELEGRAM_CLIENT_ID:
        # Не отказ пользователю, а наша ошибка настройки: с пустым `aud` проверка приняла бы
        # токен, выписанный ЛЮБОМУ боту Telegram, — то есть вход в чужой аккаунт по токену,
        # полученному где угодно. Падаем громко (§11).
        raise ImproperlyConfigured(
            "QFL_TELEGRAM_CLIENT_ID пуст: без идентификатора бота ID-токен проверить "
            "нельзя, вход через Telegram должен быть выключен."
        )

    try:
        key = public_key_for(token, _source(), TelegramTokenInvalidError)
        payload: dict[str, Any] = jwt.decode(
            token,
            key=key,
            algorithms=_ALGORITHMS,
            audience=settings.QFL_TELEGRAM_CLIENT_ID,
            issuer=settings.QFL_TELEGRAM_ISSUER,
            # Тот же явный список, что у Apple: срок, издатель и адресат — ровно те три
            # проверки, из-за отсутствия которых чужой токен становится нашим входом.
            options={"require": ["exp", "iss", "aud", "sub"]},
        )
    except jwt.PyJWTError as error:
        # Причина не пересказывается клиенту: «подпись не сошлась» и «токен не тому боту»
        # для пользователя одно и то же, а для подбирающего — подсказка.
        raise TelegramTokenInvalidError(f"Токен Telegram не прошёл проверку: {error}") from error

    return TelegramIdentity(
        subject=str(payload["sub"]),
        phone=str(payload.get("phone_number") or ""),
        # Строго `is True`: отсутствующий claim и любое другое значение означают «Telegram
        # этого не утверждал», а не «наверное, проверен».
        phone_verified=payload.get("phone_number_verified") is True,
        name=str(payload.get("name") or ""),
    )
