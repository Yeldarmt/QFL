"""Сериализаторы устройства — тело контракта `/devices/` (§6.3 его не описывает, см. `urls.py`).

Три проверки здесь стоят не ради строгости ввода, а потому что каждая из них иначе всплывает у
отправителя пушей (этап 3 недели 7), где падать уже некому:

* **таймзона** разбирается `ZoneInfo` при расчёте тихих часов — строка «Almaty/Asia» уронила бы
  отправку этому устройству, и узналось бы это по недошедшему пушу, а не по коду 400;
* **ключи `push_settings`** сверяются с реестром (`push_categories.py`) — иначе отправитель ищет
  тумблер, которого в записи нет, а опечатка клиента живёт в базе молча;
* **тихие часы** принимаются только парой — одна граница без второй не задаёт интервала вовсе.

**Почему запрос и ответ — два класса, а не один.** Соблазн описать устройство одной моделью на
оба направления велик, и первая версия этапа так и была написана. Проверка сгенерированного
клиента показала цену: `drf-spectacular` перечисляет `readOnly`-поля в `required`, а swagger_parser
`readOnly` не читает — то есть `Device` приехал в Dart с обязательными `id`, `isActive` и
`isLinkedToAccount` в конструкторе, и приложению пришлось бы выдумывать идентификатор, чтобы
зарегистрировать устройство. Та же грабля уже описана на неделе 5
(`apps/accounts/serializers.py:43-49`, `TokenRefreshRequestSerializer`) — здесь она повторилась в
точности. Дублирования при этом нет: ответ наследует список полей запроса и добавляет свои три.
"""

from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from rest_framework import serializers

from apps.catalog.models import Team
from apps.devices.models import Device
from apps.devices.push_categories import known_categories, resolve_push_settings


class DeviceRegistrationSerializer(serializers.ModelSerializer[Device]):
    """Тело запроса регистрации: только то, что присылает приложение."""

    # Объявлено полем, а не взято у модели: `unique=True` заставляет `ModelSerializer` навесить
    # `UniqueValidator`, а он отклоняет вторую отправку того же токена как «уже существует» — то
    # есть запрещает ровно ту идемпотентность, ради которой эндпоинт и сделан одним `POST`.
    # Уникальность никуда не девается: её держит база, а запись по токену находит сервис
    # (`register_device`). Снимать ограничение с модели нельзя — два устройства с одним токеном
    # дали бы два пуша на один телефон.
    push_token = serializers.CharField(max_length=255, trim_whitespace=True)
    push_settings = serializers.DictField(
        child=serializers.BooleanField(),
        required=False,
        help_text="Тумблеры категорий (§2.4). Присланные ключи сливаются с сохранёнными; "
        "отсутствующий ключ означает «включено».",
    )
    # Объявлено полем, а не взято у модели, ради help_text: смысл поля не выводится из его
    # имени, и клиент, приняв его за «любимый клуб пользователя», прислал бы его и после входа.
    favorite_team = serializers.PrimaryKeyRelatedField(
        queryset=Team.objects.all(),
        required=False,
        allow_null=True,
        help_text="Любимый клуб ГОСТЯ — для голов клуба без аккаунта (§2.4, §4.5). "
        "У устройства с аккаунтом не используется: там любимый клуб берётся из профиля.",
    )

    class Meta:
        model = Device
        # Тип выписан явно: без него mypy выводит кортеж фиксированной длины, и наследник
        # (`DeviceSerializer.Meta`), добавляющий три поля, перестаёт быть совместимым с базой.
        fields: tuple[str, ...] = (
            "push_token",
            "platform",
            "app_version",
            "language",
            "timezone",
            "quiet_hours_start",
            "quiet_hours_end",
            "push_settings",
            "favorite_team",
        )

    def validate_timezone(self, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise serializers.ValidationError(
                "Неизвестная таймзона. Ожидается имя из базы IANA, например «Asia/Almaty»."
            ) from error
        return value

    def validate_push_settings(self, value: dict[str, bool]) -> dict[str, bool]:
        unknown = sorted(set(value) - known_categories())
        if unknown:
            raise serializers.ValidationError(
                f"Неизвестные категории пушей: {', '.join(unknown)}. "
                f"Допустимые: {', '.join(sorted(known_categories()))}."
            )
        return value

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        # Границы тихих часов проверяются вместе, а не полем каждая: смысл есть только у пары.
        # Инверсия границ (22:00–08:00) при этом законна — это ночь через полночь, а не ошибка.
        start = attrs.get("quiet_hours_start")
        end = attrs.get("quiet_hours_end")
        if (start is None) != (end is None):
            raise serializers.ValidationError(
                {
                    "quiet_hours_start": [
                        "Тихие часы задаются парой границ или не задаются вовсе."
                    ],
                    "quiet_hours_end": ["Тихие часы задаются парой границ или не задаются вовсе."],
                }
            )
        return attrs


class DeviceSerializer(DeviceRegistrationSerializer):
    """Ответ: то же, что прислали, плюс то, что об устройстве знает только бэкенд."""

    is_linked_to_account = serializers.SerializerMethodField(
        help_text="Привязано ли устройство к аккаунту. Пуши фэнтези шлются только привязанным."
    )

    class Meta(DeviceRegistrationSerializer.Meta):
        fields = (
            "id",
            *DeviceRegistrationSerializer.Meta.fields,
            "is_active",
            "is_linked_to_account",
        )
        # `is_active` гасит отправитель по отказу FCM, а не клиент: приложение о смерти своего
        # токена не знает. `id` устройства клиенту нужен только для отладки — обращается он по
        # токену, потому что своего `id` при первом запросе ещё не знает.
        read_only_fields = ("id", "is_active")

    def get_is_linked_to_account(self, device: Device) -> bool:
        """Признак привязки вместо идентификатора владельца.

        `user` наружу не отдаётся: чужой аккаунт из ответа выводиться не должен, а своё
        устройство и так знает, кто в нём вошёл. Клиенту нужен ровно этот факт — обещать ли
        человеку фэнтези-пуши.
        """
        return device.user_id is not None

    def to_representation(self, instance: Device) -> dict[str, Any]:
        """В ответе `push_settings` — всегда полный набор из шести ключей.

        Хранится только то, что человек менял (`resolve_push_settings`), но отдавать наружу
        частичную карту нельзя: экран настроек (этап 7) получил бы `null` вместо состояния
        тумблера и показал бы его выключенным при включённой категории.
        """
        data = super().to_representation(instance)
        data["push_settings"] = resolve_push_settings(instance.push_settings)
        return data


class DeviceTokenSerializer(serializers.Serializer[dict[str, str]]):
    """Только push-токен — тело отвязки устройства при выходе из аккаунта.

    Токен в теле, а не в пути: путь запроса попадает в логи nginx и в трейсы Sentry, то есть
    токен в URL противоречил бы политике PII, которую вводит этот же этап (`config/sentry.py`).
    """

    push_token = serializers.CharField(max_length=255, trim_whitespace=True)
