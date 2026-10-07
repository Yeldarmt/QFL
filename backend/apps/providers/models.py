"""Настройки проигрывателя туров (`QFL_DATA_PROVIDER=replay`) — закрытый тест на устройствах.

Живут в БД, а не в env: старт тура 2 назначается после трансферов, а множитель скорости
подкручивают посреди тура — и то и другое без рестарта web и celery.
"""

from decimal import Decimal
from typing import Any

from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class ReplaySettings(models.Model):
    """Одна строка: когда стартуют туры повтора и с какой скоростью идёт время.

    Смена множителя дописывается в `speed_history` с моментом смены: виртуальная минута
    матча — это интеграл скорости от его начала, и без истории смена множителя посреди
    тура переписала бы уже сыгранное время — минута прыгнула бы назад, а показанные
    события исчезли.
    """

    round_1_start = models.DateTimeField("старт тура 1", null=True, blank=True)
    # Пустой — законно: старт тура 2 назначают после трансферов тура 1.
    round_2_start = models.DateTimeField("старт тура 2", null=True, blank=True)
    speed = models.DecimalField(
        "множитель скорости",
        max_digits=6,
        decimal_places=2,
        default=Decimal("1"),
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    slot_gap_minutes = models.PositiveSmallIntegerField(
        "шаг между слотами, реальные минуты",
        default=10,
        help_text="Матчи с одинаковым временем начала в оригинале стартуют вместе; 0 — все разом.",
    )
    # [{"since": ISO-время, "speed": "6.00"}, ...] — по возрастанию `since`.
    speed_history = models.JSONField(default=list, blank=True, editable=False)

    class Meta:
        verbose_name = "настройки проигрывателя туров"
        verbose_name_plural = "настройки проигрывателя туров"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(speed__gt=0), name="replaysettings_speed_positive"
            ),
        ]

    def __str__(self) -> str:
        return f"Повтор ×{self.speed}"

    def save(self, *args: Any, **kwargs: Any) -> None:
        last = self.speed_history[-1]["speed"] if self.speed_history else None
        if last is None or Decimal(last) != Decimal(self.speed):
            self.speed_history = [
                *self.speed_history,
                {"since": timezone.now().isoformat(), "speed": str(self.speed)},
            ]
        super().save(*args, **kwargs)
