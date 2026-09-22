"""Раскладывает картинки формы клубов для стенда: копирует файлы и проставляет ссылки.

Чем отличается от `seed_mock_media`, стоящего рядом. Тот РИСУЕТ заглушки — квадраты, по
которым видно, что каждому игроку доехала его ссылка. Здесь рисовать нечего: формы клубов
приезжают настоящими рендерами от заказчика, и выдумать их нельзя — цветной квадрат вместо
футболки показывал бы ровно то же, что и пустое поле.

Поэтому команда только копирует. Конвертация в PNG с прозрачностью живёт ВНЕ репозитория
(решение 4 kickoff этапа 2 недели 10): ради шестнадцати файлов ни зависимость на обработку
картинок, ни свой декодер в репозиторий не заводятся, а рецепт повторной конвертации лежит
в `TEST-PLAN.md` рядом с остальной раскладкой стенда.

Ссылку команда пишет САМА, а не через `MockProvider` и `upsert_team`, — в отличие от фото и
логотипов. Причина та же, по которой поле заведено мимо ingest (`catalog/models.py`,
`kit_image_url`): источник картинку формы не отдаёт вовсе, и `_apply_updates` затирал бы её
на первой же синхронизации. Граница DTO → модели здесь не обходится ради стенда — за ней
просто нет этих данных.

Файлы в каталоге-источнике названы идентификаторами источника (`13.png`, `45.png`), а не
латиницей клуба. Это не придирка: у пяти клубов из шестнадцати латинское имя рендера и
`name_en` расходятся (`kit-zhetysu` против `Jetisu`, `kit-tobol` против `Tobyl`), и
сопоставление по имени однажды надело бы форму «Жетысу» на «Женис» молча.

Идемпотентна: повторный прогон перезаписывает те же файлы и те же ссылки.
"""

import shutil
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.catalog.models import Team
from apps.providers import stand_media
from apps.providers.factory import get_provider

# Первые восемь байт любого PNG. Проверяются, потому что расширение `.png` не мешает положить
# в каталог переименованный JPEG — а именно от него этап и уводит: на плитке поверх газона
# формат без альфа-канала даёт белый прямоугольник вместо футболки.
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

# Байт типа цвета в заголовке IHDR: 26-й от начала файла. Альфа-канал есть у типов 4
# (серый с альфой) и 6 (RGBA); 0, 2 и 3 непрозрачны — палитра (3) технически умеет
# прозрачность отдельным блоком `tRNS`, но наша конвертация её не даёт, и принимать формат,
# который придётся проверять вторым способом, незачем.
_COLOR_TYPE_OFFSET = 25
_COLOR_TYPES_WITH_ALPHA = frozenset({4, 6})


class Command(BaseCommand):
    help = "Разложить картинки формы клубов для стенда из каталога с готовыми PNG (идемпотентно)"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--source",
            required=True,
            help="Каталог с готовыми PNG, названными идентификаторами источника: 13.png, 45.png",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.QFL_MOCK_MEDIA_BASE_URL:
            # Тот же отказ, что у `seed_mock_media`: скопированные файлы без ссылок на них —
            # мусор в MEDIA_ROOT, и молча разложить шестнадцать картинок в никуда хуже отказа.
            raise CommandError(
                "Не задан QFL_MOCK_MEDIA_BASE_URL — без него ссылки на эти файлы никуда не "
                "попадут. Для Android-эмулятора: http://10.0.2.2:8000, иначе "
                "http://localhost:8000"
            )

        source_dir = Path(options["source"]).expanduser()
        if not source_dir.is_dir():
            raise CommandError(f"Каталог {source_dir} не найден")

        files = sorted(source_dir.glob("*.png"))
        if not files:
            raise CommandError(
                f"В каталоге {source_dir} нет ни одного PNG. Рендеры заказчика приходят в JPEG "
                "на белом фоне — их конвертация описана в TEST-PLAN.md"
            )

        # Клубы по идентификатору АКТИВНОГО источника: раскладка — часть стенда, а стенд
        # работает на `MockProvider`, и его идентификаторами названы файлы. Клуб без такого
        # идентификатора в сопоставление не попадает вовсе — иначе все они слиплись бы в одну
        # запись под пустым ключом.
        source_key = get_provider().source_key
        teams = {
            external_id: team
            for team in Team.objects.filter(is_active=True)
            if (external_id := team.external_ids.get(source_key, ""))
        }

        media_root = Path(settings.MEDIA_ROOT)
        (media_root / stand_media.KITS_SUBDIR).mkdir(parents=True, exist_ok=True)
        base = stand_media.media_base_url()

        placed: list[Team] = []
        for file in files:
            external_id = file.stem
            team = teams.get(external_id)
            if team is None:
                # Громкий отказ, а не пропуск: файл, которому не нашлось клуба, — это опечатка
                # в имени, и тихо пропущенный клуб остался бы без формы незаметно.
                raise CommandError(
                    f"Файл {file.name}: клуба с идентификатором {external_id!r} у источника "
                    f"{source_key!r} нет. Файлы называются идентификаторами источника, "
                    "а не латиницей клуба (см. докстроку команды)"
                )
            _check_transparent_png(file)
            path = stand_media.kit_path(external_id)
            shutil.copyfile(file, media_root / path)
            team.kit_image_url = f"{base}/{path}"
            placed.append(team)

        Team.objects.bulk_update(placed, ["kit_image_url"])

        self.stdout.write(
            self.style.SUCCESS(
                f"Разложено форм: {len(placed)} в {media_root / stand_media.KITS_SUBDIR}"
            )
        )

        placed_ids = {file.stem for file in files}
        without_kit = sorted(team.name_ru for key, team in teams.items() if key not in placed_ids)
        if without_kit:
            # Предупреждение, а не отказ: клуб появляется в лиге раньше, чем его рендер, и
            # карточка у него честно красится цветами формы (`catalog/kits.py`).
            self.stdout.write(
                self.style.WARNING(
                    f"Без картинки формы остались {len(without_kit)}: {', '.join(without_kit)}"
                )
            )


def _check_transparent_png(file: Path) -> None:
    """Файл — PNG с альфа-каналом; иначе отказ с объяснением, что с ним не так."""
    with file.open("rb") as handle:
        header = handle.read(_COLOR_TYPE_OFFSET + 1)
    if not header.startswith(_PNG_SIGNATURE):
        raise CommandError(
            f"Файл {file.name} не PNG, как бы он ни назывался. Рендеры заказчика приходят "
            "в JPEG — конвертация описана в TEST-PLAN.md"
        )
    color_type = header[_COLOR_TYPE_OFFSET] if len(header) > _COLOR_TYPE_OFFSET else None
    if color_type not in _COLOR_TYPES_WITH_ALPHA:
        raise CommandError(
            f"Файл {file.name} — PNG без альфа-канала. На плитке поверх газона он даст белый "
            "прямоугольник вместо футболки; фон убирается заливкой ОТ КРАЁВ, не по цвету "
            "(белое есть и внутри футболок). Рецепт — в TEST-PLAN.md"
        )
