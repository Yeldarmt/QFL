"""Вход через Apple: проверка identity-токена и аккаунт по `sub` (§4.5).

Ключей Apple Developer у заказчика нет (§12), и проверка от них не зависит: подпись сверяется
с ПУБЛИЧНЫМИ ключами Apple. Тесты поэтому подписывают токены своим ключом и подставляют его
вместо набора Apple — то есть проверяют ровно ту логику, которая пойдёт в бой, а боевым
остаётся только `aud`.

Смысл этих тестов один: токен, выписанный не нам или не Apple, не должен пускать в аккаунт.
Каждый из четырёх сценариев отказа — это чужой вход, если проверка его пропустит.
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
from django.test import Client
from pytest_django.fixtures import SettingsWrapper

from apps.accounts import apple
from apps.accounts.errors import AppleTokenInvalidError

JWKS_URL = "https://appleid.apple.com/auth/keys"
ISSUER = "https://appleid.apple.com"
CLIENT_ID = "kz.qfl.app"
APPLE_SIGN_IN = "/api/v1/auth/apple/"


@pytest.fixture(autouse=True)
def apple_configured(settings: SettingsWrapper) -> None:
    settings.QFL_APPLE_CLIENT_IDS = [CLIENT_ID]
    settings.QFL_APPLE_JWKS_URL = JWKS_URL
    settings.QFL_APPLE_ISSUER = ISSUER


class Signer:
    """Ключ, которым тест подписывает токены, и его публичная половина в виде JWK.

    Заменяет собой Apple: набор ключей отдаётся вместо ответа `appleid.apple.com`, и вся
    остальная проверка (подпись, `aud`, `iss`, срок) идёт настоящая.
    """

    def __init__(self, kid: str = "qfl-test-key") -> None:
        self.kid = kid
        self._key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def jwks(self) -> dict[str, Any]:
        jwk = jwt.algorithms.RSAAlgorithm.to_jwk(self._key.public_key(), as_dict=True)
        return {"keys": [{**jwk, "kid": self.kid, "alg": "RS256", "use": "sig"}]}

    def token(self, **claims: Any) -> str:
        payload = {
            "iss": ISSUER,
            "aud": CLIENT_ID,
            "sub": "000123.abcdef0123456789.0001",
            "email": "fan@privaterelay.appleid.com",
            "iat": datetime.now(tz=UTC),
            "exp": datetime.now(tz=UTC) + timedelta(minutes=10),
        }
        payload.update(claims)
        return jwt.encode(
            payload,
            self._key,
            algorithm="RS256",
            headers={"kid": self.kid},
        )


@pytest.fixture
def signer() -> Signer:
    return Signer()


@pytest.fixture
def apple_keys(signer: Signer) -> Any:
    with respx.mock(assert_all_called=False) as router:
        route = router.get(JWKS_URL).mock(return_value=httpx.Response(200, json=signer.jwks()))
        yield route


def test_valid_token_yields_the_subject_and_email(signer: Signer, apple_keys: Any) -> None:
    identity = apple.verify_identity_token(signer.token())

    assert identity.subject == "000123.abcdef0123456789.0001"
    assert identity.email == "fan@privaterelay.appleid.com"


@pytest.mark.parametrize(
    ("claims", "why"),
    [
        ({"aud": "kz.someone.else"}, "токен выписан другому приложению — это чужой вход"),
        ({"iss": "https://evil.example"}, "подписан не Apple по собственному утверждению"),
        (
            {"exp": datetime.now(tz=UTC) - timedelta(minutes=1)},
            "просрочен: иначе однажды перехваченный токен служил бы вечно",
        ),
    ],
)
def test_foreign_token_does_not_open_an_account(
    signer: Signer, apple_keys: Any, claims: dict[str, Any], why: str
) -> None:
    with pytest.raises(AppleTokenInvalidError) as refusal:
        apple.verify_identity_token(signer.token(**claims))
    assert refusal.value.code == "apple_token_invalid", why


def test_token_signed_by_another_key_is_refused(signer: Signer, apple_keys: Any) -> None:
    """Подпись чужим ключом под правильным `kid`.

    Самый опасный сценарий: все поля тела верные, `kid` совпадает с публикуемым Apple, а
    подписано ключом атакующего. Ловится только проверкой подписи — то есть тем, ради чего
    здесь стоит `cryptography`.
    """
    impostor = Signer(kid=signer.kid)

    with pytest.raises(AppleTokenInvalidError):
        apple.verify_identity_token(impostor.token())


def test_unknown_key_id_is_refused_after_one_refetch(signer: Signer, apple_keys: Any) -> None:
    """Незнакомый `kid` — повод перечитать набор один раз, а не пускать.

    Перечитывание нужно ротации ключей Apple; но если и свежий набор такого ключа не знает,
    это отказ, а не бесконечные походы к Apple на каждый мусорный токен.
    """
    stranger = Signer(kid="не-ключ-apple")

    with pytest.raises(AppleTokenInvalidError):
        apple.verify_identity_token(stranger.token())
    assert apple_keys.call_count == 2


def test_garbage_key_ids_cannot_be_used_to_make_us_call_apple(
    signer: Signer, apple_keys: Any
) -> None:
    """Поток токенов со случайным `kid` не превращается в поток запросов к Apple.

    `kid` берётся из НЕПОДПИСАННОГО заголовка, а эндпоинт входа анонимный. Без ограничителя
    каждый промах уходил бы мимо суточного кеша прямо в синхронный поход к
    `appleid.apple.com` с пятисекундным таймаутом — то есть любой желающий занимал бы наши
    воркеры и шумел на Apple с нашего адреса, отправляя мусор.

    Ограничитель стоит на самом перечитывании, а не на списке плохих ключей: список атакующий
    пополняет бесплатно и бесконечно, а число походов наружу — то, что мы ограничиваем на
    самом деле.
    """
    for index in range(10):
        with pytest.raises(AppleTokenInvalidError):
            apple.verify_identity_token(Signer(kid=f"мусор-{index}").token())

    # Один поход за набором при первом промахе плюс один разрешённый перечёт — и всё.
    assert apple_keys.call_count == 2


def test_rotation_still_works_after_the_cooldown_expires(signer: Signer) -> None:
    """Ограничитель не запирает ротацию навсегда — он её только задерживает.

    Проверяется истечением ключа-ограничителя: иначе «защита» означала бы, что после ротации
    Apple в приложение не входит никто до перезапуска.
    """
    rotated = Signer(kid="apple-rotated")
    with respx.mock as router:
        route = router.get(JWKS_URL)
        route.side_effect = [
            httpx.Response(200, json=signer.jwks()),
            httpx.Response(200, json=signer.jwks()),
            httpx.Response(200, json=rotated.jwks()),
        ]

        with pytest.raises(AppleTokenInvalidError):
            apple.verify_identity_token(rotated.token())

        cache.delete("auth:apple:jwks:refreshed")
        identity = apple.verify_identity_token(rotated.token())

    assert identity.subject == "000123.abcdef0123456789.0001"


def test_rotated_key_is_picked_up_without_a_restart(signer: Signer) -> None:
    """Новый ключ Apple подхватывается перечитыванием набора.

    Обратная сторона предыдущего теста и причина, по которой набор кешируется, а не читается
    один раз на процесс: после ротации иначе не входит никто до перезапуска.
    """
    rotated = Signer(kid="apple-new-key")
    with respx.mock as router:
        route = router.get(JWKS_URL)
        route.side_effect = [
            httpx.Response(200, json=signer.jwks()),
            httpx.Response(200, json=rotated.jwks()),
        ]

        identity = apple.verify_identity_token(rotated.token())

    assert identity.subject == "000123.abcdef0123456789.0001"


def test_empty_client_ids_is_our_misconfiguration_not_a_user_refusal(
    signer: Signer, settings: SettingsWrapper
) -> None:
    """Пустой `aud` — громкая ошибка настройки, а не отказ пользователю.

    С пустым списком проверка приняла бы токен, выписанный ЛЮБОМУ приложению Apple, — то есть
    вход в чужой аккаунт по токену, полученному где угодно. §11: падать громко.
    """
    settings.QFL_APPLE_CLIENT_IDS = []

    with pytest.raises(ImproperlyConfigured):
        apple.verify_identity_token(signer.token())


def test_unreachable_apple_is_not_reported_as_an_invalid_token(signer: Signer) -> None:
    """Apple недоступен — это наша авария, а не «неверный токен».

    Разница видна пользователю: на «неверный токен» клиент предложит войти иначе, тогда как
    здесь надо повторить попытку. И только авария доедет до Sentry (§11).
    """
    with respx.mock as router:
        router.get(JWKS_URL).mock(return_value=httpx.Response(503))

        with pytest.raises(RuntimeError):
            apple.verify_identity_token(signer.token())


@pytest.mark.django_db
class TestAppleSignInApi:
    """Аккаунт по `sub` через HTTP."""

    def test_second_sign_in_finds_the_same_account(self, signer: Signer, apple_keys: Any) -> None:
        api = Client()

        first = self._sign_in(api, signer.token())
        second = self._sign_in(api, signer.token())

        assert first.status_code == second.status_code == 200
        assert set(first.json()) == {"access", "refresh"}
        assert get_user_model().objects.count() == 1

    def test_same_email_does_not_merge_two_apple_accounts(
        self, signer: Signer, apple_keys: Any
    ) -> None:
        """Совпадение почты аккаунты НЕ склеивает (решение kickoff этапа 3 недели 5).

        Apple по желанию человека отдаёт подставный адрес, так что склейка по почте всё равно
        не убрала бы дубли, зато открыла бы вход в чужой аккаунт всякому, кто заведёт себе тот
        же адрес. Ключ входа — только `sub`.
        """
        api = Client()

        self._sign_in(api, signer.token(sub="000123.first.0001"))
        self._sign_in(api, signer.token(sub="000123.second.0002"))

        assert get_user_model().objects.count() == 2

    def test_apple_account_has_no_phone_and_that_is_legal(
        self, signer: Signer, apple_keys: Any
    ) -> None:
        """Аккаунт Apple живёт без телефона.

        `phone` уникален и допускает пустоту именно для этого; два таких аккаунта не должны
        столкнуться на `NULL` — второй вход другим `sub` это и проверяет.
        """
        api = Client()

        self._sign_in(api, signer.token(sub="000123.one.0001"))
        self._sign_in(api, signer.token(sub="000123.two.0002"))

        assert get_user_model().objects.filter(phone__isnull=True).count() == 2

    def test_garbage_token_is_a_refusal_in_the_common_envelope(self, apple_keys: Any) -> None:
        api = Client()

        response = self._sign_in(api, "не.токен.вовсе")

        assert response.status_code == 400
        assert response.json()["code"] == "apple_token_invalid"
        assert response.json()["fields"] is None

    @staticmethod
    def _sign_in(api: Client, token: str) -> Any:
        return api.post(
            APPLE_SIGN_IN,
            data={"identity_token": token},
            content_type="application/json",
        )


@pytest.mark.django_db
class TestAppleButtonVisibility:
    """Кнопку Apple включает сервер, а не сборка клиента (грабля недели 6, `accounts.W001`)."""

    def test_button_is_offered_when_an_app_id_is_configured(
        self, settings: SettingsWrapper
    ) -> None:
        settings.QFL_APPLE_CLIENT_IDS = ["kz.qfl.qfl.beta"]

        assert self._enabled() is True

    def test_server_without_an_app_id_hides_the_button(self, settings: SettingsWrapper) -> None:
        """Пустой список — вход ответил бы ошибкой конфигурации, кнопки быть не должно."""
        settings.QFL_APPLE_CLIENT_IDS = []

        assert self._enabled() is False

    @staticmethod
    def _enabled() -> Any:
        return Client().get("/api/v1/config/").json()["apple_sign_in_enabled"]
