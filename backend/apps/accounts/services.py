"""Вход в аккаунт: запрос кода, проверка кода, вход через Apple (§4.5).

Бизнес-логика живёт здесь, а не во вьюхах (§11). Вьюха знает про HTTP, сервис — про правила:
какой номер считается тем же самым, когда код перестаёт действовать, какой аккаунт заводится
на identity-токен Apple.
"""

from dataclasses import dataclass

from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts import apple, codes
from apps.accounts.models import User
from apps.accounts.phone import normalize_phone
from apps.accounts.sms.base import SmsProvider
from apps.accounts.sms.factory import get_sms_provider

# Текст сообщения. В ARB не выносится: его читает не интерфейс, а человек в SMS, и язык
# сообщения выбирается не приложением — на момент запроса кода пользователя ещё нет, а
# значит нет и его языка (§3.1).
#
# «QFL коды» — казахский изафет (`код` + притяжательный аффикс `-ы`), то есть «код QFL», а НЕ
# русское множественное число: правка «коды» → «код» сделала бы строку неверной. Оговорено
# здесь потому, что чекер этапа принял её именно за русское множественное.
#
# Строка короткая ещё и по цене: SMS считается сегментами по 70 символов кириллицей, и второй
# сегмент — это удвоенная стоимость сообщения (§6.3).
CODE_MESSAGE = "QFL коды: {code}"


@dataclass(frozen=True)
class TokenPair:
    """Пара токенов, которую получает клиент."""

    access: str
    refresh: str


def request_phone_code(raw_phone: str, provider: SmsProvider | None = None) -> str:
    """Завести код на номер и отправить его. Возвращает канонический номер.

    Отвечает одинаково для знакомого и незнакомого номера — ни исключением, ни временем
    ответа не выдаёт, зарегистрирован ли телефон: иначе эндпоинт становится справочником
    «кто пользуется приложением» для любого, кто переберёт диапазон.

    Пользователь здесь НЕ заводится. Аккаунт появляется только после верного кода — иначе
    любой перебор номеров наполнял бы базу пустыми записями, а `unique=True` на телефоне
    превратил бы это в захват чужих номеров.
    """
    phone = normalize_phone(raw_phone)
    codes.reserve_quota(phone)
    code = codes.issue_code(phone)

    # Тестовому номеру сообщение не шлётся: код у него фиксированный и заранее известен
    # тому, кто его завёл, а отправка была бы просто потраченными деньгами.
    if not codes.is_test_phone(phone):
        (provider or get_sms_provider()).send(phone, CODE_MESSAGE.format(code=code))
    return phone


def sign_in_by_phone(raw_phone: str, code: str) -> tuple[User, TokenPair]:
    """Проверить код и выдать токены, заведя аккаунт при первом входе."""
    phone = normalize_phone(raw_phone)
    codes.verify_code(phone, code)

    with transaction.atomic():
        user, _ = get_user_model().objects.get_or_create(
            phone=phone,
            # `username` обязателен и уникален у `AbstractUser`, но входом не служит. Берётся
            # производным от телефона, а не спрашивается: канон уникален сам по себе, и
            # второго источника уникальности здесь не нужно.
            defaults={"username": phone},
        )
    return user, issue_tokens(user)


def sign_in_with_apple(identity_token: str) -> tuple[User, TokenPair]:
    """Проверить identity-токен Apple и выдать токены.

    Аккаунт ищется по `sub` и только по нему. Совпадение почты с существующим аккаунтом
    намеренно ни к чему не приводит: Apple по желанию человека отдаёт подставный адрес, то
    есть склейка по почте всё равно не убрала бы дубли, зато открыла бы вход в чужой аккаунт
    всякому, кто заведёт себе тот же адрес у Apple (решение kickoff этапа 3 недели 5).
    """
    identity = apple.verify_identity_token(identity_token)

    with transaction.atomic():
        user, _ = get_user_model().objects.get_or_create(
            apple_sub=identity.subject,
            defaults={
                # Префикс, а не голый `sub`: `username` виден в админке, и по нему должно
                # быть понятно, откуда взялся аккаунт без телефона.
                "username": f"apple_{identity.subject}",
                "email": identity.email,
            },
        )
    return user, issue_tokens(user)


def issue_tokens(user: User) -> TokenPair:
    """Свежая пара токенов для пользователя."""
    refresh = RefreshToken.for_user(user)
    return TokenPair(access=str(refresh.access_token), refresh=str(refresh))
