"""Вход через Telegram: проверка ID-токена и склейка с аккаунтом по номеру (§4.5).

Client ID бота у заказчика есть, но тестам он не нужен и не должен быть нужен: подпись
сверяется с ПУБЛИЧНЫМИ ключами Telegram, поэтому тесты подписывают токены своим ключом и
подставляют его вместо набора Telegram — то есть проверяют ровно ту логику, которая пойдёт
в бой, а боевым остаётся только `aud`.

Проверка подписи и ключей общая с Apple (`jwks.py`) и там же покрыта тестами ротации,
ограничителя и недоступности поставщика — здесь она не переписывается заново. Повторяются
только отказы: токен, выписанный не нам или не Telegram, не должен пускать в аккаунт.

Главный же предмет этого файла — склейка по номеру. Каждый её сценарий — это либо
выполненный критерий приёмки («у аккаунта уже есть телефон → Telegram привязывается к нему»),
либо, при ошибке, вход в ЧУЖОЙ аккаунт по номеру, которому верить было нельзя.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import jwt
import pytest
import respx
from cryptography.hazmat.primitives.asymmetric import rsa
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured
from django.db import IntegrityError
from django.test import Client
from pytest_django.fixtures import SettingsWrapper

from apps.accounts import services, telegram
from apps.accounts.errors import TelegramTokenInvalidError

JWKS_URL = "https://oauth.telegram.org/.well-known/jwks.json"
ISSUER = "https://oauth.telegram.org"
CLIENT_ID = "8781021150"
TELEGRAM_SIGN_IN = "/api/v1/auth/telegram/"
SUBJECT = "1234123412341234123"


@pytest.fixture(autouse=True)
def telegram_configured(settings: SettingsWrapper) -> None:
    settings.QFL_TELEGRAM_CLIENT_ID = CLIENT_ID
    settings.QFL_TELEGRAM_JWKS_URL = JWKS_URL
    settings.QFL_TELEGRAM_ISSUER = ISSUER


class Signer:
    """Ключ, которым тест подписывает токены, и его публичная половина в виде JWK.

    Заменяет собой Telegram: набор ключей отдаётся вместо ответа `oauth.telegram.org`, и вся
    остальная проверка (подпись, `aud`, `iss`, срок) идёт настоящая.
    """

    def __init__(self, kid: str = "oidc-1") -> None:
        self.kid = kid
        self._key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def jwks(self) -> dict[str, Any]:
        jwk = jwt.algorithms.RSAAlgorithm.to_jwk(self._key.public_key(), as_dict=True)
        return {"keys": [{**jwk, "kid": self.kid, "alg": "RS256", "use": "sig"}]}

    def token(self, **claims: Any) -> str:
        payload: dict[str, Any] = {
            "iss": ISSUER,
            "aud": CLIENT_ID,
            "sub": SUBJECT,
            "name": "Айдана Сәрсенова",
            "preferred_username": "aidana",
            # Форма номера — телеграмовская, без плюса: к нашему канону его приводит сервис.
            "phone_number": "77015550101",
            "phone_number_verified": True,
            "iat": datetime.now(tz=UTC),
            "exp": datetime.now(tz=UTC) + timedelta(minutes=10),
        }
        payload.update(claims)
        return jwt.encode(payload, self._key, algorithm="RS256", headers={"kid": self.kid})


@pytest.fixture
def signer() -> Signer:
    return Signer()


@pytest.fixture
def telegram_keys(signer: Signer) -> Any:
    with respx.mock(assert_all_called=False) as router:
        route = router.get(JWKS_URL).mock(return_value=httpx.Response(200, json=signer.jwks()))
        yield route


def test_valid_token_yields_the_subject_name_and_phone(signer: Signer, telegram_keys: Any) -> None:
    identity = telegram.verify_id_token(signer.token())

    assert identity.subject == SUBJECT
    assert identity.phone == "77015550101"
    assert identity.phone_verified
    assert identity.name == "Айдана Сәрсенова"


@pytest.mark.parametrize(
    ("claims", "why"),
    [
        ({"aud": "1111111111"}, "токен выписан другому боту — это чужой вход"),
        ({"iss": "https://evil.example"}, "подписан не Telegram по собственному утверждению"),
        (
            {"exp": datetime.now(tz=UTC) - timedelta(minutes=1)},
            "просрочен: иначе однажды перехваченный токен служил бы вечно",
        ),
    ],
)
def test_foreign_token_does_not_open_an_account(
    signer: Signer, telegram_keys: Any, claims: dict[str, Any], why: str
) -> None:
    with pytest.raises(TelegramTokenInvalidError) as refusal:
        telegram.verify_id_token(signer.token(**claims))
    assert refusal.value.code == "telegram_token_invalid", why


def test_token_signed_by_another_key_is_refused(signer: Signer, telegram_keys: Any) -> None:
    """Подпись чужим ключом под правильным `kid`.

    Самый опасный сценарий: все поля тела верные, `kid` совпадает с публикуемым Telegram, а
    подписано ключом атакующего. Ловится только проверкой подписи.
    """
    impostor = Signer(kid=signer.kid)

    with pytest.raises(TelegramTokenInvalidError):
        telegram.verify_id_token(impostor.token())


def test_token_signed_by_a_key_telegram_does_not_publish_is_refused(
    signer: Signer, telegram_keys: Any
) -> None:
    """Незнакомый `kid` — отказ, а не «наверное, новый ключ».

    Набор при этом перечитывается один раз: ключи Telegram ротируются, но мусорный `kid` не
    должен гонять нас наружу на каждый запрос (ограничитель в `jwks.py`).
    """
    stranger = Signer(kid="не-ключ-telegram")

    with pytest.raises(TelegramTokenInvalidError):
        telegram.verify_id_token(stranger.token())
    assert telegram_keys.call_count == 2


def test_telegram_keys_are_cached_apart_from_apple_keys(signer: Signer) -> None:
    """Наборы двух поставщиков не смешиваются в кеше.

    Ключи Apple и Telegram лежат под разными ключами кеша (`auth:<имя>:jwks`), и это не
    косметика: общий ключ означал бы, что набор одного поставщика проверяет подписи другого,
    — то есть ключ Apple открывал бы вход через Telegram.
    """
    with respx.mock as router:
        router.get(JWKS_URL).mock(return_value=httpx.Response(200, json=signer.jwks()))
        telegram.verify_id_token(signer.token())

    assert cache.get("auth:telegram:jwks") is not None
    assert cache.get("auth:apple:jwks") is None


def test_empty_client_id_is_our_misconfiguration_not_a_user_refusal(
    signer: Signer, settings: SettingsWrapper
) -> None:
    """Пустой `aud` — громкая ошибка настройки, а не отказ пользователю (§11).

    С пустым Client ID проверка приняла бы токен, выписанный ЛЮБОМУ боту Telegram.
    """
    settings.QFL_TELEGRAM_CLIENT_ID = ""

    with pytest.raises(ImproperlyConfigured):
        telegram.verify_id_token(signer.token())


@pytest.mark.django_db
class TestTelegramSignInApi:
    """Аккаунт по `sub` и склейка по номеру через HTTP."""

    def test_second_sign_in_finds_the_same_account(
        self, signer: Signer, telegram_keys: Any
    ) -> None:
        api = Client()

        first = self._sign_in(api, signer.token())
        second = self._sign_in(api, signer.token())

        assert first.status_code == second.status_code == 200
        assert set(first.json()) == {"access", "refresh"}
        assert get_user_model().objects.count() == 1

    def test_existing_phone_account_gets_telegram_attached_not_a_second_account(
        self, signer: Signer, telegram_keys: Any
    ) -> None:
        """Критерий приёмки этапа: телефон уже есть — второго аккаунта не появляется."""
        users = get_user_model().objects
        fan = users.create(username="+77015550101", phone="+77015550101")

        response = self._sign_in(api := Client(), signer.token())

        assert response.status_code == 200
        assert users.count() == 1
        fan.refresh_from_db()
        assert fan.telegram_id == SUBJECT
        # И вход тем же Telegram ещё раз по-прежнему попадает в него же, а не заводит новый.
        assert self._sign_in(api, signer.token()).status_code == 200
        assert users.count() == 1

    def test_unverified_phone_never_opens_someone_elses_account(
        self, signer: Signer, telegram_keys: Any
    ) -> None:
        """Номер без `phone_number_verified` — это просто строка в токене.

        Пустить по ней в аккаунт, заведённый по SMS, значило бы отдать чужой аккаунт тому,
        кто вписал себе нужный номер. Заводится свой аккаунт, и номер в него НЕ переносится.
        """
        users = get_user_model().objects
        fan = users.create(username="+77015550101", phone="+77015550101")

        response = self._sign_in(Client(), signer.token(phone_number_verified=False))

        assert response.status_code == 200
        assert users.count() == 2
        fan.refresh_from_db()
        assert fan.telegram_id is None
        assert users.get(telegram_id=SUBJECT).phone is None

    def test_foreign_number_does_not_break_the_sign_in(
        self, signer: Signer, telegram_keys: Any
    ) -> None:
        """Не казахстанский номер — законный вход со своим аккаунтом, а не отказ.

        Наш канон по природе казахстанский (`phone.py`), и втискивать в него чужие номера
        значило бы ломать `unique`. Человек просто получает свой аккаунт без телефона.
        """
        response = self._sign_in(Client(), signer.token(phone_number="971577777777"))

        assert response.status_code == 200
        assert get_user_model().objects.get(telegram_id=SUBJECT).phone is None

    def test_verified_number_is_remembered_so_sms_sign_in_finds_the_same_account(
        self, signer: Signer, telegram_keys: Any
    ) -> None:
        """Номер записывается в новый аккаунт, а не выбрасывается.

        Иначе тот же человек, войдя завтра по SMS, получил бы второй аккаунт — ту самую пару
        команд у одного болельщика, которую критерий и запрещает.
        """
        self._sign_in(Client(), signer.token())

        assert get_user_model().objects.get(telegram_id=SUBJECT).phone == "+77015550101"

    def test_account_without_a_phone_is_legal_and_two_of_them_do_not_collide(
        self, signer: Signer, telegram_keys: Any
    ) -> None:
        """Два аккаунта Telegram без телефона не должны столкнуться на `NULL`."""
        api = Client()

        self._sign_in(api, signer.token(sub="111", phone_number=""))
        self._sign_in(api, signer.token(sub="222", phone_number=""))

        assert get_user_model().objects.filter(phone__isnull=True).count() == 2

    def test_name_from_telegram_fills_an_otherwise_nameless_account(
        self, signer: Signer, telegram_keys: Any
    ) -> None:
        """Скоуп `profile` просим не напрасно: своего экрана ввода имени у входа нет."""
        self._sign_in(Client(), signer.token())

        assert get_user_model().objects.get(telegram_id=SUBJECT).display_name == "Айдана Сәрсенова"

    def test_telegram_does_not_rename_an_account_that_already_has_a_name(
        self, signer: Signer, telegram_keys: Any
    ) -> None:
        """Имя, введённое человеком в профиле, вход через Telegram не перезаписывает."""
        users = get_user_model().objects
        users.create(username="+77015550101", phone="+77015550101", display_name="Айдана")

        self._sign_in(Client(), signer.token())

        assert users.get(telegram_id=SUBJECT).display_name == "Айдана"

    def test_second_telegram_on_the_same_number_does_not_steal_the_attachment(
        self, signer: Signer, telegram_keys: Any
    ) -> None:
        """Номер перешёл к другому человеку — привязка остаётся первой.

        Вход он получает тот же, какой получил бы по SMS на этот номер, то есть доступ не
        расширяется. А перезапись `telegram_id` раскачивала бы один аккаунт между двумя
        учётками Telegram при каждом входе.
        """
        api = Client()
        self._sign_in(api, signer.token(sub="first"))

        self._sign_in(api, signer.token(sub="second"))

        users = get_user_model().objects
        assert users.count() == 1
        assert users.get().telegram_id == "first"

    def test_account_created_while_we_were_looking_is_joined_not_a_five_hundred(
        self, signer: Signer, telegram_keys: Any
    ) -> None:
        """Гонка двух первых входов кончается входом, а не пятисоткой.

        Поиск аккаунта и запись идут не одной операцией, и в зазор помещается вход по SMS
        на тот же номер. Воспроизводится без потоков: аккаунт заводится заранее, а
        `_account_for` вызывается напрямую — он на то и отделён, что не перепроверяет, а
        сразу пишет, то есть идёт ровно тем путём, каким пошла бы проигравшая гонку
        половина.
        """
        users = get_user_model().objects
        winner = users.create(username="+77015550101", phone="+77015550101")

        # Приватная функция намеренно: снаружи этот путь не дёрнуть — штатный вход
        # сначала ищет и до записи в конфликт не входит.
        found = services._account_for(
            telegram.TelegramIdentity(
                subject=SUBJECT, phone="77015550101", phone_verified=True, name="Айдана"
            ),
            "+77015550101",
        )

        assert found.pk == winner.pk
        assert users.count() == 1

    def test_conflict_we_did_not_foresee_falls_loudly(self, signer: Signer) -> None:
        """Отказ уникальности, к гонке не относящийся, не проглатывается (§11).

        Здесь сталкиваются `username` (аккаунт с таким именем уже есть, а привязки у него
        нет) и номера нет вовсе — то есть подобрать «победителя» не по чему. Молча вернуть
        чужой аккаунт в этом случае было бы хуже пятисотки: это вход не туда.
        """
        get_user_model().objects.create(username=f"telegram_{SUBJECT}")

        with pytest.raises(IntegrityError):
            services._account_for(
                telegram.TelegramIdentity(subject=SUBJECT, phone="", phone_verified=False, name=""),
                None,
            )

    def test_garbage_token_is_a_refusal_in_the_common_envelope(self, telegram_keys: Any) -> None:
        api = Client()

        response = self._sign_in(api, "не.токен.вовсе")

        assert response.status_code == 400
        assert response.json()["code"] == "telegram_token_invalid"
        assert response.json()["fields"] is None

    @staticmethod
    def _sign_in(api: Client, token: str) -> Any:
        return api.post(
            TELEGRAM_SIGN_IN,
            data={"id_token": token},
            content_type="application/json",
        )


@pytest.mark.django_db
class TestTelegramButtonVisibility:
    """Видимостью кнопки управляет сервер, а не сборка клиента.

    Прецедент недели 6 (`sign_in_screen.dart`): серверную переменную сборочный флаг не
    видит, и клиент с зашитой кнопкой против сервера без Client ID давал бы ошибку
    конфигурации по нажатию. Поэтому оба критерия видимости проверяются здесь, на `/config/`.
    """

    def test_button_is_offered_on_android_only(self, settings: SettingsWrapper) -> None:
        """Критерий приёмки: платформа, не названная сервером, кнопки не получает.

        Нативный вход регистрируется в BotFather для каждой платформы отдельно, а для iOS
        нужны bundle ID и Team ID — пока iOS не зарегистрирован, в списке его нет.
        """
        settings.QFL_TELEGRAM_PLATFORMS = ["android"]

        platforms = self._platforms()

        assert platforms == ["android"]
        assert "ios" not in platforms

    def test_server_without_a_client_id_offers_the_button_nowhere(
        self, settings: SettingsWrapper
    ) -> None:
        """Критерий приёмки: без Client ID кнопки нет ни на одной платформе.

        Список платформ при этом может остаться заполненным — он про BotFather, а не про
        то, работает ли вход вообще; решает наличие Client ID.
        """
        settings.QFL_TELEGRAM_CLIENT_ID = ""
        settings.QFL_TELEGRAM_PLATFORMS = ["android"]

        assert self._platforms() == []

    def test_ios_appears_without_a_client_release(self, settings: SettingsWrapper) -> None:
        """iOS включается переменной окружения, а не релизом (закрытый тест — `kz.qfl.qfl.beta`)."""
        settings.QFL_TELEGRAM_PLATFORMS = ["android", "ios"]

        assert self._platforms() == ["android", "ios"]

    @staticmethod
    def _platforms() -> Any:
        return Client().get("/api/v1/config/").json()["telegram_sign_in_platforms"]
