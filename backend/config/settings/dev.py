from config.sentry import init_sentry
from config.settings.base import *
from config.settings.base import env_list

DEBUG = True
# `10.0.2.2` — адрес хост-машины из Android-эмулятора: без него приложение получает
# `400 DisallowedHost` вместо ответа API, и это первое, обо что спотыкается сборка на
# эмуляторе (DoD недели 3).
DEFAULT_ALLOWED_HOSTS = "localhost,127.0.0.1,0.0.0.0,10.0.2.2"
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", DEFAULT_ALLOWED_HOSTS)

# Flutter web (`flutter run -d chrome`) обращается к API из браузера, то есть кросс-доменно.
# Только для разработки: мобильные сборки CORS не проверяют, лендинг к API не обращается
# (§6.1), поэтому в проде заголовков нет вовсе. Источники перечисляются явно — `*` открыл
# бы локальный API любой странице, открытой в том же браузере.
# Порты фиксированы: без фиксированного Flutter выбирает случайный, и список разрешённых
# источников пришлось бы править на каждый запуск. Их два, и оба живые — 5000 закреплён
# в `.claude/pipeline.config.md` под рантайм-проверку (`flutter run -d web-server
# --web-port=5000`), 8080 остался с недели 3 (`flutter run -d chrome --web-port=8080`).
#
# 5000 сюда добавлен на этапе 3 недели 6: закреплённый порт разошёлся с этим списком, и
# запросы с него молча блокировались браузером. Молча — потому что старт приложения
# конфигом не гейтится (`core/config/config_provider.dart`), то есть единственный запрос
# первого экрана проваливался невидимо; поймалось только формой входа, где отказ виден
# пользователю подписью «Байланыс жоқ».
DEV_CORS_ORIGINS = env_list(
    "DJANGO_DEV_CORS_ORIGINS",
    "http://localhost:5000,http://127.0.0.1:5000,http://localhost:8080,http://127.0.0.1:8080",
)
MIDDLEWARE = ["config.middleware.DevCorsMiddleware", *MIDDLEWARE]

# Sentry на стенде поднимается тем же кодом, что и в бою, — иначе политика PII проверялась бы
# только там, где ошибиться уже нельзя. При пустом DSN (обычный случай для разработки и тестов)
# `init_sentry` тихо ничего не делает.
init_sentry(SENTRY_DSN, SENTRY_ENVIRONMENT, SENTRY_TRACES_SAMPLE_RATE)
