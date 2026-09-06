"""Боевые настройки: то, что обязано отличаться от стенда, и то, с чем нельзя подниматься."""

from config.sentry import init_sentry
from config.settings.base import *
from config.settings.guards import refuse_dev_only_push_provider, refuse_dev_only_sms_provider

DEBUG = False

SECURE_SSL_REDIRECT = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31_536_000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

# Ниже — не настройка, а отказ стартовать: `manage.py check` в бою никто не выполняет,
# а импорт настроек выполняется всегда (`config/settings/guards.py`).
refuse_dev_only_sms_provider(QFL_SMS_PROVIDER)
refuse_dev_only_push_provider(QFL_PUSH_PROVIDER)

# Мониторинг (§7). Пустой DSN бой не гейтит — в отличие от поставщика SMS выше: он означает не
# дыру, а слепоту, и до появления проекта Sentry на неделе 8 отказ стартовать не дал бы поднять
# окружение вовсе (решение kickoff этапа 2 недели 7). О слепоте предупреждает `manage.py check`.
init_sentry(SENTRY_DSN, SENTRY_ENVIRONMENT, SENTRY_TRACES_SAMPLE_RATE)
