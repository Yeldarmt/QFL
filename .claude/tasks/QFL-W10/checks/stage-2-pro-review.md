# QFL-W10 — этап 2 «Форма клуба картинкой» — pro-review

База сравнения: рабочее дерево (uncommitted) против `df8a348` (коммит этапа 1).
Контекст: backend, `logic-only`.

## Проверено

- Прочитаны целиком все изменённые/новые файлы: `catalog/models.py`, `catalog/serializers.py`,
  `catalog/admin.py`, `catalog/migrations/0009_team_kit_image_url.py`, `providers/mock.py`,
  `providers/stand_media.py`, `providers/management/commands/seed_team_kit_images.py`,
  `config/api_views.py`, `config/settings/base.py`, `.env.example`, `Makefile`,
  `tests/test_api_reference.py`, `tests/test_stand_media.py`, `docs/openapi.yaml`, сгенерированные
  Dart-модели и фикстуры mobile-тестов, `TEST-PLAN.md`, `STAGES.md`.
- Радиус изменённых общих файлов: `grep` по `stand_media.py`/`mock.py`/`kit_image_url` —
  единственные импортёры внутри области этапа (`mock.py`, новая команда, тесты); внешних
  потребителей не задето. `media_base_url()` — чистый перенос функции без изменения поведения
  (сравнил старую `_stand_media_base` в `mock.py` и новую в `stand_media.py` построчно).
- Сверено с инвентарём этапа 1 (`round_fixture.dart`, `RoundFixtureSerializer`, `with_fixtures`,
  `fixtures`, `form_round_numbers`) — этап 2 их не касается и не дублирует, дублей нет.
- Поле `kit_image_url` не встречается ни в `ingest/mappers.py`, ни в `providers/base.py` —
  требование «мимо `DataProvider`» выполнено.
- Прогнано в контейнере: `ruff check . && ruff format --check .` — чисто; `mypy .` — 0 ошибок на
  219 файлах (strict); `manage.py makemigrations --check --dry-run` — без расхождений;
  `pytest tests/test_stand_media.py tests/test_api_reference.py` — все зелёные; полный
  `pytest` (весь бэкенд) — 0 failed, регрессий от переноса `media_base_url()` в
  `MockProvider`/командах нет.
- Контракт: `docs/openapi.yaml` и три Dart-модели (`config.dart`, `team.dart`,
  `team_short.dart`) перегенерированы консистентно с сериализаторами; фикстуры и тесты mobile
  обновлены во всех местах, где встречается `TeamShort`/`Team`/`Config`.

## Находки

Нет. Ни одной подтверждённой находки после адверсариальной перепроверки — попытки построить
сценарий вход→дефект на флаге, на отсутствующей картинке, на раскладке из каталога, на
идемпотентности команды и на защите от path traversal (`_checked`, переиспользован для
`kit_path`) не дали результата: код закрывает эти случаи явно и тестами.

Соответствие критериям приёмки:
- Флаг выключен → ссылка пустая в ответе (не скрыта на клиенте) — `KitImageUrlMixin.get_kit_image_url`
  + тест `test_kit_image_flag_empties_the_link_instead_of_hiding_it`.
- Нет картинки → цвета всё равно непустые — `KitColorMixin` отдельно от `KitImageUrlMixin`,
  тест `test_club_without_kit_image_still_gets_its_colors`.
- Правка в админке видна без релиза — `TeamAdmin.fields` включает `kit_image_url`, поле не
  read-only.
- PNG с прозрачностью на стенде — `_check_transparent_png` (сигнатура + байт color type IHDR)
  отказывает и на не-PNG, и на непрозрачный PNG; покрыто тестами.
- Рецепт повторной раскладки — описан в `TEST-PLAN.md`, включая отдельность от
  `seed_mock_media` (грабля недели 9) и тест `test_drawing_stand_placeholders_does_not_wipe_out_the_kits`.
- Схема и Dart-клиент перегенерированы в этом же дифе — подтверждено построчно.
- Поле не пишет `DataProvider`/`ingest/mappers` — подтверждено grep'ом и тестом
  `test_sync_does_not_wipe_the_kit_image`.

## Вердикт

**Approve.** Реализация точно следует решениям kickoff, границы (рубильник, обещание цветов,
граница ingest) не нарушены, тесты адекватно покрывают каждый пункт критериев приёмки,
lint/mypy/миграции/полный pytest — чисто. Блокеров нет.
