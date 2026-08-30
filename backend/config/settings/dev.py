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
# Порт 8080 — тот, с которым запускается web-сборка клиента (`flutter run -d chrome
# --web-port=8080`): без фиксированного порта Flutter выбирает случайный, и список
# разрешённых источников пришлось бы править на каждый запуск.
DEV_CORS_ORIGINS = env_list(
    "DJANGO_DEV_CORS_ORIGINS",
    "http://localhost:8080,http://127.0.0.1:8080",
)
MIDDLEWARE = ["config.middleware.DevCorsMiddleware", *MIDDLEWARE]
