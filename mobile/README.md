# mobile — Flutter-приложение QFL

Стек по ТЗ §6.1: Dio + Retrofit с клиентом, **сгенерированным из OpenAPI**,
`freezed` + `json_serializable`. С этапов 3–7 добавятся Riverpod, Drift
(офлайн-кеш), `go_router` (диплинки), ARB-локализация kk/ru/en; `firebase_messaging`
— неделя 7.

## Требования

Flutter 3.47.2 (`brew install --cask flutter`). Xcode и Android SDK нужны только
для сборок на симуляторе и эмуляторе (этап 8) — для разработки, тестов и
`flutter build web` хватает одного Flutter SDK.

## Команды

```bash
flutter pub get
dart run build_runner build   # .g.dart / .freezed.dart, в git не коммитятся
flutter analyze               # very_good_analysis, держим на нуле
flutter test                  # тесты с тегом live пропускаются
flutter run -d chrome --dart-define=QFL_API_BASE_URL=http://localhost:8000
```

Тесты против живого бэкенда (нужен `make up` в корне репозитория):

```bash
flutter test --run-skipped -t live
```

## Клиент API не пишется руками

`lib/api/` целиком генерируется из `docs/openapi.yaml` командой `make gen-api`
в корне репозитория: она выгружает схему из сериализаторов, прогоняет её через
`tool/normalize_openapi.dart` и запускает `swagger_parser` + `build_runner`.

Правило CLAUDE.md: изменил сериализатор — перегенерировал клиент **в том же PR**.
За этим следит CI (`.github/workflows/mobile.yml`): он перегенерирует клиент и
падает, если получился непустой диф.

Зачем нужен `tool/normalize_openapi.dart` — объяснено в шапке самого файла.

## Адрес бэкенда

`--dart-define=QFL_API_BASE_URL=...`, по умолчанию `http://localhost:8000`
(web и iOS-симулятор). Android-эмулятор видит хост-машину по другому адресу:

```bash
flutter run -d emulator-5554 --dart-define=QFL_API_BASE_URL=http://10.0.2.2:8000
```

## Мониторинг аварий (Sentry)

`--dart-define=SENTRY_DSN=...` и `--dart-define=SENTRY_ENVIRONMENT=...`
(по умолчанию `local`). Без DSN Sentry не поднимается вовсе, и приложение
просто стартует — так же тихо, как это делает бэкенд (`backend/config/sentry.py`).

Что вырезается из события перед отправкой — телефон, одноразовый код входа,
токены — задаёт `lib/core/monitoring/sentry_scrub.dart`, и набор правил там тот
же, что на бэкенде: тест сверяет их со списком в `config/sentry.py`, потому что
общего места у Python и Dart нет, а разойтись они могут только молча. Снимок
экрана к событиям не прикладывается сознательно: авария на шаге ввода кода
приложила бы картинку с номером телефона и кодом, и никакая чистка полей её бы
не поймала.

## Ссылка-приглашение в мини-лигу

`--dart-define=QFL_INVITE_LINK_BASE=...`, по умолчанию `qfl://leagues/join/`.
Начало ссылки задаётся сборкой, а не приходит с сервера: хост зашит в
`intent-filter` (Android) и `CFBundleURLTypes` (iOS), сервер сменить его не может,
и присланный сервером другой хост дал бы ссылку, которая молча не открывает
приложение.

Своя схема, а не App Links на `https`, потому что верификацию сегодня закончить
нечем: домена у проекта нет, `assetlinks.json` требует SHA-256 релизного ключа
(релиз пока подписывается отладочным — TODO в `android/app/build.gradle.kts`), а
iOS нужен Apple Team ID. Когда домен появится (лендинг недели 7), меняется этот
флаг и добавляются `intent-filter` с `autoVerify` и `apple-app-site-association`
— разбор ссылки в приложении не меняется, он читает путь, а не схему.

Цена решения: `qfl://` не кликается в мессенджерах, поэтому кнопка в строке лиги
копирует приглашение текстом (подпись + код + ссылка), а системный лист шеринга
приходит на неделе 7 вместе с доменом и картинкой.

Проверка на устройстве (web-сборкой диплинки не проверяются):

```bash
# Android
adb shell am start -a android.intent.action.VIEW -d "qfl://leagues/join/ABCD2345"
# iOS-симулятор
xcrun simctl openurl booted "qfl://leagues/join/ABCD2345"
```

## Что впереди

Проверка рендера казахских глифов (ә, ғ, қ, ң, ө, ұ, ү, һ, і) на iOS и Android —
системный шрифт может их не покрыть, шрифт подключается явно (этап 3, проверка на
устройствах — этап 8).
