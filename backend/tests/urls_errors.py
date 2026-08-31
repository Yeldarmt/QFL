"""Маршруты, существующие только для тестов обработчика ошибок.

Эндпоинтов, зовущих движок, до этапа 4 нет, а проверять мост исключений хочется через
полный стек DRF — сам обработчик подключается настройкой, и его легко подключить неверно,
не заметив этого в модульном тесте. Поэтому здесь заведены вьюхи, которые не делают ничего,
кроме броска нужного исключения, и подключаются через `override_settings(ROOT_URLCONF=...)`.
"""

from django.urls import path
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.fantasy.errors import FantasyError
from apps.fantasy.models import RoundLockedError
from apps.fantasy.transfers import ChipError


class RoundLockedView(APIView):
    def get(self, request: Request) -> Response:
        raise RoundLockedError("Тур 23: дедлайн прошёл 29.08 12:00.")


class ChipSpentView(APIView):
    def get(self, request: Request) -> Response:
        raise ChipError("Фишка «Wildcard» уже сыграна в этой серии.", code="chip_spent")


class BaseDomainView(APIView):
    """Отказ базового класса: своего `default_code` у него нет, только наследуемый."""

    def get(self, request: Request) -> Response:
        raise FantasyError("Отказ без своего кода.")


class BrokenView(APIView):
    """Настоящая авария: обработчик обязан пропустить её наружу пятисоткой."""

    def get(self, request: Request) -> Response:
        raise KeyError("в код пришло не то, чего он ждал")


class NonFieldListView(APIView):
    """Отказ без привязки к полю, брошенный списком сообщений."""

    def get(self, request: Request) -> Response:
        raise serializers.ValidationError(["Первое сообщение.", "Второе сообщение."])


class NestedFieldView(APIView):
    """Ошибка внутри списка: DRF отдаёт словарь, ключами которого служат индексы."""

    class Body(serializers.Serializer[dict[str, object]]):
        starters = serializers.ListField(child=serializers.IntegerField())

    def get(self, request: Request) -> Response:
        body = self.Body(data={"starters": [1, "нечисло", 3]})
        body.is_valid(raise_exception=True)
        return Response()


urlpatterns = [
    path("round-locked/", RoundLockedView.as_view()),
    path("chip-spent/", ChipSpentView.as_view()),
    path("base-domain/", BaseDomainView.as_view()),
    path("non-field-list/", NonFieldListView.as_view()),
    path("nested-field/", NestedFieldView.as_view()),
    path("broken/", BrokenView.as_view()),
]
