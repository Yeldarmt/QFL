# QFL-W10 · этап 2 «Форма клуба картинкой» — deps-audit

База: рабочее дерево vs `df8a348` (`git diff df8a348` + untracked из `git status --short`).

## Область проверки
- Манифесты: `backend/requirements/base.txt`, `backend/requirements/dev.txt` — **без изменений** (`git diff df8a348 -- backend/requirements/` пуст).
- Прочие манифесто-подобные файлы в дифе: `Makefile`, `.env.example` — изменены, но это не пакетные манифесты (новая цель `seed-kit-images` и новый флаг `QFL_CLUB_KIT_IMAGES_ENABLED`, не зависимости).
- `mobile/pubspec.yaml` / `pubspec.lock` — без изменений.
- Новые бинарные файлы в дифе: отсутствуют. `backend/media/kits-source/*.png` (16 шт.) и `backend/media/mock/kits/*.png` (16 шт.) существуют на диске, но лежат под `backend/media/`, который в `.gitignore` (строка 25); подтверждено `git check-ignore -v` (оба пути игнорируются) и `git ls-files backend/media | wc -l` → `0` — ничего из этого не отслеживается git.

## Проверка решения kickoff («Pillow вне репозитория»)
- `backend/apps/providers/management/commands/seed_team_kit_images.py` (новый файл) — импорты: `shutil`, `pathlib.Path`, `typing.Any`, `django.conf.settings`, `django.core.management.base.*`, `apps.catalog.models.Team`, `apps.providers.stand_media`, `apps.providers.factory.get_provider`. Ни `PIL`, ни `Pillow`, ни любого другого нового пакета — команда только копирует файлы и валидирует PNG вручную по сигнатуре (`_PNG_SIGNATURE`) и байту `IHDR.color_type` (offset 25), без декодирования изображения.
- `grep -ni "pillow\|PIL\|import.*Image"` по всему дифу — единственное совпадение: комментарий в `stand_media.py`/докстроке, подтверждающий решение словами («ни Pillow, ни своего декодера»), не код.
- Рецепт конвертации JPEG→PNG (реально использующий `PIL.Image`) лежит в `.claude/tasks/QFL-W10/TEST-PLAN.md` как shell-блок + вложенный python-скрипт для разовой ручной прогонки (`pip install pillow` в живом контейнере, скрипт и сам себя удаляет после прогона: `rm -rf backend/media/kits-jpg backend/media/kits_to_png.py backend/media/kits_map.txt`). В репозиторий этот скрипт не коммитится — живёт только текстом в TEST-PLAN.md. Решение kickoff выполнено буквально.

## Новые ассеты
- 32 PNG-файла (`kits-source/` — 16 исходников после конвертации, `mock/kits/` — 16 разложенных под стенд) существуют локально на диске проверяющего окружения, но не в git-дереве (gitignored, см. выше) — находок по «растр в репозитории» нет, потому что в репозитории их нет.
- Ссылки на новые файлы (`Team.kit_image_url`, сериализатор, `stand_media.kit_path`) заведены и покрыты тестами (`backend/tests/test_stand_media.py`, +187 строк) — не проверял их содержательно здесь, это вне области deps-audit.

## Прочие изменения манифесто-смежного вида
- `Makefile`: добавлена цель `seed-kit-images` и переменная `KIT_SOURCE ?= media/kits-source` — инструмент раскладки, не зависимость.
- `.env.example`: добавлена строка `QFL_CLUB_KIT_IMAGES_ENABLED=true` — фича-флаг, не зависимость.
- `backend/apps/catalog/migrations/0009_team_kit_image_url.py` — новое поле `Team.kit_image_url` (`URLField`), без новых пакетов.
- `docs/openapi.yaml` — схема API пополнена полем, синхронно с сериализатором (§11 ТЗ соблюдён), к зависимостям не относится.

## Итог
Зависимостей добавлено: **0** (0 из 0 оправданы — проверять нечего). Новых ассетов в git-дереве: **0** (32 PNG существуют вне индекса, под `.gitignore`, как и предписано решением kickoff и §11 CLAUDE.md). Дельта веса бандла не применима — раздел requirements не менялся.

Находок нет — всё чисто.
