"""Абстракция канала доставки пушей.

Классы ошибок различают три исхода, потому что реакция на них разная и это единственная
причина их существования:

* `PushUnavailableError` — до FCM не дошли (сеть, таймаут, 5xx). Повторить имеет смысл, журнал
  отправок такую попытку не запоминает.
* `PushRejectedError` — FCM отказал по нашей вине (истёкший ключ, чужой проект, кривой payload).
  Повтор не поможет, нужен алерт человеку.
* `PushTokenInvalidError` — токен мёртв (приложение удалили). Не авария вовсе: устройство
  гасится, алерт не нужен — иначе каждое удаление приложения писало бы в Telegram.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class PushMessage:
    """Одно сообщение одному устройству.

    `urgent` — не украшение: FCM доставляет сообщения обычного приоритета с задержкой, когда
    телефон в энергосбережении, а пуш за час до дедлайна опоздать не имеет права (решение
    kickoff этапа 3 недели 7). Признак берётся из реестра категорий, а не из места вызова.
    """

    token: str
    title: str
    body: str
    data: dict[str, str] = field(default_factory=dict)
    urgent: bool = False
    # Канал уведомлений Android; пусто — не указывать (FCM возьмёт канал по умолчанию).
    channel_id: str = ""


class PushError(Exception):
    """Пуш не доставлен."""


class PushUnavailableError(PushError):
    """До FCM не дошли: сеть, таймаут или 5xx."""


class PushRejectedError(PushError):
    """FCM ответил отказом: ключ, права проекта, неверный payload."""


class PushTokenInvalidError(PushError):
    """FCM сказал, что такого получателя больше нет."""


class PushSender(ABC):
    """Канал доставки."""

    # Значение `QFL_PUSH_PROVIDER`, которым выбирается эта реализация.
    code: str

    @abstractmethod
    def send(self, message: PushMessage) -> None:
        """Доставить сообщение или поднять `PushError`."""
