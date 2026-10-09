"""Ручной якорь сверки фэнтези-очков в CI: каждый тур с ручной таблицей на фикстуре чистого стенда.

`scripts/verify_fantasy_round.py` держит нижнее звено цепочки «руки → независимый счёт →
движок» — очки одного матча тура, посчитанные руками (`HAND_ANCHORS`). До этого теста оно
проверялось только запуском скрипта руками, и разъехавшиеся таблицы прожили незамеченными
до W13: позиции в них были взяты с локальной базы, а не с фикстуры.

Здесь гоняется весь `verify()`, а не одна ручная таблица: на той же фикстуре он заодно
сверяет движок, тройной пересчёт и отмену гола по VAR, а стоит это несколько секунд на тур.
Транзакцию откатывает сам тест (pytest-django), поэтому `main()` с его самопроверкой отката
здесь не нужен.
"""

from decimal import Decimal

import pytest
from django.core.management import call_command

from apps.fantasy.models import FantasySeries
from apps.matches.models import Match
from scripts.verify_fantasy_round import ASIDE_SEASON_SHIFT, HAND_ANCHORS, Report, verify

SEASON = 2026
# Каждый тур с ручной таблицей: якорь без матча в фикстуре здесь сразу краснеет.
ANCHOR_ROUNDS = sorted(HAND_ANCHORS)


def _verify(round_number: int) -> Report:
    call_command("seed_mock")
    report = Report(round_number=round_number)
    verify(SEASON, round_number, report)
    return report


@pytest.mark.django_db
@pytest.mark.parametrize("round_number", ANCHOR_ROUNDS)
def test_hand_anchor_matches_fixture(round_number: int) -> None:
    report = _verify(round_number)

    assert report.hand_players > 0
    assert report.diffs == []


@pytest.mark.django_db
def test_round_already_opening_a_series_is_verified() -> None:
    """Стенд повтора: серия начинается с тура 1, и сверка не падает на её уникальном старте."""
    call_command("seed_mock")
    match = Match.objects.filter(season=SEASON, round=1).select_related("tournament").first()
    assert match is not None
    stand = FantasySeries.objects.create(
        tournament=match.tournament,
        name_kk="Стенд",
        name_ru="Стенд",
        name_en="Stand",
        season=SEASON,
        start_round=1,
        end_round=2,
        budget=Decimal("100.0"),
        status=FantasySeries.Status.ACTIVE,
    )
    report = Report(round_number=1)

    verify(SEASON, 1, report)

    assert report.diffs == []
    stand.refresh_from_db()
    assert stand.season == SEASON + ASIDE_SEASON_SHIFT  # на время сверки; вернёт откат транзакции


@pytest.mark.django_db
def test_distorted_hand_number_is_caught(monkeypatch: pytest.MonkeyPatch) -> None:
    """Зелёный тест выше ничего не доказывает, если искажённая таблица тоже проходит."""
    match, hand_points = HAND_ANCHORS[1]
    name, awards = next((name, awards) for name, awards in hand_points.items() if awards)
    rule, value = next(iter(awards.items()))
    distorted = {**hand_points, name: {**awards, rule: value + 1}}
    monkeypatch.setitem(HAND_ANCHORS, 1, (match, distorted))

    report = _verify(1)

    assert [diff.where for diff in report.diffs] == [f"ручной расчёт: {name}"]
