"""Кому, когда и на каком языке уходит пуш (§2.4, §6.4).

Здесь собраны четыре правила, которые нельзя было оставить местам вызова — задачам этапов 4 и 5,
— потому что каждое повторение разошлось бы с оригиналом:

1. **Адресно, а не топиками.** §6.4 предписывает FCM-топики, но в том же предложении требует
   тихих часов по таймзоне устройства, а у топика нет ни таймзоны, ни языка, ни тумблера —
   тумблеры этап 2 положил в `Device.push_settings`. Имена топиков §6.4 остались в реестре
   событий и уезжают в `data` сообщения (аналитика §9), подписок на клиенте нет вовсе.
   Принятая цена: у FCM HTTP v1 нет батча, то есть один запрос на устройство.
2. **Тумблер категории.** Выключенная категория не отправляется; отсутствие ключа в записи
   означает «включено» (`push_categories.resolve_push_settings`).
3. **Тихие часы.** Пуш, попавший в тишину, ОТБРАСЫВАЕТСЯ, а не встаёт в очередь: гол в 23:40 к
   восьми утра уже не новость, а составы к утру устарели. Исключение одно — `deadline_1h`
   (`push_categories.is_urgent`): отложить его некуда, а промолчать значит отнять человеку тур.
   `deadline_24h` отбрасывается тоже, но возвращается сам: ежечасная задача этапа 4 попробует
   снова следующим проходом, пока окно до дедлайна открыто, — очередь отложенных не нужна.
4. **Один пуш — один раз.** Журнал `PushDelivery` резервирует отправку ДО обращения к FCM.

Решения kickoff этапа 3 недели 7 — там же причины, по которым выбран каждый из вариантов.
"""

import logging
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from django.db import IntegrityError, transaction
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.devices import push_events, quiet_hours, services
from apps.devices.models import Device, PushDelivery
from apps.devices.push.base import PushError, PushMessage, PushSender, PushTokenInvalidError
from apps.devices.push.factory import get_push_sender
from apps.devices.push_categories import (
    android_channel,
    is_addressed,
    is_urgent,
    resolve_push_settings,
)
from config.alerts import send_telegram_alert

logger = logging.getLogger(__name__)

ALERT_SOURCE = "push"
DELIVERY_FAILED = "доставка пушей не удалась"

# Через сколько незавершённая резервация считается брошенной.
#
# Резервация ставится ДО обращения к FCM, поэтому воркер, убитый ровно между двумя строками
# (деплой, OOM, перезапуск контейнера), оставил бы `pending` навсегда — и человек не получил бы
# этот пуш уже никогда, потому что журнал считал бы его отправленным. Пять минут заведомо больше
# таймаута запроса к FCM (10 секунд), то есть живую отправку окно не задевает.
#
# Принятая цена: если процесс умер уже ПОСЛЕ успешной отправки, повтор придёт вторым
# сообщением. Дубль напоминания о дедлайне человек переживёт, пропущенный дедлайн — нет.
STALE_RESERVATION = timedelta(minutes=5)


@dataclass(frozen=True, slots=True)
class Audience:
    """Кому адресован повод.

    Не «список устройств»: выборку строит этот модуль, иначе правила 1–3 пришлось бы повторять в
    каждой задаче. Место вызова говорит, ЧЕЙ это пуш, а не КАКИМ телефонам его нести.

    Признаков два, и они **складываются, а не пересекаются**: зритель матча — это болельщик
    любого из двух клубов ЛИБО владелец состава с игроками этих клубов, и требовать оба
    признака сразу значило бы не сказать о матче ни тому, ни другому.
    """

    user_ids: tuple[int, ...] | None = None
    # Клубы, чьих болельщиков зовут. `None` у `user_ids` означает «этот признак не задан»,
    # а пустой кортеж — «по этому признаку никто», и разница видна в `_devices`.
    fan_team_ids: tuple[int, ...] = ()

    @classmethod
    def users(cls, user_ids: Iterable[int]) -> "Audience":
        """Конкретные владельцы фэнтези-команд — дедлайн и очки."""
        return cls(user_ids=tuple(user_ids))

    @classmethod
    def fans_of(cls, team_id: int) -> "Audience":
        """Болельщики клуба — гол любимого клуба (§2.4).

        Достаёт и гостя: любимый клуб вошедшего человека живёт в профиле, а любимый клуб
        телефона — в `Device.favorite_team` (решение kickoff 4 этапа 5). Какое из двух полей
        читать, решает `_devices`, а не место вызова.
        """
        return cls(fan_team_ids=(team_id,))

    @classmethod
    def watchers_of(cls, team_ids: Iterable[int], user_ids: Iterable[int]) -> "Audience":
        """Зрители матча — старт и конец матча, объявленные составы (решение kickoff 5 этапа 5).

        Не «все устройства», хотя §2.4 объёма не называет: восемь матчей тура дали бы до 24
        пушей всем в один игровой день, и это самый короткий путь к тому, что человек выключит
        пуши целиком. Зритель — тот, кому матч свой: болельщик одного из клубов или владелец
        состава, чьи игроки в нём играют.
        """
        return cls(user_ids=tuple(user_ids), fan_team_ids=tuple(team_ids))


@dataclass(frozen=True, slots=True)
class PushRequest:
    """Повод для рассылки.

    `dedup_key` формулирует место вызова: это ответ на вопрос «что считается тем же самым
    пушем» (`deadline_1h:round:12`, `favorite_team_goal:event:8842`). Журнал сравнивает ключи
    буквально и в их смысл не вникает.
    """

    event: str
    dedup_key: str
    audience: Audience
    params: Mapping[str, Any] = field(default_factory=dict)
    # Параметры, которые у каждого языка свои — названия клубов и матчей.
    #
    # `params` одна на рассылку, а текст собирается на языке устройства, поэтому «Гол: Қайрат»
    # приезжал бы и на русское устройство: справочник для этого и держит явные `name_kk /
    # name_ru / name_en` (§6.1). Язык → перекрывающие значения; отсутствующий язык берёт
    # казахские (`push_events.FALLBACK_LANGUAGE`), как и сам текст.
    localized_params: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)

    def params_for(self, language: str) -> Mapping[str, Any]:
        """Параметры текста на этом языке."""
        if not self.localized_params:
            return self.params
        # `is None`, а не `or`: у языка, для которого место вызова осознанно прислало пустой
        # набор, перекрытий нет — и подменять его казахскими значило бы врать об именно этом.
        override = self.localized_params.get(language)
        if override is None:
            override = self.localized_params.get(push_events.FALLBACK_LANGUAGE, {})
        return {**self.params, **override}


@dataclass(slots=True)
class DeliveryReport:
    """Чем закончилась рассылка. Возвращается задачам этапов 4 и 5 для логов и метрик."""

    sent: int = 0
    duplicates: int = 0
    quiet_hours: int = 0
    disabled: int = 0
    failed: int = 0
    deactivated: int = 0

    @property
    def attempted(self) -> int:
        return self.sent + self.failed + self.deactivated


def deliver(
    request: PushRequest, *, now: datetime | None = None, sender: PushSender | None = None
) -> DeliveryReport:
    """Разослать повод по его аудитории и вернуть итог.

    Исключения наружу не выпускаются: рассылка — фон, и упавшая задача Celery не должна
    оставлять тур без напоминания из-за одного мёртвого токена. Провал доставки виден в
    журнале, в отчёте и, если он не единичный, в Telegram.

    `sender` передаётся, когда один повод распадается на НЕСКОЛЬКО рассылок с разным текстом:
    итог тура называет число очков, а оно у каждой команды своё, поэтому этап 4 зовёт `deliver`
    по группе на каждое значение. Без общего канала каждая такая группа заново читала бы
    service account и заново брала access-токен у Google — десятки лишних обменов на один тур.
    """
    moment = now or timezone.now()
    kind = push_events.event(request.event)
    report = DeliveryReport()
    # Канал создаётся один раз на рассылку: у боевого в конструкторе чтение service account, а
    # access-токен он кеширует между сообщениями.
    channel = sender or get_push_sender()
    # Текст на язык, а не на устройство: языков три, а устройств в туре тысячи.
    rendered: dict[str, push_events.RenderedPush] = {}
    errors: list[str] = []

    for device in _devices(kind.category, request.audience).iterator():
        if not resolve_push_settings(device.push_settings)[kind.category]:
            report.disabled += 1
            continue
        if not is_urgent(kind.category) and quiet_hours.is_quiet(device, moment):
            report.quiet_hours += 1
            continue

        reserved = _reserve(device, kind, request.dedup_key)
        if reserved is None:
            report.duplicates += 1
            continue

        if device.language not in rendered:
            rendered[device.language] = push_events.render(
                request.event, device.language, request.params_for(device.language)
            )
        _send(channel, device, rendered[device.language], kind.category, reserved, report, errors)

    _report(request, report, errors)
    return report


def was_delivered(dedup_key: str) -> bool:
    """Уходил ли этот пуш хоть кому-нибудь.

    Вопрос РАССЫЛКИ, а не устройства: журнал сам по себе отвечает «этому телефону уже носили»,
    и на него отвечает `_reserve` внутри `deliver`. Здесь спрашивают другое — «повод вообще уже
    объявляли?», — и ответ нужен местам вызова, где второй пуш зависит от факта первого:
    корректирующий пуш об очках (§4.3) имеет смысл только после того, как итог за тур уходил.

    Живёт здесь, а не у спрашивающего, чтобы схема журнала не расползлась по приложениям:
    `apps/fantasy` не должен знать ни про поле `status`, ни про то, что неудачная попытка
    отправкой не считается.
    """
    return PushDelivery.objects.filter(
        dedup_key=dedup_key, status=PushDelivery.Status.SENT
    ).exists()


def _devices(category: str, audience: Audience) -> QuerySet[Device]:
    """Устройства, которым этот пуш адресован.

    Устройства без аккаунта отсекаются для адресных категорий (дедлайн, очки): их не на что
    адресовать. Для справочных они остаются — §2.4 и §4.5 требуют, чтобы гол любимого клуба
    приходил и без аккаунта, и выход из аккаунта не стал бы тихой отпиской.

    Любимый клуб читается из ДВУХ полей, но не из обоих сразу: у вошедшего человека — профиль
    (`User.favorite_team`), у гостя — телефон (`Device.favorite_team`). Правило «совпало хотя бы
    по одному полю» отвергнуто на kickoff этапа 5: гость, выбравший «Кайрат» и вошедший потом с
    «Астаной» в профиле, получал бы голы обоих клубов и не понимал почему.
    """
    if audience.user_ids is None and not audience.fan_team_ids:
        # Пустая аудитория — не «всем», а ошибка вызова: аудитория объявляется явно.
        raise ValueError("Аудитория рассылки не задана: нужен Audience.users/fans_of/watchers_of")

    devices = Device.objects.filter(is_active=True)
    if is_addressed(category):
        devices = devices.exclude(user__isnull=True)

    # Признаки складываются: см. докстроку `Audience`.
    wanted = Q()
    if audience.user_ids is not None:
        wanted |= Q(user_id__in=audience.user_ids)
    if audience.fan_team_ids:
        wanted |= Q(user__favorite_team_id__in=audience.fan_team_ids) | Q(
            user__isnull=True, favorite_team_id__in=audience.fan_team_ids
        )
    return devices.filter(wanted)


def _reserve(device: Device, kind: push_events.PushEvent, dedup_key: str) -> PushDelivery | None:
    """Занять место в журнале. `None` — этот пуш этому устройству уже уходил.

    Запись создаётся ДО отправки: два воркера, взявшие рассылку одновременно (ежечасная задача
    и ручной запуск, повторная доставка сообщения Celery), иначе оба увидели бы «ещё не
    отправляли». Частичная уникальность в модели пропускает повтор только после неудачи.

    `atomic` вокруг вставки обязателен: без него нарушение ограничения оборвало бы внешнюю
    транзакцию целиком, и рассылка встала бы на первом дубле.
    """
    # Брошенные резервации освобождаются перед попыткой: иначе одна смерть воркера означала бы
    # навсегда потерянный пуш (см. `STALE_RESERVATION`).
    PushDelivery.objects.filter(
        device=device,
        dedup_key=dedup_key,
        status=PushDelivery.Status.PENDING,
        created_at__lt=timezone.now() - STALE_RESERVATION,
    ).update(status=PushDelivery.Status.FAILED, error="брошенная резервация")

    try:
        with transaction.atomic():
            return PushDelivery.objects.create(
                device=device,
                category=kind.category,
                event=kind.code,
                dedup_key=dedup_key,
                status=PushDelivery.Status.PENDING,
            )
    except IntegrityError:
        return None


def _send(
    sender: PushSender,
    device: Device,
    text: push_events.RenderedPush,
    category: str,
    delivery: PushDelivery,
    report: DeliveryReport,
    errors: list[str],
) -> None:
    message = PushMessage(
        token=device.push_token,
        title=text.title,
        body=text.body,
        data={
            "event": delivery.event,
            "category": category,
            # Диплинк: путь читает готовый разбор клиента (`deep_link.dart`), правок он не
            # требует — достаточно, чтобы роут существовал.
            "link": text.link,
            **({"topic": text.topic} if text.topic else {}),
        },
        urgent=is_urgent(category),
        channel_id=android_channel(category),
    )

    try:
        sender.send(message)
    except PushTokenInvalidError as error:
        # Не авария: приложение удалили. Устройство гасится, алерт не нужен — иначе каждое
        # удаление писало бы в Telegram. Токен не удаляем: после переустановки FCM вернёт тот
        # же, а с ним вернутся тихие часы и тумблеры (`services.deactivate_device`).
        services.deactivate_device(device.push_token)
        _fail(delivery, str(error))
        report.deactivated += 1
    except PushError as error:
        _fail(delivery, str(error))
        report.failed += 1
        errors.append(str(error))
    else:
        delivery.status = PushDelivery.Status.SENT
        delivery.sent_at = timezone.now()
        delivery.save(update_fields=["status", "sent_at", "updated_at"])
        report.sent += 1


def _fail(delivery: PushDelivery, error: str) -> None:
    delivery.status = PushDelivery.Status.FAILED
    # Код исхода, не текст ответа: в теле ответа FCM повторяет присланный токен.
    delivery.error = error[:64]
    delivery.save(update_fields=["status", "error", "updated_at"])


def _report(request: PushRequest, report: DeliveryReport, errors: list[str]) -> None:
    """Записать итог в лог и, если доставка провалилась, поднять алерт (§11).

    Алерт один на рассылку, а не на устройство: авария FCM касается всех сразу, и тысяча
    сообщений в чат означала бы, что следующую аварию там уже никто не заметит.
    """
    logger.info(
        "Рассылка %s (%s): отправлено %s, дублей %s, тишина %s, выключено %s, "
        "ошибок %s, погашено %s",
        request.event,
        request.dedup_key,
        report.sent,
        report.duplicates,
        report.quiet_hours,
        report.disabled,
        report.failed,
        report.deactivated,
    )
    if not report.failed:
        return

    send_telegram_alert(
        ALERT_SOURCE,
        DELIVERY_FAILED,
        f"{request.event}: не доставлено {report.failed} из {report.attempted}",
        context={"повод": request.dedup_key, "исходы": ", ".join(sorted(set(errors))[:5])},
    )
