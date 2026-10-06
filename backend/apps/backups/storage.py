"""Где лежат бэкапы: S3-совместимый бакет, отдельный от медиа.

Не `default_storage`: Django-хранилище медиа подписывает ссылки и знает про `MEDIA_*`, а бэкапу
нужны ровно четыре операции — положить, забрать, перечислить, удалить — и свои учётные данные
(`QFL_BACKUP_S3_*`), чтобы на боевом сервере уехать во внешнее хранилище без кода.

Протокол `BackupStorage` — граница для тестов: сервис бэкапов работает с ним, а не с boto3.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from django.conf import settings

from apps.backups.postgres import BackupError
from config.settings.guards import refuse_missing_backup_storage


@dataclass(frozen=True)
class StoredObject:
    key: str
    size: int


class BackupStorage(Protocol):
    def upload(self, path: Path, key: str) -> None: ...

    def download(self, key: str, path: Path) -> None: ...

    def list(self, prefix: str) -> list[StoredObject]: ...

    def delete(self, keys: Sequence[str]) -> None: ...


class S3BackupStorage:
    def __init__(self, endpoint_url: str, access_key: str, secret_key: str, bucket: str) -> None:
        self._bucket = bucket
        self._client: Any = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name="us-east-1",  # SeaweedFS регион игнорирует, но boto3 требует значение
            # Путевой адрес (`host/bucket/key`), как у медиа в `config/settings/prod.py`:
            # SeaweedFS не понимает virtual-hosted-style.
            config=Config(s3={"addressing_style": "path"}),
        )

    @classmethod
    def from_settings(cls) -> "S3BackupStorage":
        refuse_missing_backup_storage(
            settings.QFL_BACKUP_S3_ENDPOINT_URL,
            settings.QFL_BACKUP_S3_ACCESS_KEY,
            settings.QFL_BACKUP_S3_SECRET_KEY,
            settings.QFL_BACKUP_S3_BUCKET,
        )
        return cls(
            settings.QFL_BACKUP_S3_ENDPOINT_URL,
            settings.QFL_BACKUP_S3_ACCESS_KEY,
            settings.QFL_BACKUP_S3_SECRET_KEY,
            settings.QFL_BACKUP_S3_BUCKET,
        )

    def upload(self, path: Path, key: str) -> None:
        self._ensure_bucket()
        self._client.upload_file(str(path), self._bucket, key)

    def download(self, key: str, path: Path) -> None:
        self._client.download_file(self._bucket, key, str(path))

    def list(self, prefix: str) -> list[StoredObject]:
        objects: list[StoredObject] = []
        paginator = self._client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=self._bucket, Prefix=prefix):
            objects.extend(
                StoredObject(key=item["Key"], size=item["Size"])
                for item in page.get("Contents", [])
            )
        return objects

    def delete(self, keys: Sequence[str]) -> None:
        if not keys:
            return
        # Ротация держит десяток пар, до лимита в 1000 ключей на запрос далеко.
        response = self._client.delete_objects(
            Bucket=self._bucket, Delete={"Objects": [{"Key": key} for key in keys]}
        )
        # S3 отвечает 200 и на частичный отказ — ошибки лежат в теле, и без этой проверки
        # ротация «удаляла» бы, а бакет рос до переполнения диска молча.
        errors = response.get("Errors") or []
        if errors:
            failed = ", ".join(f"{e.get('Key')}: {e.get('Code')}" for e in errors)
            raise BackupError(f"хранилище не удалило объекты: {failed}")

    def _ensure_bucket(self) -> None:
        # Явно, а не через `-s3.autoCreateBucket` SeaweedFS: внешнее хранилище бакет само не
        # заведёт, и первый бэкап на нём упал бы на `NoSuchBucket`.
        try:
            self._client.head_bucket(Bucket=self._bucket)
        except ClientError:
            self._client.create_bucket(Bucket=self._bucket)
