"""Абстрактные базовые модели. Не Django-приложение — только миксины для конкретных моделей."""

from django.contrib.postgres.indexes import GinIndex
from django.db import models
from django.utils.translation import get_language


class TimestampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class ExternalIdsModel(models.Model):
    """Идентификаторы сущности во внешних источниках (§5.3).

    Ключ — код провайдера (`kff`, `sota`), значение — его идентификатор. Благодаря этому
    смена провайдера не требует переливки данных: сопоставление идёт по `external_ids`.
    """

    external_ids = models.JSONField(default=dict, blank=True)

    class Meta:
        abstract = True
        indexes = [GinIndex(fields=["external_ids"], name="%(class)s_ext_gin")]

    def external_id(self, provider: str) -> str | None:
        value = self.external_ids.get(provider)
        return str(value) if value is not None else None


class LocalizedNameModel(models.Model):
    """Названия явными полями (§6.1) — вместо modeltranslation.

    Казахский обязателен там, где источник его отдаёт (клубы, турниры); для сущностей,
    у которых источник казахского варианта не имеет (игроки, стадионы), поле пустое —
    расхождение видно в админке и дозаполняется вручную. Подмена казахского русской
    формой запрещена: тогда непонятно, что ещё требует перевода.
    """

    name_kk = models.CharField(max_length=200, blank=True)
    name_ru = models.CharField(max_length=200)
    name_en = models.CharField(max_length=200, blank=True)

    class Meta:
        abstract = True

    def __str__(self) -> str:
        return self.name_ru

    @property
    def name(self) -> str:
        """Название на языке запроса с фолбэком на русский — казахский по умолчанию (§3.1)."""
        by_language = {"kk": self.name_kk, "ru": self.name_ru, "en": self.name_en}
        return by_language.get(get_language() or "kk") or self.name_ru
