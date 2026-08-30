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

## Что впереди

Проверка рендера казахских глифов (ә, ғ, қ, ң, ө, ұ, ү, һ, і) на iOS и Android —
системный шрифт может их не покрыть, шрифт подключается явно (этап 3, проверка на
устройствах — этап 8).
