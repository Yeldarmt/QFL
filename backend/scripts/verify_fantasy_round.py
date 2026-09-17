"""Сверка начисления фэнтези-очков с ручным расчётом — доказательство DoD недели 4.

**Правила §4.2 применяются здесь своим кодом, независимым от `apps/fantasy/`.** Это то же
решение, что в сверке недели 2 (`scripts/verify_round.py`, где свой разбор payload вместо
парсера): движок, проверенный собственным кодом, показывает совпадение и при общей ошибке.
Поэтому здесь свои интервалы присутствия на поле, свой счёт пропущенных и своя таблица
«событие → правило». Из движка не импортируется ничего — ни `fantasy.scoring`, ни
`ingest.aggregation`, откуда движок берёт минуты.

Одного независимого кода мало: две реализации, написанные одним человеком, могут одинаково
неверно прочитать ТЗ, и «0 расхождений» доказывало бы только это. Поэтому нижний якорь —
`HAND_POINTS`: очки одного матча тура, посчитанные руками по тексту §4.2 и выписанные
числами. Сверка идёт в три звена: **руки → независимый счёт → движок**.

Коэффициенты (`ScoringRules`) — общий вход обеих сторон, а не проверяемый код: §11 держит
их в БД, и спор бывает не о числе за гол, а о том, сколько раз правило сработало.

Что доказывается (§10, DoD недели 4):
  • очки по каждому игроку тура совпадают с ручным расчётом;
  • три пересчёта подряд не меняют ни одного начисления и ни одного итога;
  • отмена гола после VAR уменьшает итог ровно на стоимость гола и ассиста.

Тур 22 в фэнтези-серию не входит, туров и составов на нём нет, поэтому сверка строит их
сама — серию, цены, тур, команды и составы — и **откатывает транзакцию в конце**: живая
база после прогона остаётся ровно такой, какой была.

Запуск (из /app):  python -m scripts.verify_fantasy_round --round 22
"""

from __future__ import annotations

import argparse
import os
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

# --- Своя копия справочников. Намеренный дубль констант рантайма ради независимости. ---

FULL_TIME = 90
CLEAN_SHEET_FROM = 60
CONCEDED_STEP = 2
CAPTAIN_DOUBLE = 2
CAPTAIN_TRIPLE = 3

STATUS_FINISHED = "finished"
STATUS_TECHNICAL_DEFEAT = "technical_defeat"
STATUSES_LIVE = ("live", "halftime")

TYPE_GOAL = "goal"
TYPE_PENALTY_GOAL = "penalty_goal"
TYPE_OWN_GOAL = "own_goal"
TYPE_SUBSTITUTION = "substitution"
TYPES_SCORING = (TYPE_GOAL, TYPE_PENALTY_GOAL)
TYPES_SENT_OFF = ("red_card", "second_yellow")

# Событие матча → правило, которое оно включает. Замена очков не приносит: она нужна
# только для вывода минут, и своего правила у неё нет.
RULE_OF_EVENT = {
    TYPE_OWN_GOAL: "own_goal",
    "penalty_missed": "penalty_missed",
    "yellow_card": "yellow_card",
    "second_yellow": "second_yellow",
    "red_card": "red_card",
}

RULE_APPEARANCE = "appearance"
RULE_PLAYED_60 = "played_60"
RULE_GOAL = "goal"
RULE_ASSIST = "assist"
RULE_CLEAN_SHEET = "clean_sheet"
RULE_CONCEDED = "goals_conceded"

POSITION_GK = "GK"
POSITION_DEF = "DEF"
POSITION_MID = "MID"
POSITION_FWD = "FWD"

# Схема стартовой одиннадцатки (§4.1) — здесь она не проверяется, а соблюдается при сборке
# составов сверки: 11 игроков, один вратарь, минимум три защитника, минимум один нападающий.
STARTING_SIZE = 11
MIN_DEFENDERS = 3
MIN_FORWARDS = 1
BENCH_SIZE = 4
SQUAD_SIZE = STARTING_SIZE + BENCH_SIZE

# Состав, по которому читается критерий §10 про отмену гола: из отменяемого матча в нём
# только автор гола и ассистент, поэтому падение итога равно ровно их стоимости.
VAR_TEAM_LABEL = "состав под VAR"

# Сколько игроков тура сверка НАМЕРЕННО не отдаёт ни одной команде (неделя 8, этап 3).
# До этапа очки такого игрока считались и выбрасывались фан-аутом по владельцам, поэтому
# покрывающие составы недели 4 закрывали собой ровно тот случай, который теперь и надо
# проверить: у непокрытых не должно быть ни одного начисления команде — и обязана быть
# строка `PlayerRoundPoints` с очками, совпадающими с ручным расчётом.
UNOWNED_SIZE = 5


# --- Ручной расчёт: якорь всей сверки ------------------------------------------------
#
# Якорь свой у каждого тура: сверка гоняется по разным турам, а руками считается матч
# ИЗ ЭТОГО тура — иначе «руки» проверяли бы чужие данные. Тура без якоря сверка не
# проходит молча (см. `check_hand_table`): пропуск нижнего звена и есть тот случай, когда
# независимая реализация и движок могут одинаково неверно прочитать §4.2 и совпасть.
#
# Матч тура 22 «Атырау» — «Окжетпес» (0:2), 15 событий, 46 заявок. Числа ниже посчитаны
# руками по тексту §4.2 и коэффициентам набора правил: gol MID 5 / FWD 4, ассист 3, сухой
# матч GK 6 / DEF 4 / MID 1 / FWD 0, «вышел на поле» 1, «60+» 2, каждые два пропущенных
# −1 вратарю и защитнику, жёлтая −1.
#
# Разбор минут (интервал полуоткрытый — минута замены принадлежит вышедшему):
#   45' ушли Кереев и Енсебаев, вышли Ткаченко и Омиртаев; 60' ушли Абдуманнонов и
#   Совпель, вышли Воменко и Муканов; 61' ушёл Бурибаев, вышел Нургалиев; 74' ушли Девенс
#   и Максимович, вышли Станич и Труфанов; 76' ушёл Садовский, вышел Жангылышбай;
#   89' ушли Офори и Пантелич, вышли Сейткалиев и Абдулла.
# Голы Окжетпеса на 77' и 87', оба с ассистом Воменко. «Атырау» пропустил два — это одна
# полная пара, −1 каждому, кто был на поле в обе минуты. Ткаченко вышел на 45' и попал под
# обе, Кереев ушёл на 45' и не попал ни под одну.
#
# Нулевые начисления не сохраняются (решение этапа 2), поэтому «сухой матч нападающего: 0»
# в таблице отсутствует, а не стоит нулём: Девенс и Максимович ушли до первого гола.
HAND_MATCH_22 = ("Атырау", "Окжетпес")
HAND_POINTS_22: dict[str, dict[str, int]] = {
    # «Окжетпес» — не пропустил, сухой матч всей обороне.
    "Мирослав Лобанцев": {RULE_PLAYED_60: 2, RULE_CLEAN_SHEET: 6},
    "Леонардо Де Ассунсау": {RULE_PLAYED_60: 2, RULE_CLEAN_SHEET: 4},
    "Иван Кузьмичев": {RULE_PLAYED_60: 2, RULE_CLEAN_SHEET: 4},
    "Дмитрий Бородин": {RULE_PLAYED_60: 2, RULE_CLEAN_SHEET: 1, RULE_GOAL: 5},
    "Марсио Родригес Веласко": {RULE_PLAYED_60: 2, RULE_CLEAN_SHEET: 1},
    "Владислав Васильев": {RULE_PLAYED_60: 2, RULE_CLEAN_SHEET: 1},
    "Нургайни Бурибаев": {RULE_PLAYED_60: 2, RULE_CLEAN_SHEET: 1},
    "Василий Совпель": {RULE_PLAYED_60: 2, RULE_CLEAN_SHEET: 1},
    "Бектемир Абдуманнонов": {RULE_PLAYED_60: 2, RULE_CLEAN_SHEET: 1},
    "Всеволод Садовский": {RULE_PLAYED_60: 2},
    "Мохаммед Енсебаев": {RULE_APPEARANCE: 1},
    "Оралхан Омиртаев": {RULE_APPEARANCE: 1, RULE_GOAL: 4},
    "Владимир Воменко": {RULE_APPEARANCE: 1, RULE_ASSIST: 6},
    "Саян Муканов": {RULE_APPEARANCE: 1},
    "Еркебулан Нургалиев": {RULE_APPEARANCE: 1},
    "Тохтар Жангылышбай": {RULE_APPEARANCE: 1},
    # «Атырау» — пропустил два.
    "Егор Хаткевич": {RULE_PLAYED_60: 2, RULE_CONCEDED: -1},
    "Санжар Сатанов": {RULE_PLAYED_60: 2, RULE_CONCEDED: -1},
    "Куаныш Калмуратов": {RULE_PLAYED_60: 2, RULE_CONCEDED: -1},
    "Франьо Прце": {RULE_PLAYED_60: 2, RULE_CONCEDED: -1},
    "Риливан Ойнидамола Рабиу": {RULE_PLAYED_60: 2, "yellow_card": -1},
    "Константин Дорофеев": {RULE_PLAYED_60: 2, "yellow_card": -1},
    "Эбенезер Офори": {RULE_PLAYED_60: 2},
    "Дорде Пантелич": {RULE_PLAYED_60: 2},
    "Энрики Сарменге Девенс": {RULE_PLAYED_60: 2},
    "Джордже Максимович": {RULE_PLAYED_60: 2},
    "Егор Ткаченко": {RULE_APPEARANCE: 1, RULE_CONCEDED: -1},
    "Бейбит Кереев": {RULE_APPEARANCE: 1},
    "Мато Станич": {RULE_APPEARANCE: 1},
    "Ян Труфанов": {RULE_APPEARANCE: 1, "yellow_card": -1},
    "Асылбек Сейткалиев": {RULE_APPEARANCE: 1},
    "Айбар Абдулла": {RULE_APPEARANCE: 1},
}


# Матч тура 1 «Актобе» — «Тобыл» (4:1), 17 событий, 49 заявок. Реальные данные сезона
# (фикстура `season_2026.json`, туры 1–2 — единственные, где протоколы настоящие), поэтому
# якорь недели 8 считается здесь, а не берётся с мок-тура 22: числа DoD обязаны стоять на
# том же, на чём стоит продукт.
#
# Разбор минут (интервал полуоткрытый — минута замены принадлежит вышедшему):
#   39' красная Мякишу — он покидает поле; 52' ушёл Жуков, вышел Корзун; 62' ушёл Марат,
#   вышел Жумашев; 63' ушли Жагоров, Хебай и Гуерра, вышли Сиссе, Милованович и Зуев;
#   71' ушли Соса и Зелькович, вышли Луиш Карлуш и Сейдахмет; 80' ушли Альварес и
#   Танжариков, вышли Байдавлетов и Кикбаев; 83' ушёл Тагыберген, вышел Усенов.
# Голы «Актобе» на 24' (Соса, ассист Шушеначева), 46' (Зелькович, ассист Сосы), 68'
# (Досмагамбетов), 74' (Ордец); «Тобыл» забил на 72' (Жумашев, ассист Зуева).
#
# «Тобыл» пропустил четыре — это две полные пары, −2 вратарю и защитникам, которые были на
# поле во все четыре минуты. Сиссе вышел на 63' и попал под две (68', 74') — одна пара, −1.
# Полузащитникам и нападающим пропущенные не считаются вовсе (коэффициент 0), поэтому у
# Тагыбергена и Хебая пропущенных в таблице нет, хотя мячи при них влетали.
# «Актобе» пропустил один — пары нет ни у кого; сухой матч остался только у тех, кто ушёл
# до 72-й минуты и отыграл свои 60: это Соса (нападающий, коэффициент 0 — строки нет) и
# Зелькович. Жуков ушёл на 52' и до «60+» не дотянул, поэтому сухого матча не получил.
#
# Позиции взяты замороженными ценой, а не из заявки на матч (решение этапа 2 недели 4), и
# матч на этом проверяется дважды: Жумашев заявлен защитником, а в справочнике он
# полузащитник — его гол стоит 5, а не 6; Сиссе заявлен полузащитником, а в справочнике
# защитник — ему единственному из вышедших идут пропущенные.
HAND_MATCH_R1 = ("Актобе", "Тобыл")
HAND_POINTS_R1: dict[str, dict[str, int]] = {
    # «Актобе» — пропустил один, на 72-й.
    "Даниель Соса": {RULE_PLAYED_60: 2, RULE_GOAL: 4, RULE_ASSIST: 3},
    "Айдин Зелькович": {RULE_PLAYED_60: 2, RULE_CLEAN_SHEET: 1, RULE_GOAL: 5},
    "Артур Шушеначев": {RULE_PLAYED_60: 2, RULE_ASSIST: 3},
    "Дмитрий Топалов": {RULE_PLAYED_60: 2},
    "Александр Заруцкий": {RULE_PLAYED_60: 2},
    "Иван Ордец": {RULE_PLAYED_60: 2, RULE_GOAL: 6},
    "Георгий Жуков": {RULE_APPEARANCE: 1},
    "Пабло Альварес Гарсия": {RULE_PLAYED_60: 2},
    "Темирлан Ерланов": {RULE_PLAYED_60: 2},
    "Тимур Досмагамбетов": {RULE_PLAYED_60: 2, RULE_GOAL: 6},
    "Адильхан Танжариков": {RULE_PLAYED_60: 2},
    "Никита Корзун": {RULE_APPEARANCE: 1},
    "Луиш Карлуш Алмейда да Кунья": {RULE_APPEARANCE: 1},
    "Еркебулан Сейдахмет": {RULE_APPEARANCE: 1, "yellow_card": -1},
    "Аян Байдавлетов": {RULE_APPEARANCE: 1},
    "Мирам Кикбаев": {RULE_APPEARANCE: 1},
    # «Тобыл» — пропустил четыре и остался в десятером с 39-й.
    "Султан Бусурманов": {RULE_PLAYED_60: 2, RULE_CONCEDED: -2},
    "Роман Асранкулов": {RULE_PLAYED_60: 2, RULE_CONCEDED: -2},
    "Неманья Кавнич": {RULE_PLAYED_60: 2, RULE_CONCEDED: -2},
    "Папе Алиун Ндиайе": {RULE_PLAYED_60: 2, RULE_CONCEDED: -2},
    "Александр Марочкин": {RULE_PLAYED_60: 2, RULE_CONCEDED: -2},
    "Максим Мякиш": {RULE_APPEARANCE: 1, "red_card": -3},
    "Асхат Тагыберген": {RULE_PLAYED_60: 2},
    "Дамир Марат": {RULE_PLAYED_60: 2},
    "Наурызбек Жагоров": {RULE_PLAYED_60: 2},
    "Луис Гуерра": {RULE_PLAYED_60: 2},
    "Рубин Хебай": {RULE_PLAYED_60: 2},
    "Жаслан Жумашев": {RULE_APPEARANCE: 1, RULE_GOAL: 5},
    "Абдулай Сиссе": {RULE_APPEARANCE: 1, RULE_CONCEDED: -1},
    "Урош Милованович": {RULE_APPEARANCE: 1},
    "Александр Зуев": {RULE_APPEARANCE: 1, RULE_ASSIST: 3},
    "Данияр Усенов": {RULE_APPEARANCE: 1},
}


# Матч тура 2 «Улытау» — «Кызылжар» (1:0), 15 событий, 43 заявки. Второй якорь взят со
# счётом «в ноль» намеренно: в туре 1 сухого матча нет ни у кого, а это самое дорогое
# правило обороны (§4.2: вратарю 6, защитнику 4) и единственное, где цена зависит и от
# позиции, и от шестидесяти минут одновременно.
#
# Разбор минут: 63' ушёл Гомис, вышел Губарев; 66' ушёл Харада, вышел Таубай; 70' ушли
# Сламбеков и Соколенко, вышли Перцух и Адиль; 77' ушли Киши и Бугулов, вышли Абылайхан и
# Афанасенко; 87' ушёл Козленко, вышел Валгушев; 90' ушли Вачиберадзе и Смитх Медина,
# вышли Нурсултанов и Муканбетжанов. Единственный гол — 13' Бугулов, без ассистента.
#
# «Улытау» не пропустил, поэтому сухой матч у всей его обороны и у полузащиты; у Смитх
# Медины строки нет — нападающему сухой матч стоит 0. Вышедшим на 66-й и позже сухой матч
# не идёт: до шестидесяти минут они не доиграли. Нурсултанов и Муканбетжанов вышли на 90-й
# и отыграли ноль минут — им причитается ровно «вышел на поле» (§4.2 платит за выход).
# «Кызылжар» пропустил один: пары нет, сухого матча нет ни у кого, у Губарева гол влетел
# до его выхода — на пропущенные это не влияет всё равно, пара не собралась.
HAND_MATCH_R2 = ("Улытау", "Кызылжар")
HAND_POINTS_R2: dict[str, dict[str, int]] = {
    # «Улытау» — не пропустил, сухой матч всей обороне и полузащите.
    "Дмитрий Непогодов": {RULE_PLAYED_60: 2, RULE_CLEAN_SHEET: 6},
    "Сергей Кейлер": {RULE_PLAYED_60: 2, RULE_CLEAN_SHEET: 4},
    "Максим Чалкин": {RULE_PLAYED_60: 2, RULE_CLEAN_SHEET: 4, "yellow_card": -1},
    "Котаро Киши": {RULE_PLAYED_60: 2, RULE_CLEAN_SHEET: 1},
    "Бека Вачиберадзе": {RULE_PLAYED_60: 2, RULE_CLEAN_SHEET: 1, "yellow_card": -1},
    "Ариагнер Стивен Смитх Медина": {RULE_PLAYED_60: 2},
    "Хироки Харада": {RULE_PLAYED_60: 2, RULE_CLEAN_SHEET: 1},
    "Артур Бугнон": {RULE_PLAYED_60: 2, RULE_CLEAN_SHEET: 1},
    "Глеб Бухал": {RULE_PLAYED_60: 2, RULE_CLEAN_SHEET: 4},
    "Георгий Бугулов": {
        RULE_PLAYED_60: 2,
        RULE_CLEAN_SHEET: 4,
        RULE_GOAL: 6,
        "yellow_card": -1,
    },
    "Давид Мартин Анане": {RULE_PLAYED_60: 2, RULE_CLEAN_SHEET: 4},
    "Абзал Таубай": {RULE_APPEARANCE: 1},
    "Рамазан Абылайхан": {RULE_APPEARANCE: 1},
    "Вадим Афанасенко": {RULE_APPEARANCE: 1},
    "Куандык Нурсултанов": {RULE_APPEARANCE: 1},
    "Абзал Муканбетжанов": {RULE_APPEARANCE: 1},
    # «Кызылжар» — пропустил один, пара не собралась.
    "Дмитрий Челядник": {RULE_PLAYED_60: 2},
    "Демият Сламбеков": {RULE_PLAYED_60: 2, "yellow_card": -1},
    "Евгений Макаренко": {RULE_PLAYED_60: 2},
    "Йоханнес Бьорталид": {RULE_PLAYED_60: 2},
    "Дамьян Краишник": {RULE_PLAYED_60: 2},
    "Анатолий Козленко": {RULE_PLAYED_60: 2},
    "Неделько Пищевич": {RULE_PLAYED_60: 2},
    "Пламен Галабов": {RULE_PLAYED_60: 2},
    "Хоноре Гомис": {RULE_PLAYED_60: 2},
    "Александр Соколенко": {RULE_PLAYED_60: 2},
    "Эдгард Анге Этиен Бугре": {RULE_PLAYED_60: 2},
    "Никита Губарев": {RULE_APPEARANCE: 1, "yellow_card": -1},
    "Юрий Перцух": {RULE_APPEARANCE: 1},
    "Аслан Адиль": {RULE_APPEARANCE: 1},
    "Глеб Валгушев": {RULE_APPEARANCE: 1},
}


# Тур → его ручной расчёт. Тур, которого здесь нет, сверка проходит с расхождением: без
# нижнего звена «0 расхождений» доказывало бы только согласие двух реализаций между собой.
HAND_ANCHORS: dict[int, tuple[tuple[str, str], dict[str, dict[str, int]]]] = {
    1: (HAND_MATCH_R1, HAND_POINTS_R1),
    2: (HAND_MATCH_R2, HAND_POINTS_R2),
    22: (HAND_MATCH_22, HAND_POINTS_22),
}


# --- Данные матча, отвязанные от моделей ----------------------------------------------
#
# Счёт идёт по этим структурам, а не по объектам Django: так независимая реализация
# проверяется тестом на выдуманных данных и не может нечаянно позвать метод модели,
# в котором живёт логика движка.


@dataclass(frozen=True, slots=True)
class Slot:
    """Строка заявки на матч."""

    player_id: int
    team_id: int
    is_starter: bool


@dataclass(frozen=True, slots=True)
class Event:
    """Событие матча. У замены `related_player_id` — тот, кто вышел на поле."""

    pk: int
    minute: int
    event_type: str
    team_id: int
    player_id: int
    related_player_id: int | None
    assist_player_id: int | None
    is_voided: bool


@dataclass(frozen=True, slots=True)
class MatchData:
    pk: int
    label: str
    status: str
    minute: int | None
    slots: tuple[Slot, ...]
    events: tuple[Event, ...]


# Ключ начисления: игрок, правило, отменено ли. Значение — сумма очков по этому ключу.
Points = dict[tuple[int, str, bool], int]


def coefficient(rules: dict[str, Any], code: str, position: str) -> int:
    """Сколько стоит правило [code] игроку позиции [position].

    Своя копия чтения набора: значение бывает числом (одинаково для всех) или словарём по
    позициям. Правила, которого в наборе нет, не существует — оно стоит ноль.
    """
    value = rules.get(code)
    if isinstance(value, dict):
        value = value.get(position)
    return value if isinstance(value, int) else 0


def played_to(match: MatchData) -> int | None:
    """До какой минуты матч отыгран; `None` — очков он не приносит."""
    if match.status == STATUS_FINISHED:
        return FULL_TIME
    if match.status in STATUSES_LIVE:
        return match.minute or 0
    return None


def time_on_pitch(match: MatchData, until: int) -> dict[int, tuple[int, int]]:
    """Кто с какой по какую минуту был на поле: игрок → (вышел, ушёл).

    Стартовый начинает с нулевой минуты, вышедший на замену — с минуты своего выхода.
    Уходит с поля по своей замене, по красной или по второй жёлтой, иначе играет до
    [until]. Не вышедший на поле в результат не попадает вовсе: §4.2 платит за выход, а
    не за место в заявке.

    Отменённые события в расчёт не идут: отменённая замена не укорачивает игроку минуты.
    """
    ordered = sorted(
        (event for event in match.events if not event.is_voided),
        key=lambda event: (event.minute, event.pk),
    )
    came_on: dict[int, int] = {}
    went_off: dict[int, int] = {}
    for event in ordered:
        if event.event_type == TYPE_SUBSTITUTION:
            went_off[event.player_id] = event.minute
            if event.related_player_id is not None:
                came_on[event.related_player_id] = event.minute
        elif event.event_type in TYPES_SENT_OFF:
            went_off[event.player_id] = event.minute

    on_pitch: dict[int, tuple[int, int]] = {}
    for slot in match.slots:
        if slot.is_starter:
            start = 0
        elif slot.player_id in came_on:
            start = came_on[slot.player_id]
        else:
            continue
        on_pitch[slot.player_id] = (start, min(went_off.get(slot.player_id, until), until))
    return on_pitch


def _was_on_pitch(start: int, end: int, minute: int) -> bool:
    """Был ли игрок на поле в эту минуту.

    Доигравшему до конца принадлежит и добавленное время: источник отдаёт его как 90+, и
    гол на 93-й минуте забит при тех, кто оставался на поле.
    """
    if minute < start:
        return False
    return True if end >= FULL_TIME else minute < end


def conceded_by(match: MatchData, slot: Slot, start: int, end: int) -> int:
    """Сколько мячей пропущено, пока игрок был на поле.

    Пропущенным считается гол соперника и автогол своей команды — то есть мяч, побывавший
    в воротах игрока, независимо от того, кто его туда отправил.
    """
    conceded = 0
    for event in match.events:
        if event.is_voided or not _was_on_pitch(start, end, event.minute):
            continue
        opponent_scored = event.event_type in TYPES_SCORING and event.team_id != slot.team_id
        scored_at_own = event.event_type == TYPE_OWN_GOAL and event.team_id == slot.team_id
        if opponent_scored or scored_at_own:
            conceded += 1
    return conceded


def match_points(match: MatchData, rules: dict[str, Any], positions: dict[int, str]) -> Points:
    """Все начисления одного матча по §4.2 — независимо от движка.

    Матч, присуждённый технически, не приносит очков никому: события в нём настоящие, но
    заявок нет, и минуты, сухой матч и пропущенные считать не из чего (решение этапа 2).
    Игрок без позиции в серии очков не получает — купить его нельзя.
    """
    if match.status == STATUS_TECHNICAL_DEFEAT:
        return {}
    until = played_to(match)
    if until is None:
        return {}

    points: Points = {}

    def add(player_id: int, rule: str, value: int, *, voided: bool = False) -> None:
        # Ноль в расшифровку не пишется: строка «сухой матч нападающего: 0» ничего не
        # объясняет (решение этапа 2).
        if value:
            points[(player_id, rule, voided)] = points.get((player_id, rule, voided), 0) + value

    slots = {slot.player_id: slot for slot in match.slots}
    for player_id, (start, end) in time_on_pitch(match, until).items():
        position = positions.get(player_id)
        if position is None:
            continue
        minutes = max(end - start, 0)
        full_shift = minutes >= CLEAN_SHEET_FROM
        # §4.2 даёт либо 1 очко за выход, либо 2 за час на поле, а не 1 + 2.
        appearance = RULE_PLAYED_60 if full_shift else RULE_APPEARANCE
        add(player_id, appearance, coefficient(rules, appearance, position))

        conceded = conceded_by(match, slots[player_id], start, end)
        if full_shift and conceded == 0:
            add(player_id, RULE_CLEAN_SHEET, coefficient(rules, RULE_CLEAN_SHEET, position))
        pairs = conceded // CONCEDED_STEP
        if pairs:
            add(player_id, RULE_CONCEDED, coefficient(rules, RULE_CONCEDED, position) * pairs)

    # Событийные награды считаются и по отменённым событиям: за отменённое начисляется
    # помеченная награда, которая в итог не входит, но остаётся строкой расшифровки (§4.3).
    for event in match.events:
        scorer_position = positions.get(event.player_id)
        if event.event_type in TYPES_SCORING:
            if scorer_position is not None:
                add(
                    event.player_id,
                    RULE_GOAL,
                    coefficient(rules, RULE_GOAL, scorer_position),
                    voided=event.is_voided,
                )
            assist_id = event.assist_player_id
            assist_position = positions.get(assist_id) if assist_id is not None else None
            if assist_id is not None and assist_position is not None:
                add(
                    assist_id,
                    RULE_ASSIST,
                    coefficient(rules, RULE_ASSIST, assist_position),
                    voided=event.is_voided,
                )
            continue
        rule = RULE_OF_EVENT.get(event.event_type)
        if rule is not None and scorer_position is not None:
            add(
                event.player_id,
                rule,
                coefficient(rules, rule, scorer_position),
                voided=event.is_voided,
            )
    return points


def round_points(
    matches: list[MatchData], rules: dict[str, Any], positions: dict[int, str]
) -> Points:
    """Начисления всего тура."""
    total: Points = {}
    for match in matches:
        for key, value in match_points(match, rules, positions).items():
            total[key] = total.get(key, 0) + value
    return total


def live_points_by_player(points: Points) -> dict[int, int]:
    """Сколько заработал каждый игрок без отменённых начислений."""
    earned: dict[int, int] = {}
    for (player_id, _, voided), value in points.items():
        if not voided:
            earned[player_id] = earned.get(player_id, 0) + value
    return earned


def appeared_in(matches: list[MatchData]) -> set[int]:
    """Кто выходил на поле в турe — по всем его матчам."""
    appeared: set[int] = set()
    for match in matches:
        until = played_to(match)
        if until is None or match.status == STATUS_TECHNICAL_DEFEAT:
            continue
        appeared |= set(time_on_pitch(match, until))
    return appeared


# --- Отчёт ----------------------------------------------------------------------------


@dataclass
class Diff:
    """Одно расхождение: где, что у движка, что в независимом расчёте."""

    where: str
    field: str
    engine: object
    expected: object


@dataclass
class Report:
    round_number: int
    matches: int = 0
    players_checked: int = 0
    players_scored: int = 0
    entries_checked: int = 0
    hand_players: int = 0
    hand_match: str = ""
    player_rows: int = 0
    unowned: int = 0
    unowned_note: str = ""
    teams_checked: int = 0
    recalculations: int = 0
    queries: int = 0
    voided_note: str = ""
    voided_price: int = 0
    survivors: str = ""
    diffs: list[Diff] = field(default_factory=list)

    def add(self, where: str, name: str, engine: object, expected: object) -> None:
        if engine != expected:
            self.diffs.append(Diff(where, name, engine, expected))


# --- Составы сверки -------------------------------------------------------------------


@dataclass
class PlannedTeam:
    """Состав, собранный сверкой, и то, каким должен выйти его итог.

    `counted` и `captain_multiplier` заданы построением, а не спрошены у движка: замысел
    «этот стартовый не выходил на поле, его меняет первый со скамейки» — часть ожидания,
    и вычислять его тем же кодом, который проверяется, значило бы сверять движок с ним же.
    """

    label: str
    starters: list[int]
    bench: list[int]
    captain: int | None
    vice_captain: int | None
    counted: list[int]
    captain_multiplier: int = CAPTAIN_DOUBLE
    transfer_cost: int = 0
    chip: str | None = None

    def expected_total(self, earned: dict[int, int]) -> tuple[int, int]:
        """Ожидаемые (`points`, `total`) команды: зачёт, капитан, штраф за трансферы.

        Ручной корректировки (§4.3) здесь нет намеренно, и это не пробел. Сверка доказывает,
        что движок правильно считает по данным матчей, а корректировка — как раз узаконенное
        отступление от расчёта, внесённое человеком: складывать её сюда значило бы проверять
        движок его же собственной поправкой. Команды сверка заводит свои и в этой же
        транзакции откатывает, так что корректировок у них не бывает; направь её на тур с
        живыми командами — и расхождение в итоге будет означать правку администратора, а не
        ошибку движка.
        """
        points = sum(earned.get(player_id, 0) for player_id in self.counted)
        bonus = (
            earned.get(self.captain, 0) * (self.captain_multiplier - 1)
            if self.captain is not None
            else 0
        )
        return points, points + bonus - self.transfer_cost


class Bench:
    """Раздатчик игроков по позициям — чтобы составы собирались без повторов внутри себя."""

    def __init__(self, by_position: dict[str, list[int]]) -> None:
        self._by_position = {position: list(ids) for position, ids in by_position.items()}
        self._cursor: Counter[str] = Counter()

    def take(self, position: str, used: set[int], exclude: set[int]) -> int:
        pool = self._by_position.get(position, [])
        while self._cursor[position] < len(pool):
            player_id = pool[self._cursor[position]]
            self._cursor[position] += 1
            if player_id not in used and player_id not in exclude:
                used.add(player_id)
                return player_id
        raise LookupError(f"в туре не осталось свободных игроков позиции {position}")


def compose(
    bench: Bench,
    positions: dict[int, str],
    seeds: list[int],
    exclude: set[int] | None = None,
) -> tuple[list[int], list[int]]:
    """Собрать 11 стартовых по схеме §4.1 и 4 игроков скамейки вокруг заданных `seeds`."""
    excluded = exclude or set()
    used = set(seeds)
    starters = list(seeds)
    counts = Counter(positions[player_id] for player_id in starters)

    def need(position: str, target: int) -> None:
        while counts[position] < target:
            starters.append(bench.take(position, used, excluded))
            counts[position] += 1

    need(POSITION_GK, 1)
    need(POSITION_DEF, MIN_DEFENDERS)
    need(POSITION_FWD, MIN_FORWARDS)
    while len(starters) < STARTING_SIZE:
        starters.append(bench.take(POSITION_MID, used, excluded))
        counts[POSITION_MID] += 1

    reserves = [bench.take(POSITION_GK, used, excluded)]
    for position in (POSITION_DEF, POSITION_MID, POSITION_FWD):
        reserves.append(bench.take(position, used, excluded))
    return starters, reserves


# --- Загрузка живых данных ------------------------------------------------------------


def load_match(match: Any) -> MatchData:
    """Матч из базы в структуры сверки. Единственное место, где сверка знает о моделях."""
    return MatchData(
        pk=match.pk,
        label=f"{match.home_team.name_ru} — {match.away_team.name_ru}",
        status=match.status,
        minute=match.minute,
        slots=tuple(
            Slot(player_id=row.player_id, team_id=row.team_id, is_starter=row.is_starter)
            for row in match.lineups.all()
        ),
        events=tuple(
            Event(
                pk=row.pk,
                minute=row.minute,
                event_type=row.event_type,
                team_id=row.team_id,
                player_id=row.player_id,
                related_player_id=row.related_player_id,
                assist_player_id=row.assist_player_id,
                is_voided=row.is_voided,
            )
            for row in match.events.all()
        ),
    )


def with_voided(match: MatchData, event_pk: int) -> MatchData:
    """Тот же матч, но названное событие отменено — вход для независимого пересчёта."""
    events = tuple(
        Event(
            pk=event.pk,
            minute=event.minute,
            event_type=event.event_type,
            team_id=event.team_id,
            player_id=event.player_id,
            related_player_id=event.related_player_id,
            assist_player_id=event.assist_player_id,
            is_voided=event.is_voided or event.pk == event_pk,
        )
        for event in match.events
    )
    return MatchData(
        pk=match.pk,
        label=match.label,
        status=match.status,
        minute=match.minute,
        slots=match.slots,
        events=events,
    )


def check_hand_table(
    matches: list[MatchData],
    rules: dict[str, Any],
    names: dict[int, str],
    positions: dict[int, str],
    round_number: int,
    report: Report,
) -> None:
    """Сверить независимый счёт с числами, посчитанными руками (`HAND_ANCHORS`).

    Нижнее звено цепочки: без него независимая реализация и движок могли бы одинаково
    неверно прочитать §4.2 и совпасть.
    """
    anchor = HAND_ANCHORS.get(round_number)
    if anchor is None:
        # Молчаливый пропуск здесь стоил бы всей сверки: она напечатала бы «0 расхождений»,
        # проверив движок только собственным кодом.
        report.add(
            "ручной расчёт", f"таблица тура {round_number}", "нет", "матч, посчитанный руками"
        )
        return
    (home, away), hand_points = anchor
    hand_match = next((m for m in matches if m.label == f"{home} — {away}"), None)
    if hand_match is None:
        report.add("ручной расчёт", "матч", None, f"{home} — {away} в туре")
        return

    in_match = {slot.player_id for slot in hand_match.slots}
    by_name: dict[str, int] = {}
    for player_id in in_match:
        name = names[player_id]
        if name in by_name:
            # Таблица ручного расчёта опирается на имена: тёзка в одном матче сделал бы
            # её двусмысленной, и молчать об этом нельзя (§11).
            report.add("ручной расчёт", f"тёзки в матче: {name}", "два игрока", "один игрок")
            return
        by_name[name] = player_id

    computed: dict[str, dict[str, int]] = {}
    for (player_id, rule, voided), value in match_points(hand_match, rules, positions).items():
        if not voided:
            computed.setdefault(names[player_id], {})[rule] = value

    report.hand_players = len(hand_points)
    report.hand_match = f"{home} — {away}"
    for name, expected in hand_points.items():
        if name not in by_name:
            report.add("ручной расчёт", f"{name}: в заявке матча", "нет", "есть")
            continue
        report.add(f"ручной расчёт: {name}", "начисления", computed.get(name, {}), expected)
    for name in computed.keys() - hand_points.keys():
        report.add(f"ручной расчёт: {name}", "начисления", computed[name], "не посчитан руками")


def engine_points(fantasy_round: Any, report: Report) -> Points:
    """Начисления движка, сведённые к тому же виду, что и независимый расчёт.

    Попутно проверяется, что одно и то же начисление одинаково у всех владельцев игрока:
    строки пишутся каждой команде отдельно, и разойтись они не имеют права.
    """
    from apps.fantasy.models import FantasyPointsEntry

    by_key: dict[tuple[int, str, bool], dict[int, int]] = {}
    rows = FantasyPointsEntry.objects.filter(round=fantasy_round).values_list(
        "team_id", "player_id", "rule_code", "is_voided", "points"
    )
    entries = 0
    for team_id, player_id, rule_code, is_voided, value in rows:
        entries += 1
        owners = by_key.setdefault((player_id, rule_code, is_voided), {})
        owners[team_id] = owners.get(team_id, 0) + value
    report.entries_checked = entries

    points: Points = {}
    for key, owners in by_key.items():
        values = set(owners.values())
        if len(values) > 1:
            report.add(f"игрок {key[0]}, правило {key[1]}", "у разных владельцев", values, "одно")
        points[key] = next(iter(values))
    return points


def compare_points(engine: Points, expected: Points, report: Report, stage: str) -> None:
    """Сверить начисления движка с независимым расчётом — ключ за ключом."""
    for key in engine.keys() | expected.keys():
        player_id, rule, voided = key
        where = f"{stage}: игрок {player_id}, правило {rule}" + (", отменено" if voided else "")
        report.add(where, "очки", engine.get(key), expected.get(key))


def owned_only(points: Points, unowned: set[int]) -> Points:
    """Начисления без игроков, которых сверка намеренно никому не отдала.

    Начисление пишется команде, поэтому у непокрытого игрока строк нет по определению —
    сравнивать с ним движок значило бы требовать того, чего правила не обещают. Что у него
    их действительно ноль, проверяется отдельной строкой отчёта, а не отсутствием проверки.
    """
    return {key: value for key, value in points.items() if key[0] not in unowned}


def check_player_points(
    fantasy_round: Any,
    earned: dict[int, int],
    appeared: set[int],
    unowned: set[int],
    names: dict[int, str],
    report: Report,
    stage: str,
) -> None:
    """Очки игрока за тур (`PlayerRoundPoints`) против независимого расчёта — критерий недели 8.

    Набор строк задаётся вышедшими на поле, а не заработавшими: отыгравший без начислений
    обязан получить честный ноль, иначе он выпадет из формы (этап 3). Поэтому ожидаемый
    набор здесь — `appeared` вместе со всеми, у кого есть неотменённые награды.

    Проверяется независимо от владения: именно в этом смысл этапа 3, и `unowned` тут нужен
    только затем, чтобы отчёт мог назвать, сколько строк приехало игрокам, которых не держит
    ни одна команда.
    """
    from apps.fantasy.models import FantasyPointsEntry, PlayerRoundPoints

    rows = dict(
        PlayerRoundPoints.objects.filter(round=fantasy_round).values_list("player_id", "points")
    )
    expected = {player_id: earned.get(player_id, 0) for player_id in appeared | earned.keys()}
    report.player_rows = len(rows)
    for player_id in rows.keys() | expected.keys():
        who = names.get(player_id, player_id)
        report.add(
            f"{stage}: очки за тур {who}", "очки", rows.get(player_id), expected.get(player_id)
        )

    # Обратная сторона того же этапа: очки игрока живут без команды, но начисления команде
    # без команды не пишутся. Разойдись это — и фан-аут раздавал бы строки кому попало.
    strays = (
        FantasyPointsEntry.objects.filter(round=fantasy_round, player_id__in=unowned)
        .values_list("player_id", flat=True)
        .distinct()
    )
    report.unowned = len(unowned & rows.keys())
    report.unowned_note = ", ".join(
        f"{names.get(player_id, player_id)}: {rows.get(player_id)}" for player_id in sorted(unowned)
    )
    report.add(f"{stage}: начисления непокрытым", "игроков со строками", len(strays), 0)


def snapshot(fantasy_round: Any) -> tuple[list[tuple[Any, ...]], list[tuple[Any, ...]]]:
    """Слепок тура: все начисления и все итоги. Сравнивается между пересчётами."""
    from apps.fantasy.models import FantasyPointsEntry, FantasyRoundScore

    entries = sorted(
        FantasyPointsEntry.objects.filter(round=fantasy_round).values_list(
            "team_id", "player_id", "event_id", "rule_code", "points", "is_voided"
        ),
        # `event_id` пуст у начислений за время на поле — сравнивать их с числом нельзя,
        # поэтому пустое место в сортировке занимает −1.
        key=lambda row: (row[0], row[1], row[2] if row[2] is not None else -1, row[3]),
    )
    scores = sorted(
        FantasyRoundScore.objects.filter(round=fantasy_round).values_list(
            "team_id", "points", "transfer_cost", "total"
        )
    )
    return entries, scores


def check_scores(
    fantasy_round: Any,
    planned: dict[int, PlannedTeam],
    earned: dict[int, int],
    report: Report,
    stage: str,
) -> dict[int, int]:
    """Сверить итоги собранных составов с ожидаемыми и вернуть итоги всех команд."""
    from apps.fantasy.models import FantasyRoundScore

    rows = {row.team_id: row for row in FantasyRoundScore.objects.filter(round=fantasy_round)}
    for team_id, plan in planned.items():
        row = rows.get(team_id)
        if row is None:
            report.add(f"{stage}: {plan.label}", "итог тура", None, "строка есть")
            continue
        points, total = plan.expected_total(earned)
        report.add(f"{stage}: {plan.label}", "очки состава", row.points, points)
        report.add(
            f"{stage}: {plan.label}", "штраф за трансферы", row.transfer_cost, plan.transfer_cost
        )
        report.add(f"{stage}: {plan.label}", "итог", row.total, total)
    return {team_id: row.total for team_id, row in rows.items()}


# --- Мир сверки: серия, цены, тур и составы, живущие до конца транзакции ---------------


def plan_teams(
    positions: dict[int, str],
    appeared: set[int],
    earned: dict[int, int],
    absent_mid: int,
    var_seeds: list[int],
    var_exclude: set[int],
) -> list[PlannedTeam]:
    """Составы сверки: капитан, автозамена, тройной капитан, штраф и состав под VAR.

    Каждый собран под один слой итога, чтобы расхождение показывало, какой именно слой
    разошёлся, а не «сумма не сошлась».
    """
    by_position: dict[str, list[int]] = {}
    for player_id in sorted(appeared):
        by_position.setdefault(positions[player_id], []).append(player_id)
    bench = Bench(by_position)

    def top_two(players: list[int]) -> tuple[int, int]:
        ranked = sorted(players, key=lambda pid: (-earned.get(pid, 0), pid))
        return ranked[0], ranked[1]

    plans: list[PlannedTeam] = []

    starters, reserves = compose(bench, positions, [])
    captain, vice = top_two(starters)
    plans.append(
        PlannedTeam("капитан ×2", starters, reserves, captain, vice, counted=list(starters))
    )

    # Автозамена: один стартовый в заявке был, но на поле не вышел, и первым на скамейке
    # стоит полузащитник — замена не ломает схему, поэтому обязана состояться.
    starters, reserves = compose(bench, positions, [])
    missing_slot = next(pid for pid in starters if positions[pid] == POSITION_MID)
    starters = [absent_mid if pid == missing_slot else pid for pid in starters]
    reserves = [reserves[2], reserves[0], reserves[1], reserves[3]]
    captain, vice = top_two([pid for pid in starters if pid != absent_mid])
    plans.append(
        PlannedTeam(
            "автозамена",
            starters,
            reserves,
            captain,
            vice,
            counted=[pid for pid in starters if pid != absent_mid] + [reserves[0]],
        )
    )

    starters, reserves = compose(bench, positions, [])
    captain, vice = top_two(starters)
    plans.append(
        PlannedTeam(
            "тройной капитан",
            starters,
            reserves,
            captain,
            vice,
            counted=list(starters),
            captain_multiplier=CAPTAIN_TRIPLE,
            chip="triple_captain",
        )
    )

    starters, reserves = compose(bench, positions, [])
    captain, vice = top_two(starters)
    plans.append(
        PlannedTeam(
            "штраф за трансферы",
            starters,
            reserves,
            captain,
            vice,
            counted=list(starters),
            transfer_cost=4,
        )
    )

    # Состав под VAR: автор гола и ассистент плюс игроки из других матчей тура. Соседей по
    # отменяемому матчу в нём нет намеренно — у них поменяются сухой матч и пропущенные, и
    # критерий «итог уменьшился ровно на стоимость гола и ассиста» перестал бы читаться.
    starters, reserves = compose(bench, positions, var_seeds, exclude=var_exclude)
    captain = next(pid for pid in starters if pid not in var_seeds)
    vice = next(pid for pid in starters if pid not in var_seeds and pid != captain)
    plans.append(
        PlannedTeam(VAR_TEAM_LABEL, starters, reserves, captain, vice, counted=list(starters))
    )
    return plans


def create_series(
    matches: list[Any], positions: dict[int, str], season: int, round_number: int
) -> tuple[Any, dict[str, Any]]:
    """Серия сверки с набором правил и ценами на всех игроков тура.

    Заводится первой и отдельно от тура: коэффициенты нужны независимому расчёту раньше,
    чем собираются составы, — капитаном ставится тот, кто в туре заработал больше всех.
    """
    from decimal import Decimal

    from apps.fantasy.management.commands.setup_scoring_rules import starting_rules
    from apps.fantasy.models import FantasySeries, PlayerPrice, ScoringRules

    series = FantasySeries.objects.create(
        tournament=matches[0].tournament,
        name_kk="Тексеру сериясы",
        name_ru="Серия сверки",
        name_en="Verification series",
        season=season,
        start_round=round_number,
        end_round=round_number,
        budget=Decimal("100.0"),
        status=FantasySeries.Status.ACTIVE,
    )
    rules = starting_rules()
    ScoringRules.objects.create(series=series, rules=rules)
    # Позиция замораживается ценой (решение этапа 2) — движок читает её отсюда, а не из
    # справочника, и сверка на этом же и ловит расхождение, если перенос потеряет позицию.
    PlayerPrice.objects.bulk_create(
        PlayerPrice(series=series, player_id=player_id, price=Decimal("5.0"), position=position)
        for player_id, position in positions.items()
    )
    return series, rules


def create_round(
    series: Any,
    matches: list[Any],
    positions: dict[int, str],
    plans: list[PlannedTeam],
    round_number: int,
    unowned: set[int],
) -> tuple[Any, dict[int, PlannedTeam]]:
    """Тур серии, его матчи, составы сверки и покрывающие составы.

    Покрывающие составы существуют ради одного: НАЧИСЛЕНИЯ пишутся только игрокам, которые
    у кого-то в составе, а критерий недели 4 требует сверки по каждому игроку тура. Все
    игроки тура разложены по составам пятнадцатками, поэтому непроверенным не остаётся никто.

    [unowned] — исключение из этого покрытия, появившееся на неделе 8: очки игрока за тур
    (`PlayerRoundPoints`) не зависят от владения, и проверить это можно только на игроке,
    которого не держит никто. Покрытие для них не строится намеренно.
    """
    from datetime import timedelta

    from django.contrib.auth import get_user_model
    from django.db.models import Min

    from apps.fantasy.models import (
        FantasyRound,
        FantasyRoundMatch,
        FantasySquad,
        FantasyTeam,
        FantasyTransfer,
    )
    from apps.matches.models import Match

    first_kickoff = Match.objects.filter(pk__in=[match.pk for match in matches]).aggregate(
        first=Min("kickoff_at")
    )["first"]
    fantasy_round = FantasyRound.objects.create(
        series=series, round=round_number, deadline_at=first_kickoff - timedelta(hours=1)
    )
    FantasyRoundMatch.objects.bulk_create(
        FantasyRoundMatch(round=fantasy_round, match=match, series=series) for match in matches
    )

    users = get_user_model()
    planned: dict[int, PlannedTeam] = {}
    squads: list[FantasySquad] = []
    for number, plan in enumerate(plans, start=1):
        team = FantasyTeam.objects.create(
            user=users.objects.create_user(username=f"verify-plan-{number}", password="x"),
            series=series,
            name=plan.label,
            chips_used={plan.chip: fantasy_round.pk} if plan.chip else {},
        )
        planned[team.pk] = plan
        squads += [
            FantasySquad(
                team=team,
                round=fantasy_round,
                player_id=player_id,
                is_starter=True,
                is_captain=player_id == plan.captain,
                is_vice_captain=player_id == plan.vice_captain,
            )
            for player_id in plan.starters
        ]
        squads += [
            FantasySquad(
                team=team,
                round=fantasy_round,
                player_id=player_id,
                is_starter=False,
                bench_order=order,
            )
            for order, player_id in enumerate(plan.bench, start=1)
        ]
        if plan.transfer_cost:
            # Штраф — вход слоя итога, а не результат расчёта цены: накопление бесплатных
            # трансферов проверено тестами этапа 5, здесь сверяется, что списание доходит
            # до итога тура.
            FantasyTransfer.objects.create(
                team=team,
                round=fantasy_round,
                player_in_id=plan.bench[0],
                player_out_id=plan.starters[0],
                cost=plan.transfer_cost,
            )

    covered = [player_id for player_id in sorted(positions) if player_id not in unowned]
    for number, start in enumerate(range(0, len(covered), SQUAD_SIZE), start=1):
        chunk = covered[start : start + SQUAD_SIZE]
        team = FantasyTeam.objects.create(
            user=users.objects.create_user(username=f"verify-cover-{number}", password="x"),
            series=series,
            name=f"Покрытие {number}",
        )
        squads += [
            FantasySquad(team=team, round=fantasy_round, player_id=player_id, is_starter=True)
            for player_id in chunk[:STARTING_SIZE]
        ]
        squads += [
            FantasySquad(
                team=team,
                round=fantasy_round,
                player_id=player_id,
                is_starter=False,
                bench_order=order,
            )
            for order, player_id in enumerate(chunk[STARTING_SIZE:], start=1)
        ]
    FantasySquad.objects.bulk_create(squads)
    return fantasy_round, planned


# --- Прогон ---------------------------------------------------------------------------


class RollbackError(Exception):
    """Сигнал отката: сверка не оставляет в живой базе ни одной своей строки."""


def pick_unowned(appeared: set[int], earned: dict[int, int], in_plans: set[int]) -> set[int]:
    """Кого сверка намеренно не отдаёт ни одной команде (неделя 8, этап 3).

    Берутся заработавшие больше всех из тех, кто не попал в именованные составы: ноль в
    строке `PlayerRoundPoints` совпал бы с отсутствием строки по значению и ничего бы не
    доказал. Порядок детерминированный, чтобы прогон был повторяемым.
    """
    free = sorted(appeared - in_plans, key=lambda pid: (-earned.get(pid, 0), pid))
    return set(free[:UNOWNED_SIZE])


def pick_voided_event(data: list[MatchData]) -> tuple[Event, int, MatchData] | None:
    """Гол с ассистом в сыгранном матче — кандидат на отмену после VAR.

    Возвращается вместе с ассистентом: у гола без ассиста проверять «стоимость гола и
    ассиста» не на чем. Отменённых событий в базе нет ни одного, сценарий §4.3 живьём
    недостижим, и проверить его можно только отменив настоящий гол в транзакции, которая
    будет откачена.
    """
    for match in data:
        if match.status != STATUS_FINISHED:
            continue
        for event in sorted(match.events, key=lambda item: item.pk):
            assist_id = event.assist_player_id
            if event.event_type in TYPES_SCORING and assist_id is not None and not event.is_voided:
                return event, assist_id, match
    return None


def verify(season: int, round_number: int, report: Report) -> None:
    """Весь прогон сверки — внутри транзакции, которая будет откачена."""
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    from apps.catalog.models import Player
    from apps.fantasy.models import FantasyRound
    from apps.fantasy.recalculation import recalculate_round
    from apps.matches.models import Match, MatchEvent

    matches = list(
        Match.objects.filter(season=season, round=round_number)
        .select_related("home_team", "away_team", "tournament")
        .prefetch_related("events", "lineups")
        .order_by("pk")
    )
    if not matches:
        report.add("тур", "матчей в базе", 0, "есть")
        return
    report.matches = len(matches)

    data = [load_match(match) for match in matches]
    players = Player.objects.filter(
        pk__in={slot.player_id for match in data for slot in match.slots}
    )
    # Позиции здесь берутся из справочника, а движок читает их из `PlayerPrice`: так сверка
    # заодно доказывает, что заморозка позиции на серию (этап 2) перенесла их без потерь.
    positions = {player.pk: player.position for player in players}
    names = {player.pk: player.full_name for player in players}
    report.players_checked = len(positions)

    chosen = pick_voided_event(data)
    if chosen is None:
        report.add("VAR", "гол с ассистом в туре", None, "есть")
        return
    voided_event, assist_id, voided_match = chosen
    report.voided_note = (
        f"{voided_event.minute}' {names[voided_event.player_id]}"
        f" + ассист {names[assist_id]}, матч «{voided_match.label}»"
    )

    series, rules = create_series(matches, positions, season, round_number)
    expected = round_points(data, rules, positions)
    check_hand_table(data, rules, names, positions, round_number, report)

    appeared = appeared_in(data)
    earned = live_points_by_player(expected)
    report.players_scored = len(earned)
    # Не вышедший на поле стартовый нужен составу «автозамена»: он есть в заявке матча, но
    # весь тур просидел на скамейке, и его место обязан занять первый со скамейки фэнтези.
    absent_mid = next(
        player_id
        for player_id in sorted(positions)
        if positions[player_id] == POSITION_MID and player_id not in appeared
    )
    plans = plan_teams(
        positions,
        appeared,
        earned,
        absent_mid=absent_mid,
        var_seeds=[voided_event.player_id, assist_id],
        var_exclude={slot.player_id for slot in voided_match.slots},
    )
    # Непокрытые выбираются после планов и из тех, кого планы не взяли: игрок именованного
    # состава владельца имеет по определению, и «никем не держится» на нём не прочитать.
    unowned = pick_unowned(
        appeared, earned, {pid for plan in plans for pid in (*plan.starters, *plan.bench)}
    )
    fantasy_round, planned = create_round(series, matches, positions, plans, round_number, unowned)
    report.teams_checked = len(planned)

    with CaptureQueriesContext(connection) as queries:
        recalculate_round(FantasyRound.objects.get(pk=fantasy_round.pk))
    report.queries = len(queries)

    first = snapshot(fantasy_round)
    report.recalculations = 1
    for _ in range(2):
        recalculate_round(FantasyRound.objects.get(pk=fantasy_round.pk))
        report.recalculations += 1
        again = snapshot(fantasy_round)
        report.add("тройной пересчёт", "начисления", again[0] == first[0], True)
        report.add("тройной пересчёт", "итоги команд", again[1] == first[1], True)

    compare_points(
        engine_points(fantasy_round, report),
        owned_only(expected, unowned),
        report,
        "начисления",
    )
    check_player_points(fantasy_round, earned, appeared, unowned, names, report, "очки игрока")
    totals_before = check_scores(fantasy_round, planned, earned, report, "итог")

    # --- Отмена гола после VAR ---
    MatchEvent.objects.filter(pk=voided_event.pk).update(is_voided=True, voided_reason="сверка")
    voided_data = [
        with_voided(match, voided_event.pk) if match.pk == voided_match.pk else match
        for match in data
    ]
    expected_after = round_points(voided_data, rules, positions)
    earned_after = live_points_by_player(expected_after)

    result = recalculate_round(FantasyRound.objects.get(pk=fantasy_round.pk))
    compare_points(
        engine_points(fantasy_round, report),
        owned_only(expected_after, unowned),
        report,
        "после отмены",
    )
    # Очки игрока за тур пересчитываются тем же проходом, что и начисления, поэтому отмена
    # по VAR обязана дойти и до них: иначе форма и прайс-лист показывали бы отменённый гол.
    check_player_points(
        fantasy_round, earned_after, appeared, unowned, names, report, "очки игрока после отмены"
    )
    totals_after = check_scores(fantasy_round, planned, earned_after, report, "итог после отмены")

    changed = {
        team_id: totals_after.get(team_id, 0) - totals_before.get(team_id, 0)
        for team_id in totals_before.keys() | totals_after.keys()
        if totals_after.get(team_id, 0) != totals_before.get(team_id, 0)
    }
    report.add("после отмены", "список изменившихся команд", result.changed, changed)

    # Критерий §10 в буквальном виде: у состава, где из отменяемого матча только автор гола
    # и ассистент, итог падает ровно на стоимость гола и ассиста — ни на очко больше.
    var_team_id = next(team_id for team_id, plan in planned.items() if plan.label == VAR_TEAM_LABEL)
    price = coefficient(rules, RULE_GOAL, positions[voided_event.player_id]) + coefficient(
        rules, RULE_ASSIST, positions[assist_id]
    )
    report.voided_price = price
    report.add(
        "после отмены: состав под VAR",
        "падение итога",
        totals_before[var_team_id] - totals_after[var_team_id],
        price,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--round", type=int, default=22)
    parser.add_argument("--season", type=int, default=2026)
    args = parser.parse_args()

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
    import django

    django.setup()

    from django.contrib.auth import get_user_model
    from django.db import transaction

    from apps.fantasy.models import (
        FantasyPointsEntry,
        FantasyRound,
        FantasyRoundMatch,
        FantasyRoundScore,
        FantasySeries,
        FantasySquad,
        FantasyTeam,
        FantasyTransfer,
        PlayerPrice,
        ScoringRules,
    )
    from apps.matches.models import MatchEvent

    def footprint() -> tuple[int, ...]:
        """След сверки в живой базе — по всем таблицам, в которые она пишет.

        Считать часть из них значило бы обещать самопроверку, а делать её наполовину:
        уцелевший состав или тур сверка бы не заметила.
        """
        return (
            *(
                model.objects.count()
                for model in (
                    FantasySeries,
                    ScoringRules,
                    FantasyRound,
                    FantasyRoundMatch,
                    FantasyTeam,
                    FantasySquad,
                    FantasyTransfer,
                    FantasyPointsEntry,
                    FantasyRoundScore,
                    PlayerPrice,
                    get_user_model(),
                )
            ),
            MatchEvent.objects.filter(is_voided=True).count(),
        )

    report = Report(round_number=args.round)
    before = footprint()
    try:
        with transaction.atomic():
            verify(args.season, args.round, report)
            raise RollbackError
    except RollbackError:
        pass

    # Сверка строит серию, цены, составы и отменяет настоящий гол — всё это обязано
    # исчезнуть вместе с транзакцией. Проверяется здесь, а не обещается комментарием.
    after = footprint()
    report.survivors = "без изменений" if after == before else f"было {before}, стало {after}"
    report.add("откат", "след сверки", after, before)

    print(f"Сверка фэнтези-очков тура {report.round_number} сезона {args.season}")
    print(f"  матчей: {report.matches}")
    print(f"  игроков тура под сверкой: {report.players_checked}")
    print(f"  из них с начислениями: {report.players_scored}")
    print(f"  начислений движка: {report.entries_checked}")
    print(f"  игроков в ручной таблице: {report.hand_players} (матч «{report.hand_match}»)")
    print(f"  строк очков за тур: {report.player_rows}")
    print(f"  из них у игроков без владельца: {report.unowned} — {report.unowned_note}")
    print(f"  составов с проверенным итогом: {report.teams_checked}")
    print(f"  пересчётов подряд без изменений: {report.recalculations}")
    print(f"  запросов на пересчёт: {report.queries}")
    print(f"  отменённое событие: {report.voided_note}")
    print(f"  падение итога после отмены: {report.voided_price}")
    print(f"  живая база после отката: {report.survivors}")
    print(f"  расхождений: {len(report.diffs)}")
    for diff in report.diffs:
        print(f"    [{diff.where}] {diff.field}: движок {diff.engine!r}, расчёт {diff.expected!r}")
    return 0 if not report.diffs else 2


if __name__ == "__main__":
    raise SystemExit(main())
