"""Реестр поводов для пуша: тексты в трёх языках, диплинк и имя топика (§2.4, §3.1, §6.4).

**Почему тексты живут на бэкенде, а не в ARB.** Правило «ни одной пользовательской строки вне
ARB» стоит в разделе Dart-конвенций и относится к экранам. Пуш экраном не является: в закрытом
приложении нотификацию рисует система, а не наш код, — то есть `title` и `body` обязаны приехать
готовыми в самом сообщении. Data-only сообщение на iOS нотификацию не покажет вовсе, и DoD недели
(«пуш приходит и открывает экран команды из закрытого приложения») тогда не закрывается ни на
одной сборке. Решение kickoff этапа 3 недели 7.

**Почему явным словарём, а не gettext.** По образцу `name_kk / name_ru / name_en` в справочной
части: строк здесь меньше двадцати, а `.po`/`.mo` добавили бы шаг компиляции в деплой и вынесли
бы текст пуша из кода, который его собирает, — расхождение стало бы невидимым.

**Почему топики только у трёх событий.** §6.4 называет ровно три имени (`team_13_goals`,
`fantasy_deadline`, `series_1_points`), и они попадают в `data` сообщения: по ним группируется
аналитика (§9) и они останутся именами подписок, если отправку когда-нибудь переведут на топики.
Придумывать имена для остальных событий не стали — это была бы строка, которую никто не слушает.
Отправка при этом адресная (решение kickoff 1): у топика нет ни языка, ни таймзоны, ни тумблера.

**Про склонения (§3.1).** «Қайраттың голы» требует родительного падежа, суффикс которого зависит
от последней буквы названия и кодом не выводится. Форма хранится полем `Team.name_kk_genitive`
(заполняется командой `setup_team_genitives`), а при пустом поле берётся вариант `without_case` —
формулировка, которой падеж не нужен. Русский и английский такого варианта не имеют намеренно:
решение о склонениях касалось казахского как главного языка продукта, а «Гол: Кайрат» на русском
читается нормально и не требует второго поля в модели.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from apps.devices.push_categories import PushCategory

# Язык, на котором собирается текст, если у устройства значение вне списка контракта. Казахский,
# а не русский (в отличие от фолбэка НАЗВАНИЙ в `apps/models_base.py`): там русский стоит потому,
# что источник не отдаёт казахских написаний, а здесь текст пишем мы и казахский заполнен всегда.
FALLBACK_LANGUAGE = "kk"

# Схема диплинков приложения. Разбор на клиенте готов с недели 6 и правок не требует:
# `qfl://fantasy/team` превращается в адрес `/fantasy/team`
# (`mobile/lib/core/deeplinks/deep_link.dart`).
#
# Пуш о дедлайне ведёт на СОСТАВ, а не в корень таба: с недели 11 корень — дом фэнтези
# (сводка тура и входы), а «закрепите состав» обязано открывать то, что закрепляют.
DEEP_LINK_SCHEME = "qfl"


@dataclass(frozen=True, slots=True)
class Text:
    """Шаблон текста на один язык.

    `without_case` — вариант той же строки для клуба, у которого нет склонённой формы названия.
    Пустой у всех событий, кроме гола: там он и есть обещанный фолбэк §3.1.
    """

    title: str
    body: str
    title_without_case: str = ""
    body_without_case: str = ""


@dataclass(frozen=True, slots=True)
class PushEvent:
    """Повод для пуша: к какой категории относится, что говорит и куда ведёт.

    `link` и `topic` — шаблоны: подставляются те же параметры, что и в текст. Топик пустой у
    событий, имени которым §6.4 не давал.
    """

    code: str
    category: str
    link: str
    texts: Mapping[str, Text]
    topic: str = ""
    # Параметры, без которых шаблоны не собираются. Объявлены явно, чтобы забытый параметр
    # ловился тестом реестра, а не пустой строкой в чужом пуше.
    params: tuple[str, ...] = field(default_factory=tuple)


# --- Дедлайн тура: два горизонта × три состояния состава (решение kickoff этапа 4 недели 7) ---
#
# Почему состояний три, а не два. `lineup.carry_over_squads` переносит состав прошлого тура в
# момент ЗАМОРОЗКИ, то есть уже после дедлайна. Значит «строк состава на тур нет» до дедлайна
# означает два разных будущих: человек сыграет прошлым составом и не знает об этом (`carried`)
# либо не сыграет вовсе (`empty`). Один текст на оба соврал бы одному из них, а `carried` — это
# ровно тот, кто отваливается, и напоминание адресовано прежде всего ему.
#
# Категория при этом ОДНА на горизонт: тумблер в профиле (этап 7) размножаться не должен —
# человек выключает «дедлайн за час», а не «дедлайн за час при пустом составе».
#
# Почему ни один из двух горизонтов не называет число в заголовке.
#
# Суточный: окно по коду — (2 ч, 24 ч], и пуш, отброшенный тихими часами, уходит первым проходом
# после их окончания (решение 2 этапа 3 — очереди отложенных нет). Смещение ограничено длиной
# тихих часов, то есть «сутки» превращались самое большее в 14–15 часов, и заголовок называл
# время, которого уже не осталось. Заказчик снял число 2026-09-06; тексты пришли к тому же
# приёму, которым часовой горизонт был устроен с самого начала.
#
# Почему заголовок часового горизонта не называет час. Задача §6.4 ежечасная, а дедлайны на
# круглые часы не попадают: окно расширено до 90 минут, иначе при дедлайне 18:05 пуш пришёл бы
# за пять минут до закрытия составов (решение kickoff 5). Пуш приходит за 30–90 минут, и «1 сағат
# қалды» в половине случаев было бы неправдой.

DEADLINE_24H_SET = PushEvent(
    code="deadline_24h_set",
    category=PushCategory.DEADLINE_24H,
    link=f"{DEEP_LINK_SCHEME}://fantasy/team",
    topic="fantasy_deadline",
    params=("round",),
    texts={
        "kk": Text(
            title="{round}-тур: дедлайн жақындап қалды",
            body="Құрам дайын. Дедлайнға дейін өзгертуге болады.",
        ),
        "ru": Text(
            title="{round}-й тур: дедлайн приближается",
            body="Состав готов. До дедлайна его ещё можно изменить.",
        ),
        "en": Text(
            title="Round {round}: deadline approaching",
            body="Your squad is set. You can still change it before the deadline.",
        ),
    },
)

DEADLINE_24H_CARRIED = PushEvent(
    code="deadline_24h_carried",
    category=PushCategory.DEADLINE_24H,
    link=f"{DEEP_LINK_SCHEME}://fantasy/team",
    topic="fantasy_deadline",
    params=("round",),
    texts={
        "kk": Text(
            title="{round}-тур: дедлайн жақындап қалды",
            body="Өткен турдың құрамы көшіріледі. Өзгерткіңіз келсе — үлгеріңіз.",
        ),
        "ru": Text(
            title="{round}-й тур: дедлайн приближается",
            body="Перенесём состав прошлого тура. Успейте изменить, если нужно.",
        ),
        "en": Text(
            title="Round {round}: deadline approaching",
            body="Last round's squad will carry over. Change it if you want.",
        ),
    },
)

DEADLINE_24H_EMPTY = PushEvent(
    code="deadline_24h_empty",
    category=PushCategory.DEADLINE_24H,
    link=f"{DEEP_LINK_SCHEME}://fantasy/team",
    topic="fantasy_deadline",
    params=("round",),
    texts={
        "kk": Text(
            title="{round}-тур: дедлайн жақындап қалды",
            body="Құрам жоқ: тур ұпайсыз өтеді.",
        ),
        "ru": Text(
            title="{round}-й тур: дедлайн приближается",
            body="Состава нет: тур пройдёт без очков.",
        ),
        "en": Text(
            title="Round {round}: deadline approaching",
            body="No squad yet: you will score nothing this round.",
        ),
    },
)

DEADLINE_1H_SET = PushEvent(
    code="deadline_1h_set",
    category=PushCategory.DEADLINE_1H,
    link=f"{DEEP_LINK_SCHEME}://fantasy/team",
    topic="fantasy_deadline",
    params=("round",),
    texts={
        "kk": Text(
            title="{round}-тур: дедлайн жақын",
            body="Құрам дайын. Дедлайннан кейін ол бекітіледі.",
        ),
        "ru": Text(
            title="{round}-й тур: дедлайн совсем скоро",
            body="Состав готов. После дедлайна он фиксируется.",
        ),
        "en": Text(
            title="Round {round}: deadline is close",
            body="Your squad is set. It locks at the deadline.",
        ),
    },
)

DEADLINE_1H_CARRIED = PushEvent(
    code="deadline_1h_carried",
    category=PushCategory.DEADLINE_1H,
    link=f"{DEEP_LINK_SCHEME}://fantasy/team",
    topic="fantasy_deadline",
    params=("round",),
    texts={
        "kk": Text(
            title="{round}-тур: дедлайн жақын",
            body="Өткен турдың құрамы көшіріледі. Өзгертуге әлі уақыт бар.",
        ),
        "ru": Text(
            title="{round}-й тур: дедлайн совсем скоро",
            body="Перенесём состав прошлого тура. Изменить ещё успеете.",
        ),
        "en": Text(
            title="Round {round}: deadline is close",
            body="Last round's squad will carry over. There is still time to change it.",
        ),
    },
)

DEADLINE_1H_EMPTY = PushEvent(
    code="deadline_1h_empty",
    category=PushCategory.DEADLINE_1H,
    link=f"{DEEP_LINK_SCHEME}://fantasy/team",
    topic="fantasy_deadline",
    params=("round",),
    texts={
        "kk": Text(
            title="{round}-тур: дедлайн жақын",
            body="Құрам жоқ: жинауға уақыт азайып барады.",
        ),
        "ru": Text(
            title="{round}-й тур: дедлайн совсем скоро",
            body="Состава нет: собрать его можно ещё несколько десятков минут.",
        ),
        "en": Text(
            title="Round {round}: deadline is close",
            body="No squad yet: only a few dozen minutes left to pick one.",
        ),
    },
)

ROUND_POINTS = PushEvent(
    code="round_points",
    category=PushCategory.MY_PLAYERS_POINTS,
    link=f"{DEEP_LINK_SCHEME}://fantasy/points",
    topic="series_{series_id}_points",
    params=("round", "points", "series_id"),
    # Число вынесено из фразы во всех трёх языках: «{points} очков» требовало бы ручной
    # плюрализации (1 очко / 2 очка / 5 очков), а ручная плюрализация в проекте запрещена.
    texts={
        "kk": Text(title="{round}-тур ұпайлары", body="Нәтижеңіз: {points}"),
        "ru": Text(title="Очки за {round}-й тур", body="Ваш результат: {points}"),
        "en": Text(title="Round {round} points", body="Your score: {points}"),
    },
)

ROUND_POINTS_CORRECTED = PushEvent(
    code="round_points_corrected",
    category=PushCategory.MY_PLAYERS_POINTS,
    link=f"{DEEP_LINK_SCHEME}://fantasy/points",
    topic="series_{series_id}_points",
    params=("round", "points", "series_id"),
    # Корректирующий пуш §4.3: очки пересчитались после отмены гола по VAR. Причина названа в
    # тексте — молчаливое изменение уже начисленных очков бьёт прямо в метрику доверия §1.3.
    texts={
        "kk": Text(
            title="{round}-тур ұпайлары өзгерді",
            body="Жаңа нәтиже: {points}. Матч хаттамасы түзетілді.",
        ),
        "ru": Text(
            title="Очки за {round}-й тур изменились",
            body="Новый результат: {points}. Протокол матча уточнён.",
        ),
        "en": Text(
            title="Round {round} points changed",
            body="New score: {points}. The match report was corrected.",
        ),
    },
)

FAVORITE_TEAM_GOAL = PushEvent(
    code="favorite_team_goal",
    category=PushCategory.FAVORITE_TEAM_GOALS,
    link=f"{DEEP_LINK_SCHEME}://matches/{{match_id}}",
    topic="team_{team_id}_goals",
    params=("match_id", "team_id", "team", "team_genitive", "score"),
    texts={
        "kk": Text(
            title="{team_genitive} голы",
            body="{score}",
            title_without_case="Гол: {team}",
            body_without_case="{score}",
        ),
        "ru": Text(title="Гол: {team}", body="{score}"),
        "en": Text(title="Goal: {team}", body="{score}"),
    },
)

MATCH_STARTED = PushEvent(
    code="match_started",
    category=PushCategory.MATCH_START_END,
    link=f"{DEEP_LINK_SCHEME}://matches/{{match_id}}",
    params=("match_id", "match"),
    texts={
        "kk": Text(title="Матч басталды", body="{match}"),
        "ru": Text(title="Матч начался", body="{match}"),
        "en": Text(title="Kick-off", body="{match}"),
    },
)

MATCH_FINISHED = PushEvent(
    code="match_finished",
    category=PushCategory.MATCH_START_END,
    link=f"{DEEP_LINK_SCHEME}://matches/{{match_id}}",
    params=("match_id", "score"),
    texts={
        "kk": Text(title="Матч бітті", body="{score}"),
        "ru": Text(title="Матч завершён", body="{score}"),
        "en": Text(title="Full time", body="{score}"),
    },
)

LINEUPS_PUBLISHED = PushEvent(
    code="lineups_published",
    category=PushCategory.LINEUPS,
    link=f"{DEEP_LINK_SCHEME}://matches/{{match_id}}",
    params=("match_id", "match"),
    texts={
        "kk": Text(title="Құрамдар жарияланды", body="{match}"),
        "ru": Text(title="Составы объявлены", body="{match}"),
        "en": Text(title="Line-ups are out", body="{match}"),
    },
)

EVENTS: Mapping[str, PushEvent] = {
    event.code: event
    for event in (
        DEADLINE_24H_SET,
        DEADLINE_24H_CARRIED,
        DEADLINE_24H_EMPTY,
        DEADLINE_1H_SET,
        DEADLINE_1H_CARRIED,
        DEADLINE_1H_EMPTY,
        ROUND_POINTS,
        ROUND_POINTS_CORRECTED,
        FAVORITE_TEAM_GOAL,
        MATCH_STARTED,
        MATCH_FINISHED,
        LINEUPS_PUBLISHED,
    )
}


@dataclass(frozen=True, slots=True)
class RenderedPush:
    """Собранный пуш: что человек увидит и что уедет в `data` сообщения."""

    title: str
    body: str
    link: str
    topic: str


def event(code: str) -> PushEvent:
    """Повод по коду. Неизвестный код — громкая ошибка, а не пустой пуш.

    Коды приходят из нашего же кода (задачи этапов 4 и 5), поэтому промах здесь означает
    опечатку разработчика, и молчаливый пропуск спрятал бы её до продакшена.
    """
    try:
        return EVENTS[code]
    except KeyError:
        raise LookupError(
            f"Неизвестное событие пуша: {code!r}. Известны: {sorted(EVENTS)}"
        ) from None


def render(code: str, language: str, params: Mapping[str, Any]) -> RenderedPush:
    """Собрать текст, диплинк и топик события на языке устройства.

    Отсутствующий параметр поднимает `KeyError` намеренно: пуш с дырой в тексте хуже
    неотправленного, а набор параметров у каждого события объявлен в реестре и закреплён тестом.
    """
    kind = event(code)
    text = kind.texts.get(language) or kind.texts[FALLBACK_LANGUAGE]

    # Клуб без склонённой формы названия: берём вариант, которому падеж не нужен (§3.1).
    without_case = text.title_without_case and not params.get("team_genitive")
    title = text.title_without_case if without_case else text.title
    body = text.body_without_case if without_case else text.body

    return RenderedPush(
        title=title.format(**params),
        body=body.format(**params),
        link=kind.link.format(**params),
        topic=kind.topic.format(**params) if kind.topic else "",
    )
