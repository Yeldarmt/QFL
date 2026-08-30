# Deps audit — QFL-W3, финал перед PR

База сравнения: `874c8c3` .. HEAD `6d2dc9f` (вся неделя, этапы 1–8).
Область по SKILL: манифесты + новые бинарники. Изменено: `mobile/pubspec.yaml` (+`.lock`),
`mobile/assets/fonts/*`, `mobile/web/*`. `backend/requirements/*.txt` — **diff пустой**,
неделя ничего не добавила на бэкенд (проверено `git diff 874c8c3 6d2dc9f -- backend/requirements/`).

Этот отчёт агрегирует уже проведённые поэтапные аудиты (`stage-2/3/4/7-deps-audit.md`) и
перепроверяет их выводы на HEAD, а не полагается на память: где вывод устарел (пофикшено
частично или версия на pub.dev успела уйти дальше) — это отмечено отдельно.

## Полный список новых зависимостей mobile/pubspec.yaml (21 прямых)

`dependencies` (12, включая SDK-пакет): `dio ^5.11.0`, `drift ^2.34.3`, `drift_flutter
^0.3.1`, `flutter_localizations` (sdk), `flutter_riverpod ^3.0.0`, `freezed_annotation
^3.1.0`, `go_router ^18.0.0`, `intl ^0.20.3`, `json_annotation ^4.12.0`, `retrofit
^4.10.0`, `shared_preferences ^2.5.5`, `url_launcher ^6.3.2`.
`dev_dependencies` (9): `build_runner ^2.16.0`, `drift_dev ^2.34.5`, `freezed ^4.0.0`,
`json_serializable ^6.14.1`, `retrofit_generator ^10.2.9`, `swagger_parser ^1.44.1`,
`very_good_analysis ^10.3.0`, `yaml ^3.1.3`, `yaml_edit ^2.2.4`.

Первый Flutter-модуль монорепо — эквивалента ни одному пакету в `backend/`/`landing/`
нет by design (другая экосистема), второго pub-воркспейса и каталога версий в репо нет
(подтверждено этапом 4 и 7: `melos.yaml`/`pubspec_overrides.yaml` отсутствуют), поэтому
разъехавшихся версий одного пакета между приложениями монорепо возникнуть не может.

## Импорт / раздел манифеста — перепроверено на HEAD

Прямой grep `package:<name>` по `mobile/lib/`, плюс проверка непрямых подключений:

| Пакет | Файлов в `lib/` | Раздел | Подключение |
|---|---|---|---|
| `dio` | 6 | main | прямой импорт (HTTP-слой сгенерированного клиента) |
| `drift` / `drift_flutter` | 1 / 1 | main | `core/cache/cache_database.dart` — `CacheDatabase`, `openCacheDatabase()` |
| `flutter_localizations` | 1 | main (sdk) | `lib/l10n/app_l10n.dart:5`, делегаты Material/Cupertino |
| `flutter_riverpod` | 24 | main | `main.dart`, все `core/*` и `features/*` |
| `freezed_annotation` | 24 | main | все модели `lib/api/models/*.dart` |
| `go_router` | 11 | main | `core/router/app_router.dart`, `app_shell.dart`, навигация |
| `intl` | 6 | main | сгенерированный `AppL10n`, форматирование дат |
| `json_annotation` | 0 напрямую | main | **не мёртвая зависимость** — `freezed_annotation-3.1.0/lib/freezed_annotation.dart:5` реэкспортирует `package:json_annotation/json_annotation.dart` целиком, а `@JsonKey(name: 'min_app_version')` и еще 33 использования в `lib/api/models/*.dart` (например `config.dart:16`) реально приходят из этого экспорта; `json_serializable` требует пакет в `dependencies` потребителя — стандартная конвенция экосистемы |
| `retrofit` | 1 | main | `lib/api/clients/v1_client.dart:6` |
| `shared_preferences` | 2 | main | `main.dart`, `core/settings/settings_store.dart` |
| `url_launcher` | 1 | main | `core/widgets/external_link_button.dart:4`, единственный call site `launchUrl` |
| `build_runner`/`drift_dev`/`freezed`/`json_serializable`/`retrofit_generator`/`swagger_parser` | 0 (генераторы) | dev | CLI-пайплайн `make gen-api` → `Makefile:72-75` (`normalize_openapi` → `swagger_parser` → `build_runner build`); сгенерированные `20×.g.dart` + `18×.freezed.dart` реально лежат в `lib/api/**` — не мёртвый дев-инструмент |
| `very_good_analysis` | 0 (линтер) | dev | `analysis_options.yaml:2` — `include: package:very_good_analysis/analysis_options.yaml` |
| `yaml`/`yaml_edit` | 0 в lib/ | dev | `tool/normalize_openapi.dart:26-27` — только build-time скрипт, в рантайм не попадает |

Раздел манифеста верный на 100% пунктов: ничего build/lint-only в `dependencies`, ничего
рантаймового в `dev_dependencies`.

## Свежесть релизов (правило репозитория для Flutter-пакетов) — снято повторно сейчас

Сверка с `pub.dev/api/packages/<name>` (это отдельное свежее снятие, не переиспользование
чисел из поэтапных отчётов):

| Пакет | Залочено | pub.dev latest | Статус |
|---|---|---|---|
| dio | 5.11.0 | 5.11.0 | последняя |
| freezed_annotation | 3.1.0 | 3.1.0 | последняя |
| retrofit | 4.10.0 | 4.10.0 | последняя |
| json_annotation | 4.12.0 | 4.12.0 | последняя |
| build_runner | 2.16.0 | 2.16.0 | последняя |
| json_serializable | 6.14.1 | 6.14.1 | последняя |
| retrofit_generator | 10.2.9 | 10.2.9 | последняя |
| swagger_parser | 1.44.1 | 1.44.1 | последняя |
| very_good_analysis | 10.3.0 | 10.3.0 | последняя |
| drift / drift_flutter / drift_dev | 2.34.3 / 0.3.1 / 2.34.5 | те же | последние |
| flutter_riverpod | 3.4.2 | 3.4.2 | последняя |
| go_router | 18.0.0 | 18.0.0 | последняя |
| shared_preferences | 2.5.5 | 2.5.5 | последняя |
| intl | 0.20.3 | 0.20.3 | последняя (транзитивно от SDK) |
| url_launcher | 6.3.2 | 6.3.2 | последняя (13.5 мес. без релиза — зрелый flutter.dev-пакет, не заброшенность) |
| **yaml** | **3.1.3** | **3.1.4** | отстаёт на один патч (dev-only, `tool/normalize_openapi.dart`) |
| **freezed** | **4.0.0** | **4.0.1** (опубликован 16 ч назад, 2026-08-29) | отстаёт на один патч, dev-only (codegen) |

Только 2 пакета из 21 не на самой свежей версии, оба — dev-инструменты, не рантайм.
Проверил changelog `freezed 4.0.1`: «убраны лишние `@override`, поддержка analyzer 14.0.0»
— не багфикс, влияющий на уже сгенерированный код этой недели (`4.0.0` уже нёс breaking
и его фиксы за собой, `4.0.1` — чистка, не критично). Риск, отмеченный в
`stage-2-deps-audit.md` («первая неделя major-версии — окно патчей вдогонку»),
подтвердился фактом, но не вызвал проблему.

## Ассеты недели

**Шрифт `mobile/assets/fonts/Inter-Variable.ttf`** — 876 576 Б (совпадает с заявленными
876 КБ), лицензия `OFL.txt` рядом (4 377 Б, SIL OFL 1.1, «The Inter Project Authors» —
подтверждено происхождение google/fonts). Ссылается `pubspec.yaml` → `fonts: family:
Inter`, используется `core/theme/app_typography.dart:12` (`AppTypography.fontFamily`) во
всех текстовых стилях темы. Один variable-файл вместо 4 статических начертаний
(~2.5 МБ) — обоснованная экономия, покрытие казахских глифов (ә ғ қ ң ө ұ ү һ і)
зарегрессено тестом `test/core/theme/app_font_test.dart`. Не находка.

**`mobile/web/sqlite3.wasm`** (748 424 Б) и **`mobile/web/drift_worker.js`** (354 758 Б)
— байт-в-байт совпадают с официальным релизом `drift-2.34.3` (та же версия, что в
`pubspec.lock`), не рассинхронизированы. Ссылка есть — `openCacheDatabase()` в
`core/cache/cache_database.dart` (`DriftWebOptions(sqlite3Wasm: ..., driftWorker: ...)`).
В `pubspec.yaml` нет `assets:`, включающего `web/**` — в Android/iOS-бандл эти 1.08 МБ
попасть не могут, это web-only. Не находка.

## Вес рантайм-бандла — по неделе

- Web `main.dart.js`: этап 2 (первый замер) → этап 8, суммарно `stage-3/4/6/7-metrics.md`
  показывают рост от `flutter_localizations`+`go_router`+`flutter_riverpod`+`shared_preferences`
  (этап 3, +1.13 МБ), `drift` (этап 4, +296 954 Б / +11.0%), экранов/ARB (этапы 5–7,
  +75 563 Б на этапе 7 от `url_launcher`+экрана матча, где сам пакет почти не весит).
- Android release APK (`stage-8-metrics.md`, 2026-08-30): `arm64-v8a` 20.9 МБ — цифра
  для стора; универсальная сборка 59.2 МБ — сумма трёх ABI, не то, что скачивает
  пользователь. Вес приложения без движка Flutter невелик: шрифт 876 КБ + Dart-код
  экранов недели, основную массу даёт рантайм Flutter/ICU, не зависимости недели.
- Транзитивный хвост в `pubspec.lock`: `sqlite3_flutter_libs`/`sqlcipher_flutter_libs`
  `+eol`-заглушки (этап 4, info, не рантайм-нагрузка), 6 федеративных платформ
  `url_launcher_*` (этап 7, `linux`/`macos`/`windows` не входят в сборку проекта).

## Живые находки (на HEAD, не по памяти поэтапных отчётов)

**1. Тестовые фикстуры частично всё ещё содержат реальный контент с kffleague.kz — Medium.**
`stage-2-deps-audit.md` флагнул это Medium ещё на этапе 2. Перепроверил на HEAD:
- `logo_url` — **исправлено**: `mobile/test/fixtures/{matches_first_page,matches_last_page}.json`
  теперь используют `https://example.invalid/team-logos/placeholder.png` вместо
  прямых ссылок на `kffleague.kz`.
- Названия клубов и турнира — **не исправлено**: те же файлы плюс
  `mobile/test/fixtures/config.json` по-прежнему несут реальные названия на трёх
  языках («Оқжетпес»/«Окжетпес»/«Okzhetpes», «Елімай», «Алтай Өскемен», турнир
  «Қазақстан Премьер-Лигасы»/«Kazakhstan Premier League»).
CLAUDE.md §11 дословно запрещает класть в репозиторий «тексты… с внешних сайтов»,
не только логотипы и фото — правило не разделяет их по важности. Форма JSON
(пагинация, nullable-поля, языковые варианты, крайние случаи), которую тесты реально
проверяют, не зависит от того, что имя клуба настоящее — синтетика («Клуб А»/«Club A»
на трёх языках) закрывает тот же тест-кейс.
Отдельно: `mobile/test/features/matches/match_screen_test.dart:252` использует
`protocolUrl: 'https://kffleague.kz/protocol.pdf'` — это просто строка-домен в
проверке `url_launcher`, не текст с сайта; риска ниже, отдельно не считаю находкой.

**2. `freezed` dev-зависимость на один патч позади (4.0.0 → 4.0.1) — Info.**
Не блокер (dev-only codegen, changelog не критичный), но раз PR открывается сейчас —
дешёво прогнать `flutter pub upgrade` (или хотя бы `dart pub outdated`) и
перегенерировать `.g.dart`/`.freezed.dart`, чтобы за это не приходилось возвращаться
отдельным PR.

**3. `yaml` dev-зависимость на один патч позади (3.1.3 → 3.1.4) — Info.**
Тот же комментарий: dev-only (`tool/normalize_openapi.dart`), можно поднять вместе с
`freezed` одним `pub upgrade`, не блокирует.

## Перенесённые из поэтапных аудитов пункты без изменений (не переоткрываю, статус тот же)

- `sqlite3_flutter_libs`/`sqlcipher_flutter_libs` `+eol` в `pubspec.lock` — info,
  ожидаемый транзитивный хвост `sqlite3` 3.x, действий не требует (этап 4).
- `url_launcher` без `<queries>` в `AndroidManifest.xml` — не нужен для текущего кода
  (прямой `launchUrl`, без `canLaunchUrl`), задел на будущее, не блокер (этап 7).

## Итог

Добавлено зависимостей за всю неделю: **21 прямых** (12 dependencies + 9 dev_dependencies)
+ 1 шрифт + 2 web-ассета drift. Оправданы: **21 из 21** — каждая либо прямо импортируется
и используется, либо (генераторы/линтер/build-скрипты) подключена конфигом/CLI и не
мертва; раздел манифеста верный везде; эквивалентов в репозитории нет ни одному (первый
Flutter-модуль). Версии — 19 из 21 на самой свежей опубликованной, 2 (`freezed`, `yaml`,
обе dev-only) на один патч позади без функционального риска. Дельта веса измерена
поэтапно: web `main.dart.js` выросло суммарно на весь стек зависимостей недели
(детали — `stage-3/4/7-metrics.md`), Android release APK на конец недели — 20.9 МБ по
ABI (`stage-8-metrics.md`). Backend за неделю зависимостей не добавил.

| # | Пакет / ассет | Что не так | Чем заменить / куда перенести | Severity |
|---|---|---|---|---|
| 1 | `mobile/test/fixtures/{config,matches_first_page,matches_last_page}.json` | Реальные названия клубов («Оқжетпес», «Елімай», «Алтай Өскемен») и турнира («Қазақстан Премьер-Лигасы») с kffleague.kz всё ещё в репозитории — нарушение §11 CLAUDE.md; `logo_url` уже заменён на `example.invalid`, названия — нет | Заменить на синтетические названия («Клуб А»/«Club A» и т.п.) на всех трёх языках, сохранив структуру полей и проверяемые edge-case'ы | Medium |
| 2 | `freezed` (dev) | Залочен на 4.0.0, на pub.dev уже 4.0.1 (патч, вышел за время работы над задачей) | `flutter pub upgrade freezed` + перегенерировать `.g.dart`/`.freezed.dart` заодно с `make gen-api-only` | Info |
| 3 | `yaml` (dev) | Залочен на 3.1.3, на pub.dev уже 3.1.4 | `flutter pub upgrade yaml`, dev-only, риска нет | Info |

Остальное — раздел манифеста, импорты, эквиваленты, лицензия шрифта, ссылки на
web-ассеты drift, EOL-заглушки sqlite, `url_launcher`-платформенные требования — чисто.
