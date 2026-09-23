# Deps audit — QFL-W10, финальная проверка перед PR

База сравнения: `e2ddc2a` (merge-base с `main`) .. `e90e6d0` (HEAD), ветка `feature/QFL-W10-fpl-squad-screen`.

## Проверено независимо (не со слов постановки)

1. **Манифесты.** `git diff e2ddc2a..HEAD -- mobile/pubspec.yaml backend/requirements/` — пусто.
   `git log --oneline e2ddc2a..HEAD -- mobile/pubspec.yaml mobile/pubspec.lock backend/requirements/` —
   пусто: ни одного коммита в ветке эти файлы не трогал (не только итоговый диф чист, но и
   промежуточные правки не заезжали и не откатывались).
2. **Новые бинарники.** `git diff --numstat e2ddc2a..HEAD` без единой строки `-\t-\t<path>`
   (маркер бинарного файла у git) и `git diff --name-status` без расширений
   png/jpg/jpeg/gif/webp/svg/ttf/otf/woff/woff2/ico/mp4 — новых файлов этого рода в индексе нет.
   `git ls-files backend/media` — пусто (каталог по-прежнему вне git, как и требует §11).
3. **pubspec.yaml, секция `flutter:`.** Только `uses-material-design: true` и `generate: true`
   (ARB→Dart). Раздела `assets:` нет вовсе — новые картинки формы клубов в бандл ассетов не
   заведены. Единственный шрифт репозитория (`mobile/assets/fonts/Inter-Variable.ttf`) не входит
   в диф этой ветки (сам pubspec.yaml не менялся, см. п.1) — он не имеет отношения к W10.
4. **Как реально подключена картинка формы.** `mobile/lib/core/widgets/club_kit.dart` (новый
   виджет) рисует форму через `Image.network(imageUrl, ...)`, где `imageUrl` —
   `player.club?.kitImageUrl` / `club?.kitImageUrl` (`squad_rows.dart:161`,
   `squad_field.dart:825`, `squad_share_card.dart:69`). Ссылка приходит с бэкенда полем
   `Team.kit_image_url` (миграция `0009_team_kit_image_url.py`, сериализатор), файлы лежат в
   `backend/media/mock/kits/` (новый `KITS_SUBDIR` в `stand_media.py`) — каталог в `.gitignore`,
   раздаётся `seed_team_kit_images.py`. Ни один байт картинки в репозиторий не попал — это
   подтверждает связку «ссылка + gitignored медиа», о которой сказано в постановке, а не
   принимает её на веру.
5. **Новые импорты бэкенда.** Грепнул `^\+import |^\+from` по всему бэкенд-дифу: только stdlib
   (`shutil`, `pathlib`, `typing`, `io`, `datetime`), Django-внутренности и свои же модули
   (`apps.catalog...`, `apps.providers...`, `apps.fantasy...`, `apps.matches...`). Ни одного
   нового стороннего пакета не импортируется — согласуется с чистым `requirements/*.txt`.
6. **PNG без новой зависимости.** `seed_team_kit_images.py` проверяет PNG-сигнатуру и байт
   `IHDR.color_type` вручную (`_PNG_SIGNATURE`, `_COLOR_TYPE_OFFSET`), не через Pillow/другую
   библиотеку обработки изображений — команда сама документирует это решение (docstring:
   «ради шестнадцати файлов ни зависимость на обработку картинок... не заводятся»). Соответствует
   правилу CLAUDE.md «не добавлять зависимость, если задача решается ...строками».

## Оценка дельты сборки (+64 КБ: 27 716 952 vs 27 651 416)

Раз `assets` (571 КБ) и `res` не выросли, а манифестов/бинарников нет — дельта может быть только
в скомпилированном Dart-коде (AOT snapshot). Проверил это по дифу:

- `mobile/lib/**` (без тестов): **+2284 / −457** строк (30 файлов), из них деструктивно —
  удалён `squad_selection_bar.dart` (мёртвый код по итогам этапа, судя по `dead-code` чекам).
- Новые файлы производственного кода: `club_kit.dart` (92), `position_label.dart` (47),
  `player_calendar.dart` (137), `round_opponent_label.dart` (32), `round_opponents.dart` (74),
  `squad_view_providers.dart` (46), `player_facts.dart` (180), `player_panel_sheet.dart` (468),
  `squad_rows.dart` (270), `round_fixture.dart` (25 — новая generated-модель) — итого ~1371
  новых строк виджетов/провайдеров/данных, плюс правки в существующих файлах.
- `mobile/test/**` в диф не входит (тесты не попадают в release-сборку) — не могли дать вклад
  в +64 КБ.
- ARB-локали выросли (`app_kk.arb` +105, `app_en.arb`/`app_ru.arb` +67 каждый) — это тоже
  компилируется в Dart-код (`generate: true`), небольшой, но ненулевой вклад в тот же раздел.

**Вывод: +64 КБ на ~1800 чистых новых строк прикладного Dart-кода (виджеты панели игрока,
календаря туров, соперников по турам, форма клуба) — это ~35 байт/строку скомпилированного
AOT-кода, правдоподобно для типичного бизнес-логика+виджеты кода без новых зависимостей.
Рост объясняется кодом, а не просочившимся ассетом или зависимостью — сходится с тем, что
разделы `assets` и `res` не двигались.** Точный сплит по AOT-снапшоту (`--analyze-size` даёт и
такую детализацию) не запрашивался — при желании можно уточнить трейс по `dart-symbols`, но для
цели этого чекера (ничего не просочилось) данных достаточно.

## Итог

Зависимостей добавлено: **0** (бэкенд и mobile). Новых ассетов в индексе: **0**. Манифесты
(`pubspec.yaml`, `requirements/*.txt`) не менялись ни разу за всю историю ветки. Находок нет —
всё чисто.
