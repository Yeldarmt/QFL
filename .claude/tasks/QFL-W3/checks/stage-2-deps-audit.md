# deps-audit — QFL-W3, этап 2 «Проект Flutter и генерация Dart-клиента»

База сравнения: `e93c79b` .. рабочее дерево. Область: `mobile/pubspec.yaml` (+`.lock`),
`mobile/swagger_parser.yaml`, новые бинарные/ассетные файлы под `mobile/`.

Первый Flutter-проект в монорепо — эталона версий внутри репо нет, сверка велась
против pub.dev (`https://pub.dev/api/packages/<name>`, снято 2026-08-29).

## Новые зависимости — `mobile/pubspec.yaml`

`dependencies` (5): `dio ^5.11.0`, `flutter` (sdk), `freezed_annotation ^3.1.0`,
`json_annotation ^4.12.0`, `retrofit ^4.10.0`.
`dev_dependencies` (9): `build_runner ^2.16.0`, `flutter_test` (sdk), `freezed ^4.0.0`,
`json_serializable ^6.14.1`, `retrofit_generator ^10.2.9`, `swagger_parser ^1.44.1`,
`very_good_analysis ^10.3.0`, `yaml ^3.1.3`, `yaml_edit ^2.2.4`.

Все версии в обоих разделах — ровно последние опубликованные на pub.dev на дату
снятия (расхождений «пин отстал» нет ни по одному пакету).

### Раздел dependencies vs dev_dependencies — верно
- `yaml`/`yaml_edit`: импортируются только в `mobile/tool/normalize_openapi.dart:26-27`
  (grep по `package:yaml` больше нигде не находит) — это ровно build-time скрипт
  `make gen-api`/`gen-api-only` (Makefile), в рантайм приложения не попадает.
  Лежат в `dev_dependencies` — корректно.
- `build_runner`, `json_serializable`, `retrofit_generator`, `swagger_parser`,
  `very_good_analysis` — не импортируются напрямую (`grep package:X` даёт 0 файлов),
  что ожидаемо: это генераторы/линтер, подключаются конфигом
  (`analysis_options.yaml:2` → `very_good_analysis`) и CLI (`dart run build_runner
  build`, `dart run swagger_parser`, см. `.github/workflows/mobile.yml:29-35`).
  Сгенерированные `.g.dart`/`.freezed.dart` реально лежат в `mobile/lib/api/**`
  (гитигнорены, но присутствуют локально) — пайплайн генерации подтверждённо
  рабочий, не мёртвый дев-инструмент. Раздел верный.
- `dio`, `retrofit`, `freezed_annotation`, `json_annotation` — прямые импорты
  подтверждены (`dio`: 9 файлов, `retrofit`: `lib/api/clients/v1_client.dart:6`,
  `freezed_annotation`: 24 файла моделей). `json_annotation` напрямую не
  импортируется нигде (0 файлов), но `freezed_annotation` реэкспортирует его
  целиком (`export 'package:json_annotation/json_annotation.dart'` в
  `freezed_annotation-3.1.0/lib/freezed_annotation.dart`) и `json_serializable`
  требует его в `dependencies` потребителя — стандартная конвенция экосистемы,
  не лишняя зависимость.
- Эквивалентов в репозитории нет ни одному пакету — это первый Flutter-проект,
  дублирования с чем-либо в `backend/`/`landing/` не возникает by design (разные
  экосистемы).
- Шаблонного мусора `flutter create` не осталось: `cupertino_icons` и
  `flutter_lints` в `pubspec.yaml`/`pubspec.lock` отсутствуют (grep — 0
  совпадений), `very_good_analysis` подключён вместо второго — как и заявлено.

### freezed 4.0.0 + `use_freezed3: true` — комбинация не случайна, но свежая
`freezed_annotation: ^3.1.0` при `freezed: ^4.0.0` выглядит как разъехавшийся
major, но это ровно официальная пара: сам пакет `freezed-4.0.0` в своём
pubspec требует `freezed_annotation: ^3.1.0` (аннотации не бампались вместе с
генератором) — подтверждено с pub.dev. Флаг `use_freezed3: true` в
`mobile/swagger_parser.yaml:11` переключает генератор на `abstract class`-стиль,
который требуют обе линии — 3.x и 4.0.0 (changelog 4.0.0 не менял этот аспект
кодогенерации; breaking-изменение версии — только про `final` в параметрах
конструктора `@unfreezed`, здесь не используется). Сгенерированные модели
(`mobile/lib/api/models/team.dart` → `abstract class Team with _$Team`) и
CI-шаг `flutter analyze`/`flutter test` (`.github/workflows/mobile.yml:37-38`)
подтверждают, что пара реально собирается.
Отдельная находка по свежести: `freezed 4.0.0` опубликован 2026-08-22 — за
неделю до снятия среза. Первая неделя major-версии после breaking-релиза — окно
повышенного риска патчей вдогонку; `^4.0.0` их подхватит автоматически.
Severity: Low (не баг, а риск волатильности; см. таблицу).

## Ассеты в дифе

- Иконки лаунчера (`android/**/mipmap-*/ic_launcher.png`,
  `ios/Runner/Assets.xcassets/AppIcon.appiconset/*.png`,
  `ios/.../LaunchImage.imageset/*.png`, `web/icons/*.png`, `web/favicon.png`) —
  дефолтные ассеты `flutter create`, на каждый есть ссылка (`AndroidManifest.xml`,
  `Info.plist`/`Contents.json`, `web/manifest.json`). Это не логотипы клубов и не
  фото игроков — правило CLAUDE.md §11 их не касается. Не находка.
- `mobile/build/` (сборочный вывод, включая `MaterialIcons-Regular.otf`) —
  в рабочем дереве присутствует, но игнорируется `mobile/.gitignore:33` (`/build/`)
  и не входит в `git status --porcelain`/diff — не часть проверяемого дифа.

## Находка: фикстуры содержат реальный контент с kffleague.kz

`mobile/test/fixtures/{config,matches_first_page,matches_last_page}.json` — не
синтетика, а сохранённые ответы живого API (сам файл `test/api/
generated_models_test.dart:9-11` это подтверждает комментарием). В них лежат:
- реальные названия клубов на трёх языках («Оқжетпес»/«Елімай»/«Алтай
  Өскемен»/«Қайрат»/«Каспий», плюс названия турнира и зон таблицы —
  «Чемпион», «Лига конференций» и т.д.);
- прямые `logo_url` на `https://kffleague.kz/storage/qfl-files/public/
  team-logos/*.{png,webp}` — реальные ссылки на логотипы клубов с внешнего сайта.

Правило CLAUDE.md §11 дословно: «Логотипы клубов, фото игроков и тексты с
внешних сайтов в репозиторий не кладутся». Здесь не сами бинарные логотипы, но
и тексты (названия клубов/турнира), и ссылки на логотипы — то, что правило
перечисляет явно. Использование фикстур оправдано (единственный источник
уверенности, что модели не разойдутся с реальным контрактом — это прямо цель
теста), но конкретный контент нарушает правило и не обязателен для его цели:
тест проверяет форму JSON (пагинация, nullable-поля, enum), а не то, что
«Қайрат» — это «Қайрат».
Severity: Medium — предложение: заменить реальные названия клубов/турнира на
синтетические (`"Клуб А"`/`"Club A"`), `logo_url` — на нейтральный
`https://example.com/logo.png`, сохранив структуру полей, языковые варианты и
крайние случаи (`next: null`, `field_type: null`, неизвестный enum), которые
тесты реально проверяют.

## Итог

Добавлено зависимостей: 14 (5 dependencies + 9 dev_dependencies), из них
оправданы все 14 (раздел манифеста верный, импорты/подключения подтверждены,
эквивалентов в репо нет). Дельта веса бандла не измерялась (нет базового
сравнения — первый Flutter-модуль монорепо, `flutter build` с отчётом о
размере в рамках этой проверки не запускался).

| # | Пакет / ассет | Что не так | Чем заменить / куда перенести | Severity |
|---|---------------|------------|-------------------------------|----------|
| 1 | `mobile/test/fixtures/*.json` | Реальные названия клубов/турнира и прямые `logo_url` на kffleague.kz — нарушение §11 CLAUDE.md («логотипы клубов… тексты с внешних сайтов в репозиторий не кладутся») | Заменить контент на синтетические названия и `logo_url: https://example.com/...`, сохранив форму JSON и проверяемые edge-case'ы | Medium |
| 2 | `freezed: ^4.0.0` (dev) | Major-версия опубликована за ~7 дней до среза (2026-08-22) — окно повышенного риска патчей вдогонку под каретным `^` | Не блокер; на следующем этапе перепроверить, не вышло ли `4.0.x` с фиксами, при желании временно сузить до `>=4.0.0 <4.1.0` | Low |

Всё остальное — раздел манифеста, отсутствие шаблонного мусора, ассеты
лауничера, связка freezed/freezed_annotation/swagger_parser как таковая —
чисто.
