"""Разбор RSC-payload страниц Next.js (App Router).

Общий модуль для скриптов: пробник источника и генератор фикстур читают один и тот же
сайт в одном и том же формате, поэтому логика разбора живёт в одном месте. Два инструмента
с копиями этого кода разъезжаются при первом же изменении формата.

Не рантайм-код приложения: рантайм-разбор появится в `ScraperProvider` на неделе 2, с
тестами и громкими алертами (§11).
"""

import json
import re

_CHUNK_RE = re.compile(r'self\.__next_f\.push\(\[1,\s*("(?:[^"\\]|\\.)*")\s*\]\)')
_CACHE_KEY_RE = re.compile(r'"((?:matches|teams|players|league|news):(?:[^"\\]|\\.)*)"')


def flight(html: str) -> str:
    """Склеить RSC-payload из чанков `self.__next_f.push([1,"..."])`.

    Данные лежат внутри разрешённой HTML-страницы, отдельных запросов к `/_next/` нет.
    """
    return "".join(json.loads(chunk) for chunk in _CHUNK_RE.findall(html))


def cache_keys(payload: str) -> list[str]:
    """Ключи дехидрированного кеша React Query — по ним видно, что пришло с сервера."""
    return sorted(set(_CACHE_KEY_RE.findall(payload)))


def json_after(payload: str, marker: str) -> object | None:
    """Вырезать JSON-значение, стоящее сразу после маркера.

    Скобки внутри строковых значений не считаются: иначе разбор молча съезжает и
    возвращает `None` — то есть «поля нет» вместо громкой ошибки.
    """
    start = payload.find(marker)
    if start == -1:
        return None
    after = start + len(marker)
    candidates = [pos for pos in (payload.find("{", after), payload.find("[", after)) if pos != -1]
    if not candidates:
        return None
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
        raise ValueError(
            f"не найден закрывающий {closer} для {marker!r} — формат страницы изменился"
        )

    raw = payload[opening : index + 1].replace('"$undefined"', "null")
    try:
        parsed: object = json.loads(raw)
    except json.JSONDecodeError:
        return None
    return parsed
