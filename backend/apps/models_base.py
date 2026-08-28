"""Абстрактные базовые модели. Не Django-приложение — только миксины для конкретных моделей."""

from django.contrib.postgres.indexes import GinIndex
from django.db import models
from django.db.models import F
from django.db.models.functions import Collate
from django.utils.translation import get_language

# Языки контракта и поля, в которых лежат названия. Карта одна: рядом жила вторая копия
# (сортировка списка клубов), и при появлении четвёртого языка или смене фолбэка список на
# казахском оказался бы отсортирован по русскому полю — ровно то, от чего сортировка и
# защищает.
LOCALIZED_NAME_FIELDS = {"kk": "name_kk", "ru": "name_ru", "en": "name_en"}
FALLBACK_NAME_FIELD = "name_ru"

# Коллации из миграции `catalog/0003`. Без явной коллации порядок сортировки зависит от
# локали базы: казахские Қ, Ө, Ұ вставали в конец алфавита, и на разных окружениях
# список клубов сортировался по-разному.
NAME_COLLATIONS = {"name_kk": "qfl_kk", "name_ru": "qfl_ru", "name_en": "qfl_en"}


def localized_name_field() -> str:
    """Поле названия для сортировки в БД — по языку запроса, с фолбэком на русский."""
    return LOCALIZED_NAME_FIELDS.get(get_language() or "kk", FALLBACK_NAME_FIELD)


def localized_name_order() -> Collate:
    """Выражение сортировки по названию на языке запроса, с коллацией этого языка."""
    field = localized_name_field()
    return Collate(F(field), NAME_COLLATIONS[field])


def localized_name(name_kk: str, name_ru: str, name_en: str) -> str:
    """Название на языке запроса с фолбэком на русский.

    Вынесено функцией, потому что нужно и абстрактной модели, и тем сущностям, которые
    не могут её наследовать (Django запрещает переопределять поля абстрактного родителя).
    """
    by_field = {"name_kk": name_kk, "name_ru": name_ru, "name_en": name_en}
    return by_field[localized_name_field()] or name_ru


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
        return localized_name(self.name_kk, self.name_ru, self.name_en)
