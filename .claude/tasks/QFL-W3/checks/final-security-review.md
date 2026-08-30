# Финальный security review перед PR — QFL-W3

Ветка: `feature/QFL-W3-flutter-skeleton`
База сравнения: `874c8c3` → HEAD `6d2dc9f`
Объём дифа: 281 файл, +33853 / −144 (в основном сгенерированный каркас Flutter, тесты, ARB и бинарные ассеты)
Дата: 2026-08-30
Методология: скилл `security-review` — поиск реально эксплуатируемых уязвимостей в дифе ветки, с адверсариальной перепроверкой каждой находки и отбрасыванием тех, для которых нет конкретного сценария эксплуатации.

## Результат

**Находок нет.** Ни HIGH, ни MEDIUM. Уязвимостей, внесённых этой веткой, не обнаружено.

Один кандидат был найден на первом проходе и отброшен на адверсариальной перепроверке (детали — в разделе «Отброшенные кандидаты»).

---

## Отброшенные кандидаты

### Отсутствие allowlist схем URL на клиенте — `mobile/lib/core/widgets/external_link_button.dart:54-56`

Вердикт: **false positive**, уверенность 2/10. В отчёт не включается.

Код действительно не проверяет схему:

```dart
final uri = Uri.tryParse(url);
final opened = uri != null &&
    await launchUrl(uri, mode: LaunchMode.externalApplication);
```

Почему это не уязвимость:

- Единственный путь записи `ticket_url` / `protocol_url` в БД — `backend/apps/ingest/mappers.py:213-214`, где оба поля проходят через `safe_url()` (там же, строки 49-59). Функция fails closed: всё, чья схема после `urlparse().scheme.lower()` не входит в `("http", "https")`, превращается в `""`. Обходные формы (ведущие пробелы и управляющие символы) `urlparse` классифицирует как path с пустой схемой — тоже `""`.
- Это **пре-существующий** код: `backend/apps/ingest/mappers.py` в дифе ветки отсутствует, санитайзер не ослаблялся.
- API только на чтение (`MatchViewSet(viewsets.ReadOnlyModelViewSet[Match])`, `backend/apps/matches/views.py:44`) — эндпоинта записи, через который атакующий подставил бы схему, нет.
- В `mobile/` нет ни одного WebView, так что `javascript:` негде исполниться даже гипотетически — URL уходит системному обработчику.
- Остаточный риск (`URLField` не валидируется без `full_clean()`, будущий путь записи в обход `safe_url`) требует гипотетического изменения кода в будущем. Это hardening для бэклога, а не находка ревью.

Опционально, как defense-in-depth (не блокер PR): продублировать правило бэкенда двумя строками в `_open` — принимать только `http`/`https`.

---

## Что проверено

### Бэкенд

| Область | Вывод |
|---|---|
| `backend/config/middleware.py` — новый `DevCorsMiddleware` | Origin сверяется с явным списком `settings.DEV_CORS_ORIGINS`. Нет `*`, нет отражения произвольного Origin, нет `Access-Control-Allow-Credentials`. `Vary: Origin` дописывается через patch, а не перетирается. Подключён только в `settings/dev.py`; `settings/prod.py` не тронут и middleware не включает. `backend/tests/test_dev_access.py` закрепляет и allowlist, и отсутствие middleware в prod. |
| `ALLOWED_HOSTS` | `10.0.2.2` (loopback-алиас эмулятора Android) добавлен только в **dev**-дефолт (`settings/dev.py`). `prod.py` наследует `base.py` без изменений. Prod-хардненинг (`SECURE_SSL_REDIRECT`, HSTS, secure cookies, `DEBUG = False`) не ослаблен. |
| `backend/config/pagination.py` | `NullAwareSchemaMixin` правит только dict OpenAPI-схемы для `next`/`previous`. На запросы и сортировку не влияет. |
| Сериализаторы `catalog` / `matches` / `standings` | Везде явные кортежи `fields`. `external_ids` наружу не отдаётся — подтверждено отсутствием в `docs/openapi.yaml`. `PlayerWithSeasonStatsSerializer` и `PlayerShortSerializer` добавляют только публичные справочные данные. Утечки лишних полей моделей нет. |
| `backend/apps/matches/services.py:44` | `match_participants` — параметризованный ORM-запрос через `Q()`. Raw SQL нет, SQL-инъекции нет. |
| `backend/apps/catalog/countries.py` | `localized_country_name` индексирует статический словарь по приведённому к верхнему регистру ISO-коду, с безопасным фолбэком. |

### Мобильный клиент

| Область | Вывод |
|---|---|
| `mobile/lib/core/api/**` | Базовый адрес — из compile-time `String.fromEnvironment` (не runtime и не remote). Единственный добавляемый заголовок — `Accept-Language` из закрытого enum `AppLanguage`, инъекция заголовков невозможна. Auth-заголовков и токенов нет. |
| `mobile/lib/core/cache/**` | В drift-БД кладётся только `(key, JSON-тело, fetchedAt)` для публичных справочных эндпоинтов. Ни учёток, ни PII. Нечитаемые строки удаляются, а не используются. Ключ включает код языка — путаницы между локалями нет. |
| `mobile/lib/features/catalog/widgets/club_logo.dart` | `WebHtmlElementStrategy.prefer` рисует platform view `<img src=…>`. `src` не является XSS-синком (`javascript:` в `img/src` не исполняется, `data:text/html` в контексте изображения не скриптует), а `logo_url` и так отфильтрован `safe_url` на бэкенде. DOM-инъекции нет. |
| `mobile/lib/core/theme/hex_color.dart` | Строгая проверка длины + парсинг по основанию 16 с `null` при неудаче — удалённые строки цвета не вырываются наружу. |
| `mobile/lib/core/router/**` | Все параметры маршрутов через `int.tryParse(...) ?? 0`. Deep-link intent-фильтров и URL-схем ни на Android, ни на iOS не зарегистрировано, снаружи маршруты недостижимы. |
| `mobile/lib/core/settings/settings_store.dart` | Хранит только код языка и bool; неизвестные коды отвергаются, а не приводятся к дефолту молча. |

### Платформа и сборка

| Область | Вывод |
|---|---|
| `mobile/android/app/src/main/AndroidManifest.xml` | Штатный шаблон Flutter. Нет `usesCleartextTraffic`, нет переопределения `networkSecurityConfig`, нет дополнительных exported-компонентов (только стандартная LAUNCHER-активность), нет deep links. |
| `mobile/ios/Runner/Info.plist` | Нет исключений `NSAppTransportSecurity`, нет `CFBundleURLTypes`. |
| `http://localhost:8000` в `app_config.dart` | Дефолт `--dart-define` для разработки; в release-сборке блокируется платформенными дефолтами (ATS / cleartext-политика). |
| `mobile/web/index.html`, `manifest.json` | Немодифицированные шаблоны Flutter. |
| `mobile/web/drift_worker.js` | Настоящий артефакт dart2js. Единственный сетевой вызов — same-origin относительный `fetch` за `sqlite3.wasm`. Внешних хостов, `eval` и beacon-ов нет. |
| `mobile/tool/normalize_openapi.dart` | Читает и пишет локальные YAML-пути из argv. Ни shell-вызовов, ни сети, ни десериализации недоверенного ввода. |
| `.github/workflows/mobile.yml` | Триггер `pull_request` (не `pull_request_target`), секреты не используются, в логи ничего чувствительного не печатается. |
| `Makefile` | Изменения — расширенный класс символов в `grep` для `help` и новые цели `gen-api-only` / `gen-l10n`. Пользовательский ввод в shell не попадает. |

### Секреты

`git ls-files` не содержит `.env`, `google-services.json`, `GoogleService-Info.plist`, keystore-ов и ключевого материала — только `.env.example`. Сплошной grep дифа по API-ключам, токенам, паролям и приватным хостам/адресам не дал ничего: единственные совпадения — `10.0.2.2` (документированный loopback-алиас эмулятора Android) и публичные URL `kffleague.kz` / `ticketon.kz` в фикстурах.

---

## Ограничения проверки

- Ревью статическое, по дифу; runtime-эксплуатация не выполнялась.
- Аутентификации на этой неделе нет по замыслу (аккаунты — неделя 5), поэтому класс находок «обход авторизации» к этому дифу неприменим.
- Уязвимости сторонних библиотек из области ревью исключены — они ведутся отдельным процессом (`deps-audit`).
