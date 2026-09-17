"""DTO внешнего источника (§5.1).

Обычные `dataclass`, а не модели Django: за границу `ingest/mappers.py` специфика
источника не проникает, а неизменяемость (`frozen`) гарантирует, что маппер не правит
данные источника по пути в базу — иначе расследовать расхождение начислений невозможно.
"""

from dataclasses import dataclass, field
from datetime import date, datetime


@dataclass(frozen=True, slots=True)
class StadiumDTO:
    external_id: str
    name_ru: str
    name_en: str = ""
    city: str = ""
    capacity: int | None = None
    field_type: str = ""
    address: str = ""


@dataclass(frozen=True, slots=True)
class TeamDTO:
    external_id: str
    name_ru: str
    name_kk: str = ""
    name_en: str = ""
    city: str = ""
    primary_color: str = ""
    secondary_color: str = ""
    accent_color: str = ""
    founded_year: int | None = None
    website: str = ""
    # Ссылка на логотип источника. Файл не скачивается (§5.2), показ гасится флагом
    # `club_logos_enabled` в `/config/`.
    logo_url: str = ""
    stadium: StadiumDTO | None = None


@dataclass(frozen=True, slots=True)
class PlayerDTO:
    external_id: str
    first_name: str
    last_name: str
    position: str
    team_external_id: str | None = None
    jersey_number: int | None = None
    country_code: str = ""
    country_name: str = ""
    # Ссылки на фото источника; файлы не скачиваются (§5.2), показ гасится флагом
    # `player_photos_enabled` в `/config/`.
    #
    # ⚠ Заполняются ТОЛЬКО из состава клуба. В заявке на матч источник отдаёт поле с тем же
    # именем `photo_url`, но другой картинкой: на странице клуба это `_main.webp`, а в
    # заявке `_leaderboard_<hash>.png`. Заполни их обоими путями — и фото игрока
    # перещёлкивалось бы между вариантами при каждом прогоне ingest (решение kickoff
    # этапа 2 недели 9; `_upsert_lineup_slot` эти поля не передаёт намеренно).
    photo_url_avatar: str = ""
    photo_url_large: str = ""
    birthday: date | None = None
    height_cm: int | None = None
    weight_kg: int | None = None


@dataclass(frozen=True, slots=True)
class MatchDTO:
    external_id: str
    tournament_slug: str
    season: int
    round: int
    home_team_external_id: str
    away_team_external_id: str
    status: str
    kickoff_at: datetime | None = None
    is_schedule_tentative: bool = False
    stage_name: str = ""
    home_score: int | None = None
    away_score: int | None = None
    home_penalty_score: int | None = None
    away_penalty_score: int | None = None
    minute: int | None = None
    half: int | None = None
    live_phase: str = ""
    stadium_external_id: str | None = None
    # Сам стадион, когда источник отдал его целиком. Нужен, потому что сущность стадиона
    # раньше создавалась только из списка матчей, и туры вне окна источника (бэкфилл через
    # детали матча) грузились без стадионов вовсе.
    stadium: StadiumDTO | None = None
    attendance: int | None = None
    referee: str = ""
    protocol_url: str = ""
    ticket_url: str = ""
    is_free_entry: bool = False


@dataclass(frozen=True, slots=True)
class LineupSlotDTO:
    """Место в заявке на матч.

    `player_external_id` у источника заполнен всегда именно в составе — в отличие от
    событий (аудит §5). Поэтому состав и служит справочником для резолва событий.

    Данные игрока (имя, гражданство) идут здесь же: при загрузке прошедших туров в
    заявках встречаются игроки, которых уже нет в текущем составе клуба, — а справочник
    берётся именно из текущих составов. Без этих полей исторический матч не загрузить.
    """

    team_external_id: str
    player_external_id: str
    jersey_number: int
    position: str
    is_starter: bool
    field_position: str = ""
    is_captain: bool = False
    first_name: str = ""
    last_name: str = ""
    country_code: str = ""
    country_name: str = ""


@dataclass(frozen=True, slots=True)
class MatchEventDTO:
    """Событие матча.

    `player_external_id` может отсутствовать — источник оставляет его пустым в 22%
    событий. Тогда игрок определяется по паре (`team_external_id`, `player_number`)
    через состав матча; поэтому оба поля обязательны.
    """

    team_external_id: str
    event_type: str
    minute: int
    player_number: int
    player_external_id: str | None = None
    player_name: str = ""
    half: int | None = None
    assist_player_external_id: str | None = None
    assist_player_number: int | None = None
    # Источник отдаёт имя ассистента наравне с идентификатором и номером, а у четверти
    # голов не даёт ни того, ни другого (замер этапа 1). Имя — единственная зацепка.
    assist_player_name: str = ""
    related_player_external_id: str | None = None
    related_player_number: int | None = None


@dataclass(frozen=True, slots=True)
class MatchDetailsDTO:
    match: MatchDTO
    lineups: tuple[LineupSlotDTO, ...] = field(default_factory=tuple)
    events: tuple[MatchEventDTO, ...] = field(default_factory=tuple)
    home_formation: str = ""
    away_formation: str = ""
    home_coach: str = ""
    away_coach: str = ""
    home_kit_color: str = ""
    away_kit_color: str = ""


@dataclass(frozen=True, slots=True)
class StandingDTO:
    team_external_id: str
    position: int
    played: int
    wins: int
    draws: int
    losses: int
    goals_for: int
    goals_against: int
    points: int
    goal_difference: int = 0
    form: str = ""
    zone: str = ""
    position_change: int | None = None
    total_yellow_cards: int = 0
    total_red_cards: int = 0


@dataclass(frozen=True, slots=True)
class PlayerStatsDTO:
    player_external_id: str
    season: int
    appearances: int = 0
    starts: int = 0
    minutes_played: int = 0
    goals: int = 0
    assists: int = 0
    penalties_scored: int = 0
    yellow_cards: int = 0
    red_cards: int = 0
    clean_sheets: int = 0
    goals_conceded: int = 0
