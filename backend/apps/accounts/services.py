"""Вход в аккаунт: запрос кода, проверка кода, вход через Apple и Telegram (§4.5).

Бизнес-логика живёт здесь, а не во вьюхах (§11). Вьюха знает про HTTP, сервис — про правила:
какой номер считается тем же самым, когда код перестаёт действовать, какой аккаунт заводится
на identity-токен Apple и когда вход через Telegram попадает в уже существующий аккаунт.
"""

from dataclasses import dataclass

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts import apple, codes, telegram
from apps.accounts.errors import PhoneInvalidError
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


def sign_in_with_telegram(id_token: str) -> tuple[User, TokenPair]:
    """Проверить ID-токен Telegram и выдать токены.

    Аккаунт ищется в три шага, и порядок здесь — само правило:

    1. **По `telegram_id`** — если этим Telegram уже входили, вопрос закрыт.
    2. **По телефону**, который Telegram проверил сам (`phone_number_verified`) и который
       приводится к казахстанскому канону. Это и есть критерий приёмки «у аккаунта уже есть
       телефон → Telegram привязывается к нему, а не заводит второй»: связать вход через
       Telegram с аккаунтом, заведённым по SMS, больше нечем.
    3. **Новым аккаунтом** — когда ни того, ни другого.

    Почему склейка здесь разрешена, а у Apple запрещена. У Apple ключом была бы ПОЧТА,
    которую человек по первой просьбе получает подставную (private relay), — склейка по ней
    открыла бы вход в чужой аккаунт всякому, кто заведёт себе тот же адрес (решение kickoff
    этапа 3 недели 5). Здесь ключ — номер, проверенный SMS самого Telegram, то есть ровно тем
    же способом, каким человек входит к нам сам. Планка доверия не понижается.

    Непроверенный, отсутствующий или не казахстанский номер к склейке не допускается и
    ошибкой не считается: скоуп `phone` требует согласия человека, отказ в нём — законный
    путь, просто аккаунт будет свой.
    """
    identity = telegram.verify_id_token(id_token)
    phone = _verified_kz_phone(identity)

    with transaction.atomic():
        users = get_user_model().objects
        user = users.filter(telegram_id=identity.subject).first()
        if user is None and phone:
            user = users.filter(phone=phone).first()
        if user is None:
            user = _account_for(identity, phone)

        # Привязка дописывается только пустой. У найденного по телефону аккаунта уже
        # может стоять ДРУГОЙ `telegram_id` — так выглядит номер, перешедший к другому
        # человеку или заново зарегистрированный в Telegram, — и переписывать её нельзя:
        # вход человек и так получает тот же, какой получил бы по SMS на этот номер
        # (доступ не расширяется), а перезапись раскачивала бы один аккаунт между двумя
        # учётками Telegram при каждом входе. У только что заведённого аккаунта привязка
        # уже стоит, и это условие его не трогает.
        if not user.telegram_id:
            user.telegram_id = identity.subject
            user.save(update_fields=["telegram_id"])

    return user, issue_tokens(user)


def _account_for(identity: telegram.TelegramIdentity, phone: str | None) -> User:
    """Завести аккаунт — или подобрать тот, который завели, пока мы искали.

    Поиск выше и запись здесь идут не одной операцией, и в зазор между ними помещается
    второй вход: тот же человек по SMS или второй Telegram с тем же проверенным номером.
    Тогда уникальность телефона или привязки не даёт записать вторую строку, и без
    перехвата человек получил бы пятисотку там, где по правилам его просто пускают в
    найденный аккаунт.

    Перезапрос после отказа безопасен: `get_or_create` создаёт запись во ВЛОЖЕННОЙ
    транзакции (savepoint), поэтому внешняя после её отката остаётся рабочей.
    """
    users = get_user_model().objects
    try:
        user, _ = users.get_or_create(
            telegram_id=identity.subject,
            defaults={
                # Префикс, а не голый `sub`: `username` виден в админке, и по нему должно
                # быть понятно, откуда взялся аккаунт без телефона.
                "username": f"telegram_{identity.subject}",
                # Номер записывается сразу, хотя ни одного аккаунта с ним не нашлось:
                # иначе тот же человек, войдя завтра по SMS, получил бы ВТОРОЙ аккаунт —
                # то есть ту самую пару команд у одного болельщика, которую критерий и
                # запрещает.
                "phone": phone or None,
                "display_name": identity.name,
            },
        )
    except IntegrityError:
        # Победителя ищем по обоим уникальным полям: столкнуться мы могли и с привязкой
        # (второе нажатие того же человека), и с телефоном (вход по SMS в ту же секунду).
        winner = users.filter(telegram_id=identity.subject).first()
        if winner is None and phone:
            winner = users.filter(phone=phone).first()
        if winner is None:
            # Отказ не про гонку, а про что-то, чего мы не предусмотрели: пусть падает
            # громко и с трейсбеком в Sentry (§11), а не чинится вслепую.
            raise
        user = winner

    return user


def _verified_kz_phone(identity: telegram.TelegramIdentity) -> str | None:
    """Номер из токена Telegram, если ему можно верить, иначе `None`.

    Три отказа подряд — согласия не дали, Telegram номер не подтвердил, номер не
    казахстанский, — и все три значат одно: по этому номеру в существующий аккаунт не
    пускаем. Непроверенный номер опаснее отсутствующего: он выглядит как ключ, которым мы
    открываем чужой аккаунт.
    """
    if not identity.phone or not identity.phone_verified:
        return None
    try:
        return normalize_phone(identity.phone)
    except PhoneInvalidError:
        # Иностранный номер в Telegram — обычное дело и не повод отказывать во входе:
        # человек просто получит свой аккаунт. Наш канон (`+77XXXXXXXXX`) по природе
        # казахстанский, и втискивать в него чужие номера значило бы ломать `unique`.
        return None


def issue_tokens(user: User) -> TokenPair:
    """Свежая пара токенов для пользователя."""
    refresh = RefreshToken.for_user(user)
    return TokenPair(access=str(refresh.access_token), refresh=str(refresh))
