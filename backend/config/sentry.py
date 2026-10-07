"""Инициализация Sentry с явной политикой персональных данных (§7, §11).

Мониторинг требует §7, но событие об аварии не имеет права нести телефон, одноразовый код входа
или токен: телефон гражданина РК — персональные данные, ради локализации которых проект и стоит
на VPS в Казахстане (§7), а Sentry — сервис за пределами страны. Утечка сюда обесценила бы всю
эту конструкцию.

Три отдельные дыры, и каждая закрыта своим средством — одного «не слать PII» здесь мало:

1. **Тело запроса и заголовки.** Закрывает `send_default_pii=False`. Выписан явно, хотя это и
   умолчание SDK: смена умолчания в мажорной версии открыла бы дыру молча, а строка в коде —
   это ещё и место, где написано, почему так.
2. **Локальные переменные в трейсбеке.** `include_local_variables` включён у SDK по умолчанию, и
   в кадре `sign_in_by_phone(raw_phone, code)` одноразовый код лежит прямо в переменных. Ни один
   флаг «не слать PII» его не убирает. Закрывает `_scrub` — обход события целиком с заменой
   значений по именам ключей. Выключать локальные переменные целиком мы не стали: без них
   трейсбек теряет большую часть смысла, а имена полей у нас известны наперёд.
3. **Хлебные крошки из логов.** `LoggingIntegration` подписан на корневой логгер (`LOGGING` в
   `config/settings/base.py` вешает один handler на root), и `WARNING` становится крошкой в
   каждом последующем событии. Консольный поставщик SMS пишет в лог `«SMS +7…: QFL коды: 1234»`
   (`apps/accounts/sms/console.py:20`) — то есть номер и код разом. Разобрать такое регулярным
   выражением нельзя, поэтому крошки этого логгера отбрасываются целиком (`drop_secret_logs`).

4. **Секрет внутри значения, а не под секретным именем.** Токен бота Telegram стоит в пути URL
   (`/bot<id>:<секрет>/sendMessage`), и интеграция httpx в SDK кладёт этот URL крошкой
   `httplib` в каждое следующее событие — уровень логгера `httpx` на неё не влияет, а ключ
   `url` секретным не назовёшь (найдено финальным security-review недели 13: после алерта о
   провале бэкапа событие Celery уезжало с токеном). Так же пароль приезжает внутри
   `redis://:пароль@…` в окружении, которое бэкапы держат локальной переменной. Закрывает
   `_scrub_text` — маскировка по виду значения в каждой строке события и каждой крошки.

Что считать секретным именем ключа, решает `is_secret_key` — и решает двумя способами разом
(корни и точные имена); почему не одним, написано у самих наборов.

Проверяется это тестами `tests/test_sentry_scrub.py`: функции чистые и вызываются напрямую, без
сети и без поднятого клиента Sentry. Имена секретных параметров тест берёт из `inspect.signature`
самих точек входа, а не переписывает руками, — иначе он проверял бы список против себя же.
"""

import re
from typing import Any

import sentry_sdk
from sentry_sdk.types import Breadcrumb, BreadcrumbHint, Event, Hint

# Секрет опознаётся двумя способами, и это не избыточность, а разбор двух разных случаев.
#
# **Корни** — совпадение по ВХОЖДЕНИЮ в имя ключа. Так закрывается класс, на котором первая
# версия этого модуля прокололась: точный список содержал `phone`, а реальный параметр обеих
# точек входа называется `raw_phone` (`apps/accounts/services.py:41,63`) — то есть настоящий
# номер телефона уезжал бы в Sentry немаскированным, ровно вопреки цели модуля. Ошибка была не в
# забытом слове, а в самом способе сравнения: точный список требует угадать все будущие имена
# наперёд, и `phone_number` или `access_token` создали бы ту же дыру молча. Корень «phone»
# покрывает их все сразу.
SECRET_KEY_PARTS = (
    "phone",
    # Покрывает `push_token`, `identity_token`, `access_token`, `refresh_token`, `csrftoken`.
    "token",
    "password",
    "secret",
    "api_key",
    # `QFL_BACKUP_S3_ACCESS_KEY` и медийный близнец — бэкапы держат окружение целиком
    # локальной переменной (`apps/backups/postgres.py`), и при сбое `pg_dump` оно в кадре.
    "access_key",
    "dsn",
)

# **Точные имена** — короткие слова, которые как корень захватили бы лишнее. Здесь важен именно
# отказ от вхождения: `code` корнем съел бы `status_code`, `error_code` и `country_code`, а это
# самое полезное, что бывает в событии, и Sentry без них превращается в список «что-то упало».
#
# Цена обратная и осознанная: в этом коде `code` значит и одноразовый код входа
# (`sign_in_by_phone(raw_phone, code)`), и машинный код отказа (`DomainError(message, code)`).
# По имени их не различить, поэтому маскируется и второй — потеря отладочной подробности
# предпочтительнее утечки кода входа.
SECRET_KEYS = frozenset(
    {
        "code",
        # Поля `TokenPair` без суффикса `_token` — корень «token» их не ловит.
        "access",
        "refresh",
        "authorization",
        "cookie",
        "sessionid",
    }
)

# Логгеры, чьи сообщения не попадают в Sentry даже крошкой: в тексте у них секрет, а текст
# свободный. Префиксом, а не полным именем, — чтобы новый модуль в `sms/` не пришлось вносить
# сюда отдельно, забыв об этом.
# Логгеры, чьи записи в Sentry не уезжают ВООБЩЕ. Скраб ниже чистит значения по именам
# ключей, а эти каналы печатают секрет прямо в тексте сообщения, где имени ключа нет:
# консольный поставщик SMS выводит код входа, консольный канал пушей — токен устройства
# целиком (найдено security-review перед PR недели 7). Оба существуют только для разработки,
# и в бою их не выбирают, но крошка в Sentry уезжает и со стенда.
SECRET_LOGGER_PREFIXES = ("apps.accounts.sms", "apps.devices.push.console")

MASK = "[filtered]"

# Секреты, которые узнаются по виду значения (пункт 4 докстроки). Токен бота — `<id>:<35 знаков>`
# после `bot` в пути Bot API; пароль в URL — между `://логин:` и `@`.
SECRET_VALUE_PATTERNS = (
    (re.compile(r"(/bot)\d+:[A-Za-z0-9_-]+"), rf"\1{MASK}"),
    (re.compile(r"(://[^/:@\s]*:)[^@/\s]+(@)"), rf"\1{MASK}\2"),
)


def init_sentry(dsn: str, environment: str, traces_sample_rate: float) -> bool:
    """Поднять Sentry, если он настроен. Возвращает, случилось ли это.

    Пустой DSN — не авария и не повод не подняться: боевого проекта Sentry у задачи ещё нет
    (§12 — заказчик), а деплой идёт на неделе 8. Поэтому здесь тихий выход, а о том, что аварии
    в бою никто не увидит, предупреждает `manage.py check` (`apps/devices/checks.py`). Это
    осознанно мягче гарда на поставщика SMS (`config/settings/guards.py`): там пустая настройка
    означала бы утечку кодов входа, здесь — только слепоту.
    """
    if not dsn:
        return False

    sentry_sdk.init(
        dsn=dsn,
        environment=environment,
        traces_sample_rate=traces_sample_rate,
        # Ни тела запроса, ни заголовков, ни IP, ни имени пользователя — см. пункт 1 докстроки.
        send_default_pii=False,
        before_send=scrub_event,
        before_send_transaction=scrub_event,
        before_breadcrumb=drop_secret_logs,
    )
    return True


def scrub_event(event: Event, hint: Hint) -> Event:
    """Заменить значения секретных ключей во всём событии, включая кадры трейсбека.

    Обход всего события, а не отдельных его разделов: одни и те же имена встречаются в теле
    запроса, в `extra`, в переменных кадра и в тегах, и перечислять разделы значило бы
    пропустить тот, который добавит следующая версия SDK.
    """
    scrubbed: Event = _scrub(event)
    return scrubbed


def drop_secret_logs(crumb: Breadcrumb, hint: BreadcrumbHint) -> Breadcrumb | None:
    """Выбросить крошку секретного логгера (пункт 3), остальные — очистить (пункты 2 и 4)."""
    logger = crumb.get("category") or ""
    if isinstance(logger, str) and logger.startswith(SECRET_LOGGER_PREFIXES):
        return None
    scrubbed: Breadcrumb = _scrub(crumb)
    return scrubbed


def is_secret_key(name: object) -> bool:
    """Секретное ли это имя ключа — по корню или по точному совпадению.

    Сравнение в нижнем регистре: заголовок приезжает как `Authorization`, поле тела — как
    `phone`, и один набор правил должен покрывать оба.
    """
    key = str(name).lower()
    return key in SECRET_KEYS or any(part in key for part in SECRET_KEY_PARTS)


def _scrub(value: Any) -> Any:
    """Рекурсивно заменить значения под секретными ключами на маску, а секреты в строках —
    по их виду."""
    if isinstance(value, str):
        return _scrub_text(value)
    if isinstance(value, dict):
        return {key: MASK if is_secret_key(key) else _scrub(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_scrub(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_scrub(item) for item in value)
    return value


def _scrub_text(text: str) -> str:
    for pattern, replacement in SECRET_VALUE_PATTERNS:
        text = pattern.sub(replacement, text)
    return text
