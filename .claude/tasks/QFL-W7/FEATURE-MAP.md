# Feature map: пуши, шеринг, лендинг (QFL-W7)

Дата: 2026-09-03  Репо: монорепо QPL — `backend/`, `mobile/`, `landing/` (все три контекста из секции Platforms `pipeline.config.md`)
Периметр недели (ТЗ §10, строки 426–431): FCM + топики + пуши дедлайна и очков + диплинки из пуша · шеринг картинкой в TG/WhatsApp · Nuxt-лендинг на трёх языках · Firebase Analytics, Sentry, force-update через `/config/`.
DoD: пуш о дедлайне приходит вовремя и открывает экран команды **из закрытого приложения**; лендинг Lighthouse > 90.

## Как работает сейчас (главное в пяти предложениях)

Ни одна из четырёх фич недели не реализована ни в одном контексте: пуши не отправляются и не принимаются, шеринг ограничен буфером обмена, лендинг — нетронутый стартер Nuxt, аналитики нет, Sentry не инициализирован. При этом **швы под все четыре подготовлены предыдущими неделями осознанно и задокументированы в коде**: модель `Device` с тумблерами категорий и тихими часами лежит пустой с W2, разбор диплинка `deepLinkLocation` написан «на неделю 7» и новых случаев не потребует, `RoundRecalculation.changed` возвращает наружу дельты очков специально под корректирующий пуш, `/config/` уже отдаёт `min_app_version`, а `sentry-sdk` и `SENTRY_DSN` уже в зависимостях и `.env.example`. Инфраструктура доставки алертов в Telegram (`ingest/alerts.py`) — работающий образец «внешний канал без зависимости, на `httpx`», и та же логика применима к FCM HTTP v1. Расписание Celery живёт в БД (`django-celery-beat`) и заводится идемпотентными management-командами — `send_deadline_reminders` из §6.4 в нём отсутствует, это единственная задача расписания ТЗ, которой ещё нет. Лендинг существует как каталог с `nuxt`, `vue`, `vue-router` и одним `app.vue` с `<NuxtWelcome />` — ни страниц, ни i18n, ни статической генерации, ни Cloudflare-конфига.

## Точки входа

| Контекст | Роут/экран/задача | Файлы | Состояние |
|---|---|---|---|
| backend | `GET /api/v1/config/` — `min_app_version`, `club_logos_enabled`, языки, зоны | `backend/config/api_views.py:22-71`, `backend/config/api_urls.py:19` | **есть**, force-update-поле отдаётся, потребителя нет |
| backend | регистрации устройства (`/devices/`) — эндпоинта **нет** | — (модель `backend/apps/devices/models.py`) | **нет**: у `devices` только `models.py` + `apps.py`, ни `serializers.py`, ни `views.py`, ни `urls.py`, ни `tests/` |
| backend | `send_deadline_reminders` (§6.4, ежечасно) | — | **нет** |
| backend | пуш об очках / корректирующий пуш при VAR-отмене | шов: `backend/apps/fantasy/recalculation.py:62-77`, `:114-122` | **нет**, дельты уже возвращаются |
| backend | пуш «гол любимого клуба», «старт/конец матча», «объявлены составы» (§2.4) | шов: `backend/apps/ingest/mappers.py:371` | **нет**, признак «событие создано» отбрасывается |
| backend | Sentry init | — (`sentry-sdk==2.*` в `backend/requirements/base.txt:18`, `SENTRY_DSN=` в `.env.example`) | **нет**: `sentry_sdk.init` не вызывается нигде; упоминания Sentry в коде — только комментарии (`config/exceptions.py:22,103`, `apps/accounts/apple.py:135`) |
| mobile | приём пуша, `firebase_messaging`, топики, диплинк из пуша | — | **нет**: ни `firebase_core`, ни `firebase_messaging`, ни `firebase_analytics` в `mobile/pubspec.yaml`; `google-services.json`/`GoogleService-Info.plist` в `.gitignore:4-5` (файлов нет) |
| mobile | настройки пушей (категории, тихие часы) в профиле | `mobile/lib/features/profile/profile_screen.dart:33-57` — язык, аккаунт, проба глифов, строка конфига | **нет** |
| mobile | экран/баннер force-update по `min_app_version` | модель приезжает: `mobile/lib/api/models/config.dart:16-17` | **нет**: `minAppVersion` в `lib/` не читает никто (единственные вхождения — сгенерированный клиент) |
| mobile | шеринг состава/результата картинкой | `mobile/lib/features/leagues/widgets/league_card.dart:121-133` (две `IconButton`), `_copy` `:138-146`, `_copyInvite` `:157-166` | **частично**: буфер обмена, `Icons.link` вместо иконки шеринга — намеренно, см. докстроку `:148-156` |
| mobile | аналитика (14 событий §9) | — | **нет**: ни одного вызова аналитики в `mobile/lib/` |
| landing | `/` | `landing/app.vue` — `<NuxtRouteAnnouncer />` + `<NuxtWelcome />` | **стартер**: ни `pages/`, ни `components/`, ни `locales/` |
| landing | правила / политика / три языка / ссылки на сторы | — | **нет** |

## Архитектура данных

**Backend.**
- `Device` (`backend/apps/devices/models.py:13-47`) — `user` **nullable** намеренно (справочная часть без аккаунта, §4.5), `push_token` unique `:25`, `platform` ios/android `:27`, `app_version` `:28`, `language` (kk/ru/en, дефолт kk) `:29`, `timezone` (дефолт `Asia/Almaty`) `:31`, `quiet_hours_start/end` `:32-33`, `push_settings: JSONField` «ключ категории → включена ли» `:35`, `is_active` `:36`, `last_seen_at` `:37`, `external_ids` + GIN-индекс от `ExternalIdsModel`, индекс `(user, is_active)` `:43`. Миграция `0001_initial` применена, писателей ноль (подтверждено `QFL-W2/checks/final-dead-code.md:84`).
- Расписание: `django_celery_beat` (`config/settings/base.py:44`), `DatabaseScheduler` в контейнере `beat` (`docker-compose.yml:59`), заводится идемпотентно — `apps/ingest/management/commands/setup_ingest_schedule.py:24-28` (5 задач) и `apps/fantasy/management/commands/setup_fantasy_schedule.py:27-40` (`lock_fantasy_round` 1 мин, `recalculate_active_rounds` 5 мин). `make schedule` = только ingest; у fantasy make-цели нет.
- Задачи фэнтези: `apps/fantasy/tasks.py` — `recalculate_round_points` `:24`, `recalculate_active_rounds_task` `:52`, `lock_fantasy_round` `:69`. **Тонкий слой над сервисами по конвенции** — логика в `recalculation.py`/`schedule.py`, и пуш обязан лечь так же.
- Шов под пуш об очках: `RoundRecalculation.changed: dict[team_id, delta]` (`apps/fantasy/recalculation.py:62-77`), заполняется `:114-122`; докстрока прямо говорит «чтобы корректирующий пуш неделя 7 подключила к готовому результату, а не вычисляла разницу второй раз».
- Дедлайны: `FantasyRound.deadline_at` + `status` (`apps/fantasy/models.py:130-131`), статусы `UPCOMING/…`; заморозка — `apps/fantasy/schedule.py:126 lock_due_rounds`. Пуши «за 24 ч и за 1 ч» опираются на те же поля.
- Алерты как образец внешнего канала: `apps/ingest/alerts.py:33 send_alert` — `httpx.post` на Telegram API, таймаут 10 с, токен из настроек, **без библиотеки** (§11), ошибка доставки не роняет задачу, токен никогда не попадает в лог (`:60-68`). Настройки `TELEGRAM_ALERT_BOT_TOKEN`/`CHAT_ID` читаются через `getattr(settings, …, "")`.
- Профиль/язык: `User.language` (`apps/accounts/models.py:29`), `MeSerializer` (`apps/accounts/serializers.py:61-71`) — `language` изменяем через `PATCH /me/`; локализация ответов по `Accept-Language`. Язык пуша, однако, ТЗ §3.1 требует брать с учётом склонений — источник языка для пуша есть и в `User.language`, и в `Device.language`, **какой из них главный — не решено**.
- Контракт: `docs/openapi.yaml` (26 путей, `/api/v1/…`), эндпоинтов `devices`/`push` в нём нет. CI держит два инварианта: схема ↔ сериализаторы (`.github/workflows/backend.yml`) и Dart-клиент ↔ схема (`.github/workflows/mobile.yml`).

**Mobile.**
- Конфиг: `configProvider` (`lib/core/config/config_provider.dart:17-20`) — cache-first, ключ кеша включает язык, **старт приложения этим запросом не гейтится** (`:22-27`). Force-update придётся строить поверх провайдера, который «может ещё не ответить» — и это уже описанное поведение, а не сюрприз.
- Сборочные константы: `AppConfig` (`lib/core/config/app_config.dart`) — `apiBaseUrl:12`, `inviteLinkBase:33` (дефолт `qfl://leagues/join/`), таймауты. Докстрока `:19-32` объясняет, почему база ссылки — сборочная константа, а не поле `/config/`: хост зашит в `intent-filter` и `CFBundleURLTypes`.
- Диплинки: `deepLinkLocation(Uri)` (`lib/core/deeplinks/deep_link.dart:33`) — приводит внешнюю ссылку к внутреннему пути, переносит query и fragment «потому что диплинки из пушей недели 7 понесут в них параметры» (`:50-53`). Подключён в `redirect` роутера (`lib/core/router/app_router.dart:44-47`), пустой путь → `AppRoutes.start` (`:57-60`), неизвестный адрес → `RouteNotFoundScreen` (`:65`).
- Роуты под диплинки уже есть: `teamPattern:/teams/:id`, `matchPattern:/matches/:id`, `playerPattern:/players/:id` (вне ветвей нижней навигации, `lib/core/router/app_routes.dart`), `fantasy`, `fantasyPoints`, `leagues/join/:code`. Нечисловой id не роняет роутер (`_idOf`, `app_router.dart:189-190`).
- Нативная регистрация схемы: Android `intent-filter` VIEW+DEFAULT, `scheme="qfl"`, **без BROWSABLE и без autoVerify** (`mobile/android/app/src/main/AndroidManifest.xml:64-68`; причины в комментарии `:35-63` — нет домена, нет релизного ключа); iOS `CFBundleURLTypes` со схемой `qfl` (`mobile/ios/Runner/Info.plist:35-47`). `launchMode="singleTop"` — обязателен для `onNewIntent`.
- Локальные настройки: `SettingsStore` (`lib/core/settings/settings_store.dart`) — только `settings.language` и `settings.language_prompt_seen`. Тумблеров пушей нет; хранилище для них — либо тут, либо на бэкенде в `Device.push_settings`.
- Точка инициализации: `main()` (`lib/main.dart:10-31`) — `SharedPreferences` и `TokenStore` читаются до первого кадра, оверрайды провайдеров в `ProviderScope`. `firebase_core` встанет сюда же; `QflApp` (`lib/app.dart`) держит `MaterialApp.router`, тёмная тема принудительно, локаль задаёт приложение, а не система.
- Зависимости (`mobile/pubspec.yaml`): dio, drift(+flutter), flutter_riverpod, flutter_secure_storage, go_router, intl, retrofit, shared_preferences, url_launcher. Firebase/share/screenshot — нет. Комментарии в pubspec ведут журнал «зачем каждая» — новые обязаны следовать формату и обосновать по §11.
- i18n: ARB `mobile/lib/l10n/arb/app_{kk,ru,en}.arb` (784/1537/784 строк), класс `AppL10n` генерируется и **не коммитится** (`git ls-files` даёт только `.arb`). Ключи шеринга уже есть: `leagueInviteCode`, `leagueCopyInvite`, `leagueInviteMessage(code, link)`, `leagueInviteCopied`.

**Landing.**
- `landing/package.json` — только `nuxt ^3.21.11`, `vue`, `vue-router`; скрипты `dev/build/generate/preview`. `landing/nuxt.config.ts` — три строки (`compatibilityDate`, `devtools`), **без `nitro.preset`, без `ssr`/`generate`-настроек, без i18n-модуля**. `landing/app.vue` — стартовый `<NuxtWelcome />`. `public/` — favicon + robots.txt. Отслеживается 11 файлов, `node_modules` установлены (445 пакетов).
- CI `.github/workflows/landing.yml` — `yarn install --immutable` + `yarn build` по путям `landing/**`. Ни линтера, ни type-check: `pipeline.config.md` помечает их `# TODO: подтвердить`, а `vue-tsc` предписано добавить **на W7**.
- `make landing-dev` → `cd landing && yarn dev` (порт 3000, `pipeline.config.md`: «поднимать только на W7»).

## Матрица контекстов

| Аспект | backend | mobile | landing |
|---|---|---|---|
| FCM | отправитель: нет (нет `firebase-admin`, нет service account, нет топиков) | приёмник: нет (нет `firebase_messaging`, нет `google-services.json`) | не участвует |
| Топики §6.4 (`team_13_goals`, `fantasy_deadline`, `series_1_points`) | имён нет в коде | подписки нет | — |
| Тихие часы | поля есть (`Device.quiet_hours_*`, `timezone`), логики нет | UI нет | — |
| Категории пушей §2.4 (6 тумблеров) | `Device.push_settings` пуст по смыслу | UI нет | — |
| Диплинк | payload пуша не формируется | **разбор готов**, роуты готовы, схема зарегистрирована; https-домена нет | будущий хост Universal/App Links |
| Шеринг | картинка не рендерится (и не должна: §11 запрещает ассеты в репо) | буфер обмена вместо листа шеринга; рендер картинки не начат | — |
| Аналитика §9 (14 событий) | — | нет | нет (Lighthouse-метрика отдельная) |
| Sentry | `sentry-sdk` в зависимостях, `init` нет, DSN пуст | нет пакета | нет |
| force-update | `min_app_version` отдаётся (`api_views.py:45`, настройка `base.py:217`) | поле приезжает, не читается | — |
| i18n | `name_kk/ru/en` + `Accept-Language` | ARB kk/ru/en, полный | **нет вовсе** — три языка с нуля |
| Дублирование между контекстами | правила начисления, валидация состава — только тут (§11) | тексты пушей могут разъехаться с ARB, если бэкенд шлёт готовый `title/body` | тексты лендинга — четвёртая копия продуктовых формулировок (правила фэнтези уже описаны в `docs/fantasy-rules.md`) |

## Швы, оставленные под эту неделю (проверено по коду, не по обещаниям)

1. `RoundRecalculation.changed` — `backend/apps/fantasy/recalculation.py:62-77`. Дельты очков по командам уже наружу; пуш подписывается, движок не правится (подтверждено `QFL-W4/PR.md:143`, `QFL-W5/STAGES.md:394`).
2. `deepLinkLocation` — `mobile/lib/core/deeplinks/deep_link.dart`. Докстрока: «Новый диплинк на неделе 7 не требует правок в этом файле вовсе — достаточно, чтобы роут существовал». Query/fragment уже переносятся.
3. `AppRoutes.team/match/player/fantasyPoints` — роуты заведены заранее именно под пуши; `dead-code`-чекеры W3/W6 их уже оправдывали этим (`QFL-W3/checks/stage-5-dead-code.md:38`).
4. `Device` — модель под токен, платформу, язык, таймзону, тихие часы и тумблеры готова; нужны только сериализатор, вьюха, `urls.py`, тесты и `make schema` + `make gen-api`.
5. `/config/` — готовое место и для `min_app_version`, и для будущих флагов пушей; клиент уже кеширует ответ и живёт на дефолтах до ответа.
6. `ingest/alerts.py` — образец внешнего HTTP-канала на `httpx` без библиотеки, с правилом «не логировать URL с токеном».
7. `sentry-sdk==2.*` + `SENTRY_DSN=` — зависимость и переменная на месте, остался `init` и решение про `traces_sample_rate`/PII.

## Зоны риска

- **R1. Признак «событие только что создано» отбрасывается.** `backend/apps/ingest/mappers.py:371` — `MatchEvent.objects.update_or_create(...)` без разбора кортежа; `apply_match_details` возвращает только `Match` (`:329`). Пуши «гол любимого клуба» и «старт/конец матча» (§2.4) без нового шва не сделать, а наивный «шлём на каждый проход» даст дубль каждые 30 секунд (`sync_live_matches`, `apps/ingest/tasks.py:197-228`). Идемпотентность доставки придётся вводить самим — в моделях её нет.
- **R2. Пуш о дедлайне и DoD «приходит вовремя».** `send_deadline_reminders` из §6.4 не существует; окно «за 24 ч и за 1 ч» при ежечасном проходе требует хранить факт отправки, иначе один и тот же пуш уйдёт несколько раз. Ни одной таблицы под «что уже отправлено» в БД нет.
- **R3. Тихие часы versus дедлайн.** §6.4 требует проверять тихие часы на бэкенде по таймзоне устройства, но пуш за 1 час до дедлайна по смыслу нельзя отложить. Правило приоритета не описано ни в ТЗ, ни в коде — вопрос заказчику.
- **R4. Топики против адресности.** §6.4 предписывает топики (`team_13_goals`, `fantasy_deadline`, `series_1_points`), но «очки МОИХ игроков» и корректирующий пуш по `changed` адресны по своей природе, а тихие часы и язык — свойства устройства, которых у топика нет. Противоречие ТЗ ↔ реальность: по CLAUDE.md — **остановиться и спросить заказчика**, а не изобретать обход.
- **R5. Диплинк из закрытого приложения на iOS.** У своей схемы `qfl://` iOS всегда показывает системный диалог «Открыть в приложении» (зафиксировано в `QFL-W6/PR.md`, п. 4 непроверенного). Пуш открывается иначе (нотификация → приложение), но DoD «открывает экран команды из закрытого приложения» проверяется на устройстве, а не в симуляторе: `simctl` не подаёт тапы. **Android — единственный контекст, где DoD закрывается синтетикой.**
- **R6. Домен как блокер трёх пунктов сразу.** Без домена нет `https`-диплинков (`autoVerify`, `assetlinks.json` требует SHA-256 релизного ключа, которого нет — TODO в `mobile/android/app/build.gradle.kts`), нет ссылки в шеринге, которая кликается в мессенджере (`league_card.dart:148-156` — именно поэтому шеринг сейчас буфер), и нет адреса лендинга. Лендинг недели 7 и есть источник этого домена — **порядок этапов внутри недели неслучаен: лендинг раньше шеринга и https-диплинков**.
- **R7. Картинка для шеринга и §11.** «Логотипы клубов, фото игроков и тексты с внешних сайтов в репозиторий не кладутся». Карточка состава картинкой либо рендерится из монограмм и силуэтов (уже есть `core/widgets/club_monogram.dart`, `club_logo.dart`), либо нарушает правило. Плюс `club_logos_enabled` (§5.2) может гасить логотипы — картинка обязана это уважать.
- **R8. Секреты.** `google-services.json` и `GoogleService-Info.plist` в `.gitignore:4-5` — значит CI (`mobile.yml`) собирает и анализирует без них: любой код, который падает без Firebase-конфига, ломает CI. Ключ SMS-провайдера и токен бота уже живут по этому правилу; service account FCM обязан лечь так же (`.env.example` + `# Заполняются позже`).
- **R9. Лендинг: три языка и Lighthouse > 90 при `NuxtWelcome`.** Стартера в CI хватает для `yarn build`, но ни линтера, ни `vue-tsc`, ни Lighthouse-проверки в CI нет; `pipeline.config.md` помечает `vue-tsc` как задачу W7. Плюс `design_source: none` — макетов лендинга нет вовсе, значит дизайн-чекеры (`figma-compare`) skip, и приёмка визуала — только user-review.
- **R10. Тексты лендинга — четвёртая копия продуктовых формулировок.** Правила фэнтези уже есть в `docs/fantasy-rules.md`, в ARB приложения и в админке (`ScoringRules`). Расхождение правил на лендинге и в приложении бьёт прямо в метрику доверия §1.3.
- **R11. Аналитика и `push_received`/`push_opened`.** Два из 14 событий §9 существуют только внутри пуш-слоя — то есть аналитика и пуши обязаны появиться вместе, а не последовательно; событие `invite_shared` завязано на шеринг.
- **R12. Размер сборки.** Firebase — самая тяжёлая зависимость, которую приложение получит. Базлайн для сравнения: `main.dart.js` 3 896 873 Б, APK arm64 23 375 947 Б (`QFL-W6/checks/final-metrics-guard.md:97`). Тот же отчёт прямо рекомендует W7 **вернуть замер на каждом этапе с новым экраном**, потому что у W6 не осталось чем разложить +21 % на составляющие.

## Кандидаты на переиспользование

**Backend.**
- `apps/ingest/alerts.py:33` — форма внешнего HTTP-вызова: `httpx`, таймаут константой, ошибка не роняет задачу, токен вне логов. FCM HTTP v1 пишется по этому образцу (нужен только OAuth-токен service account).
- `apps/fantasy/management/commands/setup_fantasy_schedule.py` — шаблон идемпотентной регистрации задачи в `django-celery-beat` с обоснованием частоты в докстроке; `send_deadline_reminders` добавляется туда же (и, скорее всего, `make schedule-fantasy`/расширение `make schedule`).
- `apps/fantasy/tasks.py` — форма «задача = найти + позвать сервис + рассказать»; логика пуша обязана лежать в `apps/devices/services/` или `apps/fantasy/services/`, не в `tasks.py` и не во вьюхе (§11).
- `RoundRecalculation.changed` — готовый вход корректирующего пуша, второй раз дельты считать нельзя.
- `config/api_views.py` — место для любых новых флагов (`push_*`, `share_*`), уже с кешем на клиенте.
- `apps/models_base.py::ExternalIdsModel/TimestampedModel` — база для любой новой модели (например, журнала отправленных пушей).

**Mobile.**
- `core/deeplinks/deep_link.dart` — единственный разбор ссылок; **второй парсер под пуш заводить нельзя**, это прямо запрещено докстрокой.
- `core/router/app_routes.dart` — адреса для payload пуша берутся отсюда, строками не пишутся.
- `core/config/app_config.dart` — форма сборочной константы через `--dart-define` (для `QFL_INVITE_LINK_BASE` с домена лендинга).
- `core/config/config_provider.dart` — cache-first-конфиг; force-update-гейт строится поверх `configProvider`, а не вторым запросом.
- `core/widgets/club_monogram.dart` + `club_logo.dart` + `core/theme/` — из чего рендерится картинка шеринга без ассетов в репо.
- `core/l10n/` (`app_language.dart`, `enum_labels.dart`, `error_labels.dart`, `rule_labels.dart`) и ARB — все строки пушей, шеринга и force-update идут только сюда (§11: ни одной пользовательской строки вне ARB).
- `features/fantasy/widgets/squad_field.dart` / `assembly_field.dart` / `round_summary.dart` — готовое визуальное представление состава и итога тура; картинка шеринга должна рендерить их, а не рисовать поле заново.
- `features/leagues/widgets/league_card.dart:157-166` — существующий текст приглашения (`leagueInviteMessage`); системный лист шеринга заменяет реализацию, но не текст и не ключи.
- `core/settings/settings_store.dart` — форма локальной настройки, если тумблеры пушей решат хранить на устройстве.

**Landing.**
- Переиспользовать нечего: контекст пустой. Источники содержания — `docs/fantasy-rules.md` (правила), ТЗ §2/§4 (описание), ARB приложения (терминология на трёх языках, чтобы формулировки не разъехались).

## Долги предыдущих недель, попадающие в периметр W7

Из `QFL-W6/PR.md` («принятые долги») и `QFL-W6/checks/final-ds-parity.md` — не входят в §10, но W6 явно адресовала их W7:
- `ClubLogo` не применён на трёх экранах W3 → рубильник `club_logos_enabled` (§5.2) там не действует. **Пересекается с картинкой шеринга** — она тоже обязана уважать флаг (`final-ds-parity.md:162` прямо говорит «W7 трогает логотипы»).
- Отсутствие `inputDecorationTheme` в теме — пять полей ввода мимо палитры §8; `final-ds-parity.md:511-515` рекомендует «до начала работ W7, отдельным PR».
- `AsyncView` (долг №1, 14 копий), `SheetHeader` (долг №3), `SingleFieldForm` (долг №2) — выносы в кит; `git mv` из `final-ds-parity.md:353` — «делать сейчас или первым шагом W7».
- Имя приложения «Qfl» вместо «QFL» — остаток шаблона; W7 идёт в сторы-адъяцентную область (пуши, аналитика), логично закрыть здесь.
- 429 `throttled` без кнопки повтора.
- Метка барьера модальных листов в казахской локали Flutter — дефект SDK, принят долгом (коммит `33dff62`).
- Процессный долг: вернуть замер размера сборки на этапах (`final-metrics-guard.md:64-75`).

## Открытые вопросы к заказчику (до kickoff первого этапа)

1. **Домен лендинга** — есть ли он, кто владелец. От него зависят https-диплинки, `assetlinks.json`, ссылка шеринга и адрес лендинга. Плюс релизный ключ подписи Android (сейчас релиз подписывается отладочным).
2. **Firebase-проект** — существует ли, кто владеет, откуда возьмётся service account для FCM HTTP v1 и `google-services.json`/`GoogleService-Info.plist` для сборок.
3. **Топики против адресных пушей** — как совместить §6.4 («через топики, а не адресно») с «очками моих игроков», корректирующим пушем по `changed`, тихими часами и языком устройства.
4. **Тихие часы против пуша за 1 час до дедлайна** — что главнее.
5. **Язык пуша** — `Device.language` или `User.language`; и кто отвечает за склонения («Кайраттың голы», §3.1) — бэкенд шлёт готовый текст или клиент собирает из ARB по коду события.
6. **Ссылки на сторы для лендинга** — приложение не публиковано (§10: публикация после договорённости с КФФ), значит кнопок сторов пока нет либо нужен заглушечный вариант.
7. **Скриншоты приложения на лендинге** (§6.1 упоминает их) — их надо чем-то снять и где-то хранить; §11 запрещает в репо только внешние ассеты, свои скриншоты формально можно, но вес и Lighthouse > 90 связаны напрямую.
8. **Юридический текст политики конфиденциальности** — §12 держит открытым вопрос «юрист по РК до публичного релиза»; ПДн граждан РК и локализация данных — не тот текст, который пишет агент.
