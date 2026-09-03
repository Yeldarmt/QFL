# Этап 5 — i18n sweep («Пуши матчей»)

База сравнения: `git diff 190bb9d` (незакоммиченные правки этапа) + новые файлы
`apps/matches/notifications.py`, `tests/test_matches_notifications.py`.

Механизм проекта (из `pipeline.config.md`): мобильная копия — ARB (`mobile/lib/l10n/`);
тексты пушей — объявленное исключение, реестр `apps/devices/push_events.py`, явно kk/ru/en
на событие; названия сущностей — явные поля `name_kk / name_ru / name_en` (не
modeltranslation), фолбэк на русский как в `apps/models_base.py::localized_name`. Этот этап
кода Dart не трогает — весь диф бэкендовый.

## Результат: находок нет

Прогнал все пять пунктов из задания. Механизм локализации пушей этапа 5 закрыт полностью и
согласован с существующими соглашениями проекта. Ниже — что именно проверено и почему каждый
пункт закрыт, а не просто «выглядит нормально».

| # | Находка | file:line | Класс | Предлагаемый ключ / фикс |
|---|---------|-----------|-------|---------------------------|
| — | Находок нет | — | — | — |

## Что проверено по каждому пункту задания

**1. Четыре события этапа — все три языка, все объявленные параметры.**
`apps/devices/push_events.py:263-315` — `FAVORITE_TEAM_GOAL`, `MATCH_STARTED`,
`MATCH_FINISHED`, `LINEUPS_PUBLISHED` — у каждого `texts={"kk":…, "ru":…, "en":…}` без
пропусков. Это уже покрыто существующим (не изменённым этим этапом, но непустым для новых
событий — параметризован по `sorted(EVENTS)`) тестом-реестром
`tests/test_devices_push_events.py`:
- `test_every_event_speaks_all_three_languages` — гоняет по всем `EVENTS`, включая 4 события
  этапа 5, проверяет `set(texts) == {"kk","ru","en"}` и непустоту title/body.
- `test_declared_params_match_the_templates` — сверяет плейсхолдеры в title/body/link/topic
  с объявленным `params=(...)`; для `FAVORITE_TEAM_GOAL` `used == {match_id, team_id, team,
  team_genitive, score}` — совпадает с объявленным один в один, лишних и недостающих нет.

**2. Главное — `localized_params`/`_localized`/`_names`: язык устройства, не язык запроса.**
`apps/devices/delivery.py:111-131` (`PushRequest.localized_params`, `params_for`) +
`apps/matches/notifications.py:309-338` (`_localized`, `_names`).

- `_names()` (notifications.py:332-338) — `{"kk": name_kk or name_ru, "ru": name_ru, "en":
  name_en or name_ru}` — побайтово то же правило, что `localized_name()` в
  `apps/models_base.py:33-40` (`by_field[field] or name_ru`), только без обращения к
  `get_language()` (которого у фоновой задачи celery нет). Ни один из трёх языков не берёт
  `name_kk` как фолбэк — казахское название физически не может утечь в ru/en текст.
- `params_for()` (delivery.py:122-131) мерджит `params` (общие) с `localized_params[language]`
  на языке КОНКРЕТНОГО устройства (`device.language`, delivery.py:189), с фолбэком на
  `push_events.FALLBACK_LANGUAGE` ("kk"), если языка устройства нет в присланных оверрайдах —
  не может случиться на практике, так как `Device.language` ограничен `choices=settings.
  LANGUAGES` (kk/ru/en, `apps/devices/models.py:30`), но и на этом пути не подставляет чужой
  язык молча — берёт объявленный дефолт проекта, как и сам `push_events.render`.
- Прямых `.name` (locale-неявного поля клуба) в новом коде нет — `grep` по
  `apps/matches/notifications.py`, `apps/devices/delivery.py`, `apps/fantasy/notifications.py`
  ничего не нашёл; используется исключительно `_names()`.
- Подтверждено тестами `tests/test_matches_notifications.py`:
  `test_club_names_follow_the_language_of_the_device` (kk-телефон → «Гол: Жеңіс», ru-телефон →
  «Гол: Женис» / «Женис 1:0 Актобе», один и тот же гол, два языка с одного PushRequest) и
  `test_missing_translation_falls_back_to_russian` (пустой `name_en` → «Goal: Женис», то есть
  фолбэк на ru, а не на kk и не KeyError).

**3. Родительный падеж §3.1 — склонение и фолбэк без падежа.**
`apps/devices/push_events.py:263-279` (kk: `title="{team_genitive} голы"`,
`title_without_case="Гол: {team}"`) + `render()` (push_events.py:360-379): `without_case =
title_without_case and not params.get("team_genitive")`. Пустая строка в
`name_kk_genitive` включает `without_case`. Фолбэк-формулировка «Гол: {team}» падежа не
требует — грамматически корректна независимо от склонения. Это ровно решение kickoff,
задокументированное в `push_events.py:20-25`, а не забытый угол: у ru/en варианта
`without_case` нет вовсе, потому что падеж — казахская специфика.
Тесты: `test_kazakh_uses_the_genitive_form_of_the_club` («Жеңістің голы» при заполненном
`name_kk_genitive`) и `test_club_without_a_genitive_form_gets_the_caseless_phrase` («Гол:
Жеңіс» при пустом) — оба в `tests/test_matches_notifications.py:224-247`, совпадает с живым
прогоном в `stage-5-smoke.md` («Оқжетпестің голы» / фолбэк «Гол: Оқжетпес»).

**4. Хардкод пользовательского текста и ручная плюрализация.**
Не нашёл ни того, ни другого в дифе. Единственный пользовательский текст этапа — reестр
`push_events.py` (объявленное исключение из правила ARB, см. его же докстрока
push_events.py:1-25). Числовые параметры (`points`, счёт) вынесены из фраз, где могли бы
потребовать склонения по числу («{points} очков» — см. существующий комментарий у
`ROUND_POINTS`, push_events.py:230-231; этап 5 паттерн не нарушает — `home_score`/`away_score`
идут только как цифры в «X:Y», без словесной формы). `help_text` у
`DeviceRegistrationSerializer.favorite_team` (serializers.py) — описание поля API-схемы для
разработчиков клиента, не экранная копия; в объём ARB/push-реестра не входит.

**5. Формат счёта и разделитель не завязаны на локаль неявно.**
`_localized()` (notifications.py:309-329): `"match": f"{home[lang]} — {away[lang]}"`,
`"score": f"{home[lang]} {home_score}:{away_score} {away[lang]}"` — разделители «—» и «:»
литеральные явные строки, одинаковые для всех трёх языков, без обращения к `Intl`,
`toLocaleString`-аналогам или Django `get_language()`. Различается по языку только сама
подстрока названия клуба (`home[lang]`/`away[lang]`), не оформление счёта. Числа
(`home_score`/`away_score`) — целые, форматируются `f"{}"` без разделителей тысяч, локаль на
эту пару цифр повлиять не может.

## Сводка по языкам

Диф этапа не добавляет и не убирает ключи мобильного ARB (Dart-кода в этапе нет). В реестре
пушей `push_events.py` все 4 новых события (`favorite_team_goal`, `match_started`,
`match_finished`, `lineups_published`) добавлены сразу в трёх языках — kk: +4, ru: +4, en: +4,
расхождений нет.

## Осознанно не переводится

- Тексты пушей вне ARB — решение kickoff 3 этапа 3 (задокументировано в
  `push_events.py:1-25`): пуш рисует система в закрытом приложении, `title`/`body` обязаны
  приехать готовыми в сообщении.
- Родительный падеж (`name_kk_genitive`) есть только у казахского — «Гол: Кайрат» на русском
  не требует второго падежного поля (push_events.py:23-25), это продуктовое решение, не пробел.
- `help_text` полей сериализатора `Device` — API-документация (OpenAPI-схема), не пользовательский
  экран.
- Диплинк `qfl://matches/{match_id}` и топик `team_{team_id}_goals` — служебные строки для
  клиента/аналитики, не копия.
