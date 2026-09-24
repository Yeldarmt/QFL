"""Реестр поводов для пуша: три языка, параметры, склонения, диплинки, топики (§3.1, §6.4).

Тексты пушей живут на бэкенде (решение kickoff этапа 3 недели 7), и это делает реестр
единственным местом, где хранится пользовательский текст вне ARB. Отсюда требование к тестам:
неполный язык или забытый параметр обязаны падать здесь, а не в чужом пуше — пуш нельзя
переоткрыть и перечитать, как экран.
"""

import string

import pytest

from apps.devices import push_events
from apps.devices.push_categories import PushCategory
from apps.devices.push_events import EVENTS, FALLBACK_LANGUAGE

LANGUAGES = ("kk", "ru", "en")

# Значения параметров для сборки любого события: реестр обещает, что других ему не нужно.
PARAMS = {
    "round": 12,
    "points": 57,
    "series_id": 1,
    "match_id": 88,
    "team_id": 13,
    "team": "Қайрат",
    "team_genitive": "Қайраттың",
    "match": "Қайрат — Астана",
    "score": "Қайрат 1:0 Астана",
}


@pytest.mark.parametrize("code", sorted(EVENTS))
def test_every_event_speaks_all_three_languages(code: str) -> None:
    """Казахский, русский и английский — контракт приложения, а не пожелание.

    Пуш на английском вместо казахского увидел бы человек, у которого в профиле стоит
    казахский, — то есть большинство: §3.1 делает его языком по умолчанию.
    """
    texts = EVENTS[code].texts
    assert set(texts) == set(LANGUAGES)
    for language in LANGUAGES:
        assert texts[language].title.strip()
        assert texts[language].body.strip()


@pytest.mark.parametrize("code", sorted(EVENTS))
def test_declared_params_match_the_templates(code: str) -> None:
    """Шаблоны не просят ничего, кроме объявленного, и объявленное всё используется.

    Первое означало бы `KeyError` в рассылке, второе — параметр, который место вызова считает
    обязательным и вычисляет зря.
    """
    event = EVENTS[code]
    used: set[str] = set()
    for text in event.texts.values():
        for template in (
            text.title,
            text.body,
            text.title_without_case,
            text.body_without_case,
        ):
            used |= _placeholders(template)
    used |= _placeholders(event.link) | _placeholders(event.topic)

    assert used == set(event.params)


@pytest.mark.parametrize("code", sorted(EVENTS))
@pytest.mark.parametrize("language", LANGUAGES)
def test_every_event_renders_without_holes(code: str, language: str) -> None:
    rendered = push_events.render(code, language, PARAMS)

    assert "{" not in rendered.title and "{" not in rendered.body
    assert rendered.link.startswith("qfl://")


def test_category_of_every_event_is_a_known_toggle() -> None:
    """Событие вне шести категорий §2.4 нечем выключить — такого быть не должно."""
    assert {event.category for event in EVENTS.values()} <= set(PushCategory.values)


# Единицы времени на трёх языках. Список — и есть содержание проверки ниже: заголовок дедлайна
# не должен называть время НИКАК, ни цифрой, ни словом. Первая редакция теста искала только
# цифры и молча пропускала русское «остались сутки» — ровно ту строку, из-за которой правку и
# делали.
TIME_WORDS = ("сағат", "тәулік", "күн", "минут", "сутк", "час", "день", "дня", "hour", "day")


def test_deadline_titles_do_not_name_how_much_time_is_left() -> None:
    """Заголовок дедлайна не называет времени, потому что назвать его точно нечем.

    Часовой горизонт: окно расширено до 90 минут, иначе при дедлайне 18:05 пуш пришёл бы за
    пять минут до закрытия составов (решение kickoff 5 этапа 4). Суточный: отброшенный тихими
    часами пуш уходит первым проходом после них (решение 2 этапа 3), и «сутки» превращаются
    самое большее в 14–15 часов — заказчик снял число 2026-09-06.

    Проверка нужна ровно потому, что такая правка не роняет ни один другой тест: девять
    заголовков сменились молча, и следующий, кто решит «вернуть конкретику», узнает о правиле
    отсюда, а не из журнала.
    """
    deadline_categories = {PushCategory.DEADLINE_24H, PushCategory.DEADLINE_1H}

    for code, event in EVENTS.items():
        if event.category not in deadline_categories:
            continue
        for language, text in event.texts.items():
            # Подстановки выкидываем: номер тура — это номер, а не длительность.
            literals = "".join(
                literal for literal, _, _, _ in string.Formatter().parse(text.title)
            ).lower()

            assert not any(char.isdigit() for char in literals), (code, language)
            assert not any(word in literals for word in TIME_WORDS), (code, language)


def test_only_the_three_topics_named_in_the_spec_exist() -> None:
    """§6.4 называет три топика. Четвёртый был бы строкой, которую никто не слушает."""
    topics = {event.topic for event in EVENTS.values() if event.topic}
    assert topics == {"fantasy_deadline", "series_{series_id}_points", "team_{team_id}_goals"}


class TestKazakhDeclension:
    """§3.1: «Кайраттың голы» — пример качества главного языка продукта."""

    def test_genitive_form_is_used_when_the_club_has_one(self) -> None:
        rendered = push_events.render("favorite_team_goal", "kk", PARAMS)

        assert rendered.title == "Қайраттың голы"

    def test_club_without_a_genitive_form_gets_a_caseless_phrase(self) -> None:
        """Фолбэк — другая формулировка, а не название в именительном падеже.

        «Қайрат голы» было бы грамматически неверным казахским, то есть ровно тем машинным
        переводом, от которого §3.1 отделяет продукт.
        """
        rendered = push_events.render("favorite_team_goal", "kk", {**PARAMS, "team_genitive": ""})

        assert rendered.title == "Гол: Қайрат"

    def test_other_languages_do_not_need_the_field(self) -> None:
        """Русский и английский обходятся без второго поля в модели — решение kickoff 4."""
        for language in ("ru", "en"):
            rendered = push_events.render(
                "favorite_team_goal", language, {**PARAMS, "team_genitive": ""}
            )
            assert "Қайрат" in rendered.title


class TestDeepLinks:
    def test_deadline_push_opens_the_squad_screen(self) -> None:
        """DoD недели: пуш о дедлайне открывает экран команды."""
        assert push_events.render("deadline_1h_set", "kk", PARAMS).link == "qfl://fantasy/team"

    def test_goal_push_opens_its_match(self) -> None:
        rendered = push_events.render("favorite_team_goal", "kk", PARAMS)

        assert rendered.link == "qfl://matches/88"


class TestUnknownInput:
    def test_unknown_event_is_loud(self) -> None:
        """Код события приходит из нашего же кода: промах здесь — опечатка разработчика."""
        with pytest.raises(LookupError):
            push_events.render("deadline_2h", "kk", PARAMS)

    def test_language_outside_the_contract_falls_back_to_kazakh(self) -> None:
        """Фолбэк на казахский, а не на русский: тексты пишем мы, и казахский заполнен всегда."""
        rendered = push_events.render("deadline_1h_set", "tr", PARAMS)

        assert (
            rendered.title == push_events.render("deadline_1h_set", FALLBACK_LANGUAGE, PARAMS).title
        )

    def test_missing_param_does_not_produce_a_push_with_a_hole(self) -> None:
        with pytest.raises(KeyError):
            push_events.render("deadline_1h_set", "kk", {})


def _placeholders(template: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(template) if name}
