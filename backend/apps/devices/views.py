"""Вьюхи устройств. Бизнес-логики здесь нет (§11) — разбор тела, вызов сервиса, код ответа."""

from drf_spectacular.utils import extend_schema
from rest_framework import status, views
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.models import User
from apps.devices import services
from apps.devices.serializers import (
    DeviceRegistrationSerializer,
    DeviceSerializer,
    DeviceTokenSerializer,
)
from config.exceptions import API_ERROR

# Отказ на чужой токен. Один текст и один код на регистрацию и на отвязку: снаружи оба случая
# обязаны быть неразличимы, а два разных сообщения выдали бы, какой из них произошёл.
DEVICE_NOT_FOUND = "Такое устройство не найдено."
DEVICE_NOT_FOUND_CODE = "device_not_found"


class DeviceRegisterView(views.APIView):
    """Регистрация и обновление устройства (§2.4, §6.4).

    `AllowAny` выписан явно, хотя таков и глобальный дефолт: справочные пуши работают без
    аккаунта (§4.5), и на пути, который принимает push-токен, молчаливое наследование читалось
    бы как забытый `IsAuthenticated`. Кто пришёл — видно по токену доступа: он же решает,
    привязать устройство к аккаунту или оставить ничьим.

    Один `POST` и на создание, и на обновление: приложение шлёт токен при каждом старте и не
    обязано помнить, регистрировало ли оно его раньше. Идемпотентность — по `push_token`.
    """

    permission_classes = (AllowAny,)

    @extend_schema(
        # Тело — своим сериализатором, ответ — своим: `readOnly`-поля попадают в `required`
        # схемы, а генератор Dart-клиента `readOnly` не читает и потребовал бы присылать `id`
        # (см. докстроку `apps/devices/serializers.py`).
        request=DeviceRegistrationSerializer,
        responses={
            200: DeviceSerializer,
            201: DeviceSerializer,
            400: API_ERROR,
            404: API_ERROR,
        },
    )
    def post(self, request: Request) -> Response:
        payload = DeviceRegistrationSerializer(data=request.data)
        payload.is_valid(raise_exception=True)

        registration = services.register_device(_actor(request), dict(payload.validated_data))
        if registration is None:
            # Токен занят другим аккаунтом. Ответ «не найдено», а не «запрещено»: 403 подтвердил
            # бы знающему чужой токен, что устройство с ним в системе есть (см. докстроку
            # `apps/devices/services.py`).
            raise NotFound(DEVICE_NOT_FOUND, code=DEVICE_NOT_FOUND_CODE)

        return Response(
            DeviceSerializer(registration.device).data,
            status=status.HTTP_201_CREATED if registration.created else status.HTTP_200_OK,
        )


class DeviceDetachView(views.APIView):
    """Отвязка устройства от аккаунта при выходе (§4.5).

    Своим путём, а не полем в теле регистрации: отвязка требует аутентификации — иначе её мог бы
    выполнить всякий, кто знает токен, — а регистрация обязана работать и без неё.

    Устройство остаётся активным: справочные пуши после выхода из аккаунта продолжают
    приходить (§2.4). Гаснут только те, которые адресуются человеку.
    """

    permission_classes = (IsAuthenticated,)

    @extend_schema(
        request=DeviceTokenSerializer,
        responses={200: DeviceSerializer, 400: API_ERROR, 401: API_ERROR, 404: API_ERROR},
    )
    def post(self, request: Request) -> Response:
        payload = DeviceTokenSerializer(data=request.data)
        payload.is_valid(raise_exception=True)

        user: User = request.user  # type: ignore[assignment]
        device = services.detach_device(user, payload.validated_data["push_token"])
        if device is None:
            raise NotFound(DEVICE_NOT_FOUND, code=DEVICE_NOT_FOUND_CODE)

        return Response(DeviceSerializer(device).data)


def _actor(request: Request) -> User | None:
    """Кто пришёл — пользователь или гость (§4.5).

    `request.user` у DRF без токена — `AnonymousUser`, а не `None`, и передавать его в сервис
    как владельца нельзя: в базу он не сохраняется, а сравнение с владельцем устройства дало бы
    неверный ответ.
    """
    if not request.user.is_authenticated:
        return None
    # Приведения не нужно: после проверки `is_authenticated` тип уже сужен до модели пользователя
    # — `AnonymousUser` эту ветку не проходит.
    return request.user
