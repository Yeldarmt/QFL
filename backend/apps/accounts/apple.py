"""Проверка identity-токена Apple Sign In (§4.5).

Что здесь происходит и почему без ключей Apple Developer. Клиент получает от iOS подписанный
Apple JWT и присылает его нам; сервер обязан убедиться, что токен подписан именно Apple,
выписан именно нашему приложению и ещё не истёк. Всё это проверяется ПУБЛИЧНЫМИ ключами
Apple. Приватный ключ (`.p8`), Team ID и Key ID нужны другому сценарию — серверному обмену
кода авторизации, — которого у нас нет, поэтому отсутствие ключей у заказчика (§12) не
блокирует ни разработку, ни тесты: боевым остаётся только `aud`, то есть идентификатор
приложения, и он приходит переменной окружения.

Чего проверка НЕ делает: не доверяет ни одному полю тела токена, кроме проверенных подписью.
Имя пользователя Apple передаёт мимо токена и только при самой первой авторизации — его
принимает профиль (`PATCH /me/`), а не этот модуль.
"""

from dataclasses import dataclass
from typing import Any

import httpx
import jwt
from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured

from apps.accounts.errors import AppleTokenInvalidError

_JWKS_CACHE_KEY = "auth:apple:jwks"
_JWKS_REFRESH_LOCK = "auth:apple:jwks:refreshed"
_ALGORITHMS = ["RS256"]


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
        key = _public_key_for(token)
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


def _public_key_for(token: str) -> Any:
    """Публичный ключ Apple, которым подписан именно этот токен.

    Ключ выбирается по `kid` из ЗАГОЛОВКА токена — то есть по неподтверждённым данным, и это
    безопасно ровно потому, что выбор ограничен набором Apple: подставить свой `kid` можно,
    но подписать чужим ключом — нет. Набор, не совпавший с `kid`, перечитывается: Apple
    ротирует ключи, и вечный кеш означал бы, что после ротации не входит никто.

    Но перечитывание НЕ бесплатное, и без ограничителя оно само становится дырой: `kid`
    приходит из неподписанного заголовка, эндпоинт анонимный, а значит любой желающий,
    подставляя случайный `kid`, заставлял бы нас на КАЖДЫЙ запрос синхронно ходить к
    `appleid.apple.com` с пятисекундным таймаутом — то есть занимать воркер и шуметь на Apple
    с нашего адреса. Поэтому перечитывание разрешено не чаще раза в минуту, и ограничитель
    стоит на самом перечитывании, а не на неизвестном `kid`: список «плохих» ключей атакующий
    пополняет бесплатно и бесконечно, а число походов наружу — величина, которую мы хотим
    ограничить на самом деле. Ротация Apple при этом подхватывается с задержкой до минуты.
    """
    try:
        kid = jwt.get_unverified_header(token).get("kid")
    except jwt.PyJWTError as error:
        raise AppleTokenInvalidError(f"Заголовок токена Apple не читается: {error}") from error

    key = _find_key(_jwks(), kid)
    if key is None and _may_refresh():
        key = _find_key(_jwks(refresh=True), kid)
    if key is None:
        raise AppleTokenInvalidError(f"Apple не публикует ключ {kid!r}.")
    return key


def _find_key(jwks: dict[str, Any], kid: Any) -> Any:
    for entry in jwks.get("keys", []):
        if entry.get("kid") == kid:
            return jwt.PyJWK(entry, algorithm=entry.get("alg")).key
    return None


def _may_refresh() -> bool:
    """Разрешить поход к Apple, если с прошлого прошла минута.

    `add` возвращает ложь, когда ключ уже есть, и делает это атомарно — то есть параллельные
    запросы с незнакомым `kid` дают ровно один поход наружу, а не по одному на каждый.
    """
    return bool(cache.add(_JWKS_REFRESH_LOCK, 1, settings.QFL_APPLE_JWKS_REFRESH_COOLDOWN_SEC))


def _jwks(refresh: bool = False) -> dict[str, Any]:
    """Набор публичных ключей Apple, кешированный на сутки."""
    if not refresh:
        cached = cache.get(_JWKS_CACHE_KEY)
        if cached is not None:
            return dict(cached)

    try:
        response = httpx.get(settings.QFL_APPLE_JWKS_URL, timeout=settings.QFL_SLOW_RESPONSE_SEC)
        response.raise_for_status()
        jwks = dict(response.json())
    except (httpx.HTTPError, ValueError) as error:
        # Недоступность Apple — не отказ пользователю по правилам предметной области, а наша
        # неспособность проверить: пятисотка и трейсбек в Sentry, а не «неверный токен».
        raise RuntimeError(f"Ключи Apple недоступны: {error}") from error

    cache.set(_JWKS_CACHE_KEY, jwks, settings.QFL_APPLE_JWKS_TTL_SEC)
    return jwks
