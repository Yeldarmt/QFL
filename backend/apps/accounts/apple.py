"""Проверка identity-токена Apple Sign In (§4.5).

Что здесь происходит и почему без ключей Apple Developer. Клиент получает от iOS подписанный
Apple JWT и присылает его нам; сервер обязан убедиться, что токен подписан именно Apple,
выписан именно нашему приложению и ещё не истёк. Всё это проверяется ПУБЛИЧНЫМИ ключами
Apple. Приватный ключ (`.p8`), Team ID и Key ID нужны другому сценарию — серверному обмену
кода авторизации, — которого у нас нет, поэтому отсутствие ключей у заказчика (§12) не
блокирует ни разработку, ни тесты: боевым остаётся только `aud`, то есть идентификатор
приложения, и он приходит переменной окружения.

Работа с набором публичных ключей — кеш, выбор по `kid`, ограничитель перечитывания — общая
с Telegram и живёт в `jwks.py`. Здесь остаётся то, что у Apple своё: какие claim'ы обязательны
и что из них мы готовы записать в аккаунт.

Чего проверка НЕ делает: не доверяет ни одному полю тела токена, кроме проверенных подписью.
Имя пользователя Apple передаёт мимо токена и только при самой первой авторизации — его
принимает профиль (`PATCH /me/`), а не этот модуль.
"""

from dataclasses import dataclass
from typing import Any

import jwt
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from apps.accounts.errors import AppleTokenInvalidError
from apps.accounts.jwks import JwksSource, public_key_for

_ALGORITHMS = ["RS256"]


def _source() -> JwksSource:
    """Набор ключей Apple. Собирается на вызов: настройки подменяются в тестах."""
    return JwksSource(
        name="apple",
        url=settings.QFL_APPLE_JWKS_URL,
        ttl_sec=settings.QFL_APPLE_JWKS_TTL_SEC,
        refresh_cooldown_sec=settings.QFL_APPLE_JWKS_REFRESH_COOLDOWN_SEC,
    )


@dataclass(frozen=True)
class AppleIdentity:
    """То, что мы узнали из токена и готовы записать в аккаунт."""

    # Идентификатор пользователя у Apple: стабилен для нашей команды разработки навсегда и
    # не меняется, даже когда человек отвязывает почту. Единственный надёжный ключ аккаунта.
    subject: str
    # Почта: может отсутствовать вовсе и может быть подставным адресом Apple (private relay),
    # поэтому аккаунты по ней НЕ склеиваются (решение kickoff этапа 3 недели 5).
    email: str


def verify_identity_token(token: str) -> AppleIdentity:
    """Разобрать токен Apple или поднять `AppleTokenInvalidError`."""
    if not settings.QFL_APPLE_CLIENT_IDS:
        # Не отказ пользователю, а наша ошибка настройки: с пустым `aud` проверка приняла бы
        # токен, выписанный ЛЮБОМУ приложению Apple, — то есть вход в чужой аккаунт по
        # токену, полученному где угодно. Падаем громко (§11).
        raise ImproperlyConfigured(
            "QFL_APPLE_CLIENT_IDS пуст: без идентификатора приложения identity-токен "
            "проверить нельзя, вход через Apple должен быть выключен."
        )

    try:
        key = public_key_for(token, _source(), AppleTokenInvalidError)
        payload: dict[str, Any] = jwt.decode(
            token,
            key=key,
            algorithms=_ALGORITHMS,
            audience=settings.QFL_APPLE_CLIENT_IDS,
            issuer=settings.QFL_APPLE_ISSUER,
            # Явным списком, а не умолчаниями библиотеки: срок, издатель и адресат — ровно те
            # три проверки, из-за отсутствия которых чужой токен становится нашим входом.
            options={"require": ["exp", "iss", "aud", "sub"]},
        )
    except jwt.PyJWTError as error:
        # Причина не пересказывается клиенту: «подпись не сошлась» и «токен не тому
        # приложению» для пользователя одно и то же, а для подбирающего — подсказка.
        raise AppleTokenInvalidError(f"Токен Apple не прошёл проверку: {error}") from error

    subject = str(payload["sub"])
    return AppleIdentity(subject=subject, email=str(payload.get("email") or ""))
