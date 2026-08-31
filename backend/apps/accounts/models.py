"""Аккаунты (§4.5).

Модель пользователя. Вход по телефону с SMS-кодом и через Apple — `services.py`; здесь
только то, что хранится.

`username` от `AbstractUser` остаётся обязательным и уникальным, но своего смысла не несёт:
входят по телефону или через Apple, а не по имени. Заполняется он поэтому производным от
способа входа значением (`services.py`), а не спрашивается у человека. Менять `USERNAME_FIELD`
не стали: это переписывание таблицы и всей админки ради поля, которого пользователь не видит.
"""

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    # Основной способ входа в КЗ — телефон (§4.5); заполняется на неделе 5.
    phone = models.CharField(max_length=20, blank=True, unique=True, null=True)
    display_name = models.CharField(max_length=120, blank=True)
    favorite_team = models.ForeignKey(
        "catalog.Team",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="fans",
    )
    # Справочник языков один на проект — settings.LANGUAGES, не копия в модели.
    language = models.CharField(max_length=2, choices=settings.LANGUAGES, default="kk")
    # Идентификатор пользователя у Apple (`sub` из identity-токена). Единственный надёжный
    # ключ входа через Apple: почту человек вправе скрыть за подставным адресом, а `sub`
    # стабилен навсегда. Аккаунты Apple и телефона НЕ склеиваются — ни по почте, ни иначе:
    # склейка по совпадению адреса это известный способ угона (решение kickoff этапа 3
    # недели 5), поэтому поле независимо от `phone` и оба допускают пустоту.
    apple_sub = models.CharField(max_length=255, blank=True, unique=True, null=True)

    class Meta:
        verbose_name = "пользователь"
        verbose_name_plural = "пользователи"

    def __str__(self) -> str:
        return self.display_name or self.get_username()
