"""Сериализаторы аккаунтов.

Тела запросов здесь — первые в контракте вообще: до недели 5 API отвечал только на GET. Форма
ответа с токенами описана явным сериализатором, а не собирается словарём во вьюхе: генератор
Dart-клиента строит модель по схеме, и ответ без описания приехал бы к клиенту как
нетипизированная карта (§11 — OpenAPI источник правды контракта).
"""

from rest_framework import serializers

from apps.accounts.models import User
from apps.accounts.services import TokenPair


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


class MeSerializer(serializers.ModelSerializer[User]):
    """Профиль: имя, любимый клуб, язык (§4.5).

    Телефон и почта только на чтение: они — способ входа, а не поле анкеты, и менять их
    правкой профиля нельзя, иначе владение новым номером никем не проверяется.
    """

    class Meta:
        model = User
        fields = ("id", "phone", "email", "display_name", "favorite_team", "language")
        read_only_fields = ("id", "phone", "email")
