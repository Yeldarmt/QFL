"""Сложность соперника (FDR): число 1–5 по месту клуба в таблице сезона.

Считается здесь, а не на клиенте, и это требование самого экрана: соперник показывается в
трёх местах — на карточке места, в строке списка и в панели игрока, — и «одинаковые число и
цвет во всех трёх» держатся на одном источнике, а не на трёх одинаковых расчётах. Пороги
берутся из `FixtureDifficultyLevel`, то есть из БД: администратор двигает границы, и число
меняется вместе с цветом, потому что оба лежат в одной строке справочника (§11).

Клуб, которого нет в таблице, уровня не получает вовсе. Серия стартует раньше, чем таблица
набирается, и «3 по умолчанию» было бы утверждением, которого никто не делал.
"""

from dataclasses import dataclass, field

from apps.standings.models import FixtureDifficultyLevel, Standing


@dataclass(frozen=True)
class DifficultyScale:
    """Шкала, готовая отвечать на единственный вопрос: насколько тяжёл этот соперник."""

    level_by_team: dict[int, int] = field(default_factory=dict)

    def of(self, team_id: int | None) -> int | None:
        """Уровень клуба [team_id]; `None` — места в таблице или шкалы для него нет."""
        return None if team_id is None else self.level_by_team.get(team_id)


def scale_for(tournament_id: int, season: int) -> DifficultyScale:
    """Шкала сезона: два запроса на любое число клубов и туров.

    Пустая шкала возвращается молча в обоих случаях — нет строк таблицы, нет настроенных
    уровней, — и это не отказ: соперник просто показывается без цвета, как и написано в
    критерии приёмки этапа.

    Место, не попавшее ни в один диапазон, уровня не получает: дыру в настройке администратор
    должен увидеть как отсутствие цвета, а не как «средний» уровень, дорисованный за него.
    """
    levels = list(FixtureDifficultyLevel.objects.filter(tournament_id=tournament_id, season=season))
    if not levels:
        return DifficultyScale()

    positions = Standing.objects.filter(tournament_id=tournament_id, season=season).values_list(
        "team_id", "position"
    )

    level_by_team: dict[int, int] = {}
    for team_id, position in positions:
        for level in levels:
            if level.contains(position):
                level_by_team[team_id] = level.level
                break

    return DifficultyScale(level_by_team)
