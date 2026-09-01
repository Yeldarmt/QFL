"""Каждый путь `/api/v1/`, требующий аккаунта, отвечает анониму 401 в общем конверте.

Свой тест на 401 есть у каждого эндпоинта недели 5, но все они перечисляют пути руками:
путь, добавленный без такого теста, не будет замечен ничем. Этот тест идёт от карты URL,
а не от списка — то есть проверяет и то, что появится после этой недели. Проверяется
именно код ответа и машинный код в теле: клиент недели 6 по нему решает, показывать ли
экран входа, и молчаливое 403 или 500 здесь означало бы пользователя, застрявшего в
приложении без объяснения.
"""

import re
from collections.abc import Iterator, Sequence

import pytest
from django.test import Client
from django.urls import URLPattern, URLResolver, get_resolver
from rest_framework.permissions import IsAuthenticated

# Пути с параметрами вызываются с единицей: до поиска объекта дело не доходит — DRF
# проверяет права в `initial()`, то есть раньше, чем обработчик вообще выбран.
_PARAMETER = re.compile(r"<[^>]+>")


def _routes(
    patterns: Sequence[URLPattern | URLResolver], prefix: str = ""
) -> Iterator[tuple[str, type]]:
    """Все вьюхи под данным префиксом вместе с их путём, включая вложенные include."""
    for entry in patterns:
        if isinstance(entry, URLResolver):
            yield from _routes(entry.url_patterns, prefix + str(entry.pattern))
        elif isinstance(entry, URLPattern):
            view = getattr(entry.callback, "cls", None)
            if view is not None:
                yield prefix + str(entry.pattern), view


def _authenticated_paths() -> list[str]:
    routes = _routes(get_resolver().url_patterns)
    return sorted(
        {
            "/" + _PARAMETER.sub("1", path)
            for path, view in routes
            if path.startswith("api/v1/")
            and IsAuthenticated in getattr(view, "permission_classes", ())
        }
    )


def test_the_map_of_authenticated_paths_is_not_empty() -> None:
    """Страховка самого теста: сломанный обход дерева URL иначе выглядел бы как успех."""
    paths = _authenticated_paths()
    assert "/api/v1/me/" in paths
    assert len([path for path in paths if path.startswith("/api/v1/fantasy/")]) >= 6


@pytest.mark.django_db
@pytest.mark.parametrize("path", _authenticated_paths())
def test_authenticated_path_answers_anonymous_with_401(path: str) -> None:
    response = Client().get(path)

    assert response.status_code == 401, path
    assert response.json()["code"] == "not_authenticated", path
