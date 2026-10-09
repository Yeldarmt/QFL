"""Граница DTO → модели.

За эту границу специфика внешнего источника не проникает (§5.1): выше живут DTO
провайдера, ниже — модели, которые не знают, откуда пришли данные.

Порядок обработки матча жёсткий: **сначала состав, потом события**. Источник оставляет
идентификатор игрока пустым в 22% событий, и восстановить его можно только через состав
по паре (клуб, номер) — обратный порядок теряет почти половину начислений (аудит §5).
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from urllib.parse import urlparse

from django.db import IntegrityError, models, transaction

from apps.catalog.models import Player, Stadium, Team, Tournament
from apps.ingest.alerts import AlertKind, send_alert
from apps.matches.models import Lineup, Match, MatchEvent
from apps.models_base import ExternalIdsModel
from apps.providers.dto import (
    LineupSlotDTO,
    MatchDetailsDTO,
    MatchDTO,
    MatchEventDTO,
    PlayerDTO,
    StadiumDTO,
    StandingDTO,
    TeamDTO,
)
from apps.standings.models import Standing


class IngestError(Exception):
    """Данные источника невозможно отобразить в модели."""


class UnresolvedEventPlayerError(IngestError):
    """Событие не удалось привязать к игроку.

    Молча пропускать такое событие нельзя: пользователь не получит очки, о которых
    знает из телевизора, и доверие к начислениям теряется целиком (§1.3, §4.3).
    """


class UnknownTournamentError(IngestError):
    """Турнира нет в справочнике — его создаёт сидинг, а не ingest на ходу."""


ALLOWED_URL_SCHEMES = ("http", "https")


@dataclass(frozen=True, slots=True)
class MatchChanges:
    """Что изменилось в матче за один проход синхронизации — шов R1.

    Проход синхронизации знает то, что после записи узнать уже нельзя: каким был статус матча
    ДО обновления и было ли у матча хоть что-то похожее на составы. Без этого шва ни один пуш
    §2.4 о матчах недостижим — `sync_live_matches` ходит каждые 30 секунд, и «матч начался»
    пришлось бы выводить из состояния базы, которое к этому моменту уже новое.

    **Голов здесь нет намеренно.** Они выводятся из сохранённых событий в любой момент
    (`apps/matches/notifications.py`), а «этот гол уже объявляли» решает журнал отправок, а не
    признак «создано» у `update_or_create`. Отчёт несёт ровно то, что теряется при записи.

    Отчёт ничего не рассылает и о пушах не знает: рассылку зовёт ЗАДАЧА после возврата маппера
    (решение kickoff 1 этапа 5), потому что запрос к FCM внутри прохода ingest растянул бы
    синхронизацию на время сети, а один мёртвый токен не должен ронять загрузку матча.
    """

    match: Match
    # `None` — матч загружен впервые. Тогда переходов нет вовсе: первая загрузка уже идущего
    # матча (перепарс сезона, `seed_mock`, новый матч в окне календаря) — это не начало игры,
    # и пуш «матч начался» о матче, который идёт второй час, был бы ложью.
    status_before: str | None
    # Сколько клубов имели заявку до прохода и после него. Составы объявляются двумя клубами,
    # и источник вправе отдать сначала один: пуш по одному был бы объявлением половины.
    lineup_teams_before: int = 0
    lineup_teams_after: int = 0
    # Приходили ли на этом проходе детали матча (состав и события) или только строка календаря.
    #
    # Разница не косметическая: проход календаря (`sync_matches`) событий не видит вовсе, и
    # искать по нему голы значило бы объявлять голы матча, доигранного месяц назад, — у
    # перепарса сезона (`backfill_season`) его события в базе есть, а в журнале отправок их нет.
    details_applied: bool = False

    @property
    def kicked_off(self) -> bool:
        """Матч только что начался."""
        return (
            self.status_before is not None
            and self.status_before not in Match.LIVE_STATUSES
            and self.match.status in Match.LIVE_STATUSES
        )

    @property
    def finished(self) -> bool:
        """Матч только что завершился.

        Только `finished`: перенос и техническое поражение — не конец игры, а её отсутствие,
        и человеку о них рассказывает календарь, а не пуш «матч завершён».
        """
        return (
            self.status_before is not None
            and self.status_before != Match.Status.FINISHED
            and self.match.status == Match.Status.FINISHED
        )

    @property
    def lineups_published(self) -> bool:
        """Составы обеих команд появились именно на этом проходе."""
        return self.lineup_teams_before < 2 and self.lineup_teams_after == 2


def safe_url(value: str) -> str:
    """Ссылка из чужого payload или пусто.

    `URLField` проверяет значение только через `full_clean()`, которого в ingest нет:
    `javascript:` или `data:` из подменённого ответа источника доехали бы до клиента
    как есть. Схема не из белого списка — не ссылка, и молча в базу не попадает.
    """
    if not value:
        return ""
    scheme = urlparse(value).scheme.lower()
    return value if scheme in ALLOWED_URL_SCHEMES else ""


def _apply_updates(instance: models.Model, fields: dict[str, object]) -> list[str]:
    """Записать поля, не затирая известное пустотой.

    Источник отдаёт разные срезы на разных страницах: у клуба на `/ru/team/{id}` нет
    казахского названия, у лёгкого live-апдейта матча нет стадиона. Безусловная запись
    в таких случаях молча стирает то, что уже знаем (реальный баг недели 1 со стадионом).
    """
    written: list[str] = []
    for field, value in fields.items():
        if value in (None, "") and getattr(instance, field, None) not in (None, ""):
            continue
        setattr(instance, field, value)
        written.append(field)
    return written


def _lookup[ModelT: models.Model](
    model: type[ModelT], source: str, external_id: str
) -> ModelT | None:
    """Найти сущность по идентификатору источника — это и есть механизм §5.3."""
    found = model._default_manager.filter(**{f"external_ids__{source}": external_id}).first()
    return found


def upsert_stadium(dto: StadiumDTO, source: str) -> Stadium:
    stadium = _lookup(Stadium, source, dto.external_id)
    fields: dict[str, object] = {
        "name_ru": dto.name_ru,
        "name_en": dto.name_en,
        "city": dto.city,
        "capacity": dto.capacity,
        "field_type": dto.field_type,
        "address": dto.address,
    }
    if stadium is None:
        return Stadium.objects.create(external_ids={source: dto.external_id}, **fields)
    written = _apply_updates(stadium, fields)
    stadium.save(update_fields=[*written, "updated_at"])
    return stadium


def upsert_team(dto: TeamDTO, source: str) -> Team:
    stadium = upsert_stadium(dto.stadium, source) if dto.stadium else None
    team = _lookup(Team, source, dto.external_id)
    if team is None and not dto.name_kk:
        # Казахские названия клубов источник отдаёт только в списке матчей
        # (`matches:center`); на странице клуба и в деталях матча их нет вовсе.
        # Поэтому требуем их при СОЗДАНИИ клуба — там данные приходят из списка, — а при
        # обновлении пустое значение не затирает сохранённое. Подмена русской формой
        # по-прежнему запрещена: она скрыла бы и поломку парсера, и отсутствие перевода.
        raise IngestError(
            f"Клуб {dto.external_id}: источник не дал казахское название при создании — "
            "подмена русской формой запрещена, проверьте структуру ответа"
        )
    # name_en и city_kk источник не отдаёт (аудит §6) — остаются пустыми, а не заполняются
    # догадкой; дозаполняются вручную через админку.
    fields: dict[str, object] = {
        "name_kk": dto.name_kk,
        "name_ru": dto.name_ru,
        "name_en": dto.name_en,
        "city": dto.city,
        "primary_color": dto.primary_color,
        "secondary_color": dto.secondary_color,
        "accent_color": dto.accent_color,
        "founded_year": dto.founded_year,
        "website": safe_url(dto.website),
        "logo_url": safe_url(dto.logo_url),
    }
    if stadium is not None:
        fields["stadium"] = stadium
    if team is None:
        return Team.objects.create(external_ids={source: dto.external_id}, **fields)
    written = _apply_updates(team, fields)
    team.save(update_fields=[*written, "updated_at"])
    return team


def upsert_player(dto: PlayerDTO, source: str, team: Team | None = None) -> Player:
    if dto.position not in Player.Position.values:
        raise IngestError(f"Неизвестное амплуа {dto.position!r} у игрока {dto.external_id}")
    resolved_team = team or (
        _lookup(Team, source, dto.team_external_id) if dto.team_external_id else None
    )
    player = _lookup(Player, source, dto.external_id)
    fields: dict[str, object] = {
        "first_name": dto.first_name,
        "last_name": dto.last_name,
        "position": dto.position,
        "jersey_number": dto.jersey_number,
        "country_code": dto.country_code,
        "country_name": dto.country_name,
        "photo_url_avatar": safe_url(dto.photo_url_avatar),
        "photo_url_large": safe_url(dto.photo_url_large),
        "birthday": dto.birthday,
        "height_cm": dto.height_cm,
        "weight_kg": dto.weight_kg,
        "team": resolved_team,
    }
    # name_kk не заполняем: казахских имён игроков источник не отдаёт, а подмена русской
    # формой сделала бы невидимым то, что ещё требует перевода (решение этапа 2).
    #
    # Фото приходят пустыми из заявки на матч (`_player_from_lineup`) и непустыми из состава
    # клуба. Разъезда это не создаёт: `_apply_updates` не затирает известное пустотой, а
    # заявка своё фото не передаёт вовсе — там под тем же именем лежит другой вариант
    # картинки (решение kickoff этапа 2 недели 9).
    if player is None:
        return Player.objects.create(external_ids={source: dto.external_id}, **fields)
    written = _apply_updates(player, fields)
    player.save(update_fields=[*written, "updated_at"])
    return player


def upsert_match(dto: MatchDTO, source: str) -> Match:
    """Записать матч. Отчёт об изменениях — `upsert_match_with_changes`."""
    return upsert_match_with_changes(dto, source).match


def upsert_match_with_changes(dto: MatchDTO, source: str) -> MatchChanges:
    """Записать матч и рассказать, каким был его статус до записи (шов R1).

    Отдельной функцией, а не вторым значением у `upsert_match`: отчёт нужен двум местам из
    шести — задаче календаря и деталям матча, — а `seed_mock`, `backfill_season` и тесты
    просят ровно матч, и `.match` был бы у них шумом.

    Статус матча меняется ЗДЕСЬ, а не в `apply_match_details`: календарь ведёт `sync_matches`,
    а `sync_live_matches` берёт уже идущие матчи по статусу. Через эту функцию идут оба пути —
    `apply_match_details` начинается с её вызова, — поэтому граница «матч начался/завершился»
    стоит на ней одной.
    """
    if dto.status not in Match.Status.values:
        raise IngestError(f"Неизвестный статус матча {dto.status!r} ({dto.external_id})")
    try:
        tournament = Tournament.objects.get(slug=dto.tournament_slug)
    except Tournament.DoesNotExist as exc:
        raise UnknownTournamentError(f"Турнир {dto.tournament_slug!r} не найден") from exc

    home = _lookup(Team, source, dto.home_team_external_id)
    away = _lookup(Team, source, dto.away_team_external_id)
    if home is None or away is None:
        raise IngestError(
            f"Матч {dto.external_id}: клубы не найдены в справочнике — "
            "сначала синхронизируйте клубы"
        )

    # Стадион создаём из самих данных матча, если источник отдал его целиком: искать только
    # в справочнике недостаточно — туры вне окна источника грузятся через детали матча, и
    # стадиона там ещё нет в базе. Сверка тура 22 нашла ровно это: 8 матчей из 8 без стадиона.
    stadium: Stadium | None
    if dto.stadium is not None:
        stadium = upsert_stadium(dto.stadium, source)
    elif dto.stadium_external_id:
        stadium = _lookup(Stadium, source, dto.stadium_external_id)
    else:
        stadium = None
    match = _lookup(Match, source, dto.external_id)
    status_before = match.status if match is not None else None
    fields: dict[str, object] = {
        "tournament": tournament,
        "season": dto.season,
        "round": dto.round,
        "stage_name": dto.stage_name,
        "home_team": home,
        "away_team": away,
        "kickoff_at": dto.kickoff_at,
        "is_schedule_tentative": dto.is_schedule_tentative,
        "status": dto.status,
        "minute": dto.minute,
        "half": dto.half,
        "live_phase": dto.live_phase,
        "home_score": dto.home_score,
        "away_score": dto.away_score,
        "home_penalty_score": dto.home_penalty_score,
        "away_penalty_score": dto.away_penalty_score,
        "attendance": dto.attendance,
        "referee": dto.referee,
        "protocol_url": safe_url(dto.protocol_url),
        "ticket_url": safe_url(dto.ticket_url),
        "is_free_entry": dto.is_free_entry,
    }
    # Стадион пишем только если источник его дал: лёгкий live-апдейт приходит без стадиона,
    # и безусловная запись обнулила бы уже известное место проведения.
    if stadium is not None:
        fields["stadium"] = stadium
    try:
        if match is None:
            created = Match.objects.create(external_ids={source: dto.external_id}, **fields)
            return MatchChanges(match=created, status_before=None)
        written = _apply_updates(match, fields)
        match.save(update_fields=[*written, "updated_at"])
    except IntegrityError as exc:
        # Чаще всего это смена идентификатора у уже загруженного матча: источник выдал
        # новый id той же паре клубов в том же туре. Сообщение должно называть причину,
        # а не оставлять в логе «duplicate key value violates unique constraint».
        raise IngestError(
            f"Матч {dto.external_id} (тур {dto.round}, {dto.home_team_external_id} — "
            f"{dto.away_team_external_id}) конфликтует с уже загруженным матчем той же "
            f"пары клубов в этом туре: {exc}"
        ) from exc
    return MatchChanges(match=match, status_before=status_before)


def _teams_with_lineup(match: Match) -> int:
    """Сколько клубов уже имеют заявку на этот матч."""
    return Lineup.objects.filter(match=match).values("team_id").distinct().count()


def _lookup_many[ModelT: ExternalIdsModel](
    model: type[ModelT], source: str, external_ids: set[str]
) -> dict[str, ModelT]:
    """`_lookup` пачкой: один запрос на все идентификаторы вместо запроса на каждый."""
    found = model._default_manager.filter(**{f"external_ids__{source}__in": list(external_ids)})
    return {item.external_ids[source]: item for item in found}


def _upsert_lineups(match: Match, slots: Sequence[LineupSlotDTO], source: str) -> None:
    """Заявка матча целиком: клубы, игроки и прежние строки — тремя запросами, запись — только
    изменившихся строк.

    Построчный `update_or_create` стоил ~9 запросов на строку, то есть ~400 на матч на каждом
    проходе, — и столько же для матча, в протоколе которого ничего не поменялось. На стенде
    закрытого теста (e2-micro) это съедало процессор целиком: `sync_live_matches` раз в 10 с и
    перечитывание протоколов окна ±3 ч в `sync_matches` (сухой прогон 2026-10-09).

    Одной транзакцией: заявка, упавшая на середине (обмен номерами упирается в
    `lineup_unique_number`), не остаётся записанной наполовину.
    """
    teams = _lookup_many(Team, source, {slot.team_external_id for slot in slots})
    players = _lookup_many(Player, source, {slot.player_external_id for slot in slots})
    with transaction.atomic():
        existing = {lineup.player_id: lineup for lineup in Lineup.objects.filter(match=match)}
        for slot in slots:
            _write_lineup_slot(match, slot, source, teams, players, existing)


def _write_lineup_slot(
    match: Match,
    slot: LineupSlotDTO,
    source: str,
    teams: dict[str, Team],
    players: dict[str, Player],
    existing: dict[int, Lineup],
) -> None:
    team = teams.get(slot.team_external_id)
    if team is None:
        raise IngestError(
            f"Состав матча {match.pk}: клуб {slot.team_external_id} не найден в справочнике"
        )
    player = players.get(slot.player_external_id)
    if player is None:
        player = _player_from_lineup(match, slot, source, team)
        players[slot.player_external_id] = player

    values: dict[str, object] = {
        "team_id": team.pk,
        "jersey_number": slot.jersey_number,
        "position": slot.position,
        "field_position": slot.field_position,
        "is_starter": slot.is_starter,
        "is_captain": slot.is_captain,
    }
    lineup = existing.get(player.pk)
    if lineup is None:
        try:
            with transaction.atomic():
                existing[player.pk] = Lineup.objects.create(match=match, player=player, **values)
            return
        except IntegrityError:
            # Параллельный проход (`sync_live_matches` и `sync_matches` по одному матчу) успел
            # завести ту же строку первым — как `update_or_create`, дальше обновляем её. Строки
            # нет — конфликт другой (номер в заявке), и он должен упасть громко.
            lineup = Lineup.objects.filter(match=match, player=player).first()
            if lineup is None:
                raise
            existing[player.pk] = lineup
    changed = [field for field, value in values.items() if getattr(lineup, field) != value]
    if changed:
        for field in changed:
            setattr(lineup, field, values[field])
        lineup.save(update_fields=[*changed, "updated_at"])


def _player_from_lineup(match: Match, dto: LineupSlotDTO, source: str, team: Team) -> Player:
    """Игрок заявки, которого нет в справочнике, — заводится по данным заявки.

    Справочник игроков берётся из ТЕКУЩИХ составов клубов, а в заявках прошедших туров
    встречаются те, кто уже ушёл. Данных заявки хватает, чтобы завести игрока: иначе
    исторический матч не загрузить вовсе (реальный случай — тур 22, матчи 1059 и 1060). То
    же произойдёт при любом трансфере в середине сезона.
    """
    if not dto.last_name:
        raise IngestError(
            f"Состав матча {match.pk}: игрок {dto.player_external_id} не найден "
            "в справочнике, а заявка не содержит его имени"
        )
    return upsert_player(
        PlayerDTO(
            external_id=dto.player_external_id,
            first_name=dto.first_name,
            last_name=dto.last_name,
            position=dto.position,
            team_external_id=dto.team_external_id,
            jersey_number=dto.jersey_number,
            country_code=dto.country_code,
            country_name=dto.country_name,
        ),
        source,
        team=team,
    )


# Казахские буквы — к русским аналогам. Источник пишет одного и того же человека двумя
# графиками: в заявке «Асхат Тагыберген», в строке гола «Асхат Тағыберген». Без складывания
# точное сравнение не возвращает ни одного из 54 потерянных ассистов (замер этапа 2).
# Складывание живёт только в сравнении: в базе имя остаётся ровно таким, как пришло, —
# угадывать казахское написание имени человека нельзя (§ комментарий к `Player`).
_NAME_FOLD = str.maketrans(
    {
        "ә": "а",
        "ғ": "г",
        "қ": "к",
        "ң": "н",
        "ө": "о",
        "ұ": "у",
        "ү": "у",
        "һ": "х",
        "і": "и",
        "ё": "е",
    }
)


def _normalized_name(value: str) -> str:
    """Имя источника и имя в базе — к одному виду для сравнения.

    Регистр, повторные пробелы и графика расходятся между заявкой и строкой события у
    одного и того же человека; на сравнение по этим различиям опираться нельзя.
    """
    return " ".join(value.casefold().translate(_NAME_FOLD).split())


def pick_by_name(name: str, candidates: Sequence[tuple[str, str]]) -> int | None:
    """Кому из состава принадлежит имя, которым источник подписал событие.

    Возвращает индекс единственного подошедшего кандидата — или `None`, если не подошёл
    никто либо подошли несколько. Два прохода, от строгого к мягкому:

    1. точное совпадение в любом порядке — источник пишет то «Асхат Тагыберген», то
       «Тагыберген Асхат»;
    2. все части имени из источника есть у игрока — источник опускает вторые имена
       («Ойва Юккола» против «Ойва Альфонс Армандо Юккола» в заявке).

    Подошло больше одного — `None`: выбор «первого попавшегося» начислил бы пас не тому
    человеку, а ошибочная привязка тише пропуска и потому опаснее (§4.3 — ноль расхождений
    с ручным расчётом). Вызывающая сторона сохраняет сырое имя и шлёт алерт.

    Функция чистая и без Django сознательно: на ней стоит и рантайм-резолв, и замер полноты
    (`scripts/audit_assist_names.py`). Считай скрипт свою копию правила — он мерил бы не то,
    что делает код, и цифра в отчёте разошлась бы с поведением на бою.
    """
    normalized = _normalized_name(name)
    if not normalized:
        return None

    exact = [
        index
        for index, (first, last) in enumerate(candidates)
        if normalized in {_normalized_name(f"{first} {last}"), _normalized_name(f"{last} {first}")}
    ]
    if exact:
        return exact[0] if len(exact) == 1 else None

    wanted = set(normalized.split())
    partial = [
        index
        for index, (first, last) in enumerate(candidates)
        if wanted <= set(_normalized_name(f"{first} {last}").split())
    ]
    return partial[0] if len(partial) == 1 else None


def _find_by_name(match: Match, team: Team, name: str) -> Player | None:
    """Игрок состава по имени — последняя зацепка, когда нет ни идентификатора, ни номера.

    Замер на сезоне-2026 (172 матча, 54 паса, подписанных одним именем): точное совпадение
    возвращает 32, проход по частям — ещё 3, неоднозначных случаев ноль. Оставшиеся 19 —
    разнобой транслитерации («Жақыпбаев» против «Жакипбаев») и игроки, которых нет в заявке;
    подгонять под них сравнение значит начать угадывать.
    """
    players = [
        slot.player
        for slot in Lineup.objects.filter(match=match, team=team).select_related("player")
    ]
    index = pick_by_name(name, [(player.first_name, player.last_name) for player in players])
    return None if index is None else players[index]


def _find_player(
    match: Match,
    team: Team,
    external_id: str | None,
    number: int | None,
    source: str,
    name: str = "",
) -> Player | None:
    """Игрок по идентификатору источника, иначе по номеру, иначе по имени через состав.

    Единственная реализация на весь резолв: этот алгоритм закрывает 22 % событий без
    `player_id` (docs/data-audit.md §5), и раньше он существовал в двух копиях —
    для главного игрока события и для ассистента. Разойдись копии, главный игрок и
    ассистент получили бы разные очки.

    Фолбэк по имени предполагался аудитом и добавлен этапом 2 недели 8: у ассистента
    источник не даёт ни идентификатора, ни номера чаще, чем у главного игрока события, и
    без имени такой пас не привязывается вовсе.
    """
    if external_id:
        player = _lookup(Player, source, external_id)
        if player is not None:
            return player
    if number is not None:
        lineup = (
            Lineup.objects.filter(match=match, team=team, jersey_number=number)
            .select_related("player")
            .first()
        )
        if lineup is not None:
            return lineup.player
    return _find_by_name(match, team, name)


def resolve_event_player(match: Match, team: Team, dto: MatchEventDTO, source: str) -> Player:
    """Игрок события. Не найден — громкая ошибка: событие без игрока роняет начисление."""
    player = _find_player(
        match, team, dto.player_external_id, dto.player_number, source, dto.player_name
    )
    if player is not None:
        return player
    raise UnresolvedEventPlayerError(
        f"Матч {match.pk}: событие {dto.event_type} на {dto.minute}' — игрок "
        f"№{dto.player_number} ({dto.player_name or 'без имени'}) клуба "
        f"{dto.team_external_id} не найден ни по идентификатору, ни в составе"
    )


def _resolve_optional_player(
    match: Match,
    team: Team,
    external_id: str | None,
    number: int | None,
    source: str,
    name: str = "",
) -> Player | None:
    """Ассистент или вратарь: тот же резолв, но отсутствие игрока — не ошибка."""
    return _find_player(match, team, external_id, number, source, name)


def apply_match_details(dto: MatchDetailsDTO, source: str) -> MatchChanges:
    """Записать матч, его состав и события — в этом порядке.

    Идемпотентно: повторный вызов на тех же данных не создаёт ни дублей составов,
    ни дублей событий (дедуп-констрейнт `matchevent_dedup`).

    Возвращает отчёт об изменениях (шов R1): статус до записи берётся у `upsert_match`, а
    появление составов видно только здесь — после записи «их не было» уже неотличимо от
    «они были всегда».
    """
    changes = replace(upsert_match_with_changes(dto.match, source), details_applied=True)
    match = changes.match
    match.home_formation = dto.home_formation
    match.away_formation = dto.away_formation
    match.home_coach = dto.home_coach
    match.away_coach = dto.away_coach
    match.home_kit_color = dto.home_kit_color
    match.away_kit_color = dto.away_kit_color
    match.save(
        update_fields=[
            "home_formation",
            "away_formation",
            "home_coach",
            "away_coach",
            "home_kit_color",
            "away_kit_color",
            "updated_at",
        ]
    )

    if dto.lineups:
        # Считаем до и после, а не «были ли строки»: заявку двух клубов источник вправе отдать
        # по одной, и объявление половины составов было бы пушем ни о чём.
        lineups_before = _teams_with_lineup(match)
        _upsert_lineups(match, dto.lineups, source)
        changes = replace(
            changes,
            lineup_teams_before=lineups_before,
            lineup_teams_after=_teams_with_lineup(match),
        )

    seen: set[tuple[str, int, int]] = set()
    for event in dto.events:
        if event.event_type not in MatchEvent.EventType.values:
            raise IngestError(f"Неизвестный тип события {event.event_type!r}")
        team = _lookup(Team, source, event.team_external_id)
        if team is None:
            raise IngestError(f"Событие матча {match.pk}: клуб {event.team_external_id} не найден")
        player = resolve_event_player(match, team, event, source)

        key = (event.event_type, event.minute, player.pk)
        if key in seen:
            _alert_indistinguishable_event(match, event, player)
        seen.add(key)

        assist_player = _resolve_optional_player(
            match,
            team,
            event.assist_player_external_id,
            event.assist_player_number,
            source,
            event.assist_player_name,
        )
        if assist_player is None and _assist_claimed(event):
            _alert_unresolved_assist(match, event)

        MatchEvent.objects.update_or_create(
            match=match,
            event_type=event.event_type,
            minute=event.minute,
            player=player,
            defaults={
                "team": team,
                "half": event.half,
                "assist_player": assist_player,
                "related_player": _resolve_optional_player(
                    match,
                    team,
                    event.related_player_external_id,
                    event.related_player_number,
                    source,
                ),
                "source_player_number": event.player_number,
                "source_player_name": event.player_name,
                "source_assist_number": event.assist_player_number,
                "source_assist_name": event.assist_player_name,
            },
        )
    return changes


def _assist_claimed(dto: MatchEventDTO) -> bool:
    """Источник утверждает, что ассистент был.

    Отличает «паса не было» от «пас был, а мы его не привязали»: молча пропустить второе
    значит недоплатить игроку и не узнать об этом.
    """
    return bool(dto.assist_player_external_id or dto.assist_player_number or dto.assist_player_name)


def _alert_unresolved_assist(match: Match, dto: MatchEventDTO) -> None:
    """Ассистент назван источником, но в базе не найден — это недоплаченные очки.

    Ошибкой не роняем, в отличие от главного игрока события: гол сам по себе начисляется
    верно, и ронять из-за паса весь ingest тура значило бы обменять одну потерю на большую.
    Но §11 требует громкости, а сырые имя и номер остаются в событии — по ним разбирают,
    кого источник имел в виду.
    """
    send_alert(
        AlertKind.UNRESOLVED_ASSIST,
        f"Матч {match.pk}: ассистент события {dto.event_type!r} на {dto.minute}-й минуте — "
        f"№{dto.assist_player_number or '?'} ({dto.assist_player_name or 'без имени'}) — "
        "не найден ни по идентификатору, ни в составе, ни по имени; ассист не начислен",
        context={
            "match": match.pk,
            "minute": dto.minute,
            "assist_number": dto.assist_player_number,
            "assist_name": dto.assist_player_name,
        },
    )


def _alert_indistinguishable_event(match: Match, dto: MatchEventDTO, player: Player) -> None:
    """Второе событие с тем же ключом дедупликации — потерянное очко, а не дубликат.

    События различаются набором (матч, тип, минута, игрок): это ограничение уровня БД, и
    оно же ключ `update_or_create`. Два одинаковых события одного игрока в одну минуту —
    скажем, две жёлтые на 45-й — неразличимы, и второе молча затрёт первое вместо того,
    чтобы добавиться. Пользователь недосчитается очков и не узнает почему, а §11 требует
    ровно обратного: парсер обязан падать громко.

    Ключ не расширяется порядковым номером сознательно (решение kickoff этапа 3): за
    сезон-2026 повтор одного типа у игрока в матче встречается 21 раз (19 голов, 2
    пенальти) и ни разу с разницей меньше двух минут — миграция в `matches` и перепарс
    сезона ради случая, которого не было, дороже алерта. Появится первый настоящий —
    алерт покажет матч и минуту, и ключ можно будет менять по факту, а не по догадке.
    """
    send_alert(
        AlertKind.DUPLICATE_EVENT,
        f"Матч {match.pk}: два события {dto.event_type!r} игрока {player.pk} "
        f"на {dto.minute}-й минуте неразличимы — второе затрёт первое, очки будут занижены",
        context={"match": match.pk, "player": player.pk, "minute": dto.minute},
    )


@transaction.atomic
def upsert_standings(
    rows: list[StandingDTO], tournament_slug: str, season: int, source: str
) -> list[Standing]:
    """Таблица пишется одной транзакцией: отложенный констрейнт позиции проверяется
    на коммите, поэтому перестановка клубов между турами не ломает запись."""
    try:
        tournament = Tournament.objects.get(slug=tournament_slug)
    except Tournament.DoesNotExist as exc:
        raise UnknownTournamentError(f"Турнир {tournament_slug!r} не найден") from exc

    if not rows:
        # Пустая таблица — признак сломанного парсера, а не пустой лиги (§11: падать громко).
        raise IngestError(f"Таблица {tournament_slug} за {season} пришла пустой")

    result: list[Standing] = []
    for row in rows:
        team = _lookup(Team, source, row.team_external_id)
        if team is None:
            raise IngestError(f"Таблица: клуб {row.team_external_id} не найден в справочнике")
        standing, _ = Standing.objects.update_or_create(
            tournament=tournament,
            season=season,
            team=team,
            defaults={
                "position": row.position,
                "position_change": row.position_change,
                "played": row.played,
                "wins": row.wins,
                "draws": row.draws,
                "losses": row.losses,
                "goals_for": row.goals_for,
                "goals_against": row.goals_against,
                "goal_difference": row.goal_difference,
                "points": row.points,
                "form": row.form,
                "zone": row.zone,
                "total_yellow_cards": row.total_yellow_cards,
                "total_red_cards": row.total_red_cards,
            },
        )
        result.append(standing)
    return result
