"""Рисует фото игроков и логотипы клубов для стенда в `MEDIA_ROOT`.

Зачем — в `apps/providers/stand_media.py`: без этих файлов путь «картинка загрузилась» не
проверяется ни на бою (403 источника), ни на фикстурах (ни полей фото, ни ссылок на логотипы
в них нет), и заглушка на экране означает разом «картинки нет», «картинка выключена» и
«картинка не загрузилась».

Команда пишет ТОЛЬКО файлы. Ссылки на них проставляет `seed_mock` обычным путём ingest —
через `MockProvider` и `upsert_player`/`upsert_team`, — потому что граница DTO → модели не
обходится ради стенда так же, как не обходится ради фикстур.

Идемпотентна: повторный прогон перезаписывает те же файлы.

Фото — квадрат сплошного цвета, посчитанного от идентификатора игрока: у соседних строк
списка разные лица, и по ним видно, что каждому игроку доехала ЕГО ссылка, а не одна общая.
Логотип — тот же квадрат с контрастной вставкой посередине: монограмма клуба
(`ClubMonogram`) — это буква на сплошной заливке, и логотип-заливка был бы от неё неотличим,
то есть не показывал бы ровно того, ради чего рисуется.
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
    help = "Нарисовать фото игроков и логотипы клубов для стенда в MEDIA_ROOT (идемпотентно)"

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
        (media_root / stand_media.PLAYERS_SUBDIR).mkdir(parents=True, exist_ok=True)
        (media_root / stand_media.TEAMS_SUBDIR).mkdir(parents=True, exist_ok=True)

        fixtures = load_fixtures()

        players = fixtures.players
        for player in players:
            avatar, large = stand_media.photo_paths(player.external_id)
            color = _color_for(player.external_id)
            (media_root / avatar).write_bytes(_png(stand_media.AVATAR_SIZE, color))
            (media_root / large).write_bytes(_png(stand_media.LARGE_SIZE, color))

        teams = fixtures.teams
        for team_id in teams:
            path = stand_media.logo_path(team_id)
            (media_root / path).write_bytes(_logo_png(stand_media.LOGO_SIZE, _color_for(team_id)))

        self.stdout.write(
            self.style.SUCCESS(
                f"Нарисовано фото: {len(players) * 2} файла на {len(players)} игроков "
                f"в {media_root / stand_media.PLAYERS_SUBDIR}"
            )
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Нарисовано логотипов: {len(teams)} в {media_root / stand_media.TEAMS_SUBDIR}"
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
    return _encode(size, (b"\x00" + bytes(color) * size) * size)


def _logo_png(size: int, color: tuple[int, int, int]) -> bytes:
    """Квадрат с контрастной вставкой в центральной трети — метка, не похожая на монограмму.

    Сплошная заливка здесь не годится: заглушка клуба (`ClubMonogram`) — это буква на
    сплошном фирменном цвете, и логотип из одного цвета читался бы как «логотип не доехал».
    """
    inset = _inset_color(color)
    start, stop = size // 3, size - size // 3
    plain = bytes(color) * size
    marked = bytes(color) * start + bytes(inset) * (stop - start) + bytes(color) * (size - stop)
    raw = b"".join(b"\x00" + (marked if start <= row < stop else plain) for row in range(size))
    return _encode(size, raw)


def _inset_color(color: tuple[int, int, int]) -> tuple[int, int, int]:
    """Тёмный вариант того же цвета: вставка видна и на светлой, и на тёмной теме."""
    return (color[0] // 3, color[1] // 3, color[2] // 3)


def _encode(size: int, raw: bytes) -> bytes:
    """Готовая развёртка → PNG."""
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
