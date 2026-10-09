"""`/config/` — то, что клиент обязан получить с бэкенда, а не зашивать у себя.

§2.2 требует, чтобы цветовые зоны таблицы настраивались на бэкенде; §7 — force-update
по минимальной версии клиента; §5.2 — возможность отключить показ логотипов клубов и фото
игроков перед публикацией в сторах без релиза приложения.

Адреса сторов лежат здесь по той же причине, что и минимальная версия: их показывает экран
блокировки, а приложение к моменту его написания не опубликовано (§10). Придут они настройкой
деплоя, а не релизом клиента.
"""

from django.conf import settings
from django.db.models import QuerySet
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, views
from rest_framework.request import Request
from rest_framework.response import Response

from apps.catalog.models import Tournament
from apps.catalog.serializers import TournamentSerializer
from apps.matches import services
from apps.standings.models import FixtureDifficultyLevel, StandingZone
from apps.standings.serializers import (
    FixtureDifficultyLevelSerializer,
    StandingZoneSerializer,
)


class ConfigView(views.APIView):
    @extend_schema(
        responses=inline_serializer(
            name="Config",
            fields={
                "min_app_version": serializers.CharField(),
                "store_url_ios": serializers.CharField(allow_blank=True),
                "store_url_android": serializers.CharField(allow_blank=True),
                "club_logos_enabled": serializers.BooleanField(),
                "player_photos_enabled": serializers.BooleanField(),
                "club_kit_images_enabled": serializers.BooleanField(),
                "apple_sign_in_enabled": serializers.BooleanField(),
                "telegram_client_id": serializers.CharField(allow_blank=True),
                "telegram_sign_in_platforms": serializers.ListField(child=serializers.CharField()),
                "languages": serializers.ListField(child=serializers.CharField()),
                "default_language": serializers.CharField(),
                "timezone": serializers.CharField(),
                "tournament": TournamentSerializer(allow_null=True),
                "current_season": serializers.IntegerField(allow_null=True),
                "current_round": serializers.IntegerField(allow_null=True),
                "rounds_total": serializers.IntegerField(allow_null=True),
                "standing_zones": StandingZoneSerializer(many=True),
                "fixture_difficulty": FixtureDifficultyLevelSerializer(many=True),
            },
        )
    )
    def get(self, request: Request) -> Response:
        season = services.current_season()
        tournament = Tournament.objects.filter(is_active=True).order_by("pk").first()
        return Response(
            {
                "min_app_version": settings.QFL_MIN_APP_VERSION,
                # Пустая строка, а не null: адрес есть или его ещё нет, третьего состояния у
                # ссылки не бывает, и клиенту незачем разбирать null отдельно от пустоты.
                "store_url_ios": settings.QFL_STORE_URL_IOS,
                "store_url_android": settings.QFL_STORE_URL_ANDROID,
                # Логотипы клубов гасятся флагом: файлы мы не храним, но их показ —
                # предмет договорённости с КФФ (§5.2).
                "club_logos_enabled": settings.QFL_CLUB_LOGOS_ENABLED,
                # Фото игроков — своим флагом, не общим с логотипами: права на портрет
                # человека и на эмблему клуба разные, и гасить их может понадобиться порознь.
                "player_photos_enabled": settings.QFL_PLAYER_PHOTOS_ENABLED,
                # Картинки формы — третьим флагом: на рендерах спонсоры, включая букмекера,
                # и права на них отдельные от эмблем и портретов (§5.2, §12).
                "club_kit_images_enabled": settings.QFL_CLUB_KIT_IMAGES_ENABLED,
                # Кнопка входа через Apple. Тем же сервером и по той же грабле недели 6, что
                # Telegram ниже: без идентификатора приложения в `QFL_APPLE_CLIENT_IDS` вход
                # отвечает ошибкой конфигурации (`accounts.W001`), и кнопка, включённая
                # сборкой, вела бы в неё. Платформу решает клиент: нативный вход Apple есть
                # только на iOS, и списка платформ, как у Telegram, здесь не нужно.
                "apple_sign_in_enabled": bool(settings.QFL_APPLE_CLIENT_IDS),
                # Client ID бота. Секретом он не является — уезжает в адрес авторизации
                # Telegram при каждом входе, — а клиенту нужен: нативный SDK без него не
                # начнёт поток. Сервером, а не константой сборки: тогда и кнопку, и вход
                # включает один источник, и разойтись им негде. Схема возврата
                # (`qfl://telegram-login`) наоборот живёт в клиенте — она вкомпилирована в
                # `intent-filter`, и присланная сервером другая молча не сработала бы.
                "telegram_client_id": settings.QFL_TELEGRAM_CLIENT_ID,
                # Платформы, на которых показывается кнопка входа через Telegram. Одним
                # полем закрыты оба условия видимости: нативный вход регистрируется в
                # BotFather для каждой платформы отдельно (для iOS — по bundle ID и Team ID,
                # см. `QFL_TELEGRAM_PLATFORMS`), а без Client ID вход не работает
                # нигде, и список пуст. Флагом сборки это решаться не может: серверную
                # переменную сборка не видит, и клиент с зашитой кнопкой против сервера без
                # Client ID давал бы ошибку конфигурации по нажатию (грабля недели 6).
                "telegram_sign_in_platforms": (
                    settings.QFL_TELEGRAM_PLATFORMS if settings.QFL_TELEGRAM_CLIENT_ID else []
                ),
                "languages": [code for code, _ in settings.LANGUAGES],
                "default_language": settings.LANGUAGE_CODE,
                "timezone": settings.TIME_ZONE,
                # Название лиги клиенту больше негде взять: §3.1 требует казахский
                # интерфейс, а турнир до этого нигде не сериализовался.
                "tournament": TournamentSerializer(tournament).data if tournament else None,
                "current_season": season,
                "current_round": services.current_round(season),
                "rounds_total": services.rounds_total(season),
                "standing_zones": StandingZoneSerializer(
                    self._zones(season),
                    many=True,
                ).data,
                # Шкала сложности соперника едет тем же ответом, что и зоны таблицы: это
                # снова «цвет и подпись, настроенные администратором», и второй запрос ради
                # пяти строк на слабой сети (§3.2) заметен. Само число сложности лежит у
                # пары тура — здесь только то, чем его красят.
                "fixture_difficulty": FixtureDifficultyLevelSerializer(
                    self._difficulty(season),
                    many=True,
                ).data,
            }
        )

    def _difficulty(self, season: int | None) -> QuerySet[FixtureDifficultyLevel]:
        if season is None:
            return FixtureDifficultyLevel.objects.none()
        return FixtureDifficultyLevel.objects.filter(season=season).order_by("level")

    def _zones(self, season: int | None) -> QuerySet[StandingZone]:
        if season is None:
            return StandingZone.objects.none()
        return StandingZone.objects.filter(season=season).order_by("position_from")
