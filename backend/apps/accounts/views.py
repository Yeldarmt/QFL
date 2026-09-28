"""Вьюхи аккаунтов. Бизнес-логики здесь нет (§11) — разбор тела, вызов сервиса, код ответа."""

import logging
from typing import Any

from drf_spectacular.utils import extend_schema
from rest_framework import generics, status, views
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework_simplejwt.exceptions import InvalidToken
from rest_framework_simplejwt.views import TokenRefreshView as SimpleJwtTokenRefreshView

from apps.accounts import services
from apps.accounts.models import User
from apps.accounts.serializers import (
    AppleSignInSerializer,
    MeSerializer,
    PhoneCodeRequestSerializer,
    PhoneCodeVerifySerializer,
    TelegramSignInSerializer,
    TokenPairSerializer,
    TokenRefreshRequestSerializer,
)
from config.exceptions import API_ERROR

logger = logging.getLogger(__name__)


class PhoneCodeRequestView(views.APIView):
    """Запрос кода подтверждения на телефон (§4.5)."""

    permission_classes = (AllowAny,)
    # Ставка объявлена в настройках (`sms_code`), а здесь только выбирается по имени. Список
    # классов не переопределяется намеренно: `throttle_classes` заменил бы дефолт целиком и
    # вывел бы этот путь из-под общей ставки `anon`.
    throttle_scope = "sms_code"

    @extend_schema(
        request=PhoneCodeRequestSerializer,
        responses={202: None, 400: API_ERROR, 429: API_ERROR},
    )
    def post(self, request: Request) -> Response:
        payload = PhoneCodeRequestSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        services.request_phone_code(payload.validated_data["phone"])
        # 202, а не 200 с телом: канонический номер в ответ не возвращается. Он подтвердил бы
        # спрашивающему, что номер разобран, — а вместе с этим и то, какие номера существуют.
        # Клиенту он и не нужен: код он вводит для того телефона, который сам же ввёл.
        return Response(status=status.HTTP_202_ACCEPTED)


class PhoneCodeVerifyView(views.APIView):
    """Проверка кода: аккаунт заводится или находится, выдаётся пара токенов."""

    permission_classes = (AllowAny,)

    @extend_schema(
        request=PhoneCodeVerifySerializer,
        responses={200: TokenPairSerializer, 400: API_ERROR},
    )
    def post(self, request: Request) -> Response:
        payload = PhoneCodeVerifySerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        _, tokens = services.sign_in_by_phone(
            payload.validated_data["phone"], payload.validated_data["code"]
        )
        return Response(TokenPairSerializer(tokens).data)


class AppleSignInView(views.APIView):
    """Вход через Apple Sign In (§4.5)."""

    permission_classes = (AllowAny,)

    @extend_schema(
        request=AppleSignInSerializer,
        responses={200: TokenPairSerializer, 400: API_ERROR},
    )
    def post(self, request: Request) -> Response:
        payload = AppleSignInSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        _, tokens = services.sign_in_with_apple(payload.validated_data["identity_token"])
        return Response(TokenPairSerializer(tokens).data)


class TelegramSignInView(views.APIView):
    """Вход через Telegram Login (§4.5, механика недели 12)."""

    permission_classes = (AllowAny,)

    @extend_schema(
        request=TelegramSignInSerializer,
        responses={200: TokenPairSerializer, 400: API_ERROR},
    )
    def post(self, request: Request) -> Response:
        payload = TelegramSignInSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        _, tokens = services.sign_in_with_telegram(payload.validated_data["id_token"])
        return Response(TokenPairSerializer(tokens).data)


@extend_schema(
    request=TokenRefreshRequestSerializer,
    responses={200: TokenPairSerializer, 401: API_ERROR},
)
class TokenRefreshView(SimpleJwtTokenRefreshView):
    """Обновление пары по `refresh`-токену.

    Берётся у `simplejwt`, а не пишется своя: разбор и проверка подписи токена — та же
    библиотека, что их выдала. Обёртка нужна только контракту: ответ описывается той же
    моделью `TokenPair`, что и вход, иначе Dart-клиент получил бы под обновление токенов
    вторую структуру с теми же двумя полями.
    """

    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        try:
            return super().post(request, *args, **kwargs)
        except User.DoesNotExist:
            # Токен с подписью в порядке, а пользователя за ним больше нет. `simplejwt`
            # читает его из базы и падает `DoesNotExist` — то есть 500 там, где отказ
            # штатный. Цена не в коде ответа: по 401 приложение гасит сессию и показывает
            # вход, а на 500 остаётся с мёртвым токеном и повторяет запрос по кругу.
            # Найдено прогоном на iOS-симуляторе (этап 7 недели 9): Keychain переживает
            # переустановку приложения, и токен от прежней базы приезжает на новую. То же
            # самое увидит любой, чей аккаунт удалили, пока приложение было закрыто.
            #
            # Перехват шире точки отказа — он накрывает весь вызов, — и это спорит с
            # правилом `config/exceptions.py`: необработанное должно оставаться
            # необработанным, чтобы Sentry видел трейсбек. Сузить нельзя: чтение
            # пользователя спрятано внутри сериализатора библиотеки. Поэтому отказ не
            # проглатывается молча, а записывается в лог — если сюда однажды попадёт
            # ДРУГОЙ `User.DoesNotExist`, это будет видно, а не растворится в 401.
            logger.warning("refresh: пользователя за токеном больше нет, отдаём 401", exc_info=True)
            raise InvalidToken("Пользователя этого токена больше нет") from None


class MeView(generics.RetrieveUpdateAPIView[User]):
    """Свой профиль: имя, любимый клуб, язык (§4.5).

    `IsAuthenticated` выписан явно, хотя иначе и не работает: глобальный дефолт API —
    `AllowAny` (справочная часть открыта, §4.5), и молчаливое наследование на пути, который
    отдаёт личные данные, читалось бы как забытое разрешение. Ровно этот дефолт назван риском
    в карте фичи (R8).
    """

    serializer_class = MeSerializer
    permission_classes = (IsAuthenticated,)
    # Только чтение и частичная правка: §6.3 объявляет `GET/PATCH /me/`, а `PUT` от базового
    # класса приехал бы в контракт лишним методом, требующим прислать профиль целиком.
    http_method_names = ("get", "patch", "head", "options")

    def get_object(self) -> User:
        # Профиль всегда свой: идентификатор в пути не принимается, поэтому и подставить
        # чужой нечем. `request.user` — единственный источник владения (инвариант входа 1).
        user: User = self.request.user  # type: ignore[assignment]
        return user
