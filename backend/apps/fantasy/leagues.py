"""Лиги: создание мини-лиги, вступление по коду, таблицы (§4.4).

Три вида лиг различаются одним — тем, как отвечают на вопрос «кто в ней состоит». В общей
состоят все команды серии, в клубной — команды тех, у кого этот клуб выбран любимым, в
мини-лиге — те, кто ввёл код. Первые два ответа считаются запросом и потому не могут
устареть; третий хранится строками `FantasyLeagueEntry`, потому что иначе его неоткуда
взять (решение kickoff этапа 5 недели 5).

Отсюда устройство модуля: `member_teams` — единственное место, знающее это различие, а всё
остальное (таблица, число участников, место пользователя) работает с готовой выборкой
команд и про вид лиги не спрашивает.

Место считается ОДНИМ правилом на весь продукт: равные суммы делят место, следующее за ними
пропускается — 1, 1, 3 (kickoff этапа 5). Записано оно ТРЕМЯ способами, и держать их
согласованными обязан тот, кто правило меняет:

1. `ranking.rank_by` — общий Python-алгоритм, использует `recalculation._ranks` (место за
   тур в общей таблице серии — итоги команд уже в памяти, это стоит ноль запросов) и
   `battle._placed` (место в таблице битвы клубов, ключ — пара «очки, сумма средних», а не
   одно число). Были двумя отдельными записями «одного алгоритма с разной формой ключа» —
   сведены финальным дедуп-пассом недели 12 (`pro-review whole-branch`).
2. `standings()` — оконной функцией `Rank()`. Таблица лиги отдаётся страницами, и поднимать
   в память всех участников общей лиги ради одной страницы нельзя.
3. `_ahead` — счётом обогнавших. Место ОДНОЙ команды в списке её лиг; ранжировать ради него
   всю лигу было бы работой на десятки тысяч строк вместо одного `COUNT`.

Все три эквивалентны по построению: «сколько соперников с ключом строго большим, плюс
один». Именно это и означает `Rank()`, и именно поэтому три записи допустимы — 2-я и 3-я
считают место в SQL ради пагинации больших лиг, и это другой слой исполнения, не сводимый с
Python-версией без потери смысла экономии запросов. Проверены они тестами, а не типами,
поэтому правка правила без правки всех трёх пройдёт молча.
"""

import secrets
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from django.db import transaction
from django.db.models import (
    Count,
    Exists,
    F,
    IntegerField,
    OuterRef,
    Q,
    QuerySet,
    Sum,
    Value,
    Window,
)
from django.db.models.functions import Coalesce, Rank

from apps.catalog.models import Team
from apps.fantasy.errors import FantasyError
from apps.fantasy.models import (
    FantasyLeague,
    FantasyLeagueEntry,
    FantasyPhase,
    FantasyRound,
    FantasyRoundFan,
    FantasyRoundScore,
    FantasySeries,
    FantasyTeam,
)
from apps.matches.models import Match

# Лимит мини-лиги (§4.4).
MINI_LEAGUE_LIMIT = 100

# Код приглашения диктуют голосом в чат и набирают руками, поэтому из алфавита выброшены
# знаки, которые в этом сценарии неразличимы: ноль и «O», единица и «I». Восемь знаков
# по тридцати двум — это 2^40 вариантов: перебором такой код не подбирается, а подсказать
# длину клиенту можно, не помогая подбору.
INVITE_CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
INVITE_CODE_LENGTH = 8

# Сколько раз пробуем выдать неповторяющийся код, прежде чем признать это аварией.
INVITE_CODE_ATTEMPTS = 5


class LeagueCodeError(FantasyError):
    """Кода не существует — либо он и правда не выдавался, либо набран с ошибкой.

    Один отказ на оба случая намеренно (критерий приёмки этапа): ответ не сообщает, есть ли
    лига с таким кодом, иначе перебор кодов превращается в оракул существования лиг.
    """

    default_code = "league_code_invalid"


class LeagueForeignSeriesError(FantasyError):
    """Код от лиги другой серии.

    Отдельный код отказа, в отличие от несуществующего: тот, кто спрашивает, код уже
    держит — сообщить ему, что лига из прошлой серии, не значит выдать чужую тайну, зато
    иначе он будет искать опечатку там, где её нет.
    """

    default_code = "league_foreign_series"


class LeagueFullError(FantasyError):
    """В мини-лиге сто участников (§4.4)."""

    default_code = "league_full"


def generate_invite_code() -> str:
    """Код приглашения. Только `secrets` (инвариант входа 6).

    Код — не идентификатор, а КЛЮЧ: он единственное, что отделяет приватную лигу от чужих.
    `random` предсказуем по нескольким выданным значениям, то есть выдал бы вместе с одним
    кодом и все соседние.
    """
    return "".join(secrets.choice(INVITE_CODE_ALPHABET) for _ in range(INVITE_CODE_LENGTH))


def normalize_invite_code(code: str) -> str:
    """Код из клавиатуры: без пробелов по краям и в верхнем регистре.

    Алфавит кода — только заглавные, и набранный в нижнем регистре код означает опечатку
    ввода, а не другой код. Отказывать в этом месте значило бы отказывать за регистр
    клавиатуры.
    """
    return code.strip().upper()


@transaction.atomic
def create_mini_league(team: FantasyTeam, name: str) -> FantasyLeague:
    """Завести мини-лигу и сразу вписать в неё создателя.

    Создатель вступает здесь же, а не отдельным вызовом: лига из нуля участников, где её
    владелец не состоит, — состояние, которого продукт не предполагает, и первым же экраном
    после создания клиент запрашивал бы таблицу, в которой нет никого.
    """
    league = FantasyLeague.objects.create(
        name=name,
        owner=team.user,
        series=team.series,
        kind=FantasyLeague.Kind.MINI,
        invite_code=_unique_invite_code(),
    )
    FantasyLeagueEntry.objects.create(league=league, team=team)
    return league


@transaction.atomic
def join_by_code(team: FantasyTeam, code: str) -> FantasyLeague:
    """Вступить в мини-лигу по коду.

    Лига читается под блокировкой: проверка лимита и запись участия обязаны быть одним
    решением. Иначе сотый и сто первый, нажавшие «вступить» одновременно, оба увидели бы
    девяносто девять занятых мест и оба вошли.

    Повторное вступление — не ошибка и не вторая строка (критерий приёмки): диплинк
    приглашения (§4.4) открывает приложение с подставленным кодом, и человек, нажавший
    ссылку из чата дважды, не делает ничего неправильного.
    """
    normalized = normalize_invite_code(code)
    if not normalized:
        # Пустой код обязан отказывать здесь, а не совпадать: `invite_code` пуст у общей и
        # клубных лиг, и выборка по пустой строке вернула бы одну из них.
        raise LeagueCodeError("Код приглашения не указан.")

    league = (
        FantasyLeague.objects.select_for_update()
        .filter(invite_code=normalized, kind=FantasyLeague.Kind.MINI)
        .first()
    )
    if league is None:
        raise LeagueCodeError("Лиги с таким кодом нет.")
    if league.series_id != team.series_id:
        raise LeagueForeignSeriesError("Эта лига играет в другой серии.")

    if FantasyLeagueEntry.objects.filter(league=league, team=team).exists():
        return league
    if FantasyLeagueEntry.objects.filter(league=league).count() >= MINI_LEAGUE_LIMIT:
        raise LeagueFullError(f"В мини-лиге уже {MINI_LEAGUE_LIMIT} участников.")

    FantasyLeagueEntry.objects.create(league=league, team=team)
    return league


def member_teams(league: FantasyLeague) -> QuerySet[FantasyTeam]:
    """Команды — участники лиги. Единственное место, знающее разницу между видами лиг.

    Мини-лига отбирается подзапросом, а не связью `league_entries__league`: связь добавила
    бы в выборку второе множественное соединение, и суммы очков в таблице умножились бы на
    число строк участия. Сейчас это не проявилось бы (участие уникально по паре), но
    зависеть от этого — значит поставить верность таблицы очков в зависимость от
    констрейнта в другой модели.
    """
    teams = FantasyTeam.objects.filter(series_id=league.series_id)
    if league.kind == FantasyLeague.Kind.GLOBAL:
        return teams
    if league.kind == FantasyLeague.Kind.CLUB:
        return teams.filter(user__favorite_team_id=league.team_id)
    return teams.filter(pk__in=FantasyLeagueEntry.objects.filter(league=league).values("team_id"))


def is_member(league: FantasyLeague, team: FantasyTeam) -> bool:
    """Состоит ли команда в лиге. Тем же правилом, каким собирается таблица."""
    return member_teams(league).filter(pk=team.pk).exists()


def standings(league: FantasyLeague, phase: FantasyPhase | None = None) -> QuerySet[FantasyTeam]:
    """Таблица лиги: место, изменение места за тур, очки за тур, всего (§4.4).

    `phase` сужает таблицу до туров одной фазы рейтинга (неделя 12); `None` — вся серия, и
    это не строка в БД, а именно её отсутствие (`FantasyPhase`).

    Считается запросом, а не хранится: таблица есть функция от `FantasyRoundScore`, и любая
    её материализация означала бы вторую правду, которую пришлось бы догонять после каждого
    пересчёта — а пересчёт идёт раз в пять минут.

    «Тур» здесь — последний тур серии, по которому вообще есть итоги, и берётся он по
    ДЕДЛАЙНУ, а не по номеру: туры играются не по порядку (тур 23 сезона-2026 играется
    между 28 и 29), и «наибольший номер» назвал бы туром результаты месячной давности.

    Изменение места считается против предыдущего по дедлайну тура с итогами и пусто, пока
    такого тура нет: до второго тура серии «изменение» существовать не может, а ноль
    читался бы как «место не менялось».

    Ранжирование — оконной функцией: место зависит от всех участников, а страница отдаёт
    двадцать. Считать его в Python значило бы поднимать всю общую лигу в память ради одной
    страницы.

    **Цена названа явно.** Окно считается по всей лиге, а не по странице, поэтому КАЖДЫЙ
    запрос страницы обходится в агрегат и сортировку по всем её участникам; смещение это не
    удешевляет — база пропускает строки уже после сортировки. Для мини-лиги (сто человек,
    §4.4) и клубной это ничто, для общей лиги на закрытой бете (до ста человек, §5) — тоже.
    Плохо это станет на общей лиге в десятки тысяч, и лечится не здесь: понадобится
    материализованная таблица мест, которую обновляет пересчёт. Заводить её сейчас значило
    бы завести вторую правду и догонять её каждые пять минут ради нагрузки, которой нет.

    Под фазой сужается ВСЁ, а не одна сумма: и «очки за тур», и «изменение места» считаются
    внутри фазы (решение kickoff этапа 4 недели 12). Иначе у завершившейся фазы над её
    суммой стояли бы очки тура, в эту сумму не входящего, — число, которому в этой таблице
    неоткуда взяться.
    """
    last = _last_scored_round(league, phase)
    rows = member_teams(league).annotate(
        total=Coalesce(_scored_total(phase), 0),
        round_points=(
            Coalesce(Sum("round_scores__total", filter=Q(round_scores__round=last)), 0)
            if last is not None
            else Value(0, IntegerField())
        ),
    )
    rows = rows.annotate(place=Window(Rank(), order_by=F("total").desc()))
    rows = rows.annotate(previous_place=_previous_place(last, phase))
    # Порядок строк и порядок ранжирования — разные вещи: в окне сортировка идёт ТОЛЬКО по
    # сумме, иначе равные суммы разъехались бы по разным местам и правило «делят место»
    # перестало бы выполняться. Устойчивость страницы даёт внешняя сортировка с `pk`.
    return rows.order_by("-total", "pk")


def _previous_place(last: FantasyRound | None, phase: FantasyPhase | None = None) -> Window | Value:
    """Место каждого участника на предыдущем туре — или `NULL`, если его не было.

    `Value(None)` вместо отсутствия поля: сериализатор обязан отличать «изменение места
    неизвестно» от «место не изменилось», и ветка «а есть ли такой атрибут» в сериализаторе
    была бы тем же различием, только выраженным через `hasattr`.

    На первом туре фазы изменения не существует — ровно так же, как на первом туре серии:
    предыдущего тура внутри фазы нет, и сравнивать не с чем.
    """
    previous = _previous_scored_round(last, phase)
    if previous is None:
        return Value(None, IntegerField())
    return Window(
        Rank(),
        order_by=Coalesce(_scored_total(phase, until=previous.deadline_at), 0).desc(),
    )


def _scored_total(phase: FantasyPhase | None, until: datetime | None = None) -> Sum:
    """Сумма итогов команды — по всей серии или только по турам фазы, не позже `until`.

    Одной функцией, а не тремя выражениями в трёх местах: сумма за фазу, сумма за серию и
    сумма на момент предыдущего тура — это одно правило с разными границами, и разойтись им
    нельзя. Разойдись они — место в таблице считалось бы по одной сумме, а показывалось
    рядом с другой.
    """
    limits = Q()
    if phase is not None:
        limits &= Q(round_scores__round__deadline_at__range=phase.window)
    if until is not None:
        limits &= Q(round_scores__round__deadline_at__lte=until)
    if not limits:
        return Sum("round_scores__total")
    return Sum("round_scores__total", filter=limits)


# Туры, которые уже играли: только у них «очки за тур» означают игру, а не пустую строку.
#
# Строка итога у тура появляется РАНЬШЕ, чем он начался: `recalculate_active_rounds` берёт
# каждый незафиксированный тур (`recalculation.py:234`), включая открытый, и пишет команде
# итог с ценой её трансферов — минус четыре очка за два трансфера появляются в базе за неделю
# до первого матча. Поэтому «есть строка итога» и «тур играли» — разные вопросы, и таблица
# лиги обязана спрашивать второй: иначе последним посчитанным туром для неё становится
# ОТКРЫТЫЙ, очки за тур показываются нулём у всех, кроме заплативших за трансферы, а изменение
# места считается против позапрошлого тура. Найдено на дев-фикстуре этапа 7 недели 6.
PLAYED_STATUSES = (
    FantasyRound.Status.LIVE,
    FantasyRound.Status.PROVISIONAL,
    FantasyRound.Status.FINAL,
)


def _last_scored_round(
    league: FantasyLeague, phase: FantasyPhase | None = None
) -> FantasyRound | None:
    """Последний уже сыгранный тур серии, по которому есть итоги, — по дедлайну.

    `locked` в счёт не идёт наравне с `upcoming`: дедлайн прошёл, но матчи не начинались, и
    очков за тур пока нет ни у кого.

    С фазой — последний сыгранный тур ВНУТРИ неё: у завершившейся фазы это её собственный
    последний тур, то есть срез, на котором она и закончилась.
    """
    rounds = _played_rounds(league.series_id)
    if phase is not None:
        rounds = rounds.filter(deadline_at__range=phase.window)
    return rounds.order_by("-deadline_at", "-round").first()


def _previous_scored_round(
    last: FantasyRound | None, phase: FantasyPhase | None = None
) -> FantasyRound | None:
    """Сыгранный тур с итогами, стоящий в календаре перед `last` — и внутри фазы."""
    if last is None:
        return None
    rounds = _played_rounds(last.series_id).filter(deadline_at__lt=last.deadline_at)
    if phase is not None:
        rounds = rounds.filter(deadline_at__gte=phase.first_round.deadline_at)
    return rounds.order_by("-deadline_at", "-round").first()


def _played_rounds(series_id: int) -> QuerySet[FantasyRound]:
    """Туры серии, которые уже играли и по которым есть итоги."""
    return FantasyRound.objects.filter(
        series_id=series_id,
        scores__isnull=False,
        status__in=PLAYED_STATUSES,
    )


def phases_of(series: FantasySeries) -> list[FantasyPhase]:
    """Фазы серии, которые уже начались, в порядке проведения (§ неделя 12).

    «Началась» — есть сыгранный тур с итогами, а не «прошёл дедлайн первого тура». Разница
    не косметическая и стоила недели 6 отдельной находки (комментарий к `PLAYED_STATUSES`):
    строка итога появляется у команды за неделю до первого матча тура, от цены трансферов.
    Считай фазу начавшейся по дедлайну — и она предлагалась бы переключателем ещё до первых
    матчей, показывая таблицу из нулей у всех, кроме заплативших за трансферы.

    Одним запросом, а не проверкой на каждую фазу: фаз единицы, но список едет вместе с
    серией, которую спрашивает каждый экран фэнтези.
    """
    started = Exists(
        FantasyRound.objects.filter(
            series_id=OuterRef("series_id"),
            scores__isnull=False,
            status__in=PLAYED_STATUSES,
            deadline_at__gte=OuterRef("first_round__deadline_at"),
            deadline_at__lte=OuterRef("last_round__deadline_at"),
        )
    )
    return list(
        FantasyPhase.objects.filter(series=series)
        .annotate(has_played_round=started)
        .filter(has_played_round=True)
        .select_related("first_round", "last_round")
    )


def phase_of(series: FantasySeries, phase_id: int) -> FantasyPhase | None:
    """Начавшаяся фаза этой серии по идентификатору, или `None`.

    Не `get_object_or_404` по одному лишь `pk`: фаза чужой серии и фаза, которая ещё не
    началась, для этого клиента не существуют так же, как несуществующая, — иначе
    переключатель предлагал бы одно, а прямой запрос отдавал другое.
    """
    return next((item for item in phases_of(series) if item.pk == phase_id), None)


@dataclass(frozen=True, slots=True)
class LeagueCard:
    """Строка экрана «Мои лиги» (§8): лига, сколько в ней участников и какое у меня место.

    Место и число участников едут вместе с лигой, а не спрашиваются отдельным запросом на
    каждую: экран показывает их сразу, и без них клиент открывал бы таблицу каждой лиги
    ради двух чисел.
    """

    league: FantasyLeague
    members: int
    place: int


def leagues_of(team: FantasyTeam) -> list[LeagueCard]:
    """Лиги, в которых состоит команда: общая, клубная и мини-лиги (§6.3).

    Цена ответа не растёт с числом мини-лиг: место и размер всех мини-лиг считаются одним
    запросом с группировкой, а не запросом на лигу. Общая и клубная считаются отдельно —
    их не больше двух, а участие в них выражается не строками, а условием.
    """
    my_total = _total_points(team)
    cards = [
        LeagueCard(league=league, members=members, place=place)
        for league, members, place in _auto_league_cards(team, my_total)
    ]
    cards.extend(_mini_league_cards(team, my_total))
    return cards


def card_of(team: FantasyTeam, league: FantasyLeague) -> LeagueCard:
    """Карточка одной лиги — ответ на создание и на вступление.

    Тем же путём, каким собирается список: иначе «место 1 из 1» после создания пришлось бы
    выписать константами, и первый же вид лиги, где это неверно, разошёлся бы со списком.
    """
    members = member_teams(league)
    return LeagueCard(
        league=league,
        members=members.count(),
        place=_place_among(members, _total_points(team)),
    )


def _auto_league_cards(team: FantasyTeam, my_total: int) -> list[tuple[FantasyLeague, int, int]]:
    """Общая и клубная лиги команды — те, участие в которых не требует действия.

    Клубная попадает сюда только если у владельца выбран любимый клуб и лига этого клуба в
    серии заведена: `setup_fantasy_leagues` мог ещё не отработать, и отсутствие лиги — не
    повод отказать в списке остальных.
    """
    conditions = Q(kind=FantasyLeague.Kind.GLOBAL)
    favorite_team_id = team.user.favorite_team_id
    if favorite_team_id is not None:
        conditions |= Q(kind=FantasyLeague.Kind.CLUB, team_id=favorite_team_id)

    cards = []
    leagues = (
        FantasyLeague.objects.filter(series_id=team.series_id)
        .filter(conditions)
        .select_related("team")
        .order_by("kind")
    )
    for league in leagues:
        members = member_teams(league)
        cards.append((league, members.count(), _place_among(members, my_total)))
    return cards


def _mini_league_cards(team: FantasyTeam, my_total: int) -> list[LeagueCard]:
    """Мини-лиги команды вместе с размером и местом — двумя запросами на все сразу."""
    leagues = list(
        FantasyLeague.objects.filter(
            kind=FantasyLeague.Kind.MINI,
            entries__team=team,
        ).order_by("name", "pk")
    )
    if not leagues:
        return []

    stats = {
        row["league"]: (row["members"], row["ahead"])
        for row in FantasyLeagueEntry.objects.filter(league__in=leagues)
        .values("league")
        .annotate(
            members=Count("team"),
            ahead=Count("team", filter=Q(team__in=_teams_ahead(team, my_total))),
        )
    }
    return [
        LeagueCard(
            league=league,
            members=stats.get(league.pk, (0, 0))[0],
            place=stats.get(league.pk, (0, 0))[1] + 1,
        )
        for league in leagues
    ]


def _ahead(teams: QuerySet[FantasyTeam], my_total: int) -> QuerySet[FantasyTeam]:
    """Команды из выборки, обогнавшие меня: сумма за серию СТРОГО больше моей.

    Одно определение «обгоняющих» на оба места, где считается место в списке лиг: и место в
    общей или клубной лиге, и место в мини-лиге сводятся к нему счётом. «Строго больше»
    здесь — не деталь, а само правило мест: при равных суммах никто никого не обгоняет,
    поэтому равные делят место, а следующий за ними получает номер по числу обогнавших, то
    есть с пропуском. Ровно это вычисляет `Rank()` в `standings()`.
    """
    return teams.annotate(total=Coalesce(Sum("round_scores__total"), 0)).filter(total__gt=my_total)


def _place_among(teams: QuerySet[FantasyTeam], my_total: int) -> int:
    """Моё место среди этих команд: сколько обогнало, плюс один."""
    return _ahead(teams, my_total).count() + 1


def _teams_ahead(team: FantasyTeam, my_total: int) -> QuerySet[FantasyTeam, Any]:
    """Обогнавшие меня в серии — подзапросом, не списком идентификаторов.

    Списком это была бы выборка всех обгоняющих в память ради того, чтобы отдать их обратно
    в базу следующим запросом; в общей лиге на десятки тысяч человек — весь список.
    """
    return _ahead(FantasyTeam.objects.filter(series_id=team.series_id), my_total).values("pk")


def _total_points(team: FantasyTeam) -> int:
    """Сумма очков команды за всю серию — то, с чем сравниваются остальные."""
    total = FantasyRoundScore.objects.filter(team=team).aggregate(total=Coalesce(Sum("total"), 0))[
        "total"
    ]
    return int(total)


def _unique_invite_code() -> str:
    """Код, которого ещё нет ни у одной лиги.

    Проверка выборкой, а последняя линия обороны — уникальный констрейнт: при 2^40
    вариантов совпадение с уже выданным кодом означает не «бывает», а поломку генератора
    случайных чисел, и тогда правильное поведение — авария, а не пятая попытка молча.
    """
    for _ in range(INVITE_CODE_ATTEMPTS):
        code = generate_invite_code()
        if not FantasyLeague.objects.filter(invite_code=code).exists():
            return code
    raise RuntimeError(
        f"Не удалось выдать неповторяющийся код приглашения за {INVITE_CODE_ATTEMPTS} попыток."
    )


@dataclass(frozen=True, slots=True)
class LeagueSetup:
    """Что команда заведения лиг сделала с одной лигой."""

    league: FantasyLeague
    created: bool


def setup_series_leagues(series: FantasySeries) -> list[LeagueSetup]:
    """Завести общую лигу серии и по клубной на каждый клуб её турнира. Идемпотентно.

    Отдельной командой, а не побочным эффектом запуска серии, по той же причине, что и
    раскладка туров: клубы турнира становятся известны из календаря, а календарь приезжает
    парсером и меняется по ходу сезона — новичок лиги должен получить свою клубную лигу без
    пересоздания серии.

    Повторный запуск ничего не удваивает: общая лига уникальна по серии, клубная — по паре
    «серия + клуб», и это констрейнты, а не аккуратность вызывающего.
    """
    overall, created = FantasyLeague.objects.get_or_create(
        series=series, kind=FantasyLeague.Kind.GLOBAL
    )
    setups = [LeagueSetup(league=overall, created=created)]
    for club in series_clubs(series):
        league, club_created = FantasyLeague.objects.get_or_create(
            series=series, kind=FantasyLeague.Kind.CLUB, team=club
        )
        setups.append(LeagueSetup(league=league, created=club_created))
    return setups


def series_clubs(series: FantasySeries) -> QuerySet[Team]:
    """Клубы, играющие в турнире и сезоне серии, — по календарю, а не по справочнику.

    В справочнике клубов лежат и те, кто в этом сезоне не играет: команды прошлых сезонов,
    первой лиги, соперники по кубку. Клубная лига для них — таблица, в которую никто
    никогда не попадёт, и она висела бы в списке у каждого, кто выбрал такой клуб любимым.
    """
    matches = Match.objects.filter(tournament_id=series.tournament_id, season=series.season)
    return Team.objects.filter(
        Q(pk__in=matches.values("home_team_id")) | Q(pk__in=matches.values("away_team_id"))
    ).order_by("name_ru", "pk")


def freeze_fan_clubs(fantasy_round: FantasyRound) -> int:
    """Запомнить, за какой клуб болел владелец каждой команды на дедлайне тура.

    Снимок нужен битве клубов: средний балл клуба за тур обязан считаться по тому составу
    болельщиков, который был в туре. Живой `User.favorite_team` для этого не годится —
    сменить любимый клуб можно и после того, как очки набраны, и сыгранная встреча
    переписывалась бы задним числом.

    Момент снимка — дедлайн, и берётся он здесь, а не при подведении итогов, потому что
    ровно в дедлайн у тура заканчивается всё, что пользователь ещё вправе менять: состав
    закрывается здесь же, строкой выше. Клуб, записанный вместе с итогом тура, замерзал бы
    на час позже — строка итога появляется от начислений, то есть уже после первого матча
    (§4.1 держит дедлайн за 60 минут до него).

    Пишется всем командам серии, а не только сыгравшим: кто сыграет, известно только после
    тура, а спрашивается снимок по клубу, а не по команде. Пустой клуб пишется строкой с
    пустым клубом — «болельщиком себя не объявил» и «команды тогда ещё не было» обязаны
    различаться, и различаются они наличием строки.

    `ignore_conflicts`, а не проверка перед записью: заморозка идёт под блокировкой тура и
    повториться не должна, но если повторится — прежний снимок обязан пережить повтор, иначе
    он перестал бы быть снимком.

    Команды отбираются по тому, существовали ли они НА ДЕДЛАЙНЕ, а не на момент прохода
    задачи: между ними обычно меньше минуты, но пропущенный запуск растягивает это окно на
    сколько угодно (§6.4 прямо допускает пропуск — следующий проход доделает), и снимок,
    зависящий от времени прохода, перестал бы быть снимком дедлайна. Команда, заведённая
    позже, в туре всё равно не играет: состав ей не записать (`FantasyRound.assert_open`).
    """
    fans = FantasyTeam.objects.filter(
        series_id=fantasy_round.series_id, created_at__lte=fantasy_round.deadline_at
    ).values_list("pk", "user__favorite_team_id")
    rows = [
        FantasyRoundFan(round=fantasy_round, team_id=team_id, club_id=club_id)
        for team_id, club_id in fans
    ]
    FantasyRoundFan.objects.bulk_create(rows, ignore_conflicts=True)
    return len(rows)
