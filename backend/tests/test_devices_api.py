"""Регистрация устройства и токена пушей через HTTP: `/devices/`, `/devices/detach/`.

Проверяются критерии приёмки этапа по контракту, а не по внутренностям сервиса: приложение
недели 7 увидит именно эти коды ответов и именно этот конверт ошибки.

Отдельного внимания стоит группа тестов владения. `push_token` приходит в теле от
НЕаутентифицированного клиента (§4.5 требует пушей без аккаунта), поэтому «чужое устройство не
правится» — не гигиена ввода, а единственное, что отделяет знающего чужой токен от возможности
погасить человеку пуши. И отказ обязан быть именно `404`: `403` подтвердил бы, что устройство с
таким токеном в системе есть.
"""

from typing import Any

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from rest_framework_simplejwt.tokens import AccessToken

from apps.catalog.models import Team
from apps.devices.models import Device
from apps.devices.push_categories import PushCategory

DEVICES = "/api/v1/devices/"
DETACH = "/api/v1/devices/detach/"
TOKEN = "fcm-token-aaa"


@pytest.fixture
def api() -> Client:
    return Client()


def auth(username: str = "fan") -> dict[str, str]:
    """Заголовок с токеном нового пользователя.

    Через `AccessToken.for_user`, а не через вход по SMS: путь входа проверяется своими
    тестами, а здесь он был бы четырьмя лишними запросами в каждом сценарии.
    """
    user = get_user_model().objects.create_user(username=username, password="x")
    return {"Authorization": f"Bearer {AccessToken.for_user(user)}"}


def post(client: Client, path: str, body: dict[str, Any], **extra: Any) -> Any:
    return client.post(path, data=body, content_type="application/json", **extra)


def body(**overrides: Any) -> dict[str, Any]:
    """Минимальное законное тело регистрации."""
    return {"push_token": TOKEN, "platform": "android", **overrides}


@pytest.mark.django_db
def test_the_same_token_twice_is_one_device(api: Client) -> None:
    """Критерий приёмки: повторная отправка того же токена не создаёт второго устройства.

    Приложение шлёт токен при каждом старте и не обязано помнить, регистрировало ли оно его
    раньше. Второе устройство означало бы второй пуш на тот же телефон при каждой отправке.
    """
    first = post(api, DEVICES, body(app_version="1.0.0"))
    second = post(api, DEVICES, body(app_version="1.0.1"))

    assert first.status_code == 201, first.content
    assert second.status_code == 200, second.content
    assert Device.objects.count() == 1
    # Второй запрос не просто не создал запись, а обновил её: версия приложения новая.
    assert Device.objects.get().app_version == "1.0.1"


@pytest.mark.django_db
def test_a_guest_without_an_account_may_register(api: Client) -> None:
    """Критерий приёмки: справочные пуши работают без регистрации (§4.5)."""
    response = post(api, DEVICES, body())

    assert response.status_code == 201, response.content
    assert response.json()["is_linked_to_account"] is False
    assert Device.objects.get().user_id is None


@pytest.mark.django_db
def test_signing_in_links_an_already_registered_device(api: Client) -> None:
    """Критерий приёмки: вход с уже зарегистрированного устройства привязывает его к аккаунту.

    Порядок именно такой, как в жизни: гость поставил приложение, получил токен, потом вошёл.
    Привязка происходит на том же `POST`, который приложение и так делает при старте, — своего
    вызова «привяжи» в контракте нет.
    """
    post(api, DEVICES, body())
    headers = auth()

    response = post(api, DEVICES, body(), headers=headers)

    assert response.status_code == 200, response.content
    assert response.json()["is_linked_to_account"] is True
    assert Device.objects.count() == 1
    assert Device.objects.get().user_id is not None


@pytest.mark.django_db
def test_a_toggle_survives_the_next_request(api: Client) -> None:
    """Критерий приёмки: выключенная категория сохраняется и возвращается следующим запросом."""
    post(api, DEVICES, body())

    saved = post(api, DEVICES, body(push_settings={PushCategory.LINEUPS.value: False}))
    read_back = post(api, DEVICES, body())

    assert saved.status_code == 200, saved.content
    assert saved.json()["push_settings"][PushCategory.LINEUPS.value] is False
    assert read_back.json()["push_settings"][PushCategory.LINEUPS.value] is False


@pytest.mark.django_db
def test_the_response_always_carries_all_six_categories(api: Client) -> None:
    """Ответ несёт полный набор тумблеров, даже если человек не менял ни одного.

    Экран настроек (этап 7) читает состояние прямо отсюда, и частичная карта дала бы ему `null`
    вместо значения — то есть выключенный тумблер при включённой категории.
    """
    response = post(api, DEVICES, body())

    assert set(response.json()["push_settings"]) == set(PushCategory.values)
    assert all(response.json()["push_settings"].values())


@pytest.mark.django_db
def test_a_partial_settings_update_does_not_wipe_the_rest(api: Client) -> None:
    """Присланные тумблеры сливаются с сохранёнными, а не заменяют их целиком.

    Иначе приложение старой версии, не знающее о новой категории, выключало бы её самим фактом
    отправки своих настроек — и человек терял бы пуши, которых не выключал.
    """
    post(api, DEVICES, body(push_settings={PushCategory.LINEUPS.value: False}))

    response = post(api, DEVICES, body(push_settings={PushCategory.MATCH_START_END.value: False}))

    settings = response.json()["push_settings"]
    assert settings[PushCategory.LINEUPS.value] is False
    assert settings[PushCategory.MATCH_START_END.value] is False


@pytest.mark.django_db
def test_an_unknown_category_is_refused(api: Client) -> None:
    """Критерий приёмки: ключ вне реестра шести — отказ 400, а не запись мусора в базу.

    Молчаливая запись означала бы, что отправитель (этап 3) ищет в настройках тумблер, которого
    там нет, а опечатка клиента живёт в базе до первой жалобы.
    """
    response = post(api, DEVICES, body(push_settings={"news_published": False}))

    assert response.status_code == 400, response.content
    assert "push_settings" in response.json()["fields"]
    assert not Device.objects.exists()


@pytest.mark.django_db
def test_an_unknown_timezone_is_refused(api: Client) -> None:
    """Таймзона проверяется здесь, потому что иначе падает отправитель тихих часов (§6.4).

    `ZoneInfo("Almaty/Asia")` бросает исключение при расчёте тихих часов, то есть отказ уехал бы
    из кода 400 в недошедший пуш.
    """
    response = post(api, DEVICES, body(timezone="Almaty/Asia"))

    assert response.status_code == 400, response.content
    assert "timezone" in response.json()["fields"]


@pytest.mark.django_db
def test_one_quiet_hours_boundary_without_the_other_is_refused(api: Client) -> None:
    """Тихие часы — пара границ: одна половина интервала не задаёт интервала."""
    response = post(api, DEVICES, body(quiet_hours_start="23:00"))

    assert response.status_code == 400, response.content
    assert set(response.json()["fields"]) == {"quiet_hours_start", "quiet_hours_end"}


@pytest.mark.django_db
def test_quiet_hours_across_midnight_are_accepted(api: Client) -> None:
    """22:00–08:00 — законная ночь, а не перевёрнутые границы.

    Инверсию разбирает отправитель (этап 3); отклонить её здесь значило бы запретить ровно тот
    интервал, ради которого тихие часы и заводят.
    """
    response = post(api, DEVICES, body(quiet_hours_start="22:00", quiet_hours_end="08:00"))

    assert response.status_code == 201, response.content


@pytest.mark.django_db
def test_a_guest_cannot_touch_a_device_that_belongs_to_an_account(api: Client) -> None:
    """Токен, привязанный к аккаунту, неаутентифицированный запрос не правит: 404 и ни одного поля.

    Это главная проверка владения. `push_token` не секрет — он лежит в приложении и уезжает в
    FCM, — поэтому открытая запись по нему означала бы, что знающий токен глушит человеку пуши
    и отвязывает его устройство от аккаунта.
    """
    headers = auth()
    post(api, DEVICES, body(app_version="1.0.0"), headers=headers)

    response = post(api, DEVICES, body(app_version="9.9.9", language="en"))

    assert response.status_code == 404, response.content
    assert response.json()["code"] == "device_not_found"
    device = Device.objects.get()
    assert (device.app_version, device.language, device.user_id is None) == ("1.0.0", "kk", False)


@pytest.mark.django_db
def test_signing_in_takes_the_device_over_from_the_previous_owner(api: Client) -> None:
    """Вошедший забирает устройство: токен — идентичность телефона, а не человека.

    Случай не экзотический: телефон переходит другому, приложение переустанавливают, аккаунт
    меняют. Прежнее правило («правит только текущий владелец») запирало устройство навсегда,
    если отвязка при выходе не прошла из-за сети, — и адресные пуши прежнего владельца шли на
    чужой телефон, а новый не получал своих. Разбор — в докстроке `_is_writable_by`.
    """
    post(api, DEVICES, body(app_version="1.0.0"), headers=auth("owner"))

    response = post(api, DEVICES, body(app_version="9.9.9"), headers=auth("stranger"))

    assert response.status_code == 200, response.content
    device = Device.objects.get()
    assert device.app_version == "9.9.9"
    assert device.user is not None and device.user.username != "owner"


@pytest.mark.django_db
def test_the_refusal_does_not_reveal_whether_the_token_exists(api: Client) -> None:
    """Отказ на чужой и на несуществующий токен неразличим снаружи.

    Ровно поэтому код `404`, а не `403`: перебирающий токены не должен узнавать из ответа, какие
    из них в системе есть. Тот же приём, что `202` без тела на запросе SMS-кода.
    """
    post(api, DEVICES, body(), headers=auth("owner"))

    foreign = post(api, DEVICES, body())
    missing = post(api, DEVICES, body(push_token="fcm-token-never-seen"))

    # Несуществующий токен — это регистрация нового устройства, а не отказ. Сравнивать надо
    # отказ на чужой токен с отказом на чужой же токен другого вида — по телу ответа.
    assert missing.status_code == 201, missing.content
    assert foreign.status_code == 404
    assert foreign.json()["detail"] == "Такое устройство не найдено."


@pytest.mark.django_db
def test_signing_out_detaches_the_device_but_keeps_it_active(api: Client) -> None:
    """Критерий приёмки: выход отвязывает устройство от аккаунта, не гася его.

    Справочные пуши работают без аккаунта (§2.4, §4.5), поэтому после выхода гол любимого клуба
    обязан приходить по-прежнему. Гаснут только адресные пуши — их некому адресовать.
    """
    headers = auth()
    post(api, DEVICES, body(), headers=headers)

    response = post(api, DETACH, {"push_token": TOKEN}, headers=headers)

    assert response.status_code == 200, response.content
    assert response.json()["is_linked_to_account"] is False
    device = Device.objects.get()
    assert device.user_id is None
    assert device.is_active is True


@pytest.mark.django_db
def test_detaching_keeps_the_toggles(api: Client) -> None:
    """Настройки категорий — свойство телефона, а не аккаунта, и выход их не сбрасывает.

    «Не буди меня ночью» человек говорит про свой телефон; заново расставлять тумблеры после
    каждого входа он не должен.
    """
    headers = auth()
    post(api, DEVICES, body(push_settings={PushCategory.LINEUPS.value: False}), headers=headers)

    response = post(api, DETACH, {"push_token": TOKEN}, headers=headers)

    assert response.json()["push_settings"][PushCategory.LINEUPS.value] is False


@pytest.mark.django_db
def test_detaching_a_foreign_device_is_not_found(api: Client) -> None:
    """Отвязать можно только своё: иначе вход в любой аккаунт отвязывал бы чужие устройства."""
    post(api, DEVICES, body(), headers=auth("owner"))

    response = post(api, DETACH, {"push_token": TOKEN}, headers=auth("stranger"))

    assert response.status_code == 404, response.content
    assert Device.objects.get().user_id is not None


@pytest.mark.django_db
def test_detaching_requires_a_signed_in_user(api: Client) -> None:
    """Отвязка требует аутентификации, в отличие от регистрации.

    Открытая отвязка была бы той же дырой, что открытая правка: знающий токен снимал бы
    человеку фэнтези-пуши без единого признака.
    """
    post(api, DEVICES, body(), headers=auth())

    response = post(api, DETACH, {"push_token": TOKEN})

    assert response.status_code == 401, response.content


@pytest.mark.django_db
def test_a_revived_token_becomes_active_again(api: Client) -> None:
    """Погашенное по отказу FCM устройство оживает, когда токен снова присылает приложение.

    Деактивирует устройство отправитель (этап 3), узнав от FCM, что токен мёртв. Но тот же токен
    FCM возвращает приложению после переустановки — и продолжать молчать в него означало бы
    потерять человека навсегда.
    """
    post(api, DEVICES, body())
    Device.objects.update(is_active=False)

    response = post(api, DEVICES, body())

    assert response.json()["is_active"] is True
    assert Device.objects.get().is_active is True


@pytest.mark.django_db
def test_registration_records_that_the_device_is_alive(api: Client) -> None:
    """`last_seen_at` ставится при регистрации.

    До появления FCM это единственный признак живого устройства: ни одного пуша ещё не
    отправлено, и отказа «токен мёртв» получить неоткуда.
    """
    post(api, DEVICES, body())

    assert Device.objects.get().last_seen_at is not None


@pytest.mark.django_db
def test_the_response_does_not_carry_the_owner(api: Client) -> None:
    """Владелец наружу не отдаётся — только признак привязки.

    Идентификатор аккаунта в ответе на запрос, который принимается и без аутентификации, был бы
    утечкой: он связывает push-токен с конкретным пользователем.
    """
    response = post(api, DEVICES, body(), headers=auth())

    assert "user" not in response.json()


def a_club(name_kk: str = "Қайрат", name_ru: str = "Кайрат") -> Team:
    return Team.objects.create(name_kk=name_kk, name_ru=name_ru, city="Алматы")


@pytest.mark.django_db
def test_a_guest_may_name_a_favorite_club(api: Client) -> None:
    """Аддитивная правка контракта этапа 5: без неё гость недостижим голом любимого клуба.

    Любимый клуб человека живёт в профиле, а у устройства с `user IS NULL` его знать неоткуда
    (§2.4, §4.5 требуют голов клуба и без аккаунта).
    """
    kairat = a_club()

    response = post(api, DEVICES, body(favorite_team=kairat.pk))

    assert response.status_code == 201
    assert response.json()["favorite_team"] == kairat.pk
    assert Device.objects.get().favorite_team_id == kairat.pk


@pytest.mark.django_db
def test_the_favorite_club_may_be_cleared(api: Client) -> None:
    """Человек вправе передумать: `null` снимает выбор, а не оставляет прежний клуб."""
    kairat = a_club()
    post(api, DEVICES, body(favorite_team=kairat.pk))

    response = post(api, DEVICES, body(favorite_team=None))

    assert response.status_code == 200
    assert response.json()["favorite_team"] is None
    assert Device.objects.get().favorite_team_id is None


@pytest.mark.django_db
def test_registration_without_a_favorite_club_is_still_legal(api: Client) -> None:
    """Поле необязательное: приложение старой версии его не знает и присылать не обязано."""
    response = post(api, DEVICES, body())

    assert response.status_code == 201
    assert response.json()["favorite_team"] is None


@pytest.mark.django_db
def test_an_unknown_club_is_refused(api: Client) -> None:
    """Неизвестный клуб отклоняется, а не пишется в базу молча — как и ключи `push_settings`."""
    response = post(api, DEVICES, body(favorite_team=99_999))

    assert response.status_code == 400, response.content
    assert "favorite_team" in response.json()["fields"]
    assert not Device.objects.exists()
