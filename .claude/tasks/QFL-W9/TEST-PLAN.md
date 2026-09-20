# QFL-W9 — стенд демо №1 и план проверок недели

Рецепт поднимает стенд, на котором **видно медиа**: логотипы клубов, фото игроков, цвета формы
и эмблему команды. Вход в приложение, сброс лимитов и запуск прогона — как на неделе 8
(`../QFL-W8/TEST-PLAN.md`), здесь только то, что неделя 9 добавила или изменила.
Обновлено: 2026-09-18.

## Почему стенд идёт на отдельной базе

Стенд работает на `MockProvider` (фикстура сезона-2026), а локальная dev-база засеяна реальными
данными источника: `seed_mock` поверх неё падает на отложенном констрейнте позиции. Переингестить
реальные данные после 403 неоткуда, и на их кеш опираются замеры этапов 1 и 4 — поэтому решением
заказчика (kickoff этапа 7) стенд живёт в своей базе, а dev-база не трогается.

## 1. База стенда

```bash
# Создаётся один раз. Реальные данные остаются в базе `qfl`.
docker compose exec -T postgres psql -U qfl -d postgres -c "CREATE DATABASE qfl_stand OWNER qfl;"
```

В `.env` (в репозиторий не коммитится) на время стенда:

```bash
POSTGRES_DB=qfl_stand
QFL_MOCK_MEDIA_BASE_URL=http://10.0.2.2:8000   # Android-эмулятор; для iOS — http://localhost:8000
DJANGO_DEBUG=true                               # без него `MEDIA_ROOT` не раздаётся по HTTP
```

```bash
docker compose up -d --force-recreate web   # web читает .env только при старте
docker compose exec -T web python manage.py migrate
```

**Адрес медиа зависит от платформы прогона.** Ссылки лежат в базе, а не считаются на клиенте:
эмулятор Android видит хост как `10.0.2.2`, симулятор iOS — как `localhost`. Меняете платформу —
меняете настройку и повторяете шаг 2 (`seed_mock`), иначе картинки не загрузятся.

## 2. Данные и медиа

```bash
docker compose exec -T web python manage.py seed_mock_media   # рисует 764 фото и 16 логотипов
docker compose exec -T web python manage.py seed_mock         # проставляет ссылки через ingest
```

Файлы ложатся в `backend/media/mock/` (git их игнорирует) — чужих картинок в репозитории нет и
не будет (§11). Фото — квадрат своего цвета на каждого игрока, логотип — квадрат с тёмной
вставкой: сплошную заливку не отличить от монограммы клуба, то есть «логотип доехал» было бы
нечем проверить.

## 3. Серия и открытый тур

Фикстура содержит туры 1, 2 и 23, **и все их даты в прошлом** — открытого тура на свежем стенде
нет вовсе, а без него «Моя команда» показывает «тура нет» и демо смотреть нечего. Тур 23
сдвигается в будущее, и только после этого планируются фэнтези-туры:

```bash
docker compose exec -T web python manage.py shell -c "
from apps.catalog.models import Tournament
from apps.fantasy.models import FantasySeries
FantasySeries.objects.get_or_create(
    tournament=Tournament.objects.get(slug='premier-league'), season=2026, start_round=23,
    defaults=dict(end_round=30, budget='100.0', status=FantasySeries.Status.ACTIVE,
                  name_ru='Осенняя серия', name_kk='Күзгі сериясы', name_en='Autumn series'))
"
docker compose exec -T web python manage.py shell -c "
from datetime import timedelta
from django.db.models import F, Min
from django.utils import timezone
from apps.matches.models import Match
first = Match.objects.filter(round=23).aggregate(Min('kickoff_at'))['kickoff_at__min']
Match.objects.filter(round=23).update(kickoff_at=F('kickoff_at') + ((timezone.now() + timedelta(days=2)) - first))
"
docker compose exec -T web python manage.py setup_scoring_rules
docker compose exec -T web python manage.py setup_fantasy_rounds 1
docker compose exec -T web python manage.py seed_fantasy_prices 1
docker compose exec -T web python manage.py setup_fantasy_leagues 1
```

⚠ **`seed_mock` возвращает даты матчей из фикстуры.** Повторили шаг 2 (например, сменили
платформу) — повторяйте и сдвиг, и `setup_fantasy_rounds`, иначе открытый тур снова исчезнет.

⚠ **Сдвиг живёт двое суток.** Дедлайн наступает по календарю, и стенд, поднятый позавчера,
сегодня показывает закрытый тур: состав не редактируется, тап по месту на поле не открывает
прайс-лист вовсе — со стороны это выглядит как «приложение не реагирует» (потеряный прогон
2026-09-20). Перед демо и перед каждым прогоном повторяйте сдвиг и `setup_fantasy_rounds`;
если тур успел закрыться, сбросьте ему статус:

```bash
docker compose exec -T web python manage.py shell -c "
from apps.fantasy.models import FantasyRound
FantasyRound.objects.filter(round=23).update(status=FantasyRound.Status.UPCOMING)"
```

## 4. Перед КАЖДЫМ прогоном

Сценарий проверяет СБОР состава, а сохранённый состав открывает прайс-лист заменой — это другой
путь. И лимиты входа настоящие: три кода на номер в час (§6.3), а каждый `flutter drive` ставит
приложение заново и входит с нуля.

```bash
docker compose exec -T web python manage.py shell -c "
from apps.fantasy.models import FantasySquad
print('составов удалено:', FantasySquad.objects.all().delete()[0])"

docker compose exec -T redis redis-cli -n 1 DEL \
  ":1:auth:quota:hour:$QFL_E2E_PHONE" ":1:auth:quota:day:$QFL_E2E_PHONE" \
  ":1:throttle_sms_code_192.168.65.1" ":1:throttle_anon_192.168.65.1" \
  ":1:throttle_user_192.168.65.1"
```

## 5. Прогон сценария

Сценарий недели 9: **собрать состав → посмотреть команду → сменить эмблему → поделиться →
логотипы в расписании**. Команды — те же, что на неделе 8, цель та же
(`integration_test/player_picker_flow_test.dart`).

```bash
# Android
cd mobile && flutter drive --driver=test_driver/integration_test.dart \
  --target=integration_test/player_picker_flow_test.dart -d emulator-5554 \
  --dart-define=QFL_API_BASE_URL=http://10.0.2.2:8000 \
  --dart-define=QFL_E2E_PHONE=$QFL_E2E_PHONE --dart-define=QFL_E2E_CODE=$QFL_E2E_CODE

# iOS (перед этим — шаг 1 и 2 с localhost, см. предупреждение про адрес медиа)
cd mobile && flutter drive --driver=test_driver/integration_test.dart \
  --target=integration_test/player_picker_flow_test.dart -d "iPhone 17" \
  --dart-define=QFL_API_BASE_URL=http://localhost:8000 \
  --dart-define=QFL_E2E_PHONE=$QFL_E2E_PHONE --dart-define=QFL_E2E_CODE=$QFL_E2E_CODE
```

Кадры — `mobile/build/screenshots/` (в git не попадают): `01`–`05` сбор состава, `06` команда на
поле, `07` смена эмблемы, `08` шеринг, `09` логотипы в расписании. **На iOS кадры выходят
белыми** (ограничение `integration_test` на Impeller) — визуальная проверка iOS остаётся ручной,
прогон на ней проверяет отсутствие падений.

**Системный лист шеринга прогон не открывает** и открыть не может: его показывает ОС, драйвер ею
не управляет, а `share` не вернётся, пока лист не закроют руками. Подменяется только он
(`integration_test/support/team_flow.dart`) — карточка рисуется настоящими кадрами, а PNG пишет
на диск сам `share_plus`, и прогон проверяет, что файл не пуст.

## 6. Критерии приёмки этапов недели

| WHEN / THEN | Чем закрыт |
|---|---|
| Этап 1. Замерено покрытие медиа у источника | `checks/stage-1-media-audit.md` (лого 16/16, фото 470/502) |
| Этап 1. Снят базлайн размера сборки | 26,4 МБ (27 650 640 байт), `--analyze-size` |
| Этап 2. Фото игрока приезжает от источника ссылкой | `tests/test_ingest_mappers.py`, `tests/test_api_reference.py` |
| Этап 2. Показ фото гасится рубильником сервера | `player_photos_enabled` в `/api/v1/config/` |
| Этап 3. Нет фото — силуэт, а не пустое место | `test/core/widgets/player_avatar_test.dart` |
| Этап 3. Фото на стенде видно вживую | кадр `06-squad-field-kk.png` (кружки на карточках) |
| Этап 4. Форма клуба правится админкой без релиза | `TeamAdmin`, `tests/test_catalog_team_kits.py` |
| Этап 4. Форма доезжает до состава на тур | `/api/v1/teams/`, `kit_primary_color` в карточке |
| Этап 5. Линия из четырёх не рвётся на 360 точках | `test/features/fantasy/squad_field_test.dart` + кадр `06` |
| Этап 5. Карточку шеринга рисует тот же виджет, что поле | `test/features/share/share_cards_test.dart` |
| Этап 6. У новой команды есть эмблема по умолчанию | `tests/test_fantasy_models.py`, миграция бэкфилла |
| Этап 6. Эмблема меняется из приложения | прогон, кадр `07-emblem-changed-kk.png` |
| Этап 6. Набор эмблем приходит из контракта | `test/features/fantasy/team_emblem_test.dart` |
| Этап 7. Логотипы, фото и формы видны на стенде | кадры `06` и `09`, прогон падает, если вместо логотипа монограмма |
| Этап 7. Сценарий проходит на Android и iOS | `flutter drive` на `qfl_pixel` и iPhone 17, оба зелёные |
| Этап 7. Рост сборки назван числом | +776 байт к базлайну (27 651 416 против 27 650 640) |
| Этап 7. Выключенные рубильники не оставляют пустых мест | `club_logo_test.dart`, `player_avatar_test.dart` (монограмма и силуэт) |

## 7. Метрики недели

```bash
docker compose exec -T web sh -c "ruff check . && ruff format --check ."   # 0
docker compose exec -T web mypy .                                          # 0, 218 файлов
docker compose exec -T web pytest                                          # 921 passed
docker compose exec -T web python manage.py makemigrations --check --dry-run
cd mobile && flutter analyze                                               # 0 issues
cd mobile && flutter test                                     # 569 passed, 1 skipped
```
