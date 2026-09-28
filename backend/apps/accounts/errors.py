"""Словарь доменных отказов входа: машинный код живёт рядом с исключением.

Устроено как `apps/fantasy/errors.py` и по той же причине: сообщения у отказов русские, а
интерфейс по умолчанию казахский (§3.1), поэтому пользователю адресован код, по которому
клиент выбирает подпись из ARB, а текст остаётся админке, логам и разбору инцидентов.

Отдельно про то, чего здесь НЕТ. Ни один отказ не отличает знакомый номер от незнакомого:
`auth/phone/request-code/` отвечает одинаково и зарегистрированному, и чужому телефону.
Иначе эндпоинт становится справочником «кто зарегистрирован в приложении» для любого, кто
переберёт диапазон номеров, — а это те же люди, чьи телефоны потом продаются списком.
"""

from config.exceptions import DomainError


class AccountError(DomainError):
    """Отказ на входе в аккаунт."""

    default_code = "account_error"


class PhoneInvalidError(AccountError):
    """Строка не приводится к казахстанскому номеру."""

    default_code = "phone_invalid"


class SmsQuotaExceededError(AccountError):
    """Кодов на этот номер за окно заказано больше, чем разрешено.

    Отличается от ставки `sms_code`: та считает адрес отправителя, эта — сам номер, то есть
    ловит бомбинг чужого телефона с разных адресов.
    """

    default_code = "sms_quota_exceeded"


class CodeExpiredError(AccountError):
    """Кода на этот номер нет: он не запрашивался, истёк или уже израсходовал попытки.

    Три причины под одним кодом намеренно: хранилище кодов после истечения TTL не помнит,
    что там было, и разделять их значило бы хранить историю запросов дольше самих кодов.
    Клиенту от всех трёх нужно одно и то же — предложить запросить код заново.
    """

    default_code = "code_expired"


class CodeInvalidError(AccountError):
    """Код не совпал, попытки ещё остались."""

    default_code = "code_invalid"


class AppleTokenInvalidError(AccountError):
    """Identity-токен Apple не прошёл проверку: подпись, `aud`, `iss` или срок."""

    default_code = "apple_token_invalid"


class TelegramTokenInvalidError(AccountError):
    """ID-токен Telegram не прошёл проверку: подпись, `aud`, `iss` или срок."""

    default_code = "telegram_token_invalid"
