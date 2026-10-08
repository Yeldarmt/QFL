"""Базовые настройки QFL. Специфика окружений — в dev.py / prod.py."""

import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]


def env(name: str, default: str | None = None) -> str:
    """Значение переменной окружения; без значения и без default — ошибка на старте."""
    value = os.environ.get(name, default)
    if value is None:
        raise RuntimeError(f"Не задана обязательная переменная окружения {name}")
    return value


def env_bool(name: str, default: bool = False) -> bool:
    return env(name, str(default)).lower() in {"1", "true", "yes", "on"}


def env_int(name: str, default: int) -> int:
    return int(env(name, str(default)))


def env_float(name: str, default: float) -> float:
    return float(env(name, str(default)))


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in env(name, default).split(",") if item.strip()]


SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env_bool("DJANGO_DEBUG")
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "rest_framework",
    "drf_spectacular",
    "django_celery_beat",
    "apps.accounts",
    "apps.catalog",
    "apps.matches",
    "apps.standings",
    "apps.devices",
    "apps.providers",
    "apps.ingest",
    "apps.fantasy",
    "apps.backups",
    "apps.monitoring",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB", "qfl"),
        "USER": env("POSTGRES_USER", "qfl"),
        "PASSWORD": env("POSTGRES_PASSWORD", "qfl"),
        "HOST": env("POSTGRES_HOST", "postgres"),
        "PORT": env("POSTGRES_PORT", "5432"),
        "CONN_MAX_AGE": 60,
    }
}

REDIS_URL = env("REDIS_URL", "redis://redis:6379/0")
# Кеш — в отдельной базе Redis. В одной с брокером `cache.clear()` (это `FLUSHDB`)
# сносил бы вместе с кешем очередь задач Celery, включая ещё не выполненные.
CACHE_URL = env("CACHE_URL", "redis://redis:6379/1")

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": CACHE_URL,
    }
}

CELERY_BROKER_URL = env("CELERY_BROKER_URL", REDIS_URL)
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", REDIS_URL)
CELERY_TIMEZONE = "Asia/Almaty"
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_REJECT_ON_WORKER_LOST = True

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Казахский — язык по умолчанию (ТЗ 3.1), не перевод.
LANGUAGE_CODE = "kk"
# Подписи эндонимами: список показывается пользователю в выборе языка.
LANGUAGES = [("kk", "Qazaqsha"), ("ru", "Русский"), ("en", "English")]
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = "Asia/Almaty"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Своя модель пользователя заводится сразу: подмена AUTH_USER_MODEL после появления
# ссылок на него из других таблиц в Django неисправима без ручной переливки данных.
AUTH_USER_MODEL = "accounts.User"

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    # Одна форма ошибки на весь API: `{code, detail, fields}` (§6.3, решение W5).
    "EXCEPTION_HANDLER": "config.exceptions.qfl_exception_handler",
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.AllowAny",),
    # Только JSON. Дефолт DRF принимает ещё форму и multipart, и цена этого — не вкусовая:
    # каждый тип попадает в `requestBody` схемы отдельной веткой, а генератор Dart-клиента
    # выбирает из них multipart и строит вызовы `@MultiPart` с `@Part` вместо тела-модели.
    # Проверено на первом же теле запроса в контракте (этап 3 недели 5, риск R3). Загрузки
    # файлов у API нет, поэтому форма ему не нужна ни для чего.
    "DEFAULT_PARSER_CLASSES": ("rest_framework.parsers.JSONParser",),
    # Сколько наших прокси стоит перед приложением. Без этого значения DRF считает
    # отправителя по ВСЕЙ строке `X-Forwarded-For` — заголовку, который присылает клиент, —
    # и любые ставки снимаются подстановкой случайного значения с одной машины. Для запроса
    # SMS-кода это прямые деньги (§6.3). Ноль означает «верить только `REMOTE_ADDR`»; за
    # nginx поставить 1. Ошибка в большую сторону даёт обход ставок, в меньшую — общий
    # счётчик на всех, то есть заметный отказ вместо тихой дыры.
    "NUM_PROXIES": env_int("QFL_NUM_PROXIES", 0),
    "DEFAULT_PAGINATION_CLASS": "config.pagination.CreatedAtCursorPagination",
    "PAGE_SIZE": 20,
    # Ставки без классов не работают вовсе, а API публичный (`AllowAny`).
    "DEFAULT_THROTTLE_CLASSES": (
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
        # Ставка по имени — глобально, а не списком на вьюхе: `ScopedRateThrottle` пропускает
        # любой запрос к вьюхе без `throttle_scope`, поэтому здесь он ничего не ограничивает
        # сверх уже объявленного. Объявлять же его на самой вьюхе значило бы ЗАМЕНИТЬ там
        # общие ставки: `throttle_classes` перекрывает дефолт целиком, и запрос SMS-кода
        # молча вышел бы из-под `anon` — то есть ужесточение обернулось бы послаблением.
        "rest_framework.throttling.ScopedRateThrottle",
    ),
    "DEFAULT_THROTTLE_RATES": {
        # Запас с расчётом на живой матч: клиент опрашивает `/matches/live/` раз в 30 сек,
        # а ответ ещё и кешируется на 10 сек — 120 запросов в минуту он не выберет.
        "anon": "120/min",
        "user": "300/min",
        # Запрос SMS-кода — прямые деньги (ТЗ 6.3).
        "sms_code": "5/hour",
    },
}

SPECTACULAR_SETTINGS = {
    "TITLE": "QFL API",
    "DESCRIPTION": "Фэнтези-футбол по Казахстанской Премьер-Лиге",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "OAS_VERSION": "3.1.0",
    # Имена перечислений закреплены руками — почему именно так, объяснено в `config/schema.py`.
    "ENUM_NAME_OVERRIDES": {
        "StatusEnum": "config.schema.MATCH_STATUS",
        "FantasyRoundStatusEnum": "config.schema.FANTASY_ROUND_STATUS",
        "FantasySeriesStatusEnum": "config.schema.FANTASY_SERIES_STATUS",
        "AvailabilityStatusEnum": "config.schema.AVAILABILITY_STATUS",
        "AvailabilityOriginEnum": "config.schema.AVAILABILITY_ORIGIN",
    },
}

# Сезон, который синхронизируют задачи ingest. В настройках, а не константой в задачах:
# дефолты management-команд брали своё значение отдельно, и расхождение развело бы матчи
# и таблицу по разным сезонам без единой падающей проверки.
QFL_INGEST_SEASON = env_int("QFL_INGEST_SEASON", 2026)

# Выбор источника данных (ТЗ 5.1): mock | scraper | sota | replay (закрытый тест)
QFL_DATA_PROVIDER = env("QFL_DATA_PROVIDER", "mock")

# Стенд закрытого теста: разрешает `setup_replay_stand` и `setup_replay_schedule` переписать
# туры 1–2 и расписание задач. Отдельным флагом, а не по `DEBUG`: стенд поднимается на VPS с
# боевыми настройками, а одного `QFL_DATA_PROVIDER=replay` мало — опечатка в одной переменной
# не должна давать сброса сыгранных туров.
QFL_REPLAY_STAND = env_bool("QFL_REPLAY_STAND")

# Алерты ingest (§11). Пусто — алерты уходят только в лог, задачи не падают.
TELEGRAM_ALERT_BOT_TOKEN = env("TELEGRAM_ALERT_BOT_TOKEN", "")
TELEGRAM_ALERT_CHAT_ID = env("TELEGRAM_ALERT_CHAT_ID", "")

# Задержка очереди Celery (§7, `apps/monitoring/queue.py`): сколько секунд задача может ждать
# воркера, прежде чем это алерт. Две минуты — четыре пропущенных прохода живого матча (раз в 30
# секунд); проверка восстановления бэкапа держит один процесс воркера минутами, но второй
# процесс в это время свободен. Повтор при не уходящей задержке — не чаще раза в 30 минут.
QFL_QUEUE_LAG_THRESHOLD_SEC = env_int("QFL_QUEUE_LAG_THRESHOLD_SEC", 120)
QFL_QUEUE_LAG_REPEAT_MINUTES = env_int("QFL_QUEUE_LAG_REPEAT_MINUTES", 30)

# Мониторинг (§7). Пусто — Sentry не поднимается вовсе, трейсбеки остаются в логах контейнера;
# `manage.py check` предупреждает об этом вне DEBUG (`apps/devices/checks.py`). Политика
# персональных данных — в `config/sentry.py`, и она не умолчание SDK, а наш код.
SENTRY_DSN = env("SENTRY_DSN", "")
# Имя окружения в интерфейсе Sentry. Отдельной переменной, а не производным от DEBUG: стенд и
# бой должны различаться в списке событий, а `DEBUG` их не различает — он выключен на обоих.
SENTRY_ENVIRONMENT = env("SENTRY_ENVIRONMENT", "local")
# Доля запросов в трассировке. Ноль по умолчанию: трассировка — это деньги и объём, а нужна она
# не с первого дня. Аварии приходят независимо от неё.
SENTRY_TRACES_SAMPLE_RATE = env_float("SENTRY_TRACES_SAMPLE_RATE", 0)

# Файловое хранилище (§7): бой — S3-совместимый сервер на VPS (SeaweedFS — §7 называет
# конкретно minio, но его образ на сегодня закрыт и с Docker Hub, и с quay.io, и в виде
# бинарника с dl.min.io, см. docker-compose.prod.yml), разработка — локальная ФС (дефолт
# Django, `MEDIA_ROOT` выше). Переключение — в `config/settings/prod.py` (`STORAGES["default"]`),
# не здесь: от пустых значений этих переменных дев-окружение зависеть не должно. Ни одна модель
# сегодня не хранит файл через Django (`FileField`/`ImageField`) — все ссылки на фото и логотипы
# внешние (URL от источника) или локальные мок-файлы для стенда
# (`apps/providers/stand_media.py`, `seed_mock_media`/`seed_team_kit_images`). Контейнер и
# хранилище заводятся сейчас по прямому требованию §7, не под конкретную фичу — когда появится
# первая настоящая загрузка (права на медиа получены, редактирование через админку и т.п.), ей
# будет куда писать.
QFL_MEDIA_S3_ENDPOINT_URL = env("QFL_MEDIA_S3_ENDPOINT_URL", "")
QFL_MEDIA_S3_ACCESS_KEY = env("QFL_MEDIA_S3_ACCESS_KEY", "")
QFL_MEDIA_S3_SECRET_KEY = env("QFL_MEDIA_S3_SECRET_KEY", "")
QFL_MEDIA_S3_BUCKET = env("QFL_MEDIA_S3_BUCKET", "")

# Бэкапы Postgres (§7, `apps/backups`). Свои переменные, а не медийные, хотя на стенде они
# указывают на тот же SeaweedFS: SeaweedFS живёт на том же диске, что и база, и на боевом
# сервере бэкапы уезжают во внешнее хранилище правкой окружения, без кода (решение kickoff
# этапа 3 недели 13). Ротация — 7 суточных плюс последний дамп каждой из 4 предыдущих недель.
QFL_BACKUP_S3_ENDPOINT_URL = env("QFL_BACKUP_S3_ENDPOINT_URL", "")
QFL_BACKUP_S3_ACCESS_KEY = env("QFL_BACKUP_S3_ACCESS_KEY", "")
QFL_BACKUP_S3_SECRET_KEY = env("QFL_BACKUP_S3_SECRET_KEY", "")
QFL_BACKUP_S3_BUCKET = env("QFL_BACKUP_S3_BUCKET", "")
QFL_BACKUP_KEEP_DAILY = env_int("QFL_BACKUP_KEEP_DAILY", 7)
QFL_BACKUP_KEEP_WEEKLY = env_int("QFL_BACKUP_KEEP_WEEKLY", 4)
# Суточный бэкап плюс два часа запаса на медленный прогон: дольше — значит, бэкап не сделан.
QFL_BACKUP_STALE_HOURS = env_int("QFL_BACKUP_STALE_HOURS", 26)
# База, в которую проверка восстановления разворачивает дамп. Живёт на том же сервере Postgres
# и удаляется после каждой проверки; с именем рабочей базы совпадать не может (`apps/backups`).
QFL_BACKUP_RESTORE_DB = env("QFL_BACKUP_RESTORE_DB", "qfl_restore_check")

# Показ логотипов клубов. Файлы не храним — только ссылку источника; флаг выключается
# перед публикацией в сторах, потому что именно логотипы требуют договорённости с КФФ (§5.2).
QFL_CLUB_LOGOS_ENABLED = env_bool("QFL_CLUB_LOGOS_ENABLED", True)

# Показ фото игроков — отдельным флагом от логотипов, а не общим «медиа». Договорённость с
# КФФ по ним может отличаться: логотип клуба и портрет человека — разные права (§5.2, §12), и
# общий рубильник заставил бы гасить одно ради другого.
QFL_PLAYER_PHOTOS_ENABLED = env_bool("QFL_PLAYER_PHOTOS_ENABLED", True)

# Показ картинок формы клубов — третьим флагом, а не под одним из двух соседних. Рендеры
# переданы заказчиком и несут спонсоров, включая букмекера: права на них отличаются и от
# эмблемы клуба, и от портрета игрока (§5.2, §12), а общий рубильник заставил бы гасить одно
# ради другого. Выключается перед публикацией в сторах, как и соседи; цвета формы при этом
# остаются — карточка состава красится ими (`catalog/kits.py`).
QFL_CLUB_KIT_IMAGES_ENABLED = env_bool("QFL_CLUB_KIT_IMAGES_ENABLED", True)

# Начало ссылок на медиа СТЕНДА: непусто — `MockProvider` подставляет игрокам фото, лежащие
# у нас же (`manage.py seed_mock_media`), вместо пустоты. Нужно потому, что путь «фото
# загрузилось» иначе не проверяется нигде: источник отвечает 403 и идентификатору приложения,
# а фикстуры сезона фото не несут вовсе — и то и другое даёт силуэт, то есть тот же вид, что
# сломанная загрузка. Пусто по умолчанию: на бою фото приезжают от источника, и выдуманные
# ссылки там были бы ложью в контракте. Значением задаётся хост целиком — Android-эмулятор
# видит хост-машину как 10.0.2.2, а не localhost.
QFL_MOCK_MEDIA_BASE_URL = env("QFL_MOCK_MEDIA_BASE_URL", "")

# Минимальная поддерживаемая версия мобильного клиента — для force-update через /config/ (§7).
QFL_MIN_APP_VERSION = env("QFL_MIN_APP_VERSION", "1.0.0")

# Адреса приложения в сторах — их показывает экран блокировки устаревшей версии. Пусто по
# умолчанию, и это не «забыли заполнить»: приложение не опубликовано (§10 — публикация после
# договорённости с КФФ), а кнопка «Обновить», уводящая на пустую страницу стора, обещала бы
# человеку выход, которого нет. Пока адреса пусты, клиент показывает экран без кнопки; появятся
# они настройкой деплоя, без релиза приложения — тем же приёмом, что `QFL_CLUB_LOGOS_ENABLED`.
QFL_STORE_URL_IOS = env("QFL_STORE_URL_IOS", "")
QFL_STORE_URL_ANDROID = env("QFL_STORE_URL_ANDROID", "")

# Порог, после которого ответ источника считается медленным (§11: «рост времени ответа»).
QFL_SLOW_RESPONSE_SEC = env_float("QFL_SLOW_RESPONSE_SEC", 5)

# Через сколько дней несыгранный матч перестаёт держать тур фэнтези живым (§4.3).
# Статуса «перенесён» источник не отдаёт — перенос приезжает обычным `scheduled` с далёкой
# датой, поэтому отличается он разрывом в календаре. Семь дней взяты из распределения
# сезона-2026: у 18 туров из 30 разрыв внутри тура не больше трёх дней, у остальных десяти
# — от 19 и выше; в другом сезоне зазор поедет, поэтому настройка, а не константа.
QFL_FANTASY_POSTPONED_GAP_DAYS = env_int("QFL_FANTASY_POSTPONED_GAP_DAYS", 7)

SIMPLE_JWT = {
    # Пара живёт по-разному: access короткий, потому что отзыва у него нет вовсе, а refresh
    # длинный осознанно. Фэнтези открывают раз в тур (§4.2), и короткий refresh выгонял бы
    # человека на повторный вход по SMS почти каждый заход — то есть прямо в счёт за
    # сообщения (§6.3). Список отозванных токенов не ведётся: он стоит приложения в
    # INSTALLED_APPS, двух таблиц, миграций и задачи-уборщика, а платежей в аккаунте нет
    # (решение kickoff этапа 3 недели 5).
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=env_int("QFL_JWT_ACCESS_MINUTES", 30)),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=env_int("QFL_JWT_REFRESH_DAYS", 90)),
    # Ротация без чёрного списка: каждый вызов `auth/refresh/` выдаёт новую пару, но старый
    # refresh дослуживает свой срок. Без хранилища отозванных иначе и не выйдет, и обещать
    # в контракте «выход на всех устройствах» мы поэтому не будем.
    "ROTATE_REFRESH_TOKENS": True,
}

# Доставка пушей (§6.4): console (пуш в лог) | fcm (боевой канал).
# Переменной окружения, как и поставщик SMS: Firebase-проект приносит владелец, его секреты в
# репозиторий не кладутся (§11), а бэкенд обязан быть проверяемым до их появления. Боевые
# настройки с `console` не поднимаются вовсе (`config/settings/guards.py`).
QFL_PUSH_PROVIDER = env("QFL_PUSH_PROVIDER", "console")
# JSON service account того же проекта Firebase, что и `google-services.json`. Путь, а не
# содержимое: приватный ключ — многострочный PEM, и в `.env` его переводы строк ломаются молча.
QFL_FCM_CREDENTIALS_FILE = env("QFL_FCM_CREDENTIALS_FILE", "")

# Отправка SMS (§6.3): console | mobizon | smsc — выбор боевого поставщика за заказчиком
# (§12), поэтому это переменная окружения, как и `QFL_DATA_PROVIDER`.
QFL_SMS_PROVIDER = env("QFL_SMS_PROVIDER", "console")
# Ключ поставщика. В репозиторий не попадает (§11) — только имя переменной в `.env.example`.
SMS_API_KEY = env("SMS_API_KEY", "")

# Жизненный цикл кода подтверждения. Пять минут и пять попыток: шестизначный код при пяти
# попытках угадывается с вероятностью 1 к 20 000, а окно перебора закрывает ещё и TTL.
QFL_SMS_CODE_TTL_SEC = env_int("QFL_SMS_CODE_TTL_SEC", 300)
QFL_SMS_CODE_ATTEMPTS = env_int("QFL_SMS_CODE_ATTEMPTS", 5)

# Сколько кодов можно запросить НА ОДИН НОМЕР. Ставка `sms_code` ниже считается по адресу и
# поэтому не ловит главный сценарий, ради которого §6.3 требует троттлинг: бомбинг чужого
# номера с разных адресов — это и деньги, и травля человека, который приложением не
# пользуется (решение kickoff этапа 3 недели 5).
QFL_SMS_PER_PHONE_HOUR = env_int("QFL_SMS_PER_PHONE_HOUR", 3)
QFL_SMS_PER_PHONE_DAY = env_int("QFL_SMS_PER_PHONE_DAY", 10)


# Пары «номер:код» для ревью App Store и ручной проверки входа: ревьюер Apple не получит SMS
# на казахстанский номер, а разработчик иначе читает код из `make logs`. В проде переменная
# пуста — и тогда обходного пути не существует ВОВСЕ, а не «существует, но с недостижимым
# номером»; разница принципиальна, потому что первое проверяется тестом.
# Строкой, а не разобранным словарём: разбирать её здесь значило бы импортировать код
# приложения в модуль настроек, то есть выполнять `apps.*` до загрузки реестра приложений.
QFL_SMS_TEST_CODES = env("QFL_SMS_TEST_CODES", "")
# Осознанное разрешение фиксированных кодов вне DEBUG — для ревью App Store, которое идёт по
# боевой сборке. Отдельным переключателем, потому что забытая переменная и намеренно
# включённый тестовый вход требуют разного отношения: первое обязано не работать, второе
# обязано работать. Без него пары игнорируются, даже если переменная выше заполнена.
QFL_SMS_TEST_CODES_PROD = env_bool("QFL_SMS_TEST_CODES_PROD")

# Apple Sign In (§4.5). Боевые идентификаторы приходят окружением: `.p8`, Team ID и Key ID в
# репозиторий не кладутся (§11). Проверка identity-токена в них и не нуждается — она идёт по
# ПУБЛИЧНЫМ ключам Apple; приватный ключ нужен только серверному обмену кода авторизации,
# которого у нас нет.
QFL_APPLE_CLIENT_IDS = env_list("QFL_APPLE_CLIENT_IDS", "")
QFL_APPLE_JWKS_URL = env("QFL_APPLE_JWKS_URL", "https://appleid.apple.com/auth/keys")
QFL_APPLE_ISSUER = env("QFL_APPLE_ISSUER", "https://appleid.apple.com")
# Ключи Apple ротирует, поэтому набор кешируется, а не читается один раз на процесс.
QFL_APPLE_JWKS_TTL_SEC = env_int("QFL_APPLE_JWKS_TTL_SEC", 86400)
# Не чаще раза в минуту перечитывать набор из-за незнакомого `kid`: иначе анонимный эндпоинт
# входа через Apple превращается в рычаг, которым нас заставляют ходить наружу по запросу.
QFL_APPLE_JWKS_REFRESH_COOLDOWN_SEC = env_int("QFL_APPLE_JWKS_REFRESH_COOLDOWN_SEC", 60)

# Telegram Login (§4.5, неделя 12). Устроено как Apple выше и по той же причине: ID-токен
# проверяется ПУБЛИЧНЫМИ ключами Telegram, секрет бота нужен только обмену кода на токен —
# а его делает нативный SDK в приложении, не мы.
QFL_TELEGRAM_CLIENT_ID = env("QFL_TELEGRAM_CLIENT_ID", "")
QFL_TELEGRAM_JWKS_URL = env(
    "QFL_TELEGRAM_JWKS_URL", "https://oauth.telegram.org/.well-known/jwks.json"
)
QFL_TELEGRAM_ISSUER = env("QFL_TELEGRAM_ISSUER", "https://oauth.telegram.org")
QFL_TELEGRAM_JWKS_TTL_SEC = env_int("QFL_TELEGRAM_JWKS_TTL_SEC", 86400)
QFL_TELEGRAM_JWKS_REFRESH_COOLDOWN_SEC = env_int("QFL_TELEGRAM_JWKS_REFRESH_COOLDOWN_SEC", 60)
# Платформы, на которых клиент показывает кнопку входа через Telegram. Список, а не флаг:
# нативный вход регистрируется в BotFather для каждой платформы отдельно, и сегодня там
# только Android — для iOS нужен Team ID из учётки Apple Developer, которой у заказчика нет
# (тот же блокер, что у кнопки Apple с недели 6). Когда iOS зарегистрируют, строка меняется
# в окружении без релиза приложения.
QFL_TELEGRAM_PLATFORMS = env_list("QFL_TELEGRAM_PLATFORMS", "android")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"verbose": {"format": "{levelname} {asctime} {name} {message}", "style": "{"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "verbose"}},
    "root": {"handlers": ["console"], "level": env("DJANGO_LOG_LEVEL", "INFO")},
    "loggers": {
        # httpx на INFO пишет каждый запрос строкой `HTTP Request: POST <полный URL>`, а у
        # Telegram токен бота лежит в пути URL. С корнем на INFO боевой токен уходил в stdout
        # воркера при каждом успешном алерте — найдено на user-review этапа 4 недели 13.
        # `config/alerts.py` закрывает ту же дыру для ошибок, здесь — для успеха. Sentry этим
        # не закрыт: его интеграция httpx пишет URL крошкой мимо логгера — это делает
        # `config/sentry.py` (маскировка по виду значения). Предупреждения и ошибки httpx видны.
        "httpx": {"level": "WARNING"},
    },
}
