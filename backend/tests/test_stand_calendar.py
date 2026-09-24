"""Свежесть календаря стенда: сдвиг фикстур к «сейчас» (этап 5 недели 11).

Стенд живёт дольше одного прогона, и дедлайн ближайшего тура обязан быть впереди: иначе дом
фэнтези показывает пустые состояния, а трансферы закрыты. До этой недели дедлайн двигали
руками — дважды за задачу, и оба раза это съедало время проверки.

Проверяется и обратное свойство, ради которого сдвиг не включён по умолчанию: без флага
календарь остаётся ровно таким, каким его записали в фикстуру, — тесты поднимают те же
данные и ждут воспроизводимых дат.
"""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone
from pytest_django.fixtures import SettingsWrapper

from apps.matches.models import Match
from apps.providers.fixtures.loader import load_fixtures
from apps.providers.stand_calendar import DEFAULT_LEAD, shift_delta, shift_details, shift_matches

NOW = datetime(2026, 9, 24, 12, 0, tzinfo=UTC)


def test_nearest_unplayed_match_moves_to_the_lead() -> None:
    """Ближайший несыгранный матч встаёт ровно через заданное время от «сейчас»."""
    matches = load_fixtures().matches
    lead = timedelta(days=3)

    shifted = shift_matches(matches, shift_delta(matches, NOW, lead))

    upcoming = [
        match.kickoff_at
        for match in shifted
        if match.kickoff_at and match.status != Match.Status.FINISHED
    ]
    assert min(upcoming) == NOW + lead


def test_played_matches_stay_in_the_past() -> None:
    """Сыгранное остаётся сыгранным: дельта считается по будущему, прошлое стоит раньше."""
    matches = load_fixtures().matches

    shifted = shift_matches(matches, shift_delta(matches, NOW))

    played = [
        match.kickoff_at
        for match in shifted
        if match.kickoff_at and match.status == Match.Status.FINISHED
    ]
    assert played, "в фикстуре есть сыгранные матчи"
    assert max(played) < NOW


def test_calendar_keeps_its_shape() -> None:
    """Сдвигается ВЕСЬ календарь одной дельтой — расстояния между матчами не меняются."""
    matches = load_fixtures().matches
    delta = shift_delta(matches, NOW)

    shifted = shift_matches(matches, delta)

    for before, after in zip(matches, shifted, strict=True):
        if before.kickoff_at is None:
            assert after.kickoff_at is None
            continue
        assert after.kickoff_at is not None
        assert after.kickoff_at - before.kickoff_at == delta


def test_match_without_kickoff_gets_no_date() -> None:
    """Матчу без назначенного времени стенд времени не придумывает — у источника такие есть."""
    matches = load_fixtures().matches
    undated = replace(matches[0], kickoff_at=None)

    shifted = shift_matches([undated, *matches[1:]], timedelta(days=5))

    assert shifted[0].kickoff_at is None


def test_nothing_to_shift_is_zero_delta() -> None:
    """Несыгранных матчей нет — двигать нечего, и это не отказ."""
    played = [match for match in load_fixtures().matches if match.status == Match.Status.FINISHED]

    assert shift_delta(played, NOW) == timedelta()
    assert shift_matches(played, timedelta()) is played


def test_details_move_with_their_matches() -> None:
    """Протокол несёт свою копию матча, и сыгранные туры загружаются именно через неё."""
    fixtures = load_fixtures()
    delta = timedelta(days=-19)

    shifted = shift_details(fixtures.details, delta)

    match_id, detail = next(iter(fixtures.details.items()))
    before = detail.match.kickoff_at
    assert before is not None
    assert shifted[match_id].match.kickoff_at == before + delta


@pytest.mark.django_db
def test_fresh_seed_puts_the_nearest_round_ahead(settings: SettingsWrapper) -> None:
    """`seed_mock --fresh` оставляет ближайший тур впереди — стенд не протухает за сутки."""
    settings.DEBUG = True
    call_command("seed_mock", fresh=True, lead_days=3)

    upcoming = Match.objects.filter(status=Match.Status.SCHEDULED).order_by("kickoff_at").first()
    assert upcoming is not None
    assert upcoming.kickoff_at is not None
    assert upcoming.kickoff_at > timezone.now()
    # Сыгранное при этом осталось позади: иначе стенд показывал бы матчи, которые уже
    # принесли очки, как будущие.
    played = Match.objects.filter(status=Match.Status.FINISHED).order_by("-kickoff_at").first()
    assert played is not None
    assert played.kickoff_at is not None
    assert played.kickoff_at < timezone.now()


@pytest.mark.django_db
def test_fresh_seed_moves_played_rounds_by_the_same_delta(settings: SettingsWrapper) -> None:
    """Сыгранные туры сдвигаются ВМЕСТЕ с будущими — календарь едет целиком.

    Тест на конкретную ошибку, а не на инвариант вообще: загрузка сыгранного тура идёт через
    ПРОТОКОЛ, который несёт свою копию матча, и первая версия команды брала протоколы из
    сырых фикстур мимо сдвига. Мартовский матч при этом всё равно оставался в прошлом, то
    есть проверка «сыгранное позади» такую ошибку пропускает — расходится именно расстояние
    между прошлым и настоящим.
    """
    settings.DEBUG = True
    call_command("seed_mock", fresh=True, lead_days=3)

    fixtures = {match.external_id: match for match in load_fixtures().matches}
    played_id = next(iter(load_fixtures().details))
    upcoming = Match.objects.filter(status=Match.Status.SCHEDULED).order_by("kickoff_at").first()
    assert upcoming is not None and upcoming.kickoff_at is not None
    expected = fixtures[upcoming.external_ids["mock"]].kickoff_at
    assert expected is not None
    delta = upcoming.kickoff_at - expected

    played = Match.objects.get(external_ids__mock=played_id)
    played_fixture = fixtures[played_id].kickoff_at
    assert played_fixture is not None
    assert played.kickoff_at == played_fixture + delta


@pytest.mark.django_db
def test_seed_without_the_flag_keeps_fixture_dates() -> None:
    """Без флага даты берутся из фикстуры дословно — на этом стоят остальные тесты."""
    call_command("seed_mock")

    first = load_fixtures().matches[0]
    assert first.kickoff_at is not None
    stored = Match.objects.get(external_ids__mock=first.external_id)
    assert stored.kickoff_at == first.kickoff_at


@pytest.mark.django_db
def test_fresh_refuses_outside_debug(settings: SettingsWrapper) -> None:
    """Сдвиг календаря — инструмент стенда: вне разработки он отбирает окно правки состава.

    Проверяется именно ФЛАГ, а не команда: сама загрузка фикстур гарда не имеет намеренно —
    она добавляет, а не переписывает, и на бете `DEBUG` выключен.
    """
    settings.DEBUG = False

    with pytest.raises(CommandError, match="--fresh"):
        call_command("seed_mock", fresh=True)

    call_command("seed_mock")
    assert Match.objects.exists(), "без флага команда работает и при выключенном DEBUG"


def test_default_lead_is_days_not_hours() -> None:
    """Значение по умолчанию — про «стенд живёт дольше прогона», а не «до вечера»."""
    assert timedelta(days=1) <= DEFAULT_LEAD
