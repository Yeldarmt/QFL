"""Пути аккаунтов внутри `/api/v1/` — дословно по §6.3.

`me/` живёт рядом с `auth/`, а не под ним: в §6.3 это путь верхнего уровня, и профиль —
не действие входа.
"""

from django.urls import path

from apps.accounts.views import (
    AppleSignInView,
    MeView,
    PhoneCodeRequestView,
    PhoneCodeVerifyView,
    TelegramSignInView,
    TokenRefreshView,
)

urlpatterns = [
    path(
        "auth/phone/request-code/",
        PhoneCodeRequestView.as_view(),
        name="auth-phone-request-code",
    ),
    path("auth/phone/verify/", PhoneCodeVerifyView.as_view(), name="auth-phone-verify"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="auth-refresh"),
    # В §6.3 не назван: вход через Apple там подразумевается текстом (§4.5), а пути ему не
    # выписано. Добавлен аддитивно, ломающего изменения контракта здесь нет.
    path("auth/apple/", AppleSignInView.as_view(), name="auth-apple"),
    # В §6.3 не назван по той же причине, что и путь Apple: механики недели 12 в ТЗ нет
    # вовсе (`PROPOSALS.md` §4). Добавлен аддитивно.
    path("auth/telegram/", TelegramSignInView.as_view(), name="auth-telegram"),
    path("me/", MeView.as_view(), name="me"),
]
