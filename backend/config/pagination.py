"""Курсорная пагинация проекта (§6.3).

DRF по умолчанию сортирует курсор по полю `created`, которого в моделях нет — у нас
`created_at` (`apps/models_base.py`). Без явной сортировки любой список падал с
`FieldError`; настройка недели 1 не проявляла этого, потому что эндпоинтов ещё не было.

Курсор требует устойчивого порядка, поэтому в сортировку всегда входит `pk`: без него
записи с одинаковым значением поля могут повторяться или пропадать между страницами.
"""

from rest_framework.pagination import CursorPagination


class CreatedAtCursorPagination(CursorPagination):
    """Дефолт: свежие записи первыми."""

    ordering = ("-created_at", "-pk")
    page_size = 20


class KickoffCursorPagination(CursorPagination):
    """Матчи листаются по календарю, а не по времени записи в базу."""

    ordering = ("kickoff_at", "pk")
    page_size = 20
