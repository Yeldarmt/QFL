"""Цвета зон таблицы различимы глазом (этап 6a закрытого теста, AC-6a.6).

Зоны — данные (`StandingZone`, правятся в админке), но стартовые цвета задаёт
`setup_standing_zones.DEFAULT_ZONES`, и именно они уходят на каждую свежую установку. На сухом
прогоне 2 «Чемпион» `#0B7A3B` и «Лига чемпионов» `#1B7F5A` читались одной зоной: ΔE2000 = 7.

Мера — CIEDE2000, а не расстояние в RGB: RGB не равномерен для глаза, и два зелёных с заметной
разницей в числах на экране сливаются. Порог 20 — заведомо «разные цвета» с одного взгляда
(≈ 2 — едва различимая разница). Формула — по Sharma, Wu, Dalal (2005); её правильность держит
эталонная пара из их таблицы проверочных данных.
"""

import math
from itertools import combinations

import pytest

from apps.standings.management.commands.setup_standing_zones import DEFAULT_ZONES

DISTINCT_DE2000 = 20.0

Lab = tuple[float, float, float]


def _linear(channel: int) -> float:
    value = channel / 255
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def _lab(hex_color: str) -> Lab:
    """sRGB → CIELAB, белая точка D65."""
    digits = hex_color.lstrip("#")
    r, g, b = (_linear(int(digits[i : i + 2], 16)) for i in (0, 2, 4))
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t: float) -> float:
        return t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116

    return 116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z))


def _de2000(first: Lab, second: Lab) -> float:
    l1, a1, b1 = first
    l2, a2, b2 = second
    c_mean = (math.hypot(a1, b1) + math.hypot(a2, b2)) / 2
    g = 0.5 * (1 - math.sqrt(c_mean**7 / (c_mean**7 + 25**7)))
    a1p, a2p = (1 + g) * a1, (1 + g) * a2
    c1p, c2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360
    h2p = math.degrees(math.atan2(b2, a2p)) % 360

    delta_l = l2 - l1
    delta_c = c2p - c1p
    if c1p * c2p == 0:
        delta_h = 0.0
    elif abs(h2p - h1p) <= 180:
        delta_h = h2p - h1p
    elif h2p - h1p > 180:
        delta_h = h2p - h1p - 360
    else:
        delta_h = h2p - h1p + 360
    delta_big_h = 2 * math.sqrt(c1p * c2p) * math.sin(math.radians(delta_h / 2))

    l_mean = (l1 + l2) / 2
    cp_mean = (c1p + c2p) / 2
    if c1p * c2p == 0:
        h_mean = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        h_mean = (h1p + h2p) / 2
    elif h1p + h2p < 360:
        h_mean = (h1p + h2p + 360) / 2
    else:
        h_mean = (h1p + h2p - 360) / 2

    t = (
        1
        - 0.17 * math.cos(math.radians(h_mean - 30))
        + 0.24 * math.cos(math.radians(2 * h_mean))
        + 0.32 * math.cos(math.radians(3 * h_mean + 6))
        - 0.20 * math.cos(math.radians(4 * h_mean - 63))
    )
    delta_theta = 30 * math.exp(-(((h_mean - 275) / 25) ** 2))
    r_c = 2 * math.sqrt(cp_mean**7 / (cp_mean**7 + 25**7))
    s_l = 1 + 0.015 * (l_mean - 50) ** 2 / math.sqrt(20 + (l_mean - 50) ** 2)
    s_c = 1 + 0.045 * cp_mean
    s_h = 1 + 0.015 * cp_mean * t
    r_t = -math.sin(math.radians(2 * delta_theta)) * r_c
    return math.sqrt(
        (delta_l / s_l) ** 2
        + (delta_c / s_c) ** 2
        + (delta_big_h / s_h) ** 2
        + r_t * (delta_c / s_c) * (delta_big_h / s_h)
    )


def test_formula_matches_reference_pair() -> None:
    # Пара 1 из проверочной таблицы Sharma et al.: без неё «порог 20» мерил бы неизвестно что.
    assert _de2000((50.0, 2.6772, -79.7751), (50.0, 0.0, -82.7485)) == pytest.approx(
        2.0425, abs=1e-4
    )


def test_old_champion_colour_is_caught() -> None:
    # Мера ловит ровно ту пару, на которую пожаловались: иначе тест ниже ничего не доказывает.
    assert _de2000(_lab("#0B7A3B"), _lab("#1B7F5A")) < DISTINCT_DE2000


@pytest.mark.parametrize(
    ("first", "second"),
    [(a[0], b[0]) for a, b in combinations(DEFAULT_ZONES, 2)],
)
def test_default_zone_colours_are_distinct(first: str, second: str) -> None:
    colours = {zone[0]: zone[4] for zone in DEFAULT_ZONES}
    distance = _de2000(_lab(colours[first]), _lab(colours[second]))
    assert distance >= DISTINCT_DE2000, (
        f"{first} {colours[first]} и {second} {colours[second]}: ΔE2000 = {distance:.1f}"
    )


# Поверхности, на которых стоит строка таблицы: `AppColors.surface`, выделенная `surfaceRaised`
# и белая — светлой темы в приложении пока нет, берётся стандартный белый фон Material.
ROW_SURFACES = ("#171C22", "#212932", "#FFFFFF")
MIN_CONTRAST = 3.0  # WCAG 1.4.11: графические элементы


def _luminance(hex_color: str) -> float:
    digits = hex_color.lstrip("#")
    r, g, b = (_linear(int(digits[i : i + 2], 16)) for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(first: str, second: str) -> float:
    high, low = sorted((_luminance(first), _luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_old_relegation_colour_is_caught() -> None:
    # Прежний вылет `#B23A3A` читался 2,9:1 к тёмной строке — мера ловит ровно его.
    assert _contrast("#B23A3A", "#171C22") < MIN_CONTRAST


@pytest.mark.parametrize("zone", DEFAULT_ZONES, ids=[z[0] for z in DEFAULT_ZONES])
def test_default_zone_stripe_is_visible_on_dark_row(zone: tuple[str, ...]) -> None:
    contrast = _contrast(zone[4], ROW_SURFACES[0])
    assert contrast >= MIN_CONTRAST, f"{zone[0]} {zone[4]}: контраст {contrast:.2f}:1"


@pytest.mark.parametrize("surface", ROW_SURFACES)
def test_relegation_stripe_is_visible_on_every_row_surface(surface: str) -> None:
    # Вылет — зона, ради которой правка: полоса обязана читаться и на приподнятой строке, и на
    # белом фоне будущей светлой темы. Остальные зоны проверяются только на реальной поверхности.
    colour = next(zone[4] for zone in DEFAULT_ZONES if zone[0] == "relegation")
    contrast = _contrast(colour, surface)
    assert contrast >= MIN_CONTRAST, f"{colour} на {surface}: контраст {contrast:.2f}:1"
