# QFL-W9 — финальный security review ветки

**Ветка:** `feature/QFL-W9-media-squad-screen`
**База сравнения:** `42b7f0a...HEAD` (7 коммитов, 139 файлов)
**Дата:** 2026-09-21
**Стек:** Django 5.2 + DRF 3.16 + simplejwt 5.5 (бэкенд), Flutter (клиент)

Каждая находка перепроверена адверсариально по коду: прослежен путь данных от входа до
выхода, проверены альтернативные пути записи и чтения. Находки, которые адверсариальную
проверку не прошли, перечислены в §«Проверено и снято» — их нет в списке намеренно.

## Сводка

| Severity | Кол-во |
|---|---|
| Critical | 0 |
| Major | 0 |
| Minor | 4 |

Ломающих безопасность дефектов в ветке не найдено. Четыре minor — про укрепление границ и
про честность контракта, ни один не эксплуатируется на текущем коде.

---

## Minor

### M1. Внешнее значение источника попадает в поле, которое контракт объявляет цветом, без проверки формата

**Файлы:**
- `backend/apps/catalog/management/commands/setup_team_kits.py:88`, `:93`, `:96`, `:98`
- `backend/apps/catalog/models.py:92-93`
- `backend/apps/catalog/serializers.py:86-105` (`KitColorMixin`)

**Что не так.** Докстрока `catalog/models.py:81-91` и докстрока `catalog/kits.py` утверждают,
что форма клуба — «наши данные, а не источника»: «форма НЕ проходит через `DataProvider` и
`ingest/mappers`». Про *поле* это верно, про *значение* — нет. `setup_team_kits` собирает
`kit_primary_color` из `Match.home_kit_color` / `Match.away_kit_color`, а те приходят прямо из
payload источника: `apps/providers/kff/parsers.py:316-317` → `_text(sides["home_team"],
"kit_color")` → `apps/ingest/mappers.py:542-543` пишет их в модель **без `safe_url`-подобной
проверки и без валидатора формата**. То есть единственное новое поле недели, которое
объявлено «нашим и админским», по факту наполняется из чужого payload.

**Сценарий эксплуатации.** Скомпрометированный или подменённый ответ источника (MITM на
парсере, взлом kffleague.kz, смена структуры) кладёт в `kit_color` произвольную строку до 7
символов — например `red`, `#FFF`, `"><b`. Ежедневный `sync_catalog` → `setup_team_kits` (или
`make seed-mock`) промотирует её в `Team.kit_primary_color`, и она уезжает в контракт
`GET /api/v1/teams/`, `/matches/`, `/fantasy/my-team/` полем `kit_primary_color`, которое
`KitColorMixin` документирует как непустой цвет.

**Почему не выше minor.** Длина ограничена сверху: `Match.home_kit_color` —
`CharField(max_length=7)`, и в Postgres строка длиннее упала бы ещё на записи матча. Все
сегодняшние потребители деградируют безопасно: Flutter разбирает значение через
`parseHexColor` (`mobile/lib/core/theme/hex_color.dart`), при `null` берёт цвет темы
(`squad_field.dart:602-603`, `:709`); лендинг эти поля не читает вовсе (проверено grep по
`landing/` без `node_modules`/`dist`/`.nuxt` — ни одного вхождения `kit_primary`,
`kit_secondary`, `primary_color`, `v-html` тоже нет). XSS сегодня не получается.

**Правка.** Валидировать формат на входе в `Team`, а не надеяться на клиентов:

```python
# apps/catalog/models.py
HEX_COLOR = RegexValidator(r"^#[0-9A-Fa-f]{6}$", "Цвет формы — только #RRGGBB.")
kit_primary_color = models.CharField(max_length=7, blank=True, validators=[HEX_COLOR])
```

и в `setup_team_kits` пропускать значение, которое регулярке не отвечает (с записью в
`stderr` — команда уже умеет докладывать о клубах без данных, строкой ниже). Заодно поправить
докстроки `models.py:81-91` и `kits.py`: «форма приходит из протоколов источника и
поправляется админкой» — иначе следующий читатель будет считать поле доверенным.

---

### M2. Имена файлов стенда строятся из `external_id` без нормализации — запись может уйти за пределы `MEDIA_ROOT`

**Файлы:**
- `backend/apps/providers/stand_media.py:33-43` (`photo_paths`, `logo_path`)
- `backend/apps/providers/management/commands/seed_mock_media.py:55-63`

**Что не так.** `photo_paths` собирает путь f-строкой: `f"{PLAYERS_SUBDIR}/{external_id}_avatar.png"`.
`seed_mock_media` подставляет результат прямо в `pathlib`: `(media_root / avatar).write_bytes(...)`.
`Path.__truediv__` сегменты `..` не запрещает, поэтому `external_id` вида `../../config/settings/x`
записал бы файл вне `MEDIA_ROOT`. Проверки, что итоговый путь лежит под `MEDIA_ROOT`, нет.

**Сценарий эксплуатации.** Требуется контроль над `external_id`, а его сегодня нет: единственный
источник — `apps/providers/fixtures/loader.py:24`, `FIXTURE_PATH = Path(__file__).parent /
"season_2026.json"`, то есть файл из репозитория, путь захардкожен и переменной окружения не
управляется. Второй потребитель, `MockProvider._with_stand_photos/_with_stand_logo`
(`mock.py:128-152`), строит только URL-строку, а не путь в ФС, и результат всё равно проходит
`safe_url` в `upsert_player`. **Значит, на текущем коде находка не эксплуатируется** — это
укрепление границы, а не дыра. Записывается потому, что подпись `photo_paths(external_id: str)`
приглашает будущего вызывающего передать идентификатор из сети (например, при переключении
стенда на реальный `ScraperProvider` или на фикстуры из каталога, задаваемого флагом).

**Правка.** Загнать проверку в модуль, который «знает правило имён», — там, где написано, что
имена знают двое:

```python
_SAFE_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

def _checked(external_id: str) -> str:
    if not _SAFE_ID.match(external_id):
        raise ValueError(f"Идентификатор {external_id!r} не годится в имя файла стенда")
    return external_id
```

и вызывать его в `photo_paths`/`logo_path`. Тест на `../` дописать в
`backend/tests/test_stand_media.py` — там уже есть раздел про каждое звено по отдельности.

---

### M3. `except User.DoesNotExist` обёрнут вокруг всего `super().post()` — шире, чем чинимая авария

**Файл:** `backend/apps/accounts/views.py:96-107`

**Что не так.** Сама правка верная и нужная: `simplejwt` 5.5 в `TokenRefreshSerializer.validate`
делает `get_user_model().objects.get(...)` без обработки промаха, и удалённый пользователь даёт
500 вместо 401. Поведение при валидном токене не меняется — `try` только оборачивает, исключение
возбуждается ровно в ветке `DoesNotExist`, для живого пользователя выполняется обычный путь
(проверено: `AUTH_USER_MODEL = "accounts.User"` в `config/settings/base.py:144`, то есть
`User.DoesNotExist` — это тот же класс, который бросает `get_user_model()`).

Вопрос к ширине: перехват накрыт на весь `super().post()`, а не на точку отказа. Это прямо
спорит с принципом, записанным в `backend/config/exceptions.py:20-23` — «Необработанное
остаётся необработанным… пусть Django поднимает 500 и Sentry видит трейсбек». Любой будущий
`User.objects.get()` внутри цепочки (свой `TokenRefreshSerializer`, сигнал, ротация с
чёрным списком) станет молчаливым 401, и дефект не доедет ни до Sentry, ни до алертов.

**Сценарий.** Не атака, а слепота мониторинга: ошибка выборки пользователя в рефреше выглядит
для оператора как обычный протухший токен, метрики 5xx чистые, пользователи выкидываются на
экран входа без следа в Sentry.

**Правка.** Либо оставить перехват, но отметить его в Sentry перед превращением в 401
(`sentry_sdk.capture_message` / `logger.warning` с `user_id` из payload), либо сузить: достать
`user_id` из токена самостоятельно и проверить существование до вызова `super().post()`.
Первое дешевле и сохраняет тест `test_refresh_of_a_deleted_user_is_refused_not_broken`.

---

### M4. Правовой рубильник `QFL_PLAYER_PHOTOS_ENABLED` по умолчанию включён

**Файлы:** `backend/config/settings/base.py:236`, `.env.example:37-39`

**Что не так.** Флаг, который по §5.2 и §12 существует ровно затем, чтобы гасить показ чужих
портретов до договорённости с КФФ, по умолчанию `True` — и в настройках, и в `.env.example`.
Деплой, забывший переменную, публикует фотографии людей.

**Адверсариально.** Это ровно тот же паттерн, что у существующего `QFL_CLUB_LOGOS_ENABLED`
(`base.py:231`, тоже `True`), то есть осознанная конвенция проекта, а не оплошность недели.
Технической дыры нет: механика гашения реализована правильно — при выключенном флаге сервер
не отдаёт ссылку вовсе (`catalog/serializers.py:194-195`, `:211-212`), а не советует клиенту
её не показывать, и клиент независимо отказывается показывать фото, когда конфиг не доехал
(`mobile/lib/core/config/config_provider.dart:83-85`, дефолт `false`). Гашение закрывает все
пути выдачи игрока: `PlayerShortSerializer`, `PlayerSerializer` и наследующий его
`PlayerWithSeasonStatsSerializer` (`apps/standings/serializers.py:83-96`) — других
сериализаторов на `Player` в бэкенде нет (проверено grep по `model = Player`).

**Правка (на решение заказчика, не код-фикс).** Либо перевернуть дефолт в `False` и включать
явно там, где договорённость есть, либо добавить проверку в `config/settings/guards.py` рядом
с `refuse_dev_only_sms_provider`: бой не поднимается, пока флаг не выставлен явной переменной
окружения. Второе сохраняет удобство стенда и снимает «забыли переменную» как класс.

---

## Проверено и снято (адверсариальная проверка находку не подтвердила)

1. **Все новые ссылки проходят `safe_url`.** `photo_url_avatar` / `photo_url_large` пишутся в
   модель ровно в одном месте — `apps/ingest/mappers.py:218-219`, обе через `safe_url`.
   Второго пути создания `Player` в репозитории нет: единственный
   `Player.objects.create(...)` — `mappers.py:233`, тем же словарём `fields`. `MockProvider`
   и `seed_mock` границу не обходят — `mock.py:128-152` подставляет DTO, а не пишет в БД, и
   значение всё равно уезжает в `upsert_player`. `safe_url` (`mappers.py:114-124`) режет всё,
   кроме `http`/`https`; протокол-относительные (`//evil/x.png`) и бессхемные значения дают
   пустую строку, `javascript:`/`data:` — тоже. Обход через `\t`/`\n` внутри схемы не
   работает: `urlsplit` эти байты удаляет ДО разбора, поэтому `java\tscript:` определяется
   как `javascript` и отбрасывается. `_apply_updates` при отбракованной ссылке не затирает
   ранее известную хорошую — поведение корректное в обе стороны.
2. **Раздача медиа под `DEBUG`.** `backend/config/urls.py:18` — условие есть, и оно двойное:
   `django.conf.urls.static.static()` сама возвращает `[]` при `DEBUG=False`.
   `config/settings/prod.py:7` задаёт `DEBUG = False` жёстко, не из окружения.
   `django.views.static.serve` строит путь через `posixpath.normpath` + `safe_join` и на `..`
   отвечает `SuspiciousFileOperation`, листинга каталога не даёт (`show_indexes` по умолчанию
   False) — обхода пути в самой раздаче нет. Загрузок пользователей в `MEDIA_ROOT` попасть
   неоткуда: ни одного `FileField`/`ImageField` в `backend/apps` нет.
3. **Владение при `PATCH /api/v1/fantasy/my-team/`.** `MyTeamView.permission_classes =
   (IsAuthenticated,)` (`apps/fantasy/views.py:228`), команда берётся только через
   `own_team(request)` (`views.py:85-98`) → `team_of(request.user, active_series())`.
   Идентификатора команды ни в пути, ни в теле нет — подставить чужую нечем.
   `TeamProfileSerializer` привязан к уже найденному инстансу, `partial=True`, поля `id`/`user`
   в `Meta.fields` не входят, так что массового присваивания нет.
4. **Валидация перечислений эмблемы.** `emblem_symbol` / `emblem_color` объявлены явными
   `ChoiceField` (`apps/fantasy/serializers.py:316-317`), а не выведены из модели, поэтому
   пустая строка (`blank=True` на модели) телом не проходит. Покрыто параметризованным тестом
   `test_emblem_outside_the_set_is_refused` — четыре случая, включая `""`. Значение цвета на
   бэкенде не хранится вовсе (имя слота), инъекции цвета в клиент нет: Flutter резолвит слот
   `switch`-ем по сгенерированному enum (`emblem_palette.dart`), неизвестное значение приезжает
   `$unknown` и даёт стальной.
5. **`TeamAdmin`.** Форма ограничена шестью полями (`fields`), из них четыре в `readonly_fields`;
   редактируемы ровно `kit_primary_color` / `kit_secondary_color`. Остальные ~15 полей `Team`
   (включая `external_ids`, `logo_url`, `website`, `is_active`, `stadium`) в форму не попадают —
   Django строит `ModelForm` по `fields`, добраться до них POST-ом нельзя.
   `has_add_permission`/`has_delete_permission` возвращают `False`, поэтому и вьюхи add/delete,
   и массовое действие `delete_selected` недоступны. Единственное замечание к содержимому
   полей — M1.
6. **Секреты.** Диффом добавлены только `QFL_PLAYER_PHOTOS_ENABLED=true` и пустой
   `QFL_MOCK_MEDIA_BASE_URL=` — значений секретов в `.env.example` не появилось. Отчёты
   `.claude/tasks/QFL-W9/**` просканированы на `secret|token|password|api_key|Bearer|eyJ…|AIza…|
   -----BEGIN` — попаданий по существу нет, только упоминания кода ошибки `token_not_valid`.
   Локально лежащий `backend/qfl-service-account.json` **не отслеживается** git,
   покрыт правилом `.gitignore:11` (`*service-account*.json`) и отсутствует в истории
   (`git log --all -- …` пуст). `backend/media/` и `backend/.probe-cache/` игнорируются,
   ни одного байта чужой картинки или HTML источника в индекс не попало — §11 соблюдён.
7. **Клиент и `Image.network`.** Две точки: `PlayerAvatar` (`core/widgets/player_avatar.dart`)
   и `ClubLogo`. Обе получают строку из ответа сервера, а сервер отдаёт только то, что прошло
   `safe_url`, — произвольной схеме взяться неоткуда. На web `webHtmlElementStrategy: prefer`
   рисует `<img src>`, но `javascript:` в `src` не исполняется ни в одном браузере, и до
   клиента такое значение всё равно не доезжает. ATS/cleartext-послаблений ветка не вносила:
   в диффе из `mobile/ios` и `mobile/android` только `Package.resolved` (добавлена запись
   `sentry-cocoa`, транзитивная резолюция SPM), `NSAllowsArbitraryLoads` и
   `usesCleartextTraffic` в проекте отсутствуют.
8. **Зависимости.** `mobile/pubspec.yaml`, `mobile/pubspec.lock`, `backend/requirements/*`,
   `landing/package.json` в диффе не менялись — новой поверхности атаки через пакеты нет.
   PNG-кодировщик `seed_mock_media` написан на `struct`+`zlib` вместо Pillow, разбора чужих
   файлов не делает (только запись) — класс уязвимостей парсера изображений не заводится.

## Что осталось за рамками

- Историю коммитов на предмет ранее утёкших секретов проверял только по путям, затронутым этой
  веткой, и по правилам `.gitignore`; полного `git log -p --all | trufflehog` не делал.
- Динамических проверок (запущенный стенд, реальные ответы `/api/v1/…`) не проводил — весь
  разбор статический, по коду и тестам ветки.
