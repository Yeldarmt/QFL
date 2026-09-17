"""Доля команд, держащих игрока, — подсказка витрины выбора (§4.1, §6.3).

Отдельный модуль, а не метод вьюхи (§11). Считается ПАЧКОЙ по всей серии: запрос на игрока
превратил бы прайс-лист из сотен строк в сотни запросов.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from django.db.models import Count, F, OuterRef, Subquery

from apps.fantasy.models import FantasySeries, FantasySquad


@dataclass(frozen=True)
class SeriesOwnership:
    """Кто кем держим в серии: число команд на игрока и общее число собравшихся команд."""

    #: Сколько команд должно собрать состав, прежде чем доля вообще публикуется.
    #:
    #: Десять — не круглое число ради красоты, а цена раскрытия. Порог не делает
    #: восстановление чужого состава невозможным: коалиция из `MIN_TEAMS - 1` команд
    #: по-прежнему вычитает себя из счётчиков и изолирует оставшуюся. Он делает это дорогим —
    #: девять аккаунтов, каждый со своим номером телефона и своим SMS (§6.3), — тогда как до
    #: порога хватало одного анонимного запроса. Ниже десяти доля и как подсказка не работает:
    #: шаг в 10 % между соседними значениями говорит о лиге больше, чем о игроке.
    MIN_TEAMS: ClassVar[int] = 10

    teams_total: int
    holders: dict[int, int]

    def share(self, player_id: int) -> float | None:
        """Доля в процентах или `None`, пока серия слишком мала, чтобы её публиковать.

        `None`, а не ноль: доля не определена, а «0 %» читалось бы как «его никто не выбрал» —
        утверждение о выборе, которого никто не делал.

        Ниже `MIN_TEAMS` доли нет вовсе, и это не осторожность, а тот же инвариант, который
        `RoundPointsView` держит явным `403 squad_hidden`: чужой состав виден только после
        дедлайна. Прайс-лист открыт анонимному клиенту, и при одной собравшейся команде доля
        обходила инвариант агрегатом — ровно пятнадцать игроков получали 100 %, и это и был её
        состав, опубликованный до дедлайна.
        """
        if self.teams_total < self.MIN_TEAMS:
            return None
        return round(100 * self.holders.get(player_id, 0) / self.teams_total, 1)


def ownership(series: FantasySeries) -> SeriesOwnership:
    """Доля владения по последнему известному составу каждой команды.

    Считается НЕ по строкам текущего тура, и это решение по факту кода: `lineup.carry_over_squads`
    переносит составы в момент ЗАМОРОЗКИ тура, а не при его открытии. До дедлайна строки
    текущего тура есть только у тех, кто заходил в приложение руками, — доля по ним показала бы
    единицы процентов у каждого игрока лиги ровно тогда, когда пользователь собирает состав и
    смотрит на неё.

    Знаменатель — команды, у которых состав вообще есть (решение kickoff этапа 4 недели 8):
    зарегистрировавшийся и не собравший команду размывал бы долю, ничего не выбрав.

    Не хранится и не кешируется: это один `GROUP BY`, а хранение потребовало бы инвалидации
    на каждую правку состава — цену выше самой работы (в отличие от очков игрока, где
    хранение выиграло у обхода всех матчей тура, см. `players.points_by_player`).
    """
    last_round = (
        FantasySquad.objects.filter(team_id=OuterRef("team_id"), round__series=series)
        .order_by("-round__deadline_at", "-round__round")
        .values("round_id")[:1]
    )
    rows = (
        FantasySquad.objects.filter(round__series=series)
        .annotate(last_round_id=Subquery(last_round))
        .filter(round_id=F("last_round_id"))
        # Порядок по умолчанию (`FantasySquad.Meta.ordering`) утащил бы свои поля в GROUP BY
        # и разбил бы счётчик на строки вместо игроков.
        .order_by()
    )
    # `Count` без `distinct`: пара «команда + тур + игрок» уникальна констрейнтом
    # `fantasysquad_unique_player`, и один тур на команду отобран выше.
    holders = {
        row["player_id"]: row["teams"]
        for row in rows.values("player_id").annotate(teams=Count("team_id"))
    }
    return SeriesOwnership(teams_total=rows.values("team_id").distinct().count(), holders=holders)
