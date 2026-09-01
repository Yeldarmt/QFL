"""Единая форма ошибки API: `{code, detail, fields}` (решение kickoff этапа 1 недели 5).

Проверяется не столько сам конверт, сколько две границы вокруг него: доменный отказ движка
обязан доехать до клиента кодом 400, а всякая иная ошибка — остаться пятисоткой. Первое —
это DoD недели («невалидный состав отклоняется с понятной ошибкой»), второе — §11: молча
проглоченная авария хуже видимой.
"""

import pytest
from django.test import Client
from django.test.utils import override_settings

ERRORS_URLCONF = "tests.urls_errors"


@pytest.fixture
def errors_client() -> Client:
    return Client()


@override_settings(ROOT_URLCONF=ERRORS_URLCONF)
@pytest.mark.django_db
def test_domain_refusal_is_client_error_with_machine_code(errors_client: Client) -> None:
    """Отказ движка — 400 с кодом, а не 500.

    `RoundLockedError` наследует `django.core.exceptions.ValidationError`, которого
    обработчик DRF не знает: без моста правка состава после дедлайна отвечала бы 500 —
    ровно на сценарии, который DoD недели требует отклонять понятно.
    """
    response = errors_client.get("/round-locked/")

    assert response.status_code == 400, response.content
    assert response.json() == {
        "code": "round_locked",
        "detail": "Тур 23: дедлайн прошёл 29.08 12:00.",
        "fields": None,
    }


@override_settings(ROOT_URLCONF=ERRORS_URLCONF)
@pytest.mark.django_db
def test_one_exception_class_can_carry_several_codes(errors_client: Client) -> None:
    """«Фишка уже сыграна в серии» отличается от прочих отказов фишки кодом, а не текстом.

    Пользователь здесь не может исправить положение выбором другого тура, и клиенту нужно
    показать другой экран — значит различие обязано быть машинным.
    """
    payload = errors_client.get("/chip-spent/").json()

    assert payload["code"] == "chip_spent"


@override_settings(ROOT_URLCONF=ERRORS_URLCONF)
@pytest.mark.django_db
def test_domain_refusal_without_own_code_falls_back_to_base(errors_client: Client) -> None:
    """Наследник без своего `default_code` отдаёт код базового класса, а не пустую строку."""
    payload = errors_client.get("/base-domain/").json()

    assert payload["code"] == "fantasy_error"
    assert payload["detail"] == "Отказ без своего кода."


@override_settings(ROOT_URLCONF=ERRORS_URLCONF)
@pytest.mark.django_db
def test_unexpected_exception_stays_a_server_error(errors_client: Client) -> None:
    """Не доменная ошибка — авария, и она обязана остаться видимой.

    Обработчик переводит в 400 только `FantasyError`. Любой другой отказ (`KeyError`,
    `IntegrityError`, сломанный запрос) означает, что в код пришло то, чего он не ждал, и
    превращение этого в «ошибку ввода» спрятало бы собственный дефект.
    """
    with pytest.raises(KeyError):
        errors_client.get("/broken/")


@pytest.mark.django_db
def test_query_parameter_error_uses_the_same_envelope(seeded_api: Client) -> None:
    """Справочная часть отдаёт ошибку той же формы, что и фэнтези.

    Ради этого конверт и сделан глобальным: две формы ошибки в одном API означают две ветки
    разбора на клиенте и вечный вопрос, какая придёт (решение kickoff этапа 1).
    """
    payload = seeded_api.get("/api/v1/matches/?season=abc").json()

    assert payload["code"] == "invalid_parameter"
    assert payload["fields"] == {"season": ["ожидается целое число, получено 'abc'"]}
    assert payload["detail"], "пояснение для разработчика не должно быть пустым"


@pytest.mark.django_db
def test_not_found_uses_the_same_envelope(seeded_api: Client) -> None:
    """404 тоже приходит конвертом: клиент разбирает одну форму на все коды ответа."""
    payload = seeded_api.get("/api/v1/matches/99999999/").json()

    assert payload["code"] == "not_found"
    assert payload["fields"] is None


@override_settings(ROOT_URLCONF=ERRORS_URLCONF)
@pytest.mark.django_db
def test_domain_refusal_is_not_a_field_error(errors_client: Client) -> None:
    """Отказ движка говорит о состоянии, а не о поле, — `fields` пуст.

    Транспортом ему служит `ValidationError` DRF (ради кода 400), и та заворачивает
    сообщение в список. Считать этот список ошибкой поля нельзя: сообщение уже в `detail`,
    и копия под `non_field_errors` была бы шумом на каждом отказе.
    """
    assert errors_client.get("/round-locked/").json()["fields"] is None


@override_settings(ROOT_URLCONF=ERRORS_URLCONF)
@pytest.mark.django_db
def test_non_field_messages_survive_in_full(errors_client: Client) -> None:
    """Отказ списком сообщений не теряет всё, кроме первого.

    Такой отказ приходит списком, а не словарём, и без разбора в ответ попадало бы только
    первое сообщение — остальные исчезали бы молча. Кладутся под `non_field_errors`: имя,
    которым DRF называет то же самое в своём формате.
    """
    payload = errors_client.get("/non-field-list/").json()

    assert payload["fields"] == {"non_field_errors": ["Первое сообщение.", "Второе сообщение."]}
    assert payload["detail"] == "Первое сообщение."


@override_settings(ROOT_URLCONF=ERRORS_URLCONF)
@pytest.mark.django_db
def test_nested_field_errors_are_flattened_to_strings(errors_client: Client) -> None:
    """Вложенная ошибка не превращается в питоновский repr внутри тела ответа.

    Список отдаёт словарь, ключами которого служат индексы неверных элементов, а вложенный
    сериализатор — словарь по своим полям. Без разбора такая ветка уехала бы в API
    результатом `str()` от словаря, с `ErrorDetail(string=...)` прямо в теле. Структура
    схлопывается до плоского списка под именем поля верхнего уровня: позиция теряется,
    сообщения — нет. Форма живая: ровно её даст валидация состава на этапе 2.
    """
    fields = errors_client.get("/nested-field/").json()["fields"]

    assert set(fields) == {"starters"}
    assert len(fields["starters"]) == 1
    assert isinstance(fields["starters"][0], str)
    assert "ErrorDetail" not in fields["starters"][0]
