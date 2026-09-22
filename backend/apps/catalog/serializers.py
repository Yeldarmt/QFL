"""Сериализаторы справочника.

Два правила, за которыми стоят конкретные решения проекта:

1. **Все три языка в каждом ответе** плюс вычисленное `name` по `Accept-Language`.
   §3.1 требует переключения языка одним тапом, §3.4 — офлайн-кеша: если в кеше лежит
   только язык запроса, переключение без сети покажет старые названия.
2. **Никаких `get_*_display()`** — только коды enum. Русские подписи статусов и амплуа
   иначе поедут в казахский интерфейс; подпись собирает клиент из ARB (§6.1).
"""

from typing import Any

from django.conf import settings
from rest_framework import serializers

from apps.catalog.countries import localized_country_name
from apps.catalog.kits import resolve_kit
from apps.catalog.models import Player, Stadium, Team, Tournament
from apps.models_base import localized_name


class BlankAsNullChoiceField(serializers.ChoiceField):
    """Выбор, у которого «не знаем» отдаётся как `null`, а не пустой строкой.

    Источник не всегда сообщает значение (у стадиона это тип поля), а в модели пустота
    хранится пустой строкой. В схеме такое поле превращалось в `oneOf` с искусственным
    `BlankEnum`: клиент получал перечисление из двух значений плюс пустую строку —
    состояние, которого в предметной области нет. `null` называет то же самое одним
    способом, общим для всей схемы.
    """

    def to_representation(self, value: Any) -> Any:
        if value in (None, ""):
            return None
        return super().to_representation(value)


class TournamentSerializer(serializers.ModelSerializer[Tournament]):
    """Турнир. Отдаётся через `/config/`: клиенту нужно название лиги на своём языке,
    а больше его взять негде (§3.1)."""

    name = serializers.CharField(read_only=True)

    class Meta:
        model = Tournament
        fields = ("id", "slug", "kind", "name", "name_kk", "name_ru", "name_en")


class StadiumSerializer(serializers.ModelSerializer[Stadium]):
    name = serializers.CharField(read_only=True)
    field_type = BlankAsNullChoiceField(
        choices=Stadium.FieldType.choices, allow_null=True, required=False
    )

    class Meta:
        model = Stadium
        fields = (
            "id",
            "name",
            "name_kk",
            "name_ru",
            "name_en",
            "city",
            "city_kk",
            "capacity",
            "field_type",
            "address",
        )


class LogoUrlMixin(serializers.Serializer[Team]):
    """Ссылка на логотип, погашенная флагом.

    Флаг `club_logos_enabled` должен именно УБИРАТЬ ссылку из ответа, а не советовать
    клиенту её не показывать: иначе перед публикацией в сторах логотипы остались бы
    доступны любому, кто дёрнет API напрямую (§5.2).
    """

    logo_url = serializers.SerializerMethodField()

    def get_logo_url(self, obj: Team) -> str:
        return obj.logo_url if settings.QFL_CLUB_LOGOS_ENABLED else ""


class KitColorMixin(serializers.Serializer[Team]):
    """Цвета формы клуба — уже разрешённые, а не как лежат в базе.

    Рубильника у формы нет и не нужно: это наш факт, а не медиа КФФ, — §5.2 и правовой
    вопрос §12 про чужие картинки сюда не распространяются.

    Поля непустые всегда, и это обещание контракта, а не удобство: клиент, получивший
    пустую строку, всё равно нарисовал бы что-то своё — и раскладка FPL в приложении
    разошлась бы с карточкой шеринга и с лендингом (`catalog/kits.py`).
    """

    kit_primary_color = serializers.SerializerMethodField()
    kit_secondary_color = serializers.SerializerMethodField()

    def get_kit_primary_color(self, obj: Team) -> str:
        return resolve_kit(obj).primary

    def get_kit_secondary_color(self, obj: Team) -> str:
        return resolve_kit(obj).secondary


class KitImageUrlMixin(serializers.Serializer[Team]):
    """Ссылка на картинку формы, погашенная флагом — тем же приёмом, что логотипы и фото.

    Флаг `club_kit_images_enabled` обязан УБИРАТЬ ссылку из ответа, а не советовать клиенту
    её не показывать: иначе рендеры остались бы доступны любому, кто дёрнет API напрямую,
    ровно как это было бы с логотипами (§5.2, `LogoUrlMixin`).

    Отдельно от `KitColorMixin`, хотя оба про форму одного клуба: цвета обещаны непустыми
    ВСЕГДА, и это обещание контракта (`catalog/kits.py`), а картинка законно пуста — у нового
    клуба, на неразложенном стенде, при выключенном флаге. Смешать их в одном месте значило бы
    связать два разных обещания, и первый же клуб без рендера потянул бы за собой цвета.
    """

    kit_image_url = serializers.SerializerMethodField()

    def get_kit_image_url(self, obj: Team) -> str:
        return obj.kit_image_url if settings.QFL_CLUB_KIT_IMAGES_ENABLED else ""


class TeamShortSerializer(
    LogoUrlMixin, KitColorMixin, KitImageUrlMixin, serializers.ModelSerializer[Team]
):
    """Клуб в списках матчей и таблице: минимум для карточки."""

    name = serializers.CharField(read_only=True)

    class Meta:
        model = Team
        fields = (
            "id",
            "name",
            "name_kk",
            "name_ru",
            "name_en",
            "short_name",
            "logo_url",
            "primary_color",
            "kit_primary_color",
            "kit_secondary_color",
            "kit_image_url",
        )


class TeamSerializer(
    LogoUrlMixin, KitColorMixin, KitImageUrlMixin, serializers.ModelSerializer[Team]
):
    name = serializers.CharField(read_only=True)
    # `allow_null` здесь не украшение схемы, а факт данных: источник не отдаёт стадион
    # в карточке клуба, и `stadium` приходит пустым у всех шестнадцати. Без этого схема
    # объявляла поле обязательным и ненулевым, сгенерированный клиент получал
    # ненулевой тип и падал на разборе КАЖДОГО ответа `/teams/` — экран клуба не
    # открылся бы ни разу (найдено на этапе 6 недели 3).
    stadium = StadiumSerializer(read_only=True, allow_null=True)

    class Meta:
        model = Team
        fields = (
            "id",
            "name",
            "name_kk",
            "name_ru",
            "name_en",
            "short_name",
            "city",
            "city_kk",
            "logo_url",
            "primary_color",
            "secondary_color",
            "accent_color",
            "kit_primary_color",
            "kit_secondary_color",
            "kit_image_url",
            "founded_year",
            "website",
            "stadium",
        )


class PlayerNameMixin(serializers.Serializer[Player]):
    """Имя игрока на языке запроса.

    `name` — фолбэк `name_kk → полное имя`: казахских имён источник не отдаёт вовсе
    (docs/data-audit.md §6). Продуктовая сторона закрыла вопрос 3 DESIGN-QUESTIONS
    2026-08-29: в казахском интерфейсе показывается русская форма, а `name_kk`
    заполняется в админке и синхронизацией не затирается (`ingest/mappers.py:158`) —
    приложение подхватывает переводы без релиза.

    Вычисление одно на оба сериализатора игрока: разойдись копии, полное имя в карточке
    и подпись того же игрока в таймлайне матча оказались бы на разных языках.
    """

    name = serializers.SerializerMethodField()

    def get_name(self, obj: Player) -> str:
        """У игрока нет поля `name_ru` — русская форма и есть `full_name` из источника."""
        return localized_name(obj.name_kk, obj.full_name, obj.name_en)


class PhotoAvatarUrlMixin(serializers.Serializer[Player]):
    """Ссылка на аватар игрока, погашенная флагом — тем же приёмом, что логотипы клубов.

    Флаг `player_photos_enabled` обязан УБИРАТЬ ссылку из ответа, а не советовать клиенту
    её не показывать: иначе фото остались бы доступны любому, кто дёрнет API напрямую,
    ровно как это было бы с логотипами (§5.2, `LogoUrlMixin`).

    Аватар отдаётся везде, где отдаётся игрок: его показывают и карточка на поле, и шит
    выбора, и заявка матча. Крупный вариант добавляет `PhotoUrlMixin` — там, где есть
    экран, который его покажет.
    """

    photo_url_avatar = serializers.SerializerMethodField()

    def get_photo_url_avatar(self, obj: Player) -> str:
        return obj.photo_url_avatar if settings.QFL_PLAYER_PHOTOS_ENABLED else ""


class PhotoUrlMixin(PhotoAvatarUrlMixin):
    """Оба варианта фото — для профиля игрока целиком.

    Второй вариант отдаётся сразу, а не дозапрашивается: достроить его из аватара нельзя
    (у части файлов источника в имени хеш), а лишнего запроса на каждого игрока экран
    не переживёт в офлайне (§3.4).

    В заявке матча крупный вариант не отдаётся намеренно: заявок на матч под сорок, ни
    один экран крупное фото оттуда не читает, а платит за него трафиком каждый клиент.
    """

    photo_url_large = serializers.SerializerMethodField()

    def get_photo_url_large(self, obj: Player) -> str:
        return obj.photo_url_large if settings.QFL_PLAYER_PHOTOS_ENABLED else ""


class PlayerShortSerializer(
    PlayerNameMixin, PhotoAvatarUrlMixin, serializers.ModelSerializer[Player]
):
    """Игрок в составе и таймлайне матча.

    Экран матча (§2.1) подписывает события и заявки именами, а события ссылаются на игрока
    идентификатором. Без этого сериализатора клиенту пришлось бы дозапрашивать каждого
    игрока поимённо — на матч это порядка сорока запросов, и ни один из них не работает
    в офлайне (§3.4). Три языка здесь по той же причине, что и у клуба: смена языка без
    сети обязана перерисовать уже показанный матч.
    """

    class Meta:
        model = Player
        fields = (
            "id",
            "name",
            "name_kk",
            "name_en",
            "first_name",
            "last_name",
            "position",
            "photo_url_avatar",
        )


class PlayerSerializer(PlayerNameMixin, PhotoUrlMixin, serializers.ModelSerializer[Player]):
    """Игрок: профиль целиком (карточка §2.3 и состав клуба)."""

    is_legionnaire = serializers.BooleanField(read_only=True)
    team = TeamShortSerializer(read_only=True)
    country_name = serializers.SerializerMethodField()

    def get_country_name(self, obj: Player) -> str:
        """Гражданство на языке запроса, а не в том виде, в каком его отдал источник.

        Сырое значение приходит смесью языков («Казахстан», но «Ghana»), и в казахском
        интерфейсе это выглядело бы случайным набором. Локализация здесь, а не на
        клиенте: справочник стран — данные, и второй клиент (веб, неделя 7) получает их
        готовыми.
        """
        return localized_country_name(obj.country_code, obj.country_name)

    class Meta:
        model = Player
        # Тип объявлен явно: карточка игрока наследует этот набор и добавляет к нему
        # статистику сезона, а выведенный кортеж фиксированной длины запрещал бы это.
        fields: tuple[str, ...] = (
            "id",
            "name",
            "name_kk",
            "name_en",
            "first_name",
            "last_name",
            "team",
            "position",
            "jersey_number",
            "country_code",
            "country_name",
            "birthday",
            "height_cm",
            "weight_kg",
            "is_legionnaire",
            "photo_url_avatar",
            "photo_url_large",
        )
