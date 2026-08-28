"""Сериализаторы справочника.

Два правила, за которыми стоят конкретные решения проекта:

1. **Все три языка в каждом ответе** плюс вычисленное `name` по `Accept-Language`.
   §3.1 требует переключения языка одним тапом, §3.4 — офлайн-кеша: если в кеше лежит
   только язык запроса, переключение без сети покажет старые названия.
2. **Никаких `get_*_display()`** — только коды enum. Русские подписи статусов и амплуа
   иначе поедут в казахский интерфейс; подпись собирает клиент из ARB (§6.1).
"""

from django.conf import settings
from rest_framework import serializers

from apps.catalog.models import Player, Stadium, Team, Tournament
from apps.models_base import localized_name


class TournamentSerializer(serializers.ModelSerializer[Tournament]):
    """Турнир. Отдаётся через `/config/`: клиенту нужно название лиги на своём языке,
    а больше его взять негде (§3.1)."""

    name = serializers.CharField(read_only=True)

    class Meta:
        model = Tournament
        fields = ("id", "slug", "kind", "name", "name_kk", "name_ru", "name_en")


class StadiumSerializer(serializers.ModelSerializer[Stadium]):
    name = serializers.CharField(read_only=True)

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


class TeamShortSerializer(LogoUrlMixin, serializers.ModelSerializer[Team]):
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
        )


class TeamSerializer(LogoUrlMixin, serializers.ModelSerializer[Team]):
    name = serializers.CharField(read_only=True)
    stadium = StadiumSerializer(read_only=True)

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
            "founded_year",
            "website",
            "stadium",
        )


class PlayerSerializer(serializers.ModelSerializer[Player]):
    """Игрок.

    `name` — фолбэк `name_kk → полное имя`: казахских имён источник не отдаёт вовсе
    (docs/data-audit.md §6), и пустое поле в интерфейсе выглядело бы как потерянные данные.
    Решение продуктовой стороны (ручной ввод, транслитерация или русская форма) остаётся
    открытым — DESIGN-QUESTIONS.md, вопрос 3.
    """

    name = serializers.SerializerMethodField()
    is_legionnaire = serializers.BooleanField(read_only=True)
    team = TeamShortSerializer(read_only=True)

    class Meta:
        model = Player
        fields = (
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
        )

    def get_name(self, obj: Player) -> str:
        """Имя на языке запроса.

        У игрока нет поля `name_ru` — русская форма и есть `full_name` из источника.
        Раньше метод возвращал `name_kk or full_name`, то есть игнорировал и язык запроса,
        и `name_en`: тот же класс бага, что был у подписи зоны таблицы.
        """
        return localized_name(obj.name_kk, obj.full_name, obj.name_en)
