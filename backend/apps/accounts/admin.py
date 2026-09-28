"""Админка аккаунтов: экран пользователя и телефона (§4.5).

Появился он вместе с ручной корректировкой очков не случайно: правя человеку счёт,
администратор обязан хотя бы понимать, кому правит, — а до сих пор пользователя в админке
не было видно вовсе. Кастомная модель `User` отменяет штатную регистрацию
`django.contrib.auth`, и без этого файла раздела «Пользователи» в админке просто нет.

**Экран намеренно почти нередактируемый.** Меняется одно поле — `is_active`, то есть
блокировка нарушителя. Телефон, `apple_sub` и `telegram_id` — ключи входа: правка руками
означает тихий
увод чужого аккаунта, и делать это в два клика из формы поддержки нельзя. Права
(`is_staff`, `is_superuser`, группы) не выдаются отсюда по той же причине: экран поддержки,
раздающий доступ к самому себе, — это не удобство, а способ повышения привилегий. Права
остаются операцией `manage.py`, которую делает человек с доступом к серверу.

Создание и удаление тоже закрыты: пользователи заводятся входом по телефону (§4.5), а
удаление аккаунта — отдельная задача со своими последствиями (у владельца мини-лиги на
`FantasyLeague.owner` стоит `CASCADE`, и удаление увело бы за собой лигу вместе с
участниками).
"""

from typing import Any

from django.contrib import admin
from django.db.models import QuerySet
from django.http import HttpRequest

from apps.accounts.models import User


# Параметр типа у `ModelAdmin` опускается по той же причине, что в админке фэнтези:
# `ModelAdmin[Model]` — синтаксис django-stubs, в рантайме он падает с `TypeError`.
@admin.register(User)
class UserAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = (
        "phone",
        "display_name",
        "favorite_team",
        "language",
        "is_active",
        "date_joined",
        "last_login",
    )
    list_filter = ("is_active", "language", "favorite_team")
    search_fields = ("phone", "display_name", "username", "email")
    ordering = ("-date_joined",)
    list_editable = ("is_active",)

    fields = (
        "phone",
        "display_name",
        "favorite_team",
        "language",
        "is_active",
        "apple_sub",
        "telegram_id",
        "date_joined",
        "last_login",
    )
    readonly_fields = (
        "phone",
        "display_name",
        "favorite_team",
        "language",
        "apple_sub",
        "telegram_id",
        "date_joined",
        "last_login",
    )

    def get_queryset(self, request: HttpRequest) -> QuerySet[User]:
        return super().get_queryset(request).select_related("favorite_team")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False
