"""Админка аккаунтов (этап 6 недели 5): что администратор видит и чего не может.

Экран поддержки — это тоже поверхность доступа, и проверяется он не «страница открылась», а
по запретам. Главный из них: телефон и `apple_sub` — ключи входа, и правка их из формы
означала бы тихий увод чужого аккаунта человеком, которому дали доступ смотреть.
"""

from typing import Any

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

LIST_URL = "/admin/accounts/user/"


@pytest.fixture
def staff() -> Any:
    return get_user_model().objects.create_user(
        username="support", password="x", is_staff=True, is_superuser=True
    )


@pytest.fixture
def admin_client(staff: Any) -> Client:
    client = Client()
    client.force_login(staff)
    return client


@pytest.fixture
def player() -> Any:
    return get_user_model().objects.create_user(
        username="+77010000001",
        password="x",
        phone="+77010000001",
        display_name="Айгүл",
        apple_sub="apple-000",
    )


@pytest.mark.django_db
def test_user_screen_exists_and_finds_by_phone(admin_client: Client, player: Any) -> None:
    """Раздела «Пользователи» до этого этапа не было вовсе: кастомная модель отменяет
    штатную регистрацию `django.contrib.auth`, и без своей админки экрана нет."""
    response = admin_client.get(LIST_URL, {"q": "+77010000001"})

    assert response.status_code == 200
    assert "Айгүл" in response.content.decode()


@pytest.mark.django_db
def test_phone_and_apple_sub_survive_an_attempt_to_edit_them(
    admin_client: Client, player: Any
) -> None:
    """Ключи входа не правятся из формы поддержки — иначе это способ увести аккаунт."""
    admin_client.post(
        f"{LIST_URL}{player.pk}/change/",
        {
            "phone": "+77019999999",
            "apple_sub": "apple-999",
            "display_name": "Подменённый",
            "is_active": "on",
        },
    )

    player.refresh_from_db()
    assert player.phone == "+77010000001"
    assert player.apple_sub == "apple-000"
    assert player.display_name == "Айгүл"


@pytest.mark.django_db
def test_blocking_a_user_is_the_one_thing_that_changes(admin_client: Client, player: Any) -> None:
    """Единственная правка, ради которой экран редактируемый, — блокировка нарушителя."""
    admin_client.post(f"{LIST_URL}{player.pk}/change/", {"is_active": ""})

    player.refresh_from_db()
    assert player.is_active is False


@pytest.mark.django_db
def test_users_are_neither_created_nor_deleted_here(admin_client: Client, player: Any) -> None:
    """Заводит пользователей вход по телефону (§4.5), а удаление аккаунта — отдельная задача:
    на `FantasyLeague.owner` стоит `CASCADE`, и удаление увело бы за собой чужую лигу."""
    assert admin_client.get(f"{LIST_URL}add/").status_code == 403
    assert admin_client.post(f"{LIST_URL}{player.pk}/delete/").status_code == 403
    assert get_user_model().objects.filter(pk=player.pk).exists()


@pytest.mark.django_db
def test_staff_rights_are_not_granted_from_the_support_screen(
    admin_client: Client, player: Any
) -> None:
    """Экран поддержки, раздающий доступ к самому себе, — это повышение привилегий.

    Права остаются операцией `manage.py` для человека с доступом к серверу.
    """
    admin_client.post(
        f"{LIST_URL}{player.pk}/change/",
        {"is_active": "on", "is_staff": "on", "is_superuser": "on"},
    )

    player.refresh_from_db()
    assert player.is_staff is False
    assert player.is_superuser is False
