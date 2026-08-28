"""Разбор RSC-payload страниц источника (Next.js App Router).

Данные лежат внутри разрешённой `robots.txt` HTML-страницы, в чанках
`self.__next_f.push([1,"..."])` — отдельных запросов к закрытому `/_next/` не требуется.
Перенесено из `scripts/_rsc.py` (аудит недели 1, проверено на 172 матчах сезона) в рантайм
и покрыто тестами: §11 требует, чтобы парсер падал громко.
"""

import json
import re
from typing import Any

from apps.providers.base import ProviderFormatError

_CHUNK_RE = re.compile(r'self\.__next_f\.push\(\[1,\s*("(?:[^"\\]|\\.)*")\s*\]\)')
_CACHE_KEY_RE = re.compile(r'"((?:matches|teams|players|league|news):(?:[^"\\]|\\.)*)"')


class RscFormatError(ProviderFormatError):
    """Структура страницы не та, которую мы умеем разбирать.

    Поднимается вместо возврата пустоты: пустой результат неотличим от «данных нет» и
    приводит к молча неверным начислениям очков.
    """


def flight(html: str) -> str:
    """Склеить RSC-payload из чанков страницы."""
    return "".join(json.loads(chunk) for chunk in _CHUNK_RE.findall(html))


def cache_keys(payload: str) -> list[str]:
    """Ключи дехидрированного кеша React Query — по ним видно, что пришло с сервера."""
    return sorted(set(_CACHE_KEY_RE.findall(payload)))


def json_after(payload: str, marker: str) -> Any:
    """Вырезать JSON-значение, стоящее сразу после маркера.

    Скобки внутри строковых значений не считаются: иначе разбор молча съезжает.
    Отсутствие маркера — это `None` (поля на странице нет), а вот оборванный или битый
    JSON — уже `RscFormatError`: разница между «нет данных» и «мы не умеем их прочитать»
    принципиальна для алертов.
    """
    start = payload.find(marker)
    if start == -1:
        return None

    after = start + len(marker)
    candidates = [pos for pos in (payload.find("{", after), payload.find("[", after)) if pos != -1]
    if not candidates:
        raise RscFormatError(f"после {marker!r} нет ни объекта, ни массива")

    opening = min(candidates)
    opener = payload[opening]
    closer = {"{": "}", "[": "]"}[opener]
    depth, index, in_string, escaped = 0, opening, False, False
    while index < len(payload):
        char = payload[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char == opener:
            depth += 1
        elif char == closer:
            depth -= 1
            if depth == 0:
                break
        index += 1
    else:
        raise RscFormatError(
            f"не найден закрывающий {closer} для {marker!r} — формат страницы изменился"
        )

    raw = payload[opening : index + 1].replace('"$undefined"', "null")
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RscFormatError(f"после {marker!r} лежит не JSON: {exc}") from exc


def dict_after(payload: str, marker: str) -> dict[str, Any]:
    """Как `json_after`, но требует объект — иначе структура страницы изменилась."""
    value = json_after(payload, marker)
    if not isinstance(value, dict):
        raise RscFormatError(f"после {marker!r} ожидался объект, получено {type(value).__name__}")
    return value
