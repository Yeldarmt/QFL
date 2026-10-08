"""Реестр категорий пушей (§2.4) — один на весь проект.

Ключи из этого реестра уходят в `Device.push_settings`, в `docs/openapi.yaml` и в Dart-модель,
поэтому список закрыт: неизвестный ключ отклоняется сериализатором, а не пишется в базу молча.
Иначе клиент любой версии наполнял бы `push_settings` опечатками, и отправитель (этап 3 недели 7)
искал бы в них тумблер, которого там нет.

Дедлайн разведён на **два** ключа, хотя §2.4 называет его одним пунктом («за 24 ч и за 1 ч»).
Причина в цене изменения, а не во вкусе: ключи — часть контракта, и разделить их позже значило бы
ломающее изменение, то есть `/api/v2` (CLAUDE.md). Обратный ход бесплатен — один переключатель в
профиле (этап 7) вправе писать оба ключа сразу, и решение «один тумблер или два» остаётся вопросом
интерфейса (решение kickoff этапа 2 недели 7).

Категории «выход новостей» здесь нет намеренно: новостная лента вырезана из первого релиза (§2.5).
"""

from django.db import models


class PushCategory(models.TextChoices):
    """Категория пуша с отдельным тумблером (§2.4)."""

    DEADLINE_24H = "deadline_24h", "Дедлайн тура за сутки"
    DEADLINE_1H = "deadline_1h", "Дедлайн тура за час"
    MY_PLAYERS_POINTS = "my_players_points", "Очки моих игроков"
    FAVORITE_TEAM_GOALS = "favorite_team_goals", "Гол в матче любимого клуба"
    MATCH_START_END = "match_start_end", "Старт и конец матча"
    LINEUPS = "lineups", "Объявленные составы"


def known_categories() -> frozenset[str]:
    """Ключи, которые разрешено присылать в `push_settings`."""
    return frozenset(PushCategory.values)


def resolve_push_settings(stored: dict[str, bool]) -> dict[str, bool]:
    """Полный набор тумблеров: всё, чего в записи нет, считается включённым.

    Отсутствие ключа означает «включено», а не «выключено», и хранится только то, что человек
    менял. Так добавление седьмой категории в будущем не требует ни миграции данных, ни прохода
    по всем устройствам: старые записи просто получают её включённой, как и новые.

    Обратный порядок (хранить все шесть ключей и держать `default` модели полным) дал бы то же
    поведение сегодня и миграцию данных на каждую новую категорию завтра.
    """
    return {category: stored.get(category, True) for category in PushCategory.values}


# Категории, которые тихие часы НЕ глушат (решение kickoff этапа 3 недели 7).
#
# §6.4 требует проверять тихие часы на бэкенде, но пуш за час до дедлайна и есть последнее
# предупреждение: отложить его некуда — к концу тишины дедлайн уже прошёл, — а промолчать значит
# отнять у человека тур. Срочность объявлена свойством КАТЕГОРИИ, а не условием в коде задачи:
# иначе правило «что важнее тишины» пришлось бы повторять в каждой задаче этапов 4 и 5, и второй
# экземпляр разошёлся бы с первым.
URGENT_CATEGORIES = frozenset({PushCategory.DEADLINE_1H})

# Категории, которые адресуются ЧЕЛОВЕКУ, а не телефону.
#
# Дедлайн и очки бессмысленны без фэнтези-команды, то есть без аккаунта, — их не на что
# адресовать устройству с `user IS NULL`. Остальные три (гол любимого клуба, старт и конец матча,
# объявленные составы) — справочные: §2.4 и §4.5 требуют, чтобы они приходили и без аккаунта, и
# выход из аккаунта не должен становиться тихой отпиской от них (`services.detach_device`).
ADDRESSED_CATEGORIES = frozenset(
    {
        PushCategory.DEADLINE_24H,
        PushCategory.DEADLINE_1H,
        PushCategory.MY_PLAYERS_POINTS,
    }
)


# Каналы уведомлений Android (этап 3a QFL-closed-test): матчевые категории — `qfl_match`
# (важность HIGH, heads-up для гола), фэнтези — `qfl_fantasy` (DEFAULT). Идентификаторы совпадают
# с теми, что клиент создаёт при старте пушей (`MainActivity.kt` по вызову из
# `mobile/lib/core/push/notification_channels.dart`): FCM кладёт нотификацию в канал по этому id,
# а при отсутствии канала падает в системный «Miscellaneous».
# Данными рядом с категориями, а не условием в отправщике: новая категория без записи
# ловится тестом, а не уходит молча не в тот канал.
CHANNEL_MATCH = "qfl_match"
CHANNEL_FANTASY = "qfl_fantasy"

ANDROID_CHANNELS: dict[str, str] = {
    PushCategory.DEADLINE_24H: CHANNEL_FANTASY,
    PushCategory.DEADLINE_1H: CHANNEL_FANTASY,
    PushCategory.MY_PLAYERS_POINTS: CHANNEL_FANTASY,
    PushCategory.FAVORITE_TEAM_GOALS: CHANNEL_MATCH,
    PushCategory.MATCH_START_END: CHANNEL_MATCH,
    PushCategory.LINEUPS: CHANNEL_MATCH,
}


def android_channel(category: str) -> str:
    """Канал уведомлений Android для категории; пусто, если категория неизвестна."""
    return ANDROID_CHANNELS.get(category, "")


def is_urgent(category: str) -> bool:
    """Пробивает ли эта категория тихие часы (§6.4 против §2.4)."""
    return category in URGENT_CATEGORIES


def is_addressed(category: str) -> bool:
    """Нужен ли аккаунт, чтобы такой пуш вообще было кому адресовать."""
    return category in ADDRESSED_CATEGORIES
