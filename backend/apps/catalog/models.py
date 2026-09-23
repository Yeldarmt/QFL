"""Справочник: турниры, стадионы, клубы, игроки.

Файлы логотипов и фото не скачиваются и не хранятся (§5.2, §11). У клуба хранится
только ССЫЛКА на логотип источника — решение заказчика от 2026-08-28, с флагом отключения
в `/config/` перед публикацией в сторах. Фото игроков не хранятся вообще: это и §5.2,
и персональные данные. Плейсхолдер игрока — силуэт, плейсхолдер клуба — монограмма
на фирменном цвете.
"""

from django.core.validators import RegexValidator
from django.db import models

from apps.models_base import ExternalIdsModel, LocalizedNameModel, TimestampedModel

# Цвет в контракте — только `#RRGGBB`. Клиент разбирает его `parseHexColor` и на мусоре
# молча берёт цвет темы, то есть кривое значение доехало бы до экрана незамеченным.
HEX_COLOR = RegexValidator(
    regex=r"^#[0-9A-Fa-f]{6}$",
    message="Цвет записывается как #RRGGBB",
)


class Tournament(LocalizedNameModel, ExternalIdsModel, TimestampedModel):
    class Kind(models.TextChoices):
        LEAGUE = "league", "Лига"
        CUP = "cup", "Кубок"

    slug = models.SlugField(max_length=64, unique=True)
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.LEAGUE)
    is_active = models.BooleanField(default=True)

    class Meta(ExternalIdsModel.Meta):
        verbose_name = "турнир"
        verbose_name_plural = "турниры"
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(name_kk=""),
                name="tournament_name_kk_required",
            )
        ]


class Stadium(LocalizedNameModel, ExternalIdsModel, TimestampedModel):
    class FieldType(models.TextChoices):
        NATURAL = "natural", "Естественный газон"
        ARTIFICIAL = "artificial", "Искусственный газон"
        HYBRID = "hybrid", "Гибридный газон"

    city = models.CharField(max_length=120)
    city_kk = models.CharField(max_length=120, blank=True)
    capacity = models.PositiveIntegerField(null=True, blank=True)
    field_type = models.CharField(max_length=16, choices=FieldType.choices, blank=True)
    address = models.CharField(max_length=255, blank=True)

    class Meta(ExternalIdsModel.Meta):
        verbose_name = "стадион"
        verbose_name_plural = "стадионы"


class Team(LocalizedNameModel, ExternalIdsModel, TimestampedModel):
    short_name = models.CharField(max_length=32, blank=True)
    city = models.CharField(max_length=120)
    city_kk = models.CharField(max_length=120, blank=True)
    # Казахское название в родительном падеже — «Қайраттың» для пуша «Қайраттың голы» (§3.1).
    #
    # Полем, а не вычислением: суффикс ілік септік зависит от последней буквы и гармонии
    # гласных («Қайрат» → «Қайраттың», «Ақтөбе» → «Ақтөбенің», «Тобыл» → «Тобылдың»), и
    # правило с исключениями на шестнадцати именах собственных короче не станет, а ошибётся
    # заметнее — в пуше, который человек видит чаще любого экрана.
    #
    # Источник его не отдаёт, поэтому поле НЕ проходит через `DataProvider` и `ingest/mappers`:
    # заполняется командой `setup_team_genitives` и правится в админке. Пустое значение
    # допустимо — текст пуша тогда берёт формулировку, которой падеж не нужен.
    name_kk_genitive = models.CharField(max_length=200, blank=True)
    stadium = models.ForeignKey(
        Stadium, null=True, blank=True, on_delete=models.SET_NULL, related_name="teams"
    )
    # Ссылка на логотип у источника. Сам файл не скачивается и не хранится — клиент
    # грузит картинку напрямую (§5.2). Показ гасится флагом `club_logos_enabled`
    # в `/config/`: перед публикацией в сторах логотипы отключаются без релиза, потому
    # что именно они, а не данные, требуют договорённости с КФФ (§5.2).
    logo_url = models.URLField(blank=True)
    # Цвета нужны для монограммы, когда логотипы выключены.
    primary_color = models.CharField(max_length=7, blank=True)
    secondary_color = models.CharField(max_length=7, blank=True)
    accent_color = models.CharField(max_length=7, blank=True)
    # Цвета игровой формы — то, чем клуб узнаётся на карточке состава (§4.1, раскладка FPL).
    #
    # Отдельно от трёх цветов выше, хотя соблазн переиспользовать `primary_color` велик.
    # Причина в данных: источник отдаёт цвет клуба у всех шестнадцати, и ни у одного он не
    # настоящий — девять раз `null` и семь раз `#000000` (замер kickoff этапа 4 недели 9 по
    # кешу списка матчей). Фирменный цвет пришлось бы заполнять руками ровно так же, но в
    # поле, которое ingest перезаписывает: `_apply_updates` не затирает известное ПУСТОТОЙ,
    # а `#000000` пустотой не является — ежедневный `sync_catalog` вернул бы чёрный.
    #
    # Поэтому ПОЛЕ формы не пишет ни `DataProvider`, ни `ingest/mappers` — как и
    # `name_kk_genitive` выше: его заполняет команда `setup_team_kits` и правит админка.
    # Но ЗНАЧЕНИЕ у команды всё равно родом от источника — самый частый цвет комплекта из
    # протоколов матчей, — поэтому формат проверяется здесь, а не принимается на веру:
    # подменённый ответ источника иначе положил бы в контракт произвольную строку
    # (находка финального security review недели 9).
    # Пустое значение допустимо и означает «не знаем»: контракт тогда отдаёт фирменный цвет,
    # а при его отсутствии — нейтральный (`catalog/kits.py`).
    kit_primary_color = models.CharField(max_length=7, blank=True, validators=[HEX_COLOR])
    kit_secondary_color = models.CharField(max_length=7, blank=True, validators=[HEX_COLOR])
    # Ссылка на картинку формы — то, чем клуб узнаётся на карточке состава в раскладке FPL:
    # там на плитке стоит футболка, а не цветной прямоугольник (§4.1).
    #
    # Пишется так же, как цвета выше, — админкой и командой, мимо `DataProvider` и
    # `ingest/mappers`: источник картинки формы не отдаёт вовсе, а поле, которое ingest
    # перезаписывает, следующая синхронизация очистила бы.
    #
    # Файл не хранится в репозитории (§11): рендеры переданы заказчиком, права на публикацию
    # не получены, и показ гасится флагом `club_kit_images_enabled` в `/config/` — своим, а не
    # общим с логотипами: права на рендер формы со спонсорами отличаются и от эмблемы клуба,
    # и от портрета игрока (§5.2, §12).
    #
    # Пустое значение допустимо и означает «картинки нет» — новый клуб, неразложенный стенд.
    # Карточка тогда красится цветами выше, и это не запасной путь, а основа: цвета обещаны
    # непустыми всегда (`catalog/kits.py`), картинка — нет.
    kit_image_url = models.URLField(blank=True)
    founded_year = models.PositiveSmallIntegerField(null=True, blank=True)
    website = models.URLField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta(ExternalIdsModel.Meta):
        verbose_name = "клуб"
        verbose_name_plural = "клубы"
        constraints = [
            models.CheckConstraint(condition=~models.Q(name_kk=""), name="team_name_kk_required")
        ]


class Player(ExternalIdsModel, TimestampedModel):
    """Игрок.

    Имя хранится так, как отдаёт источник (`first_name`/`last_name`, чаще русская форма).
    `name_kk` пустой, пока не заполнен вручную: казахских написаний источник не даёт
    (аудит §6), а угадывать транслитерацией имя человека нельзя.
    """

    class Position(models.TextChoices):
        GOALKEEPER = "GK", "Вратарь"
        DEFENDER = "DEF", "Защитник"
        MIDFIELDER = "MID", "Полузащитник"
        FORWARD = "FWD", "Нападающий"

    first_name = models.CharField(max_length=120)
    last_name = models.CharField(max_length=120)
    name_kk = models.CharField(max_length=240, blank=True)
    name_en = models.CharField(max_length=240, blank=True)
    team = models.ForeignKey(
        Team, null=True, blank=True, on_delete=models.SET_NULL, related_name="players"
    )
    position = models.CharField(max_length=3, choices=Position.choices)
    jersey_number = models.PositiveSmallIntegerField(null=True, blank=True)
    country_code = models.CharField(max_length=2, blank=True)
    # ⚠ Источник отдаёт название страны на смеси языков («Казахстан», но «Senegal»,
    # «Faroe Islands»). Показывать это поле пользователю нельзя: §2.3 требует гражданство
    # в карточке игрока, поэтому до недели 3 нужен локализованный справочник стран по
    # `country_code`, а не это значение.
    country_name = models.CharField(max_length=120, blank=True)
    # Ссылки на фото у источника — файлы не скачиваются и не хранятся, как и логотипы
    # клубов (§5.2, §11). Показ обеих гасится флагом `player_photos_enabled` в `/config/`.
    #
    # Полей два, а не одно, потому что URL вариантов НЕ выводятся друг из друга: у части
    # файлов в имени хеш (`18243_avatar_551b94dd.png`), и достроить один вариант из
    # другого строкой невозможно. Источник отдаёт четыре размера, экранам нужны два:
    # аватар — карточка на поле шириной 96 пикселей и шит выбора, крупное — карточка
    # игрока (§2.3). Остальные два (`photo_url` и `photo_url_leaderboard` источника) не
    # берём: ни один экран их не просит, а неиспользуемое поле в контракте пришлось бы
    # поддерживать при смене провайдера.
    photo_url_avatar = models.URLField(blank=True)
    photo_url_large = models.URLField(blank=True)
    birthday = models.DateField(null=True, blank=True)
    height_cm = models.PositiveSmallIntegerField(null=True, blank=True)
    weight_kg = models.PositiveSmallIntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta(ExternalIdsModel.Meta):
        verbose_name = "игрок"
        verbose_name_plural = "игроки"
        indexes = [
            *ExternalIdsModel.Meta.indexes,
            models.Index(fields=["team", "jersey_number"]),
        ]

    def __str__(self) -> str:
        return self.full_name

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def is_legionnaire(self) -> bool:
        """Лимит на легионеров реально влияет на ротацию в КПЛ (§3.3).

        Отдельного флага источник не отдаёт — признак выводится из гражданства.
        """
        return bool(self.country_code) and self.country_code != "KZ"


class PlayerAvailability(TimestampedModel):
    """Готовность игрока: что сообщил источник и что поправил администратор.

    **Пустой статус означает «сведений нет», а не «здоров»** — и это главное, ради чего
    таблица заведена. Источник КФФ травм не отдаёт вовсе (`ProviderCapabilities.has_injuries`),
    и молчание, показанное как здоровье, стоило бы пользователю очков тура: он поставил бы в
    состав игрока, о котором система просто ничего не знает.

    Дисквалификация здесь НЕ хранится: она выводится из красных и вторых жёлтых в
    `MatchEvent` (`fantasy/availability.py`) и потому не может разойтись с протоколом матча.
    Ручной отметкой её перекрывают только ради СРОКА: источник отдаёт факт удаления, но не
    решение КДК, а оно бывает и на три матча (решение kickoff этапа 4 недели 8).

    Значение источника лежит рядом с ручным и им не затирается: администратор правит
    отметку, когда источник ошибся или отстал, и затёртое значение лишило бы следующую
    синхронизацию возможности показать, что источник наконец исправился.
    """

    class Status(models.TextChoices):
        FIT = "fit", "Готов"
        DOUBTFUL = "doubtful", "Под вопросом"
        INJURED = "injured", "Травма"
        SUSPENDED = "suspended", "Дисквалификация"

    player = models.OneToOneField(Player, on_delete=models.CASCADE, related_name="availability")

    # Шов под будущий источник травм: приём в этап 4 не входит (решение kickoff), поля
    # заполняются вручную только в тестах, пока источник не назван.
    source_status = models.CharField(max_length=16, choices=Status.choices, blank=True)
    source_note = models.CharField(max_length=255, blank=True)
    source_synced_at = models.DateTimeField(null=True, blank=True)

    manual_status = models.CharField(max_length=16, choices=Status.choices, blank=True)
    manual_note = models.CharField(max_length=255, blank=True)
    # По какую дату включительно действует ручная отметка. Пусто — бессрочно, до снятия
    # администратором. Дата, а не число туров: тур принадлежит серии, а готовность игрока —
    # самому игроку, и отметка обязана переживать окончание серии.
    manual_until = models.DateField(null=True, blank=True)

    class Meta:
        verbose_name = "готовность игрока"
        verbose_name_plural = "готовность игроков"
        constraints = [
            # Срок без статуса — висящая дата, которую никто не читает: она означала бы
            # «отметка кончается», когда самой отметки нет.
            models.CheckConstraint(
                condition=models.Q(manual_until__isnull=True) | ~models.Q(manual_status=""),
                name="playeravailability_manual_until_needs_status",
            )
        ]

    def __str__(self) -> str:
        return f"{self.player_id}: {self.manual_status or self.source_status or 'нет сведений'}"
