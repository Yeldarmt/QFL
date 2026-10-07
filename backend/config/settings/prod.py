"""Боевые настройки: то, что обязано отличаться от стенда, и то, с чем нельзя подниматься."""

from config.sentry import init_sentry
from config.settings.base import *
from config.settings.guards import (
    refuse_dev_only_push_provider,
    refuse_dev_only_sms_provider,
    refuse_missing_backup_storage,
    refuse_missing_media_storage,
)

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
refuse_missing_media_storage(
    QFL_MEDIA_S3_ENDPOINT_URL, QFL_MEDIA_S3_ACCESS_KEY, QFL_MEDIA_S3_SECRET_KEY, QFL_MEDIA_S3_BUCKET
)
refuse_missing_backup_storage(
    QFL_BACKUP_S3_ENDPOINT_URL,
    QFL_BACKUP_S3_ACCESS_KEY,
    QFL_BACKUP_S3_SECRET_KEY,
    QFL_BACKUP_S3_BUCKET,
)

# Мониторинг (§7). Пустой DSN бой не гейтит — в отличие от поставщика SMS выше: он означает не
# дыру, а слепоту, и до появления проекта Sentry на неделе 8 отказ стартовать не дал бы поднять
# окружение вовсе (решение kickoff этапа 2 недели 7). О слепоте предупреждает `manage.py check`.
init_sentry(SENTRY_DSN, SENTRY_ENVIRONMENT, SENTRY_TRACES_SAMPLE_RATE)

# Файловое хранилище (§7): S3-совместимый сервер на VPS (SeaweedFS, см. docker-compose.prod.yml
# про смену решения относительно minio из §7), не локальная ФС дев-окружения.
# `addressing_style: path` — сервер не понимает virtual-hosted-style URL (`bucket.host/key`),
# только путевой (`host/bucket/key`). `default_acl: None` — приватный доступ по умолчанию,
# ссылка на файл подписывается (`querystring_auth: True`); паблик-каталог заводится явно,
# когда появится первая настоящая загрузка, а не сейчас про запас. Проверено вручную боевым
# кодом (`boto3`) против поднятого локально контейнера, не только по документации библиотеки.
STORAGES = {
    "default": {
        "BACKEND": "storages.backends.s3boto3.S3Boto3Storage",
        "OPTIONS": {
            "endpoint_url": QFL_MEDIA_S3_ENDPOINT_URL,
            "access_key": QFL_MEDIA_S3_ACCESS_KEY,
            "secret_key": QFL_MEDIA_S3_SECRET_KEY,
            "bucket_name": QFL_MEDIA_S3_BUCKET,
            "region_name": "us-east-1",  # сервер регион игнорирует, но boto3 требует значение
            "addressing_style": "path",
            "default_acl": None,
            "querystring_auth": True,
        },
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.ManifestStaticFilesStorage",
    },
}
