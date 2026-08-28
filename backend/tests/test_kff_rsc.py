"""Разбор RSC-payload источника: то, что раньше жило в скриптах без тестов."""

from pathlib import Path

import pytest

from apps.providers.kff.rsc import RscFormatError, cache_keys, dict_after, flight, json_after

FIXTURE = Path(__file__).parent / "fixtures" / "rsc" / "match_slice.txt"


@pytest.fixture
def payload() -> str:
    return flight(FIXTURE.read_text(encoding="utf-8"))


def test_flight_joins_chunks(payload: str) -> None:
    assert '"matches:932:ru:detail"' in payload
    assert '"matches:932:ru:events"' in payload


def test_cache_keys_are_extracted(payload: str) -> None:
    assert cache_keys(payload) == ["matches:932:ru:detail", "matches:932:ru:events"]


def test_dict_after_reads_match_detail(payload: str) -> None:
    detail = dict_after(payload, '"matches:932:ru:detail":')
    assert detail["id"] == 932
    assert detail["tour"] == 6
    assert detail["home_score"] == 1
    # `$undefined` источника превращается в None, а не остаётся строкой
    assert detail["referee"] is None


def test_brackets_inside_strings_do_not_break_parsing(payload: str) -> None:
    """Скобка в текстовом поле раньше сбивала сканер и давала тихий None."""
    detail = dict_after(payload, '"matches:932:ru:detail":')
    assert detail["stadium"]["name"] == "«Астана Арена» [основной]"


def test_events_include_second_yellow(payload: str) -> None:
    events = dict_after(payload, '"matches:932:ru:events":')
    assert [event["event_type"] for event in events["events"]] == ["goal", "second_yellow"]


def test_missing_marker_is_none_not_error(payload: str) -> None:
    """Отсутствие поля на странице — это None, а не ошибка формата."""
    assert json_after(payload, '"matches:932:ru:lineup":') is None


def test_truncated_payload_fails_loudly() -> None:
    with pytest.raises(RscFormatError, match="не найден закрывающий"):
        json_after('"k":{"a":1', '"k":')


def test_broken_json_fails_loudly() -> None:
    with pytest.raises(RscFormatError, match="не JSON"):
        json_after('"k":{"a":,}', '"k":')


def test_dict_after_rejects_array() -> None:
    with pytest.raises(RscFormatError, match="ожидался объект"):
        dict_after('"k":[1,2]', '"k":')


def test_no_chunks_gives_empty_payload() -> None:
    assert flight("<html><body>нет чанков</body></html>") == ""
