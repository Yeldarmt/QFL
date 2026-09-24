"""Таблица и сезонная статистика игроков."""

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.catalog.models import Player, Team, Tournament
from apps.models_base import ExternalIdsModel, TimestampedModel, localized_name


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


class StandingZone(TimestampedModel):
    """Цветовая зона таблицы: еврокубки, вылет и прочее (§2.2).

    Живёт в БД и правится из админки, а не в коде: зоны меняются от сезона к сезону
    (число мест в еврокубках, число вылетающих), и менять их деплоем — то же, что
    хардкод, от которого §2.2 и предостерегает.
    """

    tournament = models.ForeignKey(
        "catalog.Tournament", on_delete=models.CASCADE, related_name="standing_zones"
    )
    season = models.PositiveSmallIntegerField()
    code = models.CharField(max_length=32)
    name_kk = models.CharField(max_length=120)
    name_ru = models.CharField(max_length=120)
    name_en = models.CharField(max_length=120, blank=True)
    color = models.CharField(max_length=7)
    position_from = models.PositiveSmallIntegerField()
    position_to = models.PositiveSmallIntegerField()

    class Meta:
        verbose_name = "цветовая зона таблицы"
        verbose_name_plural = "цветовые зоны таблицы"
        ordering = ["tournament", "-season", "position_from"]
        constraints = [
            models.UniqueConstraint(
                fields=["tournament", "season", "code"], name="standingzone_unique_code"
            ),
            models.CheckConstraint(
                condition=models.Q(position_to__gte=models.F("position_from")),
                name="standingzone_positions_ordered",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.code}: {self.position_from}–{self.position_to}"

    def contains(self, position: int) -> bool:
        return self.position_from <= position <= self.position_to

    @property
    def name(self) -> str:
        """Подпись зоны на языке запроса.

        Наследовать `LocalizedNameModel` нельзя — Django не разрешает переопределять поля
        абстрактного родителя, а здесь названия обязательны, а не `blank=True`.
        """
        return localized_name(self.name_kk, self.name_ru, self.name_en)


class FixtureDifficultyLevel(TimestampedModel):
    """Уровень сложности соперника (FDR, §4.4): число 1–5, цвет и подпись.

    Шкала живёт в БД по той же причине, что и цветовые зоны таблицы: пороги — данные, а не
    правило игры. Формат лиги меняется (шестнадцать клубов не навсегда), и «первые три места
    — самые тяжёлые» перестаёт быть верным без единой строчки кода. Менять это деплоем — то
    же, что хардкод, от которого предостерегает §11.

    Диапазон — места в ТАБЛИЦЕ СЕЗОНА, а не что-то ещё: решение kickoff этапа 4 недели 11.
    Форма последних матчей отвергнута как шумная, очки за матч — как порог, который
    администратор читает числами вместо мест.

    Своего кода у уровня нет, в отличие от `StandingZone`: кодом служит само число, которое
    человек видит на плашке, и второй идентификатор того же развёл бы подпись с цветом.

    Со `StandingZone` эта модель намеренно схожа — диапазон мест, цвет, три имени, — и пока
    справочников такого рода два, общий предок был бы абстракцией на одном примере. Появится
    третий — выносить `position_from/position_to`, `color`, имена, `contains()` и `name` в
    `apps/models_base.py` (замечание pro-review этапа 4 недели 11).
    """

    tournament = models.ForeignKey(
        "catalog.Tournament", on_delete=models.CASCADE, related_name="fixture_difficulty_levels"
    )
    season = models.PositiveSmallIntegerField()
    # Число на плашке. Шкала «чем больше, тем тяжелее» — как на снимке FPL, с которого
    # неделя и срисована: 5 у лидера таблицы, 1 у аутсайдера.
    level = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    name_kk = models.CharField(max_length=120)
    name_ru = models.CharField(max_length=120)
    name_en = models.CharField(max_length=120, blank=True)
    color = models.CharField(max_length=7)
    position_from = models.PositiveSmallIntegerField()
    position_to = models.PositiveSmallIntegerField()

    class Meta:
        verbose_name = "уровень сложности соперника"
        verbose_name_plural = "шкала сложности соперника"
        ordering = ["tournament", "-season", "position_from"]
        constraints = [
            models.UniqueConstraint(
                fields=["tournament", "season", "level"], name="fixturedifficulty_unique_level"
            ),
            models.CheckConstraint(
                condition=models.Q(position_to__gte=models.F("position_from")),
                name="fixturedifficulty_positions_ordered",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.level}: {self.position_from}–{self.position_to}"

    def contains(self, position: int) -> bool:
        return self.position_from <= position <= self.position_to

    @property
    def name(self) -> str:
        """Подпись уровня на языке запроса — её и произносит скринридер вместо цвета."""
        return localized_name(self.name_kk, self.name_ru, self.name_en)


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
