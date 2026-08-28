"""Таблица и сезонная статистика игроков."""

from django.db import models

from apps.catalog.models import Player, Team, Tournament
from apps.models_base import ExternalIdsModel, TimestampedModel


class Standing(ExternalIdsModel, TimestampedModel):
    """Строка таблицы.

    `zone` хранится кодом, а не цветом: цветовые зоны настраиваются на бэкенде и отдаются
    клиенту через `/config/` (§2.2) — в модели и в клиенте цвета не зашиты.
    """

    tournament = models.ForeignKey(Tournament, on_delete=models.PROTECT, related_name="standings")
    season = models.PositiveSmallIntegerField()
    team = models.ForeignKey(Team, on_delete=models.PROTECT, related_name="standings")

    position = models.PositiveSmallIntegerField()
    position_change = models.SmallIntegerField(null=True, blank=True)
    played = models.PositiveSmallIntegerField(default=0)
    wins = models.PositiveSmallIntegerField(default=0)
    draws = models.PositiveSmallIntegerField(default=0)
    losses = models.PositiveSmallIntegerField(default=0)
    goals_for = models.PositiveSmallIntegerField(default=0)
    goals_against = models.PositiveSmallIntegerField(default=0)
    goal_difference = models.SmallIntegerField(default=0)
    points = models.PositiveSmallIntegerField(default=0)
    # Форма последних пяти матчей строкой вида «WLDWW» (§2.2).
    form = models.CharField(max_length=5, blank=True)
    zone = models.CharField(max_length=32, blank=True)
    total_yellow_cards = models.PositiveSmallIntegerField(default=0)
    total_red_cards = models.PositiveSmallIntegerField(default=0)

    class Meta(ExternalIdsModel.Meta):
        verbose_name = "строка таблицы"
        verbose_name_plural = "таблица"
        ordering = ["tournament", "-season", "position"]
        constraints = [
            models.UniqueConstraint(
                fields=["tournament", "season", "team"], name="standing_unique_team"
            ),
            models.UniqueConstraint(
                fields=["tournament", "season", "position"],
                name="standing_unique_position",
                # Отложенная проверка: при перестановке клубов в таблице позиции
                # обновляются построчно, и промежуточное состояние неизбежно нарушает
                # уникальность (клуб A занимает 2-е место, пока клуб B его ещё не освободил).
                # Проверять надо на коммите транзакции, иначе любая перестановка после тура
                # роняет синхронизацию таблицы.
                deferrable=models.Deferrable.DEFERRED,
            ),
        ]

    def __str__(self) -> str:
        return f"{self.position}. {self.team_id} — {self.points}"


class PlayerSeasonStats(TimestampedModel):
    """Статистика игрока за сезон.

    Источник этапа 0 её не отдаёт (аудит §3: страница игрока содержит только профиль),
    поэтому таблица наполняется агрегацией из `MatchEvent` и `Lineup` — задачей на неделе 2.
    Нужна для выставления цен игроков на старте серии (§4.1) и для карточки игрока (§2.3).
    `external_ids` нет намеренно: это вычисляемая нами сущность, а не сущность источника.
    """

    player = models.ForeignKey(Player, on_delete=models.CASCADE, related_name="season_stats")
    tournament = models.ForeignKey(
        Tournament, on_delete=models.PROTECT, related_name="player_season_stats"
    )
    season = models.PositiveSmallIntegerField()
    team = models.ForeignKey(
        Team, null=True, blank=True, on_delete=models.SET_NULL, related_name="player_season_stats"
    )

    appearances = models.PositiveSmallIntegerField(default=0)
    starts = models.PositiveSmallIntegerField(default=0)
    # Минуты источник не отдаёт напрямую — выводятся из замен (аудит §4, поле 3).
    minutes_played = models.PositiveIntegerField(default=0)
    goals = models.PositiveSmallIntegerField(default=0)
    assists = models.PositiveSmallIntegerField(default=0)
    penalties_scored = models.PositiveSmallIntegerField(default=0)
    yellow_cards = models.PositiveSmallIntegerField(default=0)
    red_cards = models.PositiveSmallIntegerField(default=0)
    clean_sheets = models.PositiveSmallIntegerField(default=0)
    goals_conceded = models.PositiveSmallIntegerField(default=0)
    computed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "статистика игрока за сезон"
        verbose_name_plural = "статистика игроков за сезон"
        constraints = [
            models.UniqueConstraint(
                fields=["player", "tournament", "season"], name="playerseasonstats_unique"
            )
        ]

    def __str__(self) -> str:
        return f"{self.player_id} · сезон {self.season}"
