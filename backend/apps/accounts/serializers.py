"""Сериализаторы аккаунтов.

Тела запросов здесь — первые в контракте вообще: до недели 5 API отвечал только на GET. Форма
ответа с токенами описана явным сериализатором, а не собирается словарём во вьюхе: генератор
Dart-клиента строит модель по схеме, и ответ без описания приехал бы к клиенту как
нетипизированная карта (§11 — OpenAPI источник правды контракта).
"""

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.accounts.models import User
from apps.accounts.services import TokenPair
from apps.fantasy import levels as account_levels
from apps.fantasy.models import FantasyLevel


class PhoneCodeRequestSerializer(serializers.Serializer[dict[str, str]]):
    """Запрос кода на номер."""

    # Без проверки формата на уровне поля: канон и правила разбора знает `phone.py`, и
    # вторая, более грубая проверка здесь отклоняла бы номера раньше, чем до них дойдёт
    # нормализация, — то есть по своим правилам, а не по правилам системы.
    phone = serializers.CharField(max_length=20, help_text="Телефон в любом привычном виде.")


class PhoneCodeVerifySerializer(serializers.Serializer[dict[str, str]]):
    """Проверка кода."""

    phone = serializers.CharField(max_length=20)
    code = serializers.CharField(max_length=10, trim_whitespace=True)


class AppleSignInSerializer(serializers.Serializer[dict[str, str]]):
    """Вход через Apple: identity-токен, полученный приложением от iOS."""

    identity_token = serializers.CharField(
        # Токен Apple — обычный JWT из трёх частей и легко перерастает тысячу символов;
        # предел стоит от мусора, а не от длинного токена.
        max_length=8192,
        trim_whitespace=True,
        help_text="Identity-токен Apple Sign In. Проверяется по публичным ключам Apple.",
    )


class TelegramSignInSerializer(serializers.Serializer[dict[str, str]]):
    """Вход через Telegram: ID-токен, полученный приложением от нативного SDK."""

    id_token = serializers.CharField(
        # Имя поля — `id_token`, как его зовёт сам Telegram и OIDC, а не `identity_token`
        # по образцу Apple: у Apple это название взято из его собственного SDK, и одинаковые
        # имена для разных поставщиков экономили бы строку ценой путаницы в документации.
        max_length=8192,
        trim_whitespace=True,
        help_text="ID-токен Telegram Login. Проверяется по публичным ключам Telegram.",
    )


class TokenRefreshRequestSerializer(serializers.Serializer[dict[str, str]]):
    """Обновление пары: на вход только `refresh`.

    Своим типом, а не сериализатором `simplejwt`: у того `access` объявлен полем ответа
    (`read_only`), но остаётся в списке обязательных, и генератор Dart-клиента — который
    `readOnly` не читает — потребовал бы присылать `access`, чтобы обновить `access`.
    """

    refresh = serializers.CharField()


class TokenPairSerializer(serializers.Serializer[TokenPair]):
    """Пара токенов. `access` живёт минуты, `refresh` — месяцы (см. `SIMPLE_JWT`)."""

    access = serializers.CharField(read_only=True)
    refresh = serializers.CharField(read_only=True)


class AccountLevelSerializer(serializers.Serializer[account_levels.AccountLevel]):
    """Уровень аккаунта и то, чем он подписан в профиле (XP, неделя 12).

    Подпись отдаётся тремя языками, как везде: смена языка в офлайне иначе показала бы
    старое слово (§3.4). `name` — та же подпись на языке запроса, чтобы клиенту не пришлось
    повторять выбор поля.

    `next_points_from` пуст на верхней ступени шкалы — законный конец лестницы, а не ошибка:
    строка профиля показывает уровень без «осталось N».

    Сумма очков едет внутри уровня, а не отдельным полем профиля: она и уровень выводятся из
    одного запроса и врозь не встречаются, а двумя независимыми полями дали бы клиенту четыре
    состояния, из которых два невозможны.
    """

    level = serializers.IntegerField(source="level.level", read_only=True)
    name = serializers.CharField(source="level.name", read_only=True)
    name_kk = serializers.CharField(source="level.name_kk", read_only=True)
    name_ru = serializers.CharField(source="level.name_ru", read_only=True)
    name_en = serializers.CharField(source="level.name_en", read_only=True)
    points_from = serializers.IntegerField(source="level.points_from", read_only=True)
    next_points_from = serializers.SerializerMethodField()
    total_points = serializers.IntegerField(read_only=True)

    @extend_schema_field(serializers.IntegerField(allow_null=True))
    def get_next_points_from(self, obj: account_levels.AccountLevel) -> int | None:
        """Порог следующей ступени; `null` на верхней."""
        next_level: FantasyLevel | None = obj.next_level
        return None if next_level is None else next_level.points_from


class MeSerializer(serializers.ModelSerializer[User]):
    """Профиль: имя, любимый клуб, язык (§4.5) и уровень аккаунта (неделя 12).

    Телефон и почта только на чтение: они — способ входа, а не поле анкеты, и менять их
    правкой профиля нельзя, иначе владение новым номером никем не проверяется.
    """

    level = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ("id", "phone", "email", "display_name", "favorite_team", "language", "level")
        read_only_fields = ("id", "phone", "email")

    @extend_schema_field(AccountLevelSerializer(allow_null=True))
    def get_level(self, obj: User) -> dict[str, object] | None:
        """Уровень по сумме очков за все серии; `null`, если шкала уровней не заполнена.

        Считается на каждый ответ, а не хранится полем: поправленный в админке порог обязан
        действовать без релиза, и записанное значение пережило бы правку (`levels.py`).
        Цена — один агрегат по итогам туров этого аккаунта.
        """
        account_level = account_levels.level_of(obj.pk)
        if account_level is None:
            return None
        return dict(AccountLevelSerializer(account_level, context=self.context).data)
