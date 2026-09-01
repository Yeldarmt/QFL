"""Канон телефона: один аппарат — одна строка в базе.

Проверяется не форматирование, а то, ради чего оно заведено. `unique=True` на `User.phone`
без нормализации не значит ничего: `+7 701…`, `8701…` и `77 01…` — один человек и три
аккаунта, то есть три состава и три места в лиге у одного участника.
"""

import pytest

from apps.accounts.errors import PhoneInvalidError
from apps.accounts.phone import normalize_phone

CANONICAL = "+77012345678"


@pytest.mark.parametrize(
    "raw",
    [
        "+77012345678",
        "77012345678",
        "87012345678",
        "8 701 234 56 78",
        "+7 (701) 234-56-78",
        "7012345678",
        " +7-701-234.56.78 ",
    ],
)
def test_one_device_one_canonical_string(raw: str) -> None:
    assert normalize_phone(raw) == CANONICAL


@pytest.mark.parametrize(
    ("raw", "why"),
    [
        ("+79991112233", "российский мобильный: тот же код страны, но не наше пространство"),
        ("+77012345", "цифр не хватает"),
        ("+770123456789", "цифр слишком много"),
        ("", "пустая строка"),
        ("не телефон", "букв нет в номере"),
        ("+380671234567", "чужой код страны"),
        (
            "+7701\u0662\u0663\u0664\u0665\u0666\u0667\u0668",
            "арабо-индийские цифры: `\\d` в Python их пропускает, и номер прошёл бы "
            "нормализацию отдельной строкой — то есть отдельным ключом лимита на тот же номер",
        ),
    ],
)
def test_refuses_what_is_not_a_kazakh_number(raw: str, why: str) -> None:
    with pytest.raises(PhoneInvalidError) as refusal:
        normalize_phone(raw)
    assert refusal.value.code == "phone_invalid", why
