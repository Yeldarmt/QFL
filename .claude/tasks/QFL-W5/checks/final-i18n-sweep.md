# i18n-sweep — QFL-W5, финальный проход по всей ветке

База сравнения: `git diff 81dd720..HEAD` (36 файлов backend + 42 файла mobile, только
`backend/apps/{accounts,fantasy}`, `backend/config/exceptions.py` — по критерию задания;
mobile и `docs/openapi.yaml` — контекстом).

Механизм проекта (`.claude/pipeline.config.md#i18n` + `config/exceptions.py`): backend не
переводит текст сам — конверт `{code, detail, fields}`; `code` машинный (клиент выбирает
подпись из `mobile/lib/l10n/`, kk/ru/en, kk по умолчанию), `detail` — русский, документированно
для админки/логов/Sentry, пользователю не показывается. Справочные названия — явные поля
`name_kk/name_ru/name_en`. Уже пройдено пятью per-stage отчётами
(`checks/stage-{1,3,4,5,6}-i18n-sweep.md`, 0 находок каждый); эта проверка — не переоткрытие,
а (1) сверка заявленного реестра кодов из `STAGES.md` с реальным кодом и (2) один структурный
класс, который per-stage сканы не пересекали — поведение `fields` в конверте.

## Находки

| # | Находка | file:line | Класс | Предлагаемый фикс |
|---|---------|-----------|-------|--------------------|
| 1 | Долг W6 «24 кода» в `STAGES.md:180-188` внутренне противоречив: текст говорит «**Девятнадцать** машинных кодов», список из 8+7+4+4+1 даёт **24**, итоговая фраза — «**двадцать четыре** кода» | `.claude/tasks/QFL-W5/STAGES.md:180,188` | неполная локаль (учётный документ) | поправить «Девятнадцать» → «Двадцать четыре» (или наоборот пересчитать состав, если 19 — не опечатка, а более старая версия списка) |
| 2 | Реестр «24 кода» не включает 7 кодов, которые сам же этап 1 занёс в долг W6 и которые реально бросаются в продовом пути: `round_locked`, `formation_invalid`, `chip_unavailable`, `chip_spent`, `fantasy_error`, `invalid_parameter`, `series_not_started` | `backend/apps/fantasy/models.py:23`, `lineup.py:62-65`, `transfers.py:59-62,143`, `errors.py:25`, `config/query_params.py:24`, `views.py:77` | неполная локаль | добавить эти 7 в реестр `STAGES.md` (они уже верно перечислены в `checks/stage-1-i18n-sweep.md`, реестр их просто не унаследовал) |
| 3 | Реестр не включает сквозные DRF-коды, которые сам этап 1 тоже назвал долгом: `not_found` (подтверждён тестом `test_api_errors.py:95`), `throttled` (ставка `sms_code`, `accounts/views.py:30`), `authentication_failed`/`bad_authorization_header` (JWT со сломанным заголовком), `error` (`FALLBACK_CODE`, `config/exceptions.py:31`) | `backend/tests/test_api_errors.py:95`, `backend/apps/accounts/views.py:30`, `backend/config/exceptions.py:31` | неполная локаль | добавить строку «сквозные DRF» в реестр W6 явно, а не полагаться на то, что о ней помнят по этапу 1 |
| 4 | Отказ уровня поля (обычный `serializers.ValidationError` без домена — required/blank/max_length/invalid_choice и т.п.) отдаёт клиенту `code: "invalid"` (один код на все причины) плюс `fields.<name>` с готовым **текстом**, а не кодом: `_messages()` (`config/exceptions.py:196-206`) конвертит `ErrorDetail` в `str`, теряя `ErrorDetail.code` (`required`/`blank`/`max_length`/`invalid_choice`/...) безвозвратно | `backend/config/exceptions.py:151-206` | неполная локаль / архитектурный разрыв | см. подробности и проверку ниже — не однозначный баг, но реестр W6 «24 кода» его вообще не касается |

### Детали находки 4

Подтверждено вживую через дев-контейнер (`docker compose exec web`, `curl` на `localhost:8000`)
и Django shell:

```
POST /api/v1/auth/phone/request-code/  {}                       (без Accept-Language, LANGUAGE_CODE=kk)
→ {"code":"invalid","detail":"Қате енгізу деректері.","fields":{"phone":["Бұл мән міндетті."]}}
POST ...                                Accept-Language: ru
→ {"code":"invalid","detail":"Қате енгізу деректері.","fields":{"phone":["Обязательное поле."]}}
POST ...                                Accept-Language: en
→ {"code":"invalid","detail":"Invalid input.","fields":{"phone":["This field is required."]}}
```

Хорошая новость: DRF несёт собственный `locale/kk` (`site-packages/rest_framework/locale/kk`),
и стандартные валидаторы (`required`, `blank`, `max_length`, `invalid_choice`, `null`,
`invalid`) реально переведены на все три языка проекта — проверил `ChipSerializer`,
`LeagueCreateSerializer.name` (max_length), `SquadWriteSerializer` (invalid type/null/required)
в Django shell с `translation.override(lang)` для kk/ru/en — утечки нетранслированной строки
не нашёл ни в одном из проверенных случаев. Мобильный клиент действительно передаёт язык
интерфейса в заголовке (`mobile/lib/core/api/interceptors/language_interceptor.dart`), так что
сервер получает правильный `Accept-Language` для выбора локали DRF.

Но это не то же самое, что «клиент строит подпись из ARB по коду» — декларированный
единственный механизм проекта (см. докстроку `config/exceptions.py:1-12`: «форма здесь одна на
весь API… чтобы клиент разбирал ошибку одним способом»). Для `fields` на деле образуются
**два** способа: доменный отказ → код → ARB-подпись клиента; отказ уровня поля → готовый текст
из серверного gettext-каталога DRF, код обезличен до одного «invalid» на любую причину.
Риск не в найденной прямо сейчас утечке (её нет), а в том, что: (а) полнота перевода зависит от
стороннего пакета (`djangorestframework==<версия>`), а не от собственного ARB-реестра проекта —
апдейт DRF или нестандартный валидатор (`RegexValidator`, кастомный `error_messages=`) может
молча просесть в английский без сигнала; (б) реестр W6 «24 кода» полностью игнорирует этот
класс — при потребности показать причину отказа по-своему (не строкой DRF, а через ARB, как у
доменных ошибок) придётся сначала вернуть `ErrorDetail.code` в `_messages()`, а сейчас он
безвозвратно теряется. Не блокер этой недели (тел запросов, требующих валидации, не так много,
и по факту утечки не нашёл), но стоит явное решение на kickoff недели 6: считать ли
`fields`-текст официальным каналом (тогда описать это в докстроке рядом с `detail`, как решённый
вопрос) или всё же перевести его на код + ARB для консистентности с остальным API.

## Что перепроверено заново (не найдено нового)

- Полный список `default_code=`/`code="..."` в `accounts/`, `fantasy/`, `config/exceptions.py`,
  `config/query_params.py` — все реально существуют, ни один код из «24» не выдуман и не мёртв
  (пересчитал вручную по `grep` + чтению каждого файла).
- `manual_adjustment` — подтверждено, что это `{"code": ADJUSTMENT_CODE, "points": ...}` в
  `PointsAdjustmentSerializer.get_adjustment` (`fantasy/serializers.py:296`), не текст — реестр
  прав, включая его в «24».
- Хардкод пользовательской копии мимо конверта — не найден нигде в `views.py`/`serializers.py`
  обоих приложений (все `Response(...)` — либо статус без тела, либо через объявленный
  сериализатор).
- Админки (`accounts/admin.py`, `fantasy/admin.py`) — русские `list_display`/подписи полей,
  это внутренний интерфейс Django-админки, приемлемо, не находка.
- ARB (`mobile/lib/l10n/arb/*`): в этой ветке не редактировался вовсе (только переименование
  Dart-типа `KindEnum`→`TournamentKindEnum` поверх существующих ключей, подтверждено stage-5
  отчётом) — 0 добавлений, 0 расхождений kk/ru/en, 0 новых сирот.
- Новые сгенерированные Dart-enum'ы без `label()` (`ChipEnum`, `LeagueKindEnum`,
  `FantasyRoundStatusEnum`, `FantasySeriesStatusEnum`, `LanguageEnum`, `SortEnum`) — экранов-
  потребителей на этой неделе нет (W6), это осознанный, а не забытый пропуск (методология,
  п.2: ключ без потребителя не заводится заранее).
- Динамическая склейка ключей (`t('errors.' + code)`), ручная плюрализация, форматирование дат/
  чисел без локали — не встречено; сервер не форматирует пользовательский вывод, клиент этой
  веткой такого кода не добавлял.

## Сводка по языкам

Backend не ведёт свой ARB-словарь; ключей локализации в этой ветке добавлено 0 (mobile ARB не
менялся). kk/ru/en синхронны там, где раньше были синхронны (129/129/129 ключей, зафиксировано
stage-3 отчётом, этой веткой не тронуто).

Долг ARB недели 6 по машинным кодам с учётом находок 2-3 выше — не «24», а минимум **32**:
исходные 24 из `STAGES.md` + 7 из стадии 1 (`round_locked, formation_invalid, chip_unavailable,
chip_spent, fantasy_error, invalid_parameter, series_not_started`) + 1 сквозной набор DRF
(`not_found, throttled, authentication_failed, error` — как минимум эти четыре подтверждены
кодом/тестом; полный список зависит от того, что W6 решит делать с находкой 4).

## Осознанно не переводится (подтверждено)

- `ApiError.detail` во всех отказах — русский текст для разработчика/админки/Sentry,
  пользователю не показывается по докстроке `config/exceptions.py`.
- Русский текст в админках `accounts/admin.py`, `fantasy/admin.py` — внутренний интерфейс.
- `help_text`/`OpenApiParameter.description` в `extend_schema` — документация Swagger/схемы,
  не тело ответа.
- `PlayerShortSerializer` без `name_ru` (у `Player` такого поля нет, фолбэк на `full_name`) —
  решение week 3, не в этом дифе, подтверждено ранее stage-4.
- `TeamRefSerializer.name`/имя мини-лиги — пользовательский ввод, не справочная сущность.
- `CODE_MESSAGE` (SMS-текст) — адресат не интерфейс, а сама SMS; у пользователя на момент
  отправки ещё нет ни аккаунта, ни выбранного языка (week 3 решение).

## Что смотрел

`backend/apps/accounts/{errors,codes,phone,apple,serializers,views,urls,checks,sms/*}.py`,
`backend/apps/fantasy/{errors,models,lineup,transfers,teams,leagues,views,serializers,
adjustments,admin,recalculation}.py`, `backend/config/{exceptions,query_params}.py`,
`.claude/tasks/QFL-W5/STAGES.md` (реестр кодов), все пять `checks/stage-*-i18n-sweep.md`,
`mobile/lib/core/l10n/enum_labels.dart`, `mobile/lib/core/api/interceptors/
language_interceptor.dart`, `mobile/lib/l10n/arb/app_{kk,ru,en}.arb` (не менялись), живой
дев-стенд (`docker compose`) — `curl` на 3 языках плюс Django shell (`translation.override`)
для проверки реального перевода `required`/`max_length`/`invalid_choice`/`null`/`invalid`.
