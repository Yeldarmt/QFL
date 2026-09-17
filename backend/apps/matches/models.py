"""Матчи: сам матч, составы, события.

`MatchStat` (пер-матчевая статистика: удары, владение, угловые) сознательно отсутствует —
источник этапа 0 её не отдаёт вообще (аудит §4), таблица без данных и без потребителя
не создаётся. Появится вместе с `SotaProvider`.
"""

from django.db import models

from apps.catalog.models import Player, Stadium, Team, Tournament
from apps.models_base import ExternalIdsModel, TimestampedModel


class Match(ExternalIdsModel, TimestampedModel):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Не начался"
        LIVE = "live", "Идёт"
        HALFTIME = "halftime", "Перерыв"
        FINISHED = "finished", "Завершён"
        POSTPONED = "postponed", "Перенесён"
        TECHNICAL_DEFEAT = "technical_defeat", "Техническое поражение"

    # Что считается «матч идёт» — одно определение на проект. Раньше их было три
    # (свойство модели, вьюха `/matches/live/`, выборка `sync_live_matches`), и новая
    # live-фаза у источника дала бы `is_live: true` в API при матче, который синхронизация
    # не забирает: счёт замёрз бы молча (whole-branch dedup-pass W2).
    LIVE_STATUSES = (Status.LIVE, Status.HALFTIME)

    tournament = models.ForeignKey(Tournament, on_delete=models.PROTECT, related_name="matches")
    season = models.PositiveSmallIntegerField()
    round = models.PositiveSmallIntegerField()
    stage_name = models.CharField(max_length=64, blank=True)

    home_team = models.ForeignKey(Team, on_delete=models.PROTECT, related_name="home_matches")
    away_team = models.ForeignKey(Team, on_delete=models.PROTECT, related_name="away_matches")

    kickoff_at = models.DateTimeField(null=True, blank=True, db_index=True)
    # Источник помечает часть календаря предварительным: время матча ещё не назначено.
    is_schedule_tentative = models.BooleanField(default=False)

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SCHEDULED)
    minute = models.PositiveSmallIntegerField(null=True, blank=True)
    half = models.PositiveSmallIntegerField(null=True, blank=True)
    # Фаза live отдаётся источником отдельной строкой и не сводится к статусу однозначно.
    live_phase = models.CharField(max_length=32, blank=True)

    home_score = models.PositiveSmallIntegerField(null=True, blank=True)
    away_score = models.PositiveSmallIntegerField(null=True, blank=True)
    home_penalty_score = models.PositiveSmallIntegerField(null=True, blank=True)
    away_penalty_score = models.PositiveSmallIntegerField(null=True, blank=True)

    stadium = models.ForeignKey(
        Stadium, null=True, blank=True, on_delete=models.SET_NULL, related_name="matches"
    )
    # Посещаемость — публичная метрика лиги, показывается на экране матча (§3.5).
    attendance = models.PositiveIntegerField(null=True, blank=True)
    referee = models.CharField(max_length=200, blank=True)
    ticket_url = models.URLField(blank=True)
    is_free_entry = models.BooleanField(default=False)
    # Ссылка на официальный протокол — инструмент ручной сверки начислений (§4.3):
    # при спорном начислении должно быть куда посмотреть глазами. Сам файл не храним.
    protocol_url = models.URLField(blank=True)

    # Схема и тренер относятся к паре «матч + команда», отдельной модели под них не вводим.
    home_formation = models.CharField(max_length=16, blank=True)
    away_formation = models.CharField(max_length=16, blank=True)
    home_coach = models.CharField(max_length=200, blank=True)
    away_coach = models.CharField(max_length=200, blank=True)
    home_kit_color = models.CharField(max_length=7, blank=True)
    away_kit_color = models.CharField(max_length=7, blank=True)

    class Meta(ExternalIdsModel.Meta):
        verbose_name = "матч"
        verbose_name_plural = "матчи"
        indexes = [
            *ExternalIdsModel.Meta.indexes,
            models.Index(fields=["tournament", "season", "round"]),
            models.Index(fields=["status"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["tournament", "season", "round", "home_team", "away_team"],
                name="match_unique_pairing",
            ),
            models.CheckConstraint(
                condition=~models.Q(home_team=models.F("away_team")),
                name="match_teams_differ",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.home_team_id} — {self.away_team_id} (тур {self.round})"

    @property
    def is_live(self) -> bool:
        return self.status in self.LIVE_STATUSES


class Lineup(TimestampedModel):
    """Заявка игрока на матч: старт или скамейка.

    Ключевая роль для фэнтези: именно состав позволяет разрешить событие в игрока по паре
    (клуб, номер), когда источник не отдал `player_id` — а он не отдаёт его в 22% событий
    (аудит §5). Поэтому ingest грузит состав до событий.
    """

    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name="lineups")
    team = models.ForeignKey(Team, on_delete=models.PROTECT, related_name="lineups")
    player = models.ForeignKey(Player, on_delete=models.PROTECT, related_name="lineups")
    jersey_number = models.PositiveSmallIntegerField()
    position = models.CharField(max_length=3, choices=Player.Position.choices)
    field_position = models.CharField(max_length=8, blank=True)
    is_starter = models.BooleanField()
    is_captain = models.BooleanField(default=False)

    class Meta:
        verbose_name = "заявка на матч"
        verbose_name_plural = "заявки на матч"
        constraints = [
            models.UniqueConstraint(fields=["match", "player"], name="lineup_unique_player"),
            models.UniqueConstraint(
                fields=["match", "team", "jersey_number"], name="lineup_unique_number"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.player_id} в матче {self.match_id}"


class MatchEvent(TimestampedModel):
    """Событие матча — единица, на которой стоит начисление фэнтези-очков (§4.3).

    `player` обязателен: источник оставляет `player_id` пустым в 22% событий, а в Postgres
    `NULL != NULL`, поэтому на незаполненном игроке дедуп-констрейнт не задержал бы дубликаты
    и идемпотентность пересчёта сломалась бы молча. Резолв по (клуб, номер) выполняется
    в `ingest/mappers.py` до сохранения; неразрешённое событие не сохраняется.

    Сырые `source_player_number` / `source_player_name` и та же пара для ассистента
    хранятся для разбора спорных начислений: пользователь должен видеть, за что именно
    начислено (§4.3).
    """

    class EventType(models.TextChoices):
        GOAL = "goal", "Гол"
        PENALTY_GOAL = "penalty_goal", "Забитый пенальти"
        PENALTY_MISSED = "penalty_missed", "Незабитый пенальти"
        OWN_GOAL = "own_goal", "Автогол"
        YELLOW_CARD = "yellow_card", "Жёлтая карточка"
        SECOND_YELLOW = "second_yellow", "Вторая жёлтая"
        RED_CARD = "red_card", "Красная карточка"
        SUBSTITUTION = "substitution", "Замена"

        # `SECOND_YELLOW` отдаётся источником отдельным событием, а не парой
        # «жёлтая + красная» — найдено расширенным аудитом (14 случаев за сезон-2026).
        # Как её начислять, решает заказчик (DESIGN-QUESTIONS.md, гейт недели 4);
        # хранить надо независимо от этого решения.

    # Что считается удалением с поля — одно определение на проект, как `Match.LIVE_STATUSES`.
    # Копий было две (`ingest/aggregation.py` и `scripts/audit_minutes.py`), третьей стала бы
    # готовность игрока к туру. Забытая вторая жёлтая в любой из них означала бы, что минуты,
    # дисквалификация и статистика сезона считают разное по одному протоколу матча.
    DISMISSAL_TYPES = (EventType.RED_CARD, EventType.SECOND_YELLOW)

    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name="events")
    team = models.ForeignKey(Team, on_delete=models.PROTECT, related_name="events")
    player = models.ForeignKey(Player, on_delete=models.PROTECT, related_name="events")
    event_type = models.CharField(max_length=16, choices=EventType.choices)
    minute = models.PositiveSmallIntegerField()
    half = models.PositiveSmallIntegerField(null=True, blank=True)

    assist_player = models.ForeignKey(
        Player, null=True, blank=True, on_delete=models.PROTECT, related_name="assists"
    )
    # Для замены — вышедший игрок, для гола — пропустивший вратарь.
    related_player = models.ForeignKey(
        Player, null=True, blank=True, on_delete=models.PROTECT, related_name="related_events"
    )

    source_player_number = models.PositiveSmallIntegerField(null=True, blank=True)
    source_player_name = models.CharField(max_length=240, blank=True)

    # Те же сырые значения для ассистента. Ассист у четверти голов не привязывается ни по
    # идентификатору, ни по номеру (замер этапа 1), и без сохранённого сырья разбор
    # «почему за этот пас не начислено» упирается в перепарс матча.
    source_assist_number = models.PositiveSmallIntegerField(null=True, blank=True)
    source_assist_name = models.CharField(max_length=240, blank=True)

    # Отменённое после VAR событие не удаляется, а помечается (§4.3): пересчёт должен
    # уметь вернуть очки назад и объяснить пользователю, почему они изменились.
    is_voided = models.BooleanField(default=False)
    voided_reason = models.CharField(max_length=255, blank=True)

    class Meta:
        verbose_name = "событие матча"
        verbose_name_plural = "события матча"
        indexes = [models.Index(fields=["match", "minute"])]
        constraints = [
            models.UniqueConstraint(
                fields=["match", "event_type", "minute", "player"],
                name="matchevent_dedup",
            )
        ]

    def __str__(self) -> str:
        return f"{self.get_event_type_display()} {self.minute}' ({self.player_id})"
