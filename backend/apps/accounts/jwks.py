"""Публичные ключи поставщика входа: кеш, выбор по `kid`, ограничитель перечитывания.

Общая часть входа через Apple (§4.5) и через Telegram: оба поставщика подписывают ID-токен
своим приватным ключом и публикуют публичную половину набором JWKS, оба ключи ротируют.
Разными у них остаются только claim'ы — и они живут в `apple.py` и `telegram.py`, а не здесь.

Модуль появился на этапе 6 недели 12 выносом из `apple.py`: дословная копия этих девяноста
строк во втором поставщике разъехалась бы с первой при первой же правке, а рассуждение про
ограничитель ниже пришлось бы поддерживать в двух местах.

Чего модуль НЕ делает: не проверяет ни одного claim'а и не знает, что такое аккаунт. Он
отвечает на единственный вопрос — каким публичным ключом проверять подпись этого токена.
"""

from dataclasses import dataclass
from typing import Any

import httpx
import jwt
from django.conf import settings
from django.core.cache import cache

from apps.accounts.errors import AccountError


@dataclass(frozen=True)
class JwksSource:
    """Откуда берутся ключи одного поставщика входа и насколько им верить по времени."""

    # Имя поставщика: идёт в ключи кеша, то есть наборы Apple и Telegram не смешиваются.
    name: str
    url: str
    ttl_sec: int
    refresh_cooldown_sec: int


def public_key_for(token: str, source: JwksSource, refusal: type[AccountError]) -> Any:
    """Публичный ключ, которым подписан именно этот токен.

    Ключ выбирается по `kid` из ЗАГОЛОВКА токена — то есть по неподтверждённым данным, и это
    безопасно ровно потому, что выбор ограничен набором поставщика: подставить свой `kid`
    можно, но подписать чужим ключом — нет. Набор, не совпавший с `kid`, перечитывается:
    ключи ротируются, и вечный кеш означал бы, что после ротации не входит никто.

    Но перечитывание НЕ бесплатное, и без ограничителя оно само становится дырой: `kid`
    приходит из неподписанного заголовка, эндпоинт входа анонимный, а значит любой желающий,
    подставляя случайный `kid`, заставлял бы нас на КАЖДЫЙ запрос синхронно ходить наружу с
    пятисекундным таймаутом — то есть занимать воркер и шуметь на поставщика с нашего адреса.
    Поэтому перечитывание разрешено не чаще раза в минуту, и ограничитель стоит на самом
    перечитывании, а не на списке «плохих» ключей: список атакующий пополняет бесплатно и
    бесконечно, а число походов наружу — величина, которую мы хотим ограничить на самом деле.
    Ротация при этом подхватывается с задержкой до минуты.

    `refusal` — класс доменного отказа поставщика: коды `apple_token_invalid` и
    `telegram_token_invalid` разные, и клиент выбирает по ним подпись из ARB.
    """
    try:
        kid = jwt.get_unverified_header(token).get("kid")
    except jwt.PyJWTError as error:
        raise refusal(f"Заголовок токена не читается: {error}") from error

    key = _find_key(_jwks(source), kid)
    if key is None and _may_refresh(source):
        key = _find_key(_jwks(source, refresh=True), kid)
    if key is None:
        raise refusal(f"{source.name}: ключ {kid!r} не публикуется.")
    return key


def _find_key(jwks: dict[str, Any], kid: Any) -> Any:
    for entry in jwks.get("keys", []):
        if entry.get("kid") == kid:
            return jwt.PyJWK(entry, algorithm=entry.get("alg")).key
    return None


def _may_refresh(source: JwksSource) -> bool:
    """Разрешить поход к поставщику, если с прошлого прошла минута.

    `add` возвращает ложь, когда ключ уже есть, и делает это атомарно — то есть параллельные
    запросы с незнакомым `kid` дают ровно один поход наружу, а не по одному на каждый.
    """
    return bool(cache.add(f"auth:{source.name}:jwks:refreshed", 1, source.refresh_cooldown_sec))


def _jwks(source: JwksSource, refresh: bool = False) -> dict[str, Any]:
    """Набор публичных ключей поставщика, кешированный на сутки."""
    cache_key = f"auth:{source.name}:jwks"
    if not refresh:
        cached = cache.get(cache_key)
        if cached is not None:
            return dict(cached)

    try:
        response = httpx.get(source.url, timeout=settings.QFL_SLOW_RESPONSE_SEC)
        response.raise_for_status()
        jwks = dict(response.json())
    except (httpx.HTTPError, ValueError) as error:
        # Недоступность поставщика — не отказ пользователю по правилам предметной области, а
        # наша неспособность проверить: пятисотка и трейсбек в Sentry, а не «неверный токен».
        raise RuntimeError(f"Ключи {source.name} недоступны: {error}") from error

    cache.set(cache_key, jwks, source.ttl_sec)
    return jwks
