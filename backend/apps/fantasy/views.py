"""Вьюхи фэнтези. Бизнес-логики здесь нет (§11) — выборка, сериализация и коды ответов."""

from drf_spectacular.utils import extend_schema
from rest_framework import views
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from apps.fantasy import series as series_selectors
from apps.fantasy.serializers import FantasySeriesSerializer
from config.exceptions import API_ERROR


class SeriesCurrentView(views.APIView):
    """Серия, в которую играют сейчас (§6.3)."""

    # Докстрока класса уезжает в описание пути контракта целиком, поэтому обоснование —
    # комментарием: публичным эндпоинт сделан по §4.5 (аккаунт спрашивается на входе в
    # фэнтези, а правила серии, бюджет и дедлайн — витрина, которую смотрят до регистрации).
    # Разрешение выписано явно, хотя совпадает с глобальным дефолтом: на путях `/fantasy/`
    # `AllowAny` — исключение, и молчаливое наследование читалось бы как забытый
    # `IsAuthenticated`.
    permission_classes = (AllowAny,)

    @extend_schema(
        responses={
            200: FantasySeriesSerializer,
            404: API_ERROR,
        }
    )
    def get(self, request: Request) -> Response:
        series = series_selectors.current_series()
        if series is None:
            # 404, а не 200 с пустым телом: «серия ещё не началась» — состояние, которое
            # клиент уже умеет отличать от «бэкенд не ответил» (`ApiNotFound` в
            # `mobile/lib/core/api/api_exception.dart`), а пустой объект пришлось бы
            # разбирать вручную на каждом экране.
            #
            # Исключением, а не собранным здесь телом ответа: форму конверта знает один
            # `config/exceptions.py`, и вторая её копия во вьюхе разъехалась бы с первой при
            # первой же правке контракта.
            raise NotFound("Активной серии сейчас нет.", code="series_not_started")
        return Response(FantasySeriesSerializer(series).data)
