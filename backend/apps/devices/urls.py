"""Пути устройств внутри `/api/v1/`.

В §6.3 их нет вовсе: перечень эндпоинтов там заканчивается фэнтези, а пуши описаны текстом
(§2.4, §6.4) без своего раздела API. Пути добавлены аддитивно — ломающего изменения контракта
здесь нет, ровно как у входа через Apple, которого §6.3 тоже не называет
(`apps/accounts/urls.py:25-27`).

Оба действия — `POST` с токеном в теле. Токена в пути нет нигде: путь запроса пишется в логи
nginx и попадает в трейсы Sentry, и push-токен в URL противоречил бы политике PII, которую
вводит этот же этап (решение kickoff этапа 2 недели 7).
"""

from django.urls import path

from apps.devices.views import DeviceDetachView, DeviceRegisterView

urlpatterns = [
    path("devices/", DeviceRegisterView.as_view(), name="device-register"),
    path("devices/detach/", DeviceDetachView.as_view(), name="device-detach"),
]
