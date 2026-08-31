"""Жизненный цикл кода подтверждения и лимит на один номер.

Здесь проверяется то, что отличает код от пароля, живущего пять минут: одноразовость,
конечное число попыток и невозможность купить перебору время. Каждый из этих пунктов —
критерий приёмки этапа, а не деталь реализации.
"""

from typing import Any

import pytest
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured
from pytest_django.fixtures import SettingsWrapper

from apps.accounts import codes
from apps.accounts.errors import CodeExpiredError, CodeInvalidError, SmsQuotaExceededError

PHONE = "+77012345678"


def test_correct_code_burns_after_use() -> None:
    """Верный код срабатывает один раз.

    Второй вход тем же кодом — уже отказ: иначе перехваченная SMS оставалась бы работающим
    паролем до конца TTL.
    """
    code = codes.issue_code(PHONE)
    codes.verify_code(PHONE, code)

    with pytest.raises(CodeExpiredError):
        codes.verify_code(PHONE, code)


def test_attempts_are_finite_and_kill_the_code(settings: SettingsWrapper) -> None:
    """Неверный код не перебирается бесконечно.

    Критерий приёмки этапа: после N промахов код инвалидируется, а не остаётся полем для
    перебора. Проверяется и то, что ВЕРНЫЙ код после исчерпания попыток тоже не работает —
    иначе «инвалидация» означала бы только счётчик, а не гашение.
    """
    settings.QFL_SMS_CODE_ATTEMPTS = 3
    code = codes.issue_code(PHONE)

    for _ in range(settings.QFL_SMS_CODE_ATTEMPTS - 1):
        with pytest.raises(CodeInvalidError):
            codes.verify_code(PHONE, "000000")

    with pytest.raises(CodeExpiredError):
        codes.verify_code(PHONE, "000000")
    with pytest.raises(CodeExpiredError):
        codes.verify_code(PHONE, code)


def test_missing_code_is_not_the_same_refusal_as_wrong_one() -> None:
    """Просроченный и неверный — разные машинные коды.

    Критерий приёмки этапа. Клиенту от них нужно разное: одному предложить запросить код
    заново, другому — исправить ввод, и одна подпись на два случая посылала бы человека
    перезапрашивать код, который у него на руках верный.
    """
    with pytest.raises(CodeExpiredError) as expired:
        codes.verify_code(PHONE, "000000")
    assert expired.value.code == "code_expired"

    codes.issue_code(PHONE)
    with pytest.raises(CodeInvalidError) as invalid:
        codes.verify_code(PHONE, "000000")
    assert invalid.value.code == "code_invalid"


def test_new_code_cancels_the_previous_one() -> None:
    """Повторный запрос отменяет прежний код.

    Иначе каждый запрос добавлял бы к перебору ещё одну живую комбинацию, и десять запросов
    давали бы десять шансов вместо одного.
    """
    first = codes.issue_code(PHONE)
    second = codes.issue_code(PHONE)
    assert first != second

    with pytest.raises(CodeInvalidError):
        codes.verify_code(PHONE, first)


def test_wrong_attempt_never_rewrites_the_code_record() -> None:
    """Промах не продлевает жизнь кода — потому что не трогает его запись вовсе.

    Так эта проверка выглядит после найденного регресса. Прошлая версия хранила попытки
    ВНУТРИ записи кода и перезаписывала её, а перезапись в кеше означает новый срок жизни:
    остаток спросить не у кого, метода `ttl` у бэкенда проекта
    (`django.core.cache.backends.redis.RedisCache`) нет. На живом Redis это давало 297 → 300
    после каждого промаха, то есть перебор сам себе покупал время.

    Тот тест был зелёным, потому что подменял кеш самодельным классом с методом `ttl` — то
    есть проверял заглушку, а не систему. Здесь проверяется инвариант, из которого свойство
    следует при ЛЮБОМ бэкенде: запись кода пишется ровно один раз, при выдаче.
    """
    written: list[str] = []
    real_set = cache.set

    def spy(key: str, value: Any, timeout: Any = None, **kwargs: Any) -> Any:
        written.append(key)
        return real_set(key, value, timeout, **kwargs)

    codes.issue_code(PHONE)
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(cache, "set", spy)
    try:
        for _ in range(3):
            with pytest.raises(CodeInvalidError):
                codes.verify_code(PHONE, "000000")
    finally:
        monkeypatch.undo()

    assert f"auth:code:{PHONE}" not in written, "запись кода перезаписана — срок жизни сдвинут"


def test_attempts_are_counted_atomically() -> None:
    """Попытки считаются отдельным ключом, а не чтением-записью общей записи.

    Счётчик, читаемый и записываемый двумя действиями, между ними теряет параллельную
    попытку: настоящее число догадок равно пяти, умноженным на число воркеров. `incr` у Redis
    атомарен, поэтому попытка считается ровно одна на запрос.
    """
    codes.issue_code(PHONE)

    with pytest.raises(CodeInvalidError):
        codes.verify_code(PHONE, "000000")

    assert cache.get(f"auth:attempts:{PHONE}") == 1


def test_new_code_resets_the_attempt_counter(settings: SettingsWrapper) -> None:
    """Попытки принадлежат коду, а не номеру.

    Иначе человек, дважды ошибшийся и запросивший новый код, получал бы урезанное число
    попыток за то, чего не делал.
    """
    settings.QFL_SMS_CODE_ATTEMPTS = 3
    codes.issue_code(PHONE)
    for _ in range(2):
        with pytest.raises(CodeInvalidError):
            codes.verify_code(PHONE, "000000")

    code = codes.issue_code(PHONE)

    with pytest.raises(CodeInvalidError):
        codes.verify_code(PHONE, "000000")
    codes.verify_code(PHONE, code)


def test_non_ascii_code_is_a_refusal_not_a_crash() -> None:
    """Код не латиницей — отказ, а не пятисотка.

    `secrets.compare_digest` на СТРОКАХ отказывается работать, если хоть в одной есть символ
    вне ASCII, и роняет `TypeError` — то есть аварию на анонимном эндпоинте от одного
    неудачного нажатия на клавиатуре.
    """
    codes.issue_code(PHONE)

    with pytest.raises(CodeInvalidError):
        codes.verify_code(PHONE, "кодкод")


def test_quota_counts_the_phone_not_the_caller(settings: SettingsWrapper) -> None:
    """Лимит на номер срабатывает независимо от того, кто просит.

    Ставка `sms_code` в DRF считает адрес и потому не видит бомбинг чужого телефона с разных
    адресов — ради этого счётчика этап и заводит второй слой (решение kickoff этапа 3).
    """
    settings.QFL_SMS_PER_PHONE_HOUR = 2
    codes.reserve_quota(PHONE)
    codes.reserve_quota(PHONE)

    with pytest.raises(SmsQuotaExceededError) as refusal:
        codes.reserve_quota(PHONE)
    assert refusal.value.code == "sms_quota_exceeded"
    # Другой номер тем же лимитом не задет: счётчик персональный, а не общий на приложение.
    codes.reserve_quota("+77770000001")


def test_daily_quota_closes_what_hourly_lets_through(settings: SettingsWrapper) -> None:
    """Суточный лимит нужен отдельно от часового.

    Часовой не мешает слать по три сообщения в час круглосуточно — семьдесят две штуки на
    один номер за ночь.
    """
    settings.QFL_SMS_PER_PHONE_HOUR = 100
    settings.QFL_SMS_PER_PHONE_DAY = 2
    codes.reserve_quota(PHONE)
    codes.reserve_quota(PHONE)

    with pytest.raises(SmsQuotaExceededError):
        codes.reserve_quota(PHONE)


class TestTestPhones:
    """Фиксированные коды: работают там, где разрешены, и не существуют там, где нет.

    `DEBUG` в тестах выключен, как и в бою, поэтому каждый тест этой группы включает ровно то
    окружение, которое проверяет. Само по себе это уже проверка: по умолчанию — не работают.
    """

    def test_fixed_code_is_used_when_declared(self, settings: SettingsWrapper) -> None:
        settings.DEBUG = True
        settings.QFL_SMS_TEST_CODES = "8 701 000 00 01:123456"
        assert codes.issue_code("+77010000001") == "123456"
        assert codes.is_test_phone("+77010000001")
        # Номер в переменной записан не каноном — и всё равно совпал: пары нормализуются тем
        # же кодом, что и ввод клиента.

    def test_no_backdoor_when_variable_is_empty(self, settings: SettingsWrapper) -> None:
        """Пустая переменная означает отсутствие обходного пути, а не недостижимый номер.

        Это и есть условие, при котором фиксированные коды безопасно жить в проде: код
        тестового номера становится случайным, как у всех.
        """
        settings.DEBUG = True
        settings.QFL_SMS_TEST_CODES = ""
        assert not codes.is_test_phone("+77010000001")
        assert codes.issue_code("+77010000001") != "123456"

    def test_forgotten_variable_does_not_work_outside_debug(
        self, settings: SettingsWrapper
    ) -> None:
        """Забытая в боевом окружении переменная — не вход, а ничто.

        Проверка на старте (`checks.py`) этого не гарантирует: `manage.py check` не идёт ни
        при запуске gunicorn, ни в CI, где `DEBUG` включён. Запрет обязан жить в коде, иначе
        он держится на том, что кто-то посмотрел вывод команды.
        """
        settings.DEBUG = False
        settings.QFL_SMS_TEST_CODES = "+77010000001:123456"

        assert codes.test_codes() == {}
        assert not codes.is_test_phone("+77010000001")
        assert codes.issue_code("+77010000001") != "123456"

    def test_explicit_flag_turns_them_on_in_prod(self, settings: SettingsWrapper) -> None:
        """Осознанное включение работает: ревью App Store идёт по боевой сборке.

        Второй переключатель и разделяет два случая — забытая переменная не работает,
        намеренно включённый тестовый вход работает.
        """
        settings.DEBUG = False
        settings.QFL_SMS_TEST_CODES = "+77010000001:123456"
        settings.QFL_SMS_TEST_CODES_PROD = True

        assert codes.issue_code("+77010000001") == "123456"

    def test_typo_in_the_variable_is_loud(self, settings: SettingsWrapper) -> None:
        """Переменную заполняют руками перед сдачей в App Store — опечатка обязана всплыть."""
        settings.DEBUG = True
        settings.QFL_SMS_TEST_CODES = "+77010000001"
        with pytest.raises(ImproperlyConfigured):
            codes.test_codes()

        settings.QFL_SMS_TEST_CODES = "не-номер:123456"
        with pytest.raises(ImproperlyConfigured):
            codes.test_codes()
