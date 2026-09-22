"""Медиа стенда: фото, логотипы и формы клубов, которые лежат у нас, пока источник отвечает 403.

Проверяется то, ради чего стенд заведён: что путь «картинка загрузилась» вообще отличим от
заглушки. Сломанный PNG, не доехавшая до модели ссылка и выключенный стенд дают на экране
ровно один и тот же вид, поэтому каждое из трёх звеньев проверяется здесь по отдельности.
"""

import struct
import zlib
from pathlib import Path

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from pytest_django.fixtures import SettingsWrapper

from apps.catalog.models import Player, Team
from apps.providers import stand_media
from apps.providers.management.commands.seed_mock_media import (
    _color_for,
    _logo_png,
    _png,
)
from apps.providers.mock import MockProvider

STAND_HOST = "http://localhost:8000"


def test_squad_has_no_photos_while_stand_is_off(settings: SettingsWrapper) -> None:
    """Пустая настройка — фото нет: на бою они приезжают от источника, а не от нас.

    Настройка гасится явно, а не берётся из окружения: у разработчика, поднявшего стенд,
    `QFL_MOCK_MEDIA_BASE_URL` стоит в `.env`, и тест про выключенный стенд падал бы ровно у
    того, кто им пользуется (найдено на этапе 4 недели 9).
    """
    settings.QFL_MOCK_MEDIA_BASE_URL = ""

    squad = MockProvider().get_squad("92")

    assert squad, "фикстуры должны давать состав клуба 92"
    assert all(not player.photo_url_avatar and not player.photo_url_large for player in squad)


def test_squad_gets_both_photo_variants_from_stand(settings: SettingsWrapper) -> None:
    """Включённый стенд даёт оба варианта, и они разные — экраны читают разные поля."""
    settings.QFL_MOCK_MEDIA_BASE_URL = STAND_HOST

    player = MockProvider().get_squad("92")[0]

    prefix = f"{STAND_HOST}/media/mock/players/{player.external_id}"
    assert player.photo_url_avatar == f"{prefix}_avatar.png"
    assert player.photo_url_large == f"{prefix}_large.png"


def test_stand_host_without_trailing_slash_does_not_double_it(
    settings: SettingsWrapper,
) -> None:
    """Хост с косой чертой на конце — обычная опечатка в `.env`, и она не должна ломать ссылку."""
    settings.QFL_MOCK_MEDIA_BASE_URL = f"{STAND_HOST}/"

    player = MockProvider().get_squad("92")[0]

    assert "//media/" not in player.photo_url_avatar


@pytest.mark.django_db
def test_seed_mock_writes_stand_photos_to_players(settings: SettingsWrapper) -> None:
    """Ссылка доезжает до модели обычным путём ingest, а не правкой строк в обход mappers."""
    settings.QFL_MOCK_MEDIA_BASE_URL = STAND_HOST

    call_command("seed_mock")

    with_photos = Player.objects.exclude(photo_url_avatar="").count()
    assert with_photos == Player.objects.count()
    assert Player.objects.exclude(photo_url_large="").count() == with_photos


@pytest.mark.django_db
def test_seed_mock_leaves_photos_empty_while_stand_is_off(settings: SettingsWrapper) -> None:
    """Без стенда фото пусты — и это отличается от «фото выключены» только флагом в /config/."""
    settings.QFL_MOCK_MEDIA_BASE_URL = ""

    call_command("seed_mock")

    assert not Player.objects.exclude(photo_url_avatar="").exists()


def test_command_refuses_to_draw_files_nobody_will_link(
    settings: SettingsWrapper, tmp_path: Path
) -> None:
    """Без настройки файлы остались бы мусором в MEDIA_ROOT: ссылок на них не будет."""
    settings.QFL_MOCK_MEDIA_BASE_URL = ""
    settings.MEDIA_ROOT = tmp_path

    with pytest.raises(CommandError, match="QFL_MOCK_MEDIA_BASE_URL"):
        call_command("seed_mock_media")

    assert not list(tmp_path.iterdir())


def test_command_draws_both_variants_for_every_player(
    settings: SettingsWrapper, tmp_path: Path
) -> None:
    settings.QFL_MOCK_MEDIA_BASE_URL = STAND_HOST
    settings.MEDIA_ROOT = tmp_path

    call_command("seed_mock_media")
    # Повторный прогон перезаписывает те же файлы: команда идемпотентна, как и `seed_mock`.
    call_command("seed_mock_media")

    drawn = list((tmp_path / stand_media.PLAYERS_SUBDIR).iterdir())
    squad = MockProvider().get_squad("92")
    assert len(drawn) == len({file.name for file in drawn})
    for player in squad:
        avatar, large = stand_media.photo_paths(player.external_id)
        assert (tmp_path / avatar).exists()
        assert (tmp_path / large).exists()


@pytest.mark.parametrize(
    "external_id",
    ["../../../etc/passwd", "12/34", "", "a" * 65, "id with space"],
)
def test_path_rule_refuses_identifiers_unfit_for_a_file_name(external_id: str) -> None:
    """Путь строится только из безопасного идентификатора.

    Сегодня они приходят из фикстуры репозитория и опасности не несут, но подпись функции
    приглашает передать сюда значение из сети, а `Path` сегмент `..` не запрещает — файл
    уехал бы мимо `MEDIA_ROOT` (находка финального security review недели).
    """
    with pytest.raises(ValueError, match="не годится для имени файла"):
        stand_media.photo_paths(external_id)
    with pytest.raises(ValueError, match="не годится для имени файла"):
        stand_media.logo_path(external_id)
    with pytest.raises(ValueError, match="не годится для имени файла"):
        stand_media.kit_path(external_id)


def test_drawn_file_is_a_png_of_the_declared_size() -> None:
    """Битый PNG на экране выглядит силуэтом — то есть ровно тем, что стенд и должен опровергнуть.

    Заголовок и пиксели читаются здесь вручную: Pillow ради заглушек в зависимости не берётся,
    а «файл записался» без разбора содержимого проверяло бы запись на диск, а не картинку.
    """
    data = _png(stand_media.AVATAR_SIZE, (10, 20, 30))

    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    width, height, depth, color_type = struct.unpack(">IIBB", data[16:26])
    assert (width, height) == (stand_media.AVATAR_SIZE, stand_media.AVATAR_SIZE)
    assert (depth, color_type) == (8, 2), "8 бит на канал, truecolor без палитры"
    assert _first_pixel(data) == (10, 20, 30)


def test_players_get_different_faces() -> None:
    """Одинаковые заглушки не показали бы, что каждому игроку доехала ЕГО ссылка."""
    squad = MockProvider().get_squad("92")
    faces = {
        _first_pixel(_png(stand_media.AVATAR_SIZE, _color_for(player.external_id)))
        for player in squad
    }

    assert len(faces) > 1


def test_team_has_no_logo_while_stand_is_off(settings: SettingsWrapper) -> None:
    """Пустая настройка — логотипа нет: у фикстур его нет ни у одного из 16 клубов."""
    settings.QFL_MOCK_MEDIA_BASE_URL = ""

    assert not MockProvider().get_team("92").logo_url
    assert all(not team.logo_url for team in MockProvider().get_teams(2026))


def test_team_gets_logo_from_stand(settings: SettingsWrapper) -> None:
    """Логотип приезжает тем же способом, что и фото, — ссылкой на наш же хост."""
    settings.QFL_MOCK_MEDIA_BASE_URL = STAND_HOST

    team = MockProvider().get_team("92")

    assert team.logo_url == f"{STAND_HOST}/media/mock/teams/92.png"


def test_team_list_gets_the_same_logo_as_a_single_team(settings: SettingsWrapper) -> None:
    """Ingest ходит обоими путями (`get_teams`, затем `get_team`) — расходиться им нельзя."""
    settings.QFL_MOCK_MEDIA_BASE_URL = STAND_HOST

    provider = MockProvider()
    listed = {team.external_id: team.logo_url for team in provider.get_teams(2026)}

    assert listed
    for external_id, logo_url in listed.items():
        assert provider.get_team(external_id).logo_url == logo_url


@pytest.mark.django_db
def test_seed_mock_writes_stand_logos_to_teams(settings: SettingsWrapper) -> None:
    """Ссылка доезжает до модели обычным путём ingest, а не правкой строк в обход mappers."""
    settings.QFL_MOCK_MEDIA_BASE_URL = STAND_HOST

    call_command("seed_mock")

    assert Team.objects.exclude(logo_url="").count() == Team.objects.count()


@pytest.mark.django_db
def test_seed_mock_leaves_logos_empty_while_stand_is_off(settings: SettingsWrapper) -> None:
    """Без стенда логотипов нет — экран показывает монограмму, и это не поломка."""
    settings.QFL_MOCK_MEDIA_BASE_URL = ""

    call_command("seed_mock")

    assert not Team.objects.exclude(logo_url="").exists()


def test_command_draws_a_logo_for_every_team(settings: SettingsWrapper, tmp_path: Path) -> None:
    settings.QFL_MOCK_MEDIA_BASE_URL = STAND_HOST
    settings.MEDIA_ROOT = tmp_path

    call_command("seed_mock_media")
    call_command("seed_mock_media")

    for team in MockProvider().get_teams(2026):
        assert (tmp_path / stand_media.logo_path(team.external_id)).exists()


def test_logo_is_not_a_flat_fill() -> None:
    """Монограмма клуба — буква на сплошном цвете; сплошной логотип был бы от неё неотличим.

    Проверяется именно вставка: угол картинки и её центр обязаны различаться, иначе приёмка
    «логотип доехал» снова становится приёмкой вслепую — ровно та ошибка, от которой стенд.
    """
    logo = _logo_png(stand_media.LOGO_SIZE, (200, 180, 160))

    assert _first_pixel(logo) == (200, 180, 160)
    assert _pixel_at(logo, stand_media.LOGO_SIZE // 2, stand_media.LOGO_SIZE // 2) == (66, 60, 53)


def test_clubs_get_different_logos() -> None:
    """Одинаковые заглушки не показали бы, что каждому клубу доехала ЕГО ссылка."""
    marks = {
        _first_pixel(_logo_png(stand_media.LOGO_SIZE, _color_for(team.external_id)))
        for team in MockProvider().get_teams(2026)
    }

    assert len(marks) > 1


def _first_pixel(png: bytes) -> tuple[int, int, int]:
    """Первый пиксель картинки: разбор блоков PNG до `IDAT` и распаковка развёртки."""
    offset = 8
    while offset < len(png):
        (length,) = struct.unpack(">I", png[offset : offset + 4])
        tag = png[offset + 4 : offset + 8]
        if tag == b"IDAT":
            raw = zlib.decompress(png[offset + 8 : offset + 8 + length])
            # Первый байт строки развёртки — фильтр, дальше идут каналы пикселя.
            return (raw[1], raw[2], raw[3])
        offset += 12 + length
    raise AssertionError("в PNG нет блока IDAT")


def _pixel_at(png: bytes, x: int, y: int) -> tuple[int, int, int]:
    """Пиксель по координатам: строки развёртки идут подряд, каждая с байтом фильтра впереди."""
    offset = 8
    while offset < len(png):
        (length,) = struct.unpack(">I", png[offset : offset + 4])
        tag = png[offset + 4 : offset + 8]
        if tag == b"IHDR":
            (width,) = struct.unpack(">I", png[offset + 8 : offset + 12])
        if tag == b"IDAT":
            raw = zlib.decompress(png[offset + 8 : offset + 8 + length])
            start = y * (width * 3 + 1) + 1 + x * 3
            return (raw[start], raw[start + 1], raw[start + 2])
        offset += 12 + length
    raise AssertionError("в PNG нет блока IDAT")


# --- Формы клубов -------------------------------------------------------------------------
#
# Отличаются от фото и логотипов тем, что их не нарисовать: это настоящие рендеры заказчика,
# они раскладываются из каталога (`seed_team_kit_images`), а ссылку команда пишет сама —
# поле заведено мимо ingest, иначе синхронизация затирала бы его (`catalog/models.py`).


@pytest.mark.django_db
def test_kit_command_refuses_to_copy_files_nobody_will_link(
    settings: SettingsWrapper, tmp_path: Path
) -> None:
    """Без настройки скопированные файлы остались бы мусором — тот же отказ, что у фото."""
    settings.QFL_MOCK_MEDIA_BASE_URL = ""
    settings.MEDIA_ROOT = tmp_path / "media"
    source = _kit_source(tmp_path, {"13": _rgba_png()})

    with pytest.raises(CommandError, match="QFL_MOCK_MEDIA_BASE_URL"):
        call_command("seed_team_kit_images", source=str(source))

    assert not (tmp_path / "media").exists()


@pytest.mark.django_db
def test_kit_command_lays_out_files_and_writes_links(
    settings: SettingsWrapper, tmp_path: Path
) -> None:
    """Файл доезжает до MEDIA_ROOT, ссылка — до клуба, повторный прогон ничего не ломает."""
    settings.QFL_MOCK_MEDIA_BASE_URL = STAND_HOST
    settings.MEDIA_ROOT = tmp_path / "media"
    call_command("seed_mock")
    source = _kit_source(tmp_path, {"13": _rgba_png(), "91": _rgba_png()})

    call_command("seed_team_kit_images", source=str(source))
    # Идемпотентность — как у соседей: стенд раскладывают повторно после каждого seed_mock.
    call_command("seed_team_kit_images", source=str(source))

    assert (tmp_path / "media" / stand_media.kit_path("13")).exists()
    kairat = Team.objects.get(external_ids__mock="13")
    assert kairat.kit_image_url == f"{STAND_HOST}/media/mock/kits/13.png"
    assert Team.objects.exclude(kit_image_url="").count() == 2


@pytest.mark.django_db
def test_kit_command_refuses_a_file_that_matches_no_club(
    settings: SettingsWrapper, tmp_path: Path
) -> None:
    """Опечатка в имени — отказ, а не пропуск: молча пропущенный клуб остался бы без формы.

    Имена файлов — идентификаторы источника, а не латиница клуба: у пяти клубов из
    шестнадцати рендер назван не так, как `name_en` (`kit-zhetysu` против `Jetisu`), и
    сопоставление по имени однажды надело бы форму «Жетысу» на «Женис».
    """
    settings.QFL_MOCK_MEDIA_BASE_URL = STAND_HOST
    settings.MEDIA_ROOT = tmp_path / "media"
    call_command("seed_mock")
    source = _kit_source(tmp_path, {"kit-kairat": _rgba_png()})

    with pytest.raises(CommandError, match="kit-kairat"):
        call_command("seed_team_kit_images", source=str(source))

    assert not Team.objects.exclude(kit_image_url="").exists()


@pytest.mark.django_db
def test_kit_command_refuses_a_picture_without_transparency(
    settings: SettingsWrapper, tmp_path: Path
) -> None:
    """Рендеры приходят JPEG на белом фоне, и непрозрачный файл — главная ошибка раскладки.

    На плитке поверх газона (снимок FPL `17.14.40.jpg`) он даёт белый прямоугольник вместо
    футболки — то есть ровно тот вид, ради которого картинка и заводилась.
    """
    settings.QFL_MOCK_MEDIA_BASE_URL = STAND_HOST
    settings.MEDIA_ROOT = tmp_path / "media"
    call_command("seed_mock")
    opaque = _kit_source(tmp_path / "opaque", {"13": _png(8, (255, 255, 255))})
    # Начало настоящего JPEG: SOI и APP0 — то, чем начинается переименованный рендер.
    renamed = _kit_source(tmp_path / "renamed", {"13": b"\xff\xd8\xff\xe0\x00\x10JFIF"})

    with pytest.raises(CommandError, match="без альфа-канала"):
        call_command("seed_team_kit_images", source=str(opaque))
    with pytest.raises(CommandError, match="не PNG"):
        call_command("seed_team_kit_images", source=str(renamed))

    assert not Team.objects.exclude(kit_image_url="").exists()


@pytest.mark.django_db
def test_kit_command_names_clubs_left_without_a_kit(
    settings: SettingsWrapper, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Клуб без рендера — предупреждение со списком, а не отказ.

    Клуб появляется в лиге раньше своего рендера, и карточка у него честно красится цветами
    формы; но пропажа пятнадцати форм из шестнадцати обязана быть видна в выводе команды.
    """
    settings.QFL_MOCK_MEDIA_BASE_URL = STAND_HOST
    settings.MEDIA_ROOT = tmp_path / "media"
    call_command("seed_mock")
    source = _kit_source(tmp_path, {"13": _rgba_png()})

    call_command("seed_team_kit_images", source=str(source))

    warning = capsys.readouterr().out
    assert "Без картинки формы остались 15" in warning
    assert "Астана" in warning


@pytest.mark.django_db
def test_drawing_stand_placeholders_does_not_wipe_out_the_kits(
    settings: SettingsWrapper, tmp_path: Path
) -> None:
    """`seed_mock_media` не трогает формы — грабля недели 9 в обратную сторону.

    Заглушки рисуются поверх содержимого своих папок, а формы собраны заказчиком вручную и
    восстановлению одной командой не подлежат. Лежи они вместе с логотипами, первый же
    прогон стенда затёр бы шестнадцать рендеров квадратами.
    """
    settings.QFL_MOCK_MEDIA_BASE_URL = STAND_HOST
    settings.MEDIA_ROOT = tmp_path / "media"
    call_command("seed_mock")
    source = _kit_source(tmp_path, {"13": _rgba_png()})
    call_command("seed_team_kit_images", source=str(source))
    kit = tmp_path / "media" / stand_media.kit_path("13")
    before = kit.read_bytes()

    call_command("seed_mock_media")

    assert kit.read_bytes() == before


@pytest.mark.django_db
def test_sync_does_not_wipe_the_kit_image(settings: SettingsWrapper, tmp_path: Path) -> None:
    """Ежедневная синхронизация не трогает картинку формы — иначе админка была бы бесполезна.

    Поле заведено мимо `DataProvider` и `ingest/mappers` по тому же доводу, что цвета формы
    (`catalog/models.py`): источник картинку не отдаёт, а `_apply_updates` не затирает
    известное пустотой — но проверять это надо на живом прогоне, а не на чтении кода.
    """
    settings.QFL_MOCK_MEDIA_BASE_URL = STAND_HOST
    settings.MEDIA_ROOT = tmp_path / "media"
    call_command("seed_mock")
    call_command("seed_team_kit_images", source=str(_kit_source(tmp_path, {"13": _rgba_png()})))

    call_command("seed_mock")

    kairat = Team.objects.get(external_ids__mock="13")
    assert kairat.kit_image_url == f"{STAND_HOST}/media/mock/kits/13.png"


def _kit_source(directory: Path, files: dict[str, bytes]) -> Path:
    """Каталог с файлами форм: имя — идентификатор источника, как ждёт команда."""
    directory.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (directory / f"{name}.png").write_bytes(data)
    return directory


def _rgba_png(side: int = 8) -> bytes:
    """Крошечный PNG с альфа-каналом — тем же кодировщиком в двадцать строк, что у заглушек.

    Пиксели прозрачные: команда читает только заголовок, а тесту важно, что тип цвета в нём
    именно с альфой — за это отвечает четвёртый канал, а не их значения.
    """
    header = struct.pack(">IIBBBBB", side, side, 8, 6, 0, 0, 0)
    row = b"\x00" + bytes([0, 0, 0, 0]) * side
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", header)
        + _chunk(b"IDAT", zlib.compress(row * side))
        + _chunk(b"IEND", b"")
    )


def _chunk(tag: bytes, payload: bytes) -> bytes:
    return (
        struct.pack(">I", len(payload))
        + tag
        + payload
        + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)
    )
