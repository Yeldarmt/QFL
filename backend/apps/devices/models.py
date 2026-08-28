"""Устройства и настройки пушей.

Справочная часть приложения работает без аккаунта (§4.5), поэтому `user` может быть пуст:
устройство регистрируется до регистрации пользователя и привязывается позже.
"""

from django.conf import settings
from django.db import models

from apps.models_base import ExternalIdsModel, TimestampedModel


class Device(ExternalIdsModel, TimestampedModel):
    class Platform(models.TextChoices):
        IOS = "ios", "iOS"
        ANDROID = "android", "Android"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="devices",
    )
    push_token = models.CharField(max_length=255, unique=True)
    platform = models.CharField(max_length=8, choices=Platform.choices)
    app_version = models.CharField(max_length=32, blank=True)
    language = models.CharField(max_length=2, choices=settings.LANGUAGES, default="kk")
    # Тихие часы проверяются на бэкенде с учётом таймзоны устройства (§6.4).
    timezone = models.CharField(max_length=64, default="Asia/Almaty")
    quiet_hours_start = models.TimeField(null=True, blank=True)
    quiet_hours_end = models.TimeField(null=True, blank=True)
    # Категории пушей с отдельными тумблерами (§2.4): ключ категории → включена ли.
    push_settings = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)

    class Meta(ExternalIdsModel.Meta):
        verbose_name = "устройство"
        verbose_name_plural = "устройства"
        indexes = [
            *ExternalIdsModel.Meta.indexes,
            models.Index(fields=["user", "is_active"]),
        ]

    def __str__(self) -> str:
        return f"{self.get_platform_display()} · {self.push_token[:12]}…"
