"""Критерии приёмки этапа 6 недели 5: ручная корректировка очков с обязательным комментарием.

Экран правит пользователю счёт, и проверяется он поэтому не «сумма сошлась», а по свойствам,
которые обязаны пережить пересчёт: корректировка не исчезает под регулярным тиком, не ломает
идемпотентность §4.3, работает на зафиксированном туре и оставляет след, который нельзя
потерять.

Пересчёт стирает и пишет начисления тура заново каждые пять минут — это и есть та причина,
по которой корректировка сделана отдельной сущностью, а не правкой строки. Здесь эта причина
проверяется прямо: между внесением правки и сверкой итога прогоняется настоящий пересчёт.
"""

from datetime import UTC, datetime
from typing import Any

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db.utils import IntegrityError
from django.test import Client
from django.utils import timezone

from apps.catalog.models import Player, Team
from apps.fantasy.adjustments import active_adjustments
from apps.fantasy.models import (
    FantasyPointsAdjustment,
    FantasyRound,
    FantasyRoundMatch,
    FantasyRoundScore,
    FantasySeries,
    FantasyTeam,
)
from apps.fantasy.recalculation import apply_adjustments, recalculate_round
from apps.matches.models import Match, MatchEvent
from tests.conftest import Squad

ADD_URL = "/admin/fantasy/fantasypointsadjustment/add/"
LIST_URL = "/admin/fantasy/fantasypointsadjustment/"


@pytest.fixture
def staff() -> Any:
    """Администратор, от чьего имени вносится правка: автор берётся из сессии, не из формы."""
    return get_user_model().objects.create_user(
        username="admin", password="x", is_staff=True, is_superuser=True
    )


@pytest.fixture
def admin_client(staff: Any) -> Client:
    client = Client()
    client.force_login(staff)
    return client


@pytest.fixture
def scored_team(
    match: Match,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> FantasyTeam:
    """Команда с одним забитым голом в туре — четыре очка расчётных, до всяких правок."""
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    scorer = squad.add(home_team, Player.Position.FORWARD)
    MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=scorer,
        event_type=MatchEvent.EventType.GOAL,
        minute=30,
    )
    team: FantasyTeam = fantasy_team_factory(fantasy_round, (scorer,))
    recalculate_round(fantasy_round)
    return team


def adjust(
    team: FantasyTeam,
    fantasy_round: FantasyRound,
    author: Any,
    *,
    delta: int,
    comment: str = "Ошибка протокола: гол записан не тому игроку.",
) -> FantasyPointsAdjustment:
    adjustment = FantasyPointsAdjustment.objects.create(
        team=team, round=fantasy_round, delta=delta, comment=comment, author=author
    )
    apply_adjustments(fantasy_round)
    return adjustment


def total_of(team: FantasyTeam, fantasy_round: FantasyRound) -> int:
    return FantasyRoundScore.objects.get(team=team, round=fantasy_round).total


@pytest.mark.django_db
def test_empty_comment_is_not_saved(
    scored_team: FantasyTeam, fantasy_round: FantasyRound, staff: Any
) -> None:
    """Критерий приёмки: комментарий обязателен, пустой не сохраняется.

    Проверяются оба рубежа. Форма (`clean`) — тот, что видит человек: он должен получить
    внятную ошибку, а не 500. Констрейнт — тот, что переживает код в обход формы: правка,
    внесённая скриптом без причины, неотличима от произвола ровно так же.
    """
    blank = FantasyPointsAdjustment(
        team=scored_team, round=fantasy_round, delta=-3, comment="   ", author=staff
    )
    with pytest.raises(ValidationError) as form_error:
        blank.full_clean()
    assert "comment" in form_error.value.message_dict

    with pytest.raises(IntegrityError):
        FantasyPointsAdjustment.objects.create(
            team=scored_team, round=fantasy_round, delta=-3, comment="", author=staff
        )


@pytest.mark.django_db
def test_zero_delta_and_foreign_series_are_refused(
    scored_team: FantasyTeam, fantasy_round: FantasyRound, staff: Any, tournament: Any
) -> None:
    """Ноль ничего не меняет, а тур чужой серии менял бы не то, что показано в форме."""
    zero = FantasyPointsAdjustment(
        team=scored_team, round=fantasy_round, delta=0, comment="повод", author=staff
    )
    with pytest.raises(ValidationError) as error:
        zero.full_clean()
    assert "delta" in error.value.message_dict

    other_series = FantasySeries.objects.create(
        tournament=tournament,
        season=2027,
        start_round=1,
        end_round=5,
        budget=100,
        name_kk="Басқа",
        name_ru="Другая",
        name_en="Other",
    )
    other_round = FantasyRound.objects.create(
        series=other_series, round=1, deadline_at=datetime(2027, 3, 1, 12, 0, tzinfo=UTC)
    )
    foreign = FantasyPointsAdjustment(
        team=scored_team, round=other_round, delta=-3, comment="повод", author=staff
    )
    with pytest.raises(ValidationError) as foreign_error:
        foreign.full_clean()
    assert "round" in foreign_error.value.message_dict


@pytest.mark.django_db
def test_adjustment_survives_the_regular_recalculation(
    scored_team: FantasyTeam, fantasy_round: FantasyRound, staff: Any
) -> None:
    """Критерий приёмки: после регулярного пересчёта корректировка сохранилась и учтена.

    Это главный тест этапа. Наивная правка строки начисления прошла бы всё остальное и
    провалилась бы ровно здесь — через пять минут, молча, уже на живых данных.
    """
    computed = total_of(scored_team, fantasy_round)
    adjust(scored_team, fantasy_round, staff, delta=-3)
    assert total_of(scored_team, fantasy_round) == computed - 3

    recalculate_round(fantasy_round)

    assert FantasyPointsAdjustment.objects.filter(round=fantasy_round).count() == 1
    score = FantasyRoundScore.objects.get(team=scored_team, round=fantasy_round)
    assert score.adjustment == -3
    assert score.total == computed - 3


@pytest.mark.django_db
def test_three_runs_with_an_adjustment_change_nothing(
    scored_team: FantasyTeam, fantasy_round: FantasyRound, staff: Any
) -> None:
    """Критерий приёмки: пересчёт трижды подряд — итог с корректировкой не изменился.

    Свойство §4.3, ради которого корректировка вообще сделана данными пересчёта, а не его
    результатом: сколько раз ни запусти, он складывает ту же сумму поверх тех же начислений.
    """
    adjust(scored_team, fantasy_round, staff, delta=7)
    first = recalculate_round(fantasy_round)
    expected = total_of(scored_team, fantasy_round)

    for _ in range(2):
        again = recalculate_round(fantasy_round)
        assert again.entries == first.entries
        assert again.changed == {}
        assert total_of(scored_team, fantasy_round) == expected


@pytest.mark.django_db
def test_adjustment_applies_to_a_finalized_round(
    scored_team: FantasyTeam, fantasy_round: FantasyRound, staff: Any
) -> None:
    """Зафиксированный тур — главный случай правки, и он обязан работать.

    Спор разбирают через сутки после `final`, а пересчёт зафиксированный тур не трогает
    вовсе. Узкий путь применения при этом не имеет права переписать начисления: `final`
    защищает их от позднего ответа источника, и эта защита остаётся на месте.
    """
    FantasyRound.objects.filter(pk=fantasy_round.pk).update(status=FantasyRound.Status.FINAL)
    fantasy_round.refresh_from_db()
    computed = total_of(scored_team, fantasy_round)
    entries_before = list(
        fantasy_round.points_entries.order_by("pk").values_list("player_id", "rule_code", "points")
    )

    adjust(scored_team, fantasy_round, staff, delta=-4)

    assert total_of(scored_team, fantasy_round) == computed - 4
    assert recalculate_round(fantasy_round).skipped is True
    assert total_of(scored_team, fantasy_round) == computed - 4
    assert (
        list(
            fantasy_round.points_entries.order_by("pk").values_list(
                "player_id", "rule_code", "points"
            )
        )
        == entries_before
    )


@pytest.mark.django_db
def test_cancelled_adjustment_returns_the_total_and_keeps_the_log(
    scored_team: FantasyTeam, fantasy_round: FantasyRound, staff: Any
) -> None:
    """Критерий приёмки: отмена возвращает итог к расчётному, а запись в логе остаётся."""
    computed = total_of(scored_team, fantasy_round)
    adjustment = adjust(scored_team, fantasy_round, staff, delta=-3)

    adjustment.cancelled_at = timezone.now()
    adjustment.cancelled_by = staff
    adjustment.save(update_fields=["cancelled_at", "cancelled_by", "updated_at"])
    apply_adjustments(fantasy_round)

    assert total_of(scored_team, fantasy_round) == computed
    assert active_adjustments(fantasy_round) == {}
    survivor = FantasyPointsAdjustment.objects.get(pk=adjustment.pk)
    assert survivor.is_cancelled
    assert survivor.delta == -3
    assert survivor.cancelled_by == staff
    # И регулярный пересчёт отменённую обратно не поднимает.
    recalculate_round(fantasy_round)
    assert total_of(scored_team, fantasy_round) == computed


@pytest.mark.django_db
def test_adjustment_moves_the_rank_of_everyone_around(
    match: Match,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    away_team: Team,
    fantasy_team_factory: Any,
    staff: Any,
) -> None:
    """Корректировка одной команде двигает место в туре и у тех, кто стоял рядом с ней."""
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    scorer = squad.add(home_team, Player.Position.FORWARD)
    keeper = squad.add(away_team, Player.Position.GOALKEEPER)
    MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=scorer,
        event_type=MatchEvent.EventType.GOAL,
        minute=30,
    )
    leader = fantasy_team_factory(fantasy_round, (scorer,))
    chaser = fantasy_team_factory(fantasy_round, (keeper,))
    recalculate_round(fantasy_round)
    assert FantasyRoundScore.objects.get(team=leader, round=fantasy_round).rank == 1

    adjust(leader, fantasy_round, staff, delta=-10, comment="Гол отдан другому игроку.")

    assert FantasyRoundScore.objects.get(team=chaser, round=fantasy_round).rank == 1
    assert FantasyRoundScore.objects.get(team=leader, round=fantasy_round).rank == 2


@pytest.mark.django_db
def test_a_team_without_a_squad_still_gets_its_adjustment(
    series: FantasySeries, fantasy_round: FantasyRound, staff: Any
) -> None:
    """Команда без состава в туре: строки итога у неё нет, а правка ей уже внесена.

    Без отдельной ветки корректировка тут пропала бы молча — то есть отказала бы ровно в том
    случае, ради которого экран и делается.
    """
    team = FantasyTeam.objects.create(
        user=get_user_model().objects.create_user(username="latecomer", password="x"),
        series=series,
        name="Кешіккен",
    )
    assert not FantasyRoundScore.objects.filter(team=team, round=fantasy_round).exists()

    adjust(team, fantasy_round, staff, delta=5, comment="Компенсация за сбой заявки.")

    assert total_of(team, fantasy_round) == 5
    recalculate_round(fantasy_round)
    assert total_of(team, fantasy_round) == 5


@pytest.mark.django_db
def test_cancelling_the_only_adjustment_of_a_squadless_team_removes_the_row(
    series: FantasySeries, fantasy_round: FantasyRound, staff: Any
) -> None:
    """Отмена последней корректировки у команды без состава убирает и строку итога.

    Строка была заведена самой корректировкой: играть команде в этом туре нечем, начислений
    нет, штрафа нет. Отменили — оснований у строки не осталось, и она обязана исчезнуть, а не
    остаться нулём. Разница видна пользователю прямо: `total: null` означает «в туре не
    играл», `total: 0` — «сыграл и не набрал», и второе было бы ложью.

    На незафиксированном туре такую строку убрал бы следующий полный пересчёт. На
    зафиксированном — некому: `recalculate_round` его не трогает вовсе, поэтому ноль остался
    бы навсегда. Тур здесь `final` именно поэтому.
    """
    FantasyRound.objects.filter(pk=fantasy_round.pk).update(status=FantasyRound.Status.FINAL)
    fantasy_round.refresh_from_db()
    team = FantasyTeam.objects.create(
        user=get_user_model().objects.create_user(username="latecomer", password="x"),
        series=series,
        name="Кешіккен",
    )
    adjustment = adjust(team, fantasy_round, staff, delta=5, comment="Компенсация за сбой.")
    assert total_of(team, fantasy_round) == 5

    adjustment.cancelled_at = timezone.now()
    adjustment.cancelled_by = staff
    adjustment.save(update_fields=["cancelled_at", "cancelled_by", "updated_at"])
    apply_adjustments(fantasy_round)

    assert not FantasyRoundScore.objects.filter(team=team, round=fantasy_round).exists()


@pytest.mark.django_db
def test_cancelling_does_not_erase_a_row_that_stands_on_its_own(
    scored_team: FantasyTeam, fantasy_round: FantasyRound, staff: Any
) -> None:
    """Обратная сторона: строка команды, которая играла, отмену переживает.

    Тест парный к предыдущему и нужен ровно затем, чтобы уборка не оказалась слишком жадной:
    «сыграл и набрал ноль» — не то же самое, что «в туре не играл», и начисления держат
    строку сами, без всякой корректировки.
    """
    computed = total_of(scored_team, fantasy_round)
    adjustment = adjust(scored_team, fantasy_round, staff, delta=-computed)
    assert total_of(scored_team, fantasy_round) == 0

    adjustment.cancelled_at = timezone.now()
    adjustment.cancelled_by = staff
    adjustment.save(update_fields=["cancelled_at", "cancelled_by", "updated_at"])
    apply_adjustments(fantasy_round)

    assert total_of(scored_team, fantasy_round) == computed


@pytest.mark.django_db
def test_several_adjustments_add_up(
    scored_team: FantasyTeam, fantasy_round: FantasyRound, staff: Any
) -> None:
    """Спор разбирают по частям: у команды за тур может быть несколько правок, идёт сумма."""
    computed = total_of(scored_team, fantasy_round)
    adjust(scored_team, fantasy_round, staff, delta=-3, comment="Снят гол.")
    adjust(scored_team, fantasy_round, staff, delta=1, comment="Возвращён ассист.")

    assert active_adjustments(fantasy_round) == {scored_team.pk: -2}
    assert total_of(scored_team, fantasy_round) == computed - 2


@pytest.mark.django_db
def test_applying_twice_changes_nothing_the_second_time(
    scored_team: FantasyTeam, fantasy_round: FantasyRound, staff: Any
) -> None:
    """Узкий путь тоже идемпотентен, и это не следствие свойства полного пересчёта.

    Итог здесь правится разностью (`total − прежняя сумма + новая`), а такая арифметика
    ошибается именно повтором: второй проход, не заметивший, что сумма уже учтена, удвоил бы
    правку. Отдельный тест нужен потому, что критерий «три прогона подряд» проверяет
    `recalculate_round`, а на зафиксированном туре работает не он.
    """
    computed = total_of(scored_team, fantasy_round)
    FantasyPointsAdjustment.objects.create(
        team=scored_team, round=fantasy_round, delta=-3, comment="Снят гол.", author=staff
    )

    first = apply_adjustments(fantasy_round)
    assert first == {scored_team.pk: -3}
    assert total_of(scored_team, fantasy_round) == computed - 3

    # Второй и третий проход не меняют ни итога, ни того, что путь сообщает наверх: пустой
    # `changed` — это то, по чему неделя 7 решит не слать корректирующий пуш повторно.
    for _ in range(2):
        assert apply_adjustments(fantasy_round) == {}
        assert total_of(scored_team, fantasy_round) == computed - 3


@pytest.mark.django_db
def test_admin_takes_the_author_from_the_session_and_logs_everything(
    admin_client: Client, scored_team: FantasyTeam, fantasy_round: FantasyRound, staff: Any
) -> None:
    """Критерий приёмки: в логе видны автор, время, тур, команда, дельта и комментарий.

    Автор не спрашивается формой намеренно: поле, которое можно заполнить руками, в логе не
    стоит ничего. Здесь же проверяется, что итог применяется сразу на сохранении, а не ждёт
    регулярного тика — зафиксированный тур его и не дождался бы.
    """
    computed = total_of(scored_team, fantasy_round)
    response = admin_client.post(
        ADD_URL,
        {
            "round": fantasy_round.pk,
            "team": scored_team.pk,
            "delta": "-3",
            "comment": "Гол отменён судейским комитетом после апелляции.",
        },
    )

    assert response.status_code == 302, response.content
    logged = FantasyPointsAdjustment.objects.get()
    assert logged.author == staff
    assert logged.round == fantasy_round
    assert logged.team == scored_team
    assert logged.delta == -3
    assert logged.comment.startswith("Гол отменён")
    assert logged.created_at is not None
    assert total_of(scored_team, fantasy_round) == computed - 3


@pytest.mark.django_db
def test_admin_form_refuses_an_empty_comment(
    admin_client: Client, scored_team: FantasyTeam, fantasy_round: FantasyRound
) -> None:
    """Пустой комментарий не сохраняется и не роняет форму: человек видит, что заполнить."""
    response = admin_client.post(
        ADD_URL,
        {"round": fantasy_round.pk, "team": scored_team.pk, "delta": "-3", "comment": ""},
    )

    assert response.status_code == 200
    assert not FantasyPointsAdjustment.objects.exists()


@pytest.mark.django_db
def test_admin_cancels_without_erasing(
    admin_client: Client, scored_team: FantasyTeam, fantasy_round: FantasyRound, staff: Any
) -> None:
    """Отмена действием: итог вернулся, строка осталась, отменивший записан."""
    computed = total_of(scored_team, fantasy_round)
    adjustment = adjust(scored_team, fantasy_round, staff, delta=-3)

    response = admin_client.post(
        LIST_URL,
        {"action": "cancel_adjustments", "_selected_action": [str(adjustment.pk)]},
        follow=True,
    )

    assert response.status_code == 200
    adjustment.refresh_from_db()
    assert adjustment.cancelled_by == staff
    assert total_of(scored_team, fantasy_round) == computed


@pytest.mark.django_db
def test_admin_forbids_editing_and_deleting_the_log(
    admin_client: Client, scored_team: FantasyTeam, fantasy_round: FantasyRound, staff: Any
) -> None:
    """Лог неизменяем: строку можно открыть и прочитать, но не переписать и не удалить.

    Форма открывается (Django показывает её в режиме чтения), и это правильно: разбирающий
    спор должен видеть, что именно было внесено. Отказывает именно сохранение — иначе
    «−3, ошибка протокола» через месяц стало бы «+3, уточнение» без следа.
    """
    adjustment = adjust(scored_team, fantasy_round, staff, delta=-3)
    base = f"/admin/fantasy/fantasypointsadjustment/{adjustment.pk}/"

    assert admin_client.get(f"{base}change/").status_code == 200
    admin_client.post(
        f"{base}change/",
        {
            "round": fantasy_round.pk,
            "team": scored_team.pk,
            "delta": "99",
            "comment": "Переписано задним числом.",
        },
    )
    assert admin_client.post(f"{base}delete/").status_code == 403

    adjustment.refresh_from_db()
    assert adjustment.delta == -3
    assert adjustment.comment.startswith("Ошибка протокола")


@pytest.mark.django_db
def test_recalculation_query_budget_holds_with_adjustments(
    scored_team: FantasyTeam,
    fantasy_round: FantasyRound,
    staff: Any,
    django_assert_max_num_queries: Any,
) -> None:
    """Сумма корректировок стоит один агрегат на тур, а не запрос на команду.

    Регулярный пересчёт ходит по всем незафиксированным турам раз в пять минут, и цена,
    растущая по числу команд, упёрлась бы в тысячи запросов на тик. Корректировки в потолок
    по-прежнему не добавляют ничего: замер показал одно и то же число с ними и без них —
    агрегат занял ровно ту единицу запаса, что оставалась в бюджете этапа 5.

    Само число выросло с 24 до 26 на этапе 3 недели 8 — очки игрока за тур пишутся удалением
    и одной групповой вставкой, оба запроса на тур.
    """
    adjust(scored_team, fantasy_round, staff, delta=-3)
    with django_assert_max_num_queries(26):
        recalculate_round(fantasy_round)


@pytest.mark.django_db
def test_cancelling_needs_a_right_and_not_just_access_to_the_screen(
    scored_team: FantasyTeam, fantasy_round: FantasyRound, staff: Any
) -> None:
    """Отмена — действие с правом, а не кнопка для всякого, кто открыл список.

    Действие админки без объявленного права не фильтруется вовсе, а список открывает уже
    право «просматривать». Роли «только смотреть лог корректировок» в проекте пока нет, и
    именно поэтому проверка ставится сейчас: появившись, такая роль иначе получила бы
    возможность переписывать итоги туров — то есть ровно то, ради лога чего экран и заведён.
    """
    computed = total_of(scored_team, fantasy_round)
    adjustment = adjust(scored_team, fantasy_round, staff, delta=-3)
    watcher = get_user_model().objects.create_user(username="watcher", password="x", is_staff=True)
    watcher.user_permissions.add(
        Permission.objects.get(
            codename="view_fantasypointsadjustment",
            content_type=ContentType.objects.get_for_model(FantasyPointsAdjustment),
        )
    )
    client = Client()
    client.force_login(watcher)

    assert client.get(LIST_URL).status_code == 200

    client.post(
        LIST_URL,
        {"action": "cancel_adjustments", "_selected_action": [str(adjustment.pk)]},
        follow=True,
    )

    adjustment.refresh_from_db()
    assert adjustment.cancelled_at is None
    assert total_of(scored_team, fantasy_round) == computed - 3
