"""Рисует фото игроков для стенда в `MEDIA_ROOT`.

Зачем — в `apps/providers/stand_media.py`: без этих файлов путь «фото загрузилось» не
проверяется ни на бою (403 источника), ни на фикстурах (полей фото в них нет), и силуэт на
экране означает разом «фото нет», «фото выключено» и «фото не загрузилось».

Команда пишет ТОЛЬКО файлы. Ссылки на них проставляет `seed_mock` обычным путём ingest —
через `MockProvider` и `upsert_player`, — потому что граница DTO → модели не обходится ради
стенда так же, как не обходится ради фикстур.

Идемпотентна: повторный прогон перезаписывает те же файлы.

Картинка — квадрат сплошного цвета, посчитанного от идентификатора игрока: у соседних строк
списка разные лица, и по ним видно, что каждому игроку доехала ЕГО ссылка, а не одна общая.
Кодировщик PNG здесь свой, в двадцать строк, — ради заглушек не стоит тянуть Pillow (CLAUDE.md).
"""

import struct
import zlib
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.providers import stand_media
from apps.providers.fixtures.loader import load_fixtures


class Command(BaseCommand):
    help = "Нарисовать фото игроков для стенда в MEDIA_ROOT (идемпотентно)"

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.QFL_MOCK_MEDIA_BASE_URL:
            # Файлы без ссылок на них — мусор в MEDIA_ROOT: ссылки проставляются только при
            # непустой настройке, и молча нарисовать тысячу картинок в никуда хуже отказа.
            raise CommandError(
                "Не задан QFL_MOCK_MEDIA_BASE_URL — без него ссылки на эти файлы никуда не "
                "попадут. Для Android-эмулятора: http://10.0.2.2:8000, иначе "
                "http://localhost:8000"
            )

        media_root = Path(settings.MEDIA_ROOT)
        (media_root / stand_media.SUBDIR).mkdir(parents=True, exist_ok=True)

        players = load_fixtures().players
        for player in players:
            avatar, large = stand_media.photo_paths(player.external_id)
            color = _color_for(player.external_id)
            (media_root / avatar).write_bytes(_png(stand_media.AVATAR_SIZE, color))
            (media_root / large).write_bytes(_png(stand_media.LARGE_SIZE, color))

        self.stdout.write(
            self.style.SUCCESS(
                f"Нарисовано фото: {len(players) * 2} файла на {len(players)} игроков "
                f"в {media_root / stand_media.SUBDIR}"
            )
        )
        self.stdout.write("Дальше: make seed-mock — он проставит ссылки на них через MockProvider.")


def _color_for(external_id: str) -> tuple[int, int, int]:
    """Цвет заглушки по идентификатору: у разных игроков разный, у одного — всегда тот же.

    Светлая половина диапазона: силуэт рисуется на приглушённом фоне тёмной темы, и тёмная
    заглушка от него не отличалась бы — то есть не показывала бы, что фото вообще доехало.
    """
    digest = zlib.crc32(external_id.encode())
    return (
        128 + (digest & 0x7F),
        128 + ((digest >> 8) & 0x7F),
        128 + ((digest >> 16) & 0x7F),
    )


def _png(size: int, color: tuple[int, int, int]) -> bytes:
    """Квадрат сплошного цвета в PNG: 8 бит на канал, без альфы, без палитры."""
    # Каждая строка развёртки начинается с байта фильтра; `0` — фильтра нет.
    raw = (b"\x00" + bytes(color) * size) * size
    header = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", header)
        + _chunk(b"IDAT", zlib.compress(raw))
        + _chunk(b"IEND", b"")
    )


def _chunk(tag: bytes, data: bytes) -> bytes:
    """Блок PNG: длина, тег, данные, контрольная сумма тега с данными."""
    return (
        struct.pack(">I", len(data))
        + tag
        + data
        + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    )
