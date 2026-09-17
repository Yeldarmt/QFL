# QFL-W8 — план проверок недели

Собран из критериев приёмки всех семи этапов. Колонка «чем закрыт» называет то, что проверяет
критерий СЕГОДНЯ: пока это тест или прогон, повторная ручная проверка не нужна.
Обновлено: 2026-09-17.

## Подготовка стенда

```bash
make up                       # web + worker + beat + postgres + redis
make migrate                  # отдельным шагом, не при старте контейнера
make seed-mock                # фикстура сезона-2026: 16 клубов, туры 1, 2, 23
```

Очки и форма в прайс-листе появляются только после пересчёта сыгранных туров серии — на свежей
базе их нет, и витрина честно показывает прочерки:

```bash
docker compose exec -T web python manage.py shell -c "
from apps.fantasy.models import FantasyRound
from apps.fantasy.recalculation import recalculate_round
for number in (25, 29):
    recalculate_round(FantasyRound.objects.get(round=number))
"
```

## Вход в приложение без SMS

Нужен только для рантайм-прогона. Работает исключительно при `DJANGO_DEBUG=true`: вне его пары
игнорируются самим кодом (`apps/accounts/codes.py`), а не предупреждением.

**Пара «номер — код» в этот файл не выписывается.** Файл лежит в репозитории, а пара открывает
вход в аккаунт на любом стенде, где кто-то оставил `DJANGO_DEBUG=true`. Подставьте свою и держите
её там же, где `.env`, — то есть вне git. Код берите шестизначный и не из ряда `424242` / `111111`:
стенд бывает доступен из сети чаще, чем кажется.

```bash
# Своя пара на время прогона — в окружении оболочки, не в файле репозитория.
export QFL_E2E_PHONE=+7XXXXXXXXXX     # номер тестового аккаунта
export QFL_E2E_CODE=XXXXXX            # код к нему, придумывается вами

# .env (в репозиторий не коммитится)
QFL_SMS_PROVIDER=console
QFL_SMS_TEST_CODES=$QFL_E2E_PHONE:$QFL_E2E_CODE
docker compose up -d --force-recreate web
```

**Ограничения, в которые упирается повторный прогон** — они настоящие и защищают деньги (§6.3):
три кода на номер в час, десять в сутки, пять запросов в час с адреса. Сбросить на стенде:

```bash
docker compose exec -T redis redis-cli -n 1 DEL \
  ":1:auth:quota:hour:$QFL_E2E_PHONE" \
  ":1:auth:quota:day:$QFL_E2E_PHONE" \
  ":1:throttle_sms_code_192.168.65.1"
```

## Рантайм-прогон на устройстве

Сценарий проверяет СБОР состава, поэтому состав тестового аккаунта перед прогоном очищается —
у собранного прайс-лист открывается заменой, это другой путь:

```bash
docker compose exec -T web python manage.py shell -c "
from apps.fantasy.models import FantasySquad, FantasyTeam
FantasySquad.objects.filter(team=FantasyTeam.objects.get(name='Test QA')).delete()
"
```

```bash
# Android: адрес хоста из эмулятора — 10.0.2.2
flutter emulators --launch qfl_pixel
cd mobile && flutter drive \
  --driver=test_driver/integration_test.dart \
  --target=integration_test/player_picker_flow_test.dart \
  -d emulator-5554 \
  --dart-define=QFL_API_BASE_URL=http://10.0.2.2:8000 \
  --dart-define=QFL_E2E_PHONE=$QFL_E2E_PHONE --dart-define=QFL_E2E_CODE=$QFL_E2E_CODE

# iOS: симулятор ходит на localhost напрямую
xcrun simctl boot "iPhone 17"
cd mobile && flutter drive \
  --driver=test_driver/integration_test.dart \
  --target=integration_test/player_picker_flow_test.dart \
  -d "iPhone 17" \
  --dart-define=QFL_API_BASE_URL=http://localhost:8000 \
  --dart-define=QFL_E2E_PHONE=$QFL_E2E_PHONE --dart-define=QFL_E2E_CODE=$QFL_E2E_CODE
```

Кадры — в `mobile/build/screenshots/` (в git не попадают). **На iOS они выходят белыми**
(ограничение `integration_test` на Impeller), и там же симулятор показывает системный запрос
push-разрешения поверх приложения: на прогон он не влияет, но визуальную проверку iOS
приходится делать глазами.

## Офлайн

Проверка «шит показывает кеш с плашкой» на устройстве **не проходит** — до шита без сети не
добраться, у «Моей команды» нет кеша (подробности и развилка — `checks/stage-7-dod.md` §4).
Что проверяемо сегодня:

```bash
cd mobile && flutter test test/features/fantasy/player_pick_test.dart
# «прайс-лист не ответил — шит показывает кеш с плашкой времени»
```

Ручная проверка справочной части (там кеш есть и без фэнтези): открыть «Матчи» и «Таблицу» при
живой сети, выключить сеть, перезапустить приложение — экраны открываются из кеша с плашкой
«Данные от HH:MM».

## Сверка очков с ручным расчётом

```bash
docker compose exec -T web python -m scripts.verify_fantasy_round --round 1
docker compose exec -T web python -m scripts.verify_fantasy_round --round 2
# ожидается: «расхождений: 0»; тур без ручной таблицы даёт расхождение и код 2
```

## Метрики

```bash
docker compose exec -T web sh -c "ruff check . && ruff format --check ."   # 0
docker compose exec -T web mypy .                                          # 0
docker compose exec -T web pytest                                          # 875 passed
docker compose exec -T web python manage.py makemigrations --check --dry-run
cd mobile && flutter analyze                                               # 0 issues
cd mobile && flutter test                                     # 539 passed, 1 skipped
```

## Критерии приёмки по этапам

### Этап 1 — замер фида и базлайны
| WHEN / THEN | Чем закрыт |
|---|---|
| Прогнан аудит → доля голов с ассистентом разложена по четырём категориям | `scripts/audit_assists.py`, отчёт `checks/stage-1-feed-audit.md` |
| В фиде есть имя без идентификатора → известно, сколько таких и теряются ли | тот же аудит: 54 из 365, терялись на границе `ingest/` |
| Составлен запрос к КФФ → покрывает ассисты и медиа W9 одним текстом | `checks/stage-1-feed-audit.md` §5, **ждёт отправки заказчиком** |
| Событие после 90-й минуты → попадает в начисление | `test_goals_conceded_in_stoppage_time_break_the_clean_sheet` |
| Замеры сняты → `metrics-baseline` в журнале | `checks/stage-1-feed-audit.md` §4 |

### Этап 2 — ассисты
| WHEN / THEN | Чем закрыт |
|---|---|
| Ассистента не привязать → сырое значение сохранено, ушёл алерт | тесты `ingest`, алерт `UNRESOLVED_ASSIST` |
| Повторный ingest того же тура → дублей событий нет | тест идемпотентности |
| Прогнан `pytest` → доля разрешённых ассистов выросла | **218 → 253 из 365 (60 % → 69 %)**, `scripts/audit_assist_names.py` |
| Правка минут прогнана на фикстуре → замер лежит в отчёте | `checks/stage-2-minutes-impact.md` |
| ~~Четыре критерия про добавленное время~~ | отменены решением заказчика 2026-09-16 |

### Этап 3 — очки игрока за тур
| WHEN / THEN | Чем закрыт |
|---|---|
| Тур пересчитан → у каждого игрока прайс-листа есть очки за тур | `test_fantasy_player_points.py` + сверка, туры 1–2 |
| Игрока не держит никто → очки всё равно посчитаны | сверка: пять непокрытых игроков в каждом туре |
| Пересчёт трижды → результат не изменился | сверка: три пересчёта, слепок совпал |
| Гол отменён по VAR → очки игрока уменьшились вместе с командными | сверка: падение ровно на 7 (гол + ассист) |
| Запрошена форма → собрана из последних N туров, N — настройка | `FantasySeries.form_rounds`, тесты `player_form` |

### Этап 4 — владение и готовность
| WHEN / THEN | Чем закрыт |
|---|---|
| Игрок заявлен N командами из M → доля посчитана без запроса на игрока | `test_fantasy_ownership.py`, два запроса на серию |
| Игрок удалён в прошлом туре → помечен пропускающим следующий | `test_fantasy_availability.py` |
| Администратор отметил травму/дисквалификацию → видно в прайс-листе | `test_fantasy_price_list.py` |
| Нет ни отметок, ни удалений → статус пуст, а не «здоров» | `test_fantasy_availability.py` |
| Провайдер не отдаёт травмы → отсутствие данных не выглядит как «здоров» | флаг `has_injuries`, плашка в шите (кадр 01) |
| Статус источника перекрыт вручную → показано ручное, исходное сохранено | `test_fantasy_availability.py` |

### Этап 5 — прайс-лист
| WHEN / THEN | Чем закрыт |
|---|---|
| Запрошен прайс-лист → строка несёт цену, позицию, клуб, статистику, очки, форму, владение, статус | `test_fantasy_price_list.py`, живой ответ `/fantasy/players/` |
| Отсортирован по очкам/форме/владению → порядок устойчив при равных | `test_fantasy_price_list.py` |
| Игрок без статистики → пустые поля, а не нули | `test_fantasy_price_list.py` |
| Изменён сериализатор → схема и Dart-клиент перегенерированы в том же коммите | `docs/openapi.yaml`, `make gen-api` (этапы 5 и 6) |
| Прайс-лист без авторизации → доступен (§4.5) | `test_api_contract.py` |

### Этап 6 — карточка игрока в шите
| WHEN / THEN | Чем закрыт |
|---|---|
| Открыт выбор игрока → в строке видны цена, форма и владение | кадры 01/04, `player_pick_test.dart` |
| Игрок пропускает тур → видно до выбора | `player_pick_test.dart`, тест ширины телефона |
| Список отсортирован по форме/владению → порядок совпадает с серверным | прогон (шаг «отсортировать», кадр 02) + тест |
| Интерфейс на казахском → ни одной строки вне ARB | `i18n-sweep` этапа 6, кадры на казахском |
| Сеть выключена → шит открывается из кеша с плашкой | **частично**: витрина закрыта тестом, полный путь недостижим — `checks/stage-7-dod.md` §4 |
| Изменён `AvailabilitySerializer` → схема и клиент перегенерированы | коммит `57730be` |

### Этап 7 — DoD недели
| WHEN / THEN | Чем закрыт |
|---|---|
| Сценарий на обеих платформах → падений нет | `flutter drive` на Android и iOS, оба зелёные |
| Очки за тур сверены с ручным расчётом → расхождений ноль | `scripts/verify_fantasy_round.py --round 1` и `--round 2` |
| Прогнаны линтеры и тесты → ошибок нет, тестов не меньше базлайна | §«Метрики» выше |
| Авиарежим → шит показывает кеш с плашкой | **не пройден**, вынесен заказчику |

## Что осталось за кадром проверок

- **Визуальная проверка iOS** — ручная (белые кадры + системный диалог push).
- **Боевой ingest** — упирается в 403 на `QFL-bot/0.1`, до ответа КФФ не проверяем.
- **Лендинг** — задачей не тронут, `vue-tsc` не прогонялся.
