"""Устройства и настройки пушей.

Справочная часть приложения работает без аккаунта (§4.5), поэтому `user` может быть пуст:
устройство регистрируется до регистрации пользователя и привязывается позже.
"""

from django.conf import settings
from django.db import models

from apps.catalog.models import Team
from apps.devices.push_categories import PushCategory
from apps.models_base import ExternalIdsModel, TimestampedModel


class Device(ExternalIdsModel, TimestampedModel):
    class Platform(models.TextChoices):
        IOS = "ios", "iOS"
        ANDROID = "android", "Android"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="devices",
    )
    push_token = models.CharField(max_length=255, unique=True)
    platform = models.CharField(max_length=8, choices=Platform.choices)
    app_version = models.CharField(max_length=32, blank=True)
    language = models.CharField(max_length=2, choices=settings.LANGUAGES, default="kk")
    # Тихие часы проверяются на бэкенде с учётом таймзоны устройства (§6.4).
    timezone = models.CharField(max_length=64, default="Asia/Almaty")
    quiet_hours_start = models.TimeField(null=True, blank=True)
    quiet_hours_end = models.TimeField(null=True, blank=True)
    # Категории пушей с отдельными тумблерами (§2.4): ключ категории → включена ли.
    push_settings = models.JSONField(default=dict, blank=True)
    # Любимый клуб ТЕЛЕФОНА, а не человека, и существует ровно для гостя.
    #
    # Голы любимого клуба обязаны приходить без аккаунта (§2.4, §4.5), а сам клуб живёт в
    # `User.favorite_team` — у устройства с `user IS NULL` его знать неоткуда. Под топиками
    # §6.4 гость подписался бы сам, но отправка адресная (решение kickoff 1 этапа 3), поэтому
    # выбор гостя приходится хранить здесь. Крючок роли «болельщик клуба» (§1.2) этой
    # категорией и оправдан: заставлять регистрироваться ради него — значит его потерять.
    #
    # **Читается только при `user IS NULL`** (`delivery._devices`): у вошедшего человека
    # источник правды — профиль, который он и правит. Иначе гость, выбравший «Кайрат» и
    # вошедший с «Астаной» в профиле, получал бы голы обоих клубов и не понимал почему.
    favorite_team = models.ForeignKey(
        Team,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="fan_devices",
    )
    is_active = models.BooleanField(default=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)

    class Meta(ExternalIdsModel.Meta):
        verbose_name = "устройство"
        verbose_name_plural = "устройства"
        indexes = [
            *ExternalIdsModel.Meta.indexes,
            models.Index(fields=["user", "is_active"]),
            # Выборка болельщиков клуба среди устройств без аккаунта — запрос гола
            # (`delivery._devices`), который идёт на каждый гол каждого матча тура.
            models.Index(fields=["favorite_team", "is_active"]),
        ]

    def __str__(self) -> str:
        return f"{self.get_platform_display()} · {self.push_token[:12]}…"


class PushDelivery(TimestampedModel):
    """Журнал отправок: что именно этому устройству уже уходило (§6.4).

    Зачем он вообще. Задача напоминаний о дедлайне идёт **ежечасно** (§6.4), а окно «за 24 часа»
    и «за час» шире одного прохода — без записи о факте отправки один и тот же пуш ушёл бы
    столько раз, сколько проходов попало в окно. То же у матчей: `sync_live_matches` работает
    каждые 15 секунд, и «гол забит» без журнала превратилось бы в пуш каждые 15 секунд.

    `dedup_key` — это ответ на вопрос «что считается ТЕМ ЖЕ САМЫМ пушем», и его формулирует
    место вызова, а не журнал: для дедлайна это тур и окно (`deadline_1h:round:12`), для гола —
    событие матча (`favorite_team_goal:event:8842`). Ключ, а не пара «событие + объект», потому
    что у корректирующего пуша §4.3 повод повторяется осознанно: пересчёт после отмены гола по
    VAR обязан прийти вторым сообщением, и его ключ несёт номер пересчёта.

    Уникальность **частичная** — только для `pending` и `sent`. Неудачная попытка остаётся в
    журнале историей и повтору не мешает: FCM лежал минуту, а тур ждать не будет. Полная
    уникальность превратила бы любой сетевой сбой в потерянный навсегда пуш.
    """

    class Status(models.TextChoices):
        # `pending` ставится ДО обращения к FCM: два воркера, взявшие рассылку одновременно,
        # иначе оба увидели бы «ещё не отправляли» и человек получил бы два одинаковых пуша.
        PENDING = "pending", "В отправке"
        SENT = "sent", "Отправлен"
        FAILED = "failed", "Не отправлен"

    device = models.ForeignKey(
        "devices.Device", on_delete=models.CASCADE, related_name="deliveries"
    )
    category = models.CharField(max_length=32, choices=PushCategory.choices)
    event = models.CharField(max_length=48)
    dedup_key = models.CharField(max_length=200)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.PENDING)
    sent_at = models.DateTimeField(null=True, blank=True)
    # Код исхода FCM (`UNREGISTERED`, `UNAVAILABLE`, `HTTP 503`) — без текста ответа и без токена.
    error = models.CharField(max_length=64, blank=True)

    class Meta:
        verbose_name = "отправка пуша"
        verbose_name_plural = "отправки пушей"
        constraints = [
            models.UniqueConstraint(
                fields=["device", "dedup_key"],
                condition=models.Q(status__in=("pending", "sent")),
                name="push_delivery_once_per_device",
            )
        ]
        indexes = [models.Index(fields=["dedup_key"])]

    def __str__(self) -> str:
        return f"{self.dedup_key} → {self.device_id} ({self.get_status_display()})"
