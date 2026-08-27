"""Аккаунты.

Полноценная регистрация по телефону с SMS-кодом, JWT и Apple Sign In — неделя 5 (§4.5).
Здесь заводится только сама модель пользователя: подменить `AUTH_USER_MODEL` после того,
как на него начнут ссылаться другие таблицы, в Django практически невозможно без ручной
переливки данных. Модель нужна уже сейчас, потому что на неё ссылается `Device`.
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

    class Meta:
        verbose_name = "пользователь"
        verbose_name_plural = "пользователи"

    def __str__(self) -> str:
        return self.display_name or self.get_username()
