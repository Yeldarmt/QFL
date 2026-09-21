# QFL-W9 — финальное pro-review всей ветки

База: `42b7f0a` (merge-base с `main`) → `HEAD` (`2cfa693`), 7 коммитов, 139 файлов, +8211/-426.
Не постадийный проход — целенаправленно искал то, что стадийные ревью видеть не могли: дубли
между этапами, радиус правок общих модулей, согласованность решений между этапами, чистоту
HEAD.

## Область и метод

Прочитаны целиком: `catalog/kits.py`, `fantasy/emblem.py`, `providers/stand_media.py`,
`providers/management/commands/seed_mock_media.py`, `providers/mock.py`, `catalog/models.py`,
`catalog/serializers.py`, `catalog/admin.py`, `catalog/management/commands/setup_team_kits.py`,
`fantasy/models.py`, `fantasy/serializers.py`, `fantasy/teams.py`, `fantasy/views.py`,
`ingest/mappers.py`, `providers/dto.py`, `providers/kff/parsers.py`, `accounts/views.py` +
тест, обе миграции (`0006_player_photo_urls`, `0007_team_kit_*`, `0013_team_emblem`),
`config/api_views.py`, `config/settings/base.py`, `Makefile`, `.env.example`; на Flutter —
`core/widgets/{player_avatar,team_emblem,image_placeholder,club_logo,club_monogram}.dart`,
`core/theme/{emblem_palette,hex_color,app_spacing,app_colors}.dart`,
`features/fantasy/widgets/{squad_field,team_emblem_sheet,team_header}.dart`,
`features/share/widgets/{share_card,squad_share_card,round_share_card}.dart`,
`features/share/{squad_share_button,round_share_button}.dart`,
`features/catalog/{player_screen,widgets/squad_list}.dart`,
`features/fantasy/{widgets/assembly_field,widgets/player_picker_sheet,data/squad_assembly}.dart`,
`api/models/{squad_player,team_short,team_ref,config}.dart`, плюс сверка callers `ClubLogo` /
`PlayerAvatar` / `readableOn` по всему `mobile/lib`.

## Находок нет

Проверены все четыре пункта задания:

1. **Дубли между этапами.** `kits.py` (форма клуба, строка `#RRGGBB`, серверное разрешение)
   и `emblem.py` (эмблема пользователя, слот-перечисление) решают разные задачи и не
   пересекаются с `reuse_baseline`: до этой недели ни формы клуба, ни генерируемой эмблемы в
   репозитории не было. `stand_media.py` + `seed_mock_media.py` — единственное место, которое
   рисует и именует медиа стенда; `mock.py` только читает оттуда пути, дублирования правила
   именования нет. На Flutter `player_avatar.dart` и `team_emblem.dart` — параллельные, но не
   дублирующие друг друга виджеты (фото vs генерируемый знак), оба используют общий
   `image_placeholder.dart` (единый хелпер `placeholderUntilFirstFrame`, заведён явно ПОТОМУ
   что баг с пустым кадром воспроизвёлся у обоих виджетов на демо этапа 7 — не дубль, а
   осознанное обобщение). `emblem_palette.dart` — тонкая прослойка enum→`AppColors`, сами
   цвета определены один раз в `app_colors.dart`. `club_monogram.dart` в этом дифе, наоборот,
   избавился от локальной копии `estimateBrightnessForColor`-логики в пользу общего
   `readableOn` из `hex_color.dart` — дедуп в правильную сторону, не в обратную.

2. **Радиус общего кода.** `ClubLogo`/`PlayerAvatar` получили только новые опциональные
   параметры (`isRasterized`, вотчер рубильника) — обязательные сигнатуры не менялись, все
   существующие вызовы (`team_screen`, `team_list`, `league_card`, `match_card`,
   `match_header`, `club_sheet`, `standings_table`) не тронуты и не могли сломаться от этого
   дифа. `SquadSlot` получил `width`/`isRasterized`/`isCompact` тем же путём — опциональные
   параметры с дефолтами, старые вызовы (`AssemblyField`) продолжают работать. `hex_color.dart`
   и `app_spacing.dart` только прирастили (новая функция `readableOn`, новые токены
   `pitch`/`pitchLine`/`squadSlot*`/`teamEmblem`) — ни одна существующая константа не
   переопределена и не удалена. `ShareCard` получил новые обязательные параметры
   (`emblemSymbol`/`emblemColor`) — оба вызывающих (`SquadShareCard`, `RoundShareCard`)
   обновлены в этом же дифе (проверено `git diff` на `round_share_button.dart`,
   `round_share_card.dart`, `squad_share_button.dart`, `squad_share_card.dart`). Внешних
   вызывающих `ShareCard` за пределами `features/share/` нет.

3. **Согласованность решений между этапами.** Форма клуба — строка `#RRGGBB` от сервера
   (`resolve_kit`), эмблема — enum-слоты (`EmblemColor`/`EmblemSymbol`); в докстроке
   `fantasy/emblem.py` это разведено явно и осознанно (цвет формы — факт источника вне нашей
   власти, цвет эмблемы — наше решение о виде, поэтому живёт как токен темы, а не хардкод в
   контракте). Фото/логотипы гасятся серверным флагом (`QFL_PLAYER_PHOTOS_ENABLED` /
   `QFL_CLUB_LOGOS_ENABLED`) и задваиваются клиентским вотчером тех же провайдеров конфига;
   эмблема рубильника не имеет — тоже осознанно и документировано (эмблема не грузится
   картинкой, генерируется из кодов контракта, правовой риск чужих изображений — §11/§12 — к
   ней не относится). Оба флага независимы (`player_photos_enabled` отдельно от
   `club_logos_enabled`), с явным обоснованием разной природы прав. Противоречий между этими
   решениями в реализации не нашёл — код соответствует тому, что декларируют докстроки.

4. **Чистый HEAD.** `git status --short` показывает только незакоммиченные файлы задачи
   (`STAGES.md`, `checks/stage-7-demo-report.md`, `PR.md`) — рабочее дерево кода чистое,
   расхождений между HEAD и рабочим деревом в код-файлах нет. Метрики на HEAD прогнаны
   оркестратором (ruff 0, mypy 0/218, pytest 921, `makemigrations --check` чисто, `make schema`
   без диффа, `flutter analyze` 0, `flutter test` 571/1 skipped) — не перепрогонял по
   инструкции.

## Что ещё проверил адверсариально и отбросил как не-finding

- `resolve_kit`: тай-брейк «primary == secondary» на равенство с нейтральным белым —
  логика верна для обоих направлений (тёмная форма на тёмной, светлая на светлой), проверено
  вручную на белом/белом и чёрном/чёрном случаях.
- `_with_stand_photos`/`_with_stand_logo` в `MockProvider`: подмена ссылок срабатывает только
  при непустом `QFL_MOCK_MEDIA_BASE_URL` — на бою (пустая настройка) код не выполняется,
  утечки выдуманных ссылок в прод нет.
- `imageUrls` в `SquadShareCard` и байтовый путь `isRasterized` на web, упирающийся в CORS
  хоста и всё равно показывающий силуэты, — задокументированное и принятое поведение (kickoff
  решение 3), не новый баг.
- `TokenRefreshView.post` (`accounts/views.py`) — не относится к теме недели (медиа), но
  найден и закрыт тестом в этом же дифе (`test_refresh_of_a_deleted_user_is_refused_not_broken`),
  реальный баг на удалённом пользователе с живым refresh-токеном (симулятор iOS, Keychain
  переживает переустановку) — исправление корректно, side-effect не нашёл.
- Стилистический артефакт в сгенерированных Dart-моделях (`team_ref.dart` и другие): лишние
  точки в конце строк многострочных doc-комментариев — сверил, это существующий баг генератора
  `make gen-api` (воспроизводится и в файлах из `42b7f0a`, не привнесён этим дифом), не в
  области этой задачи.

## Вердикт

**Approve.**

Что сделано хорошо: серверное разрешение цвета формы одним местом на три платформы вместо
дублирования цепочки на клиентах; эмблема как генерируемый знак снимает и хранение, и
модерацию, и правовой риск; общий `placeholderUntilFirstFrame` закрыл реальный баг «дыры в
кадре», найденный на демо, а не выдуман заранее; медиа стенда собрано так, что путь «картинка
загрузилась» впервые вообще проверяем (источник даёт 403, фикстуры без фото) — без плейсхолдер-
медиа тестового покрытия у этого пути не было бы вовсе. Главный риск не в этом дифе, а в
известном гейте проекта: 403 у внешнего источника фото/лого остаётся открытым вопросом к КФФ и
блокирует боевой ingest недели 11 — это уже зафиксировано в `pipeline.config.md` и не относится
к качеству кода этой ветки.

Проверено: все файлы из чек-листа задания целиком (бэкенд + мобайл), радиус вызовов
изменённых общих виджетов по всему `mobile/lib`, согласованность серверных/клиентских решений
по форме и эмблеме, состояние рабочего дерева на предмет расхождения HEAD/working tree. Не
перепрогонял lint/type/test/schema/analyze — использовал уже прогнанные оркестратором
результаты на HEAD, как указано в задании.
