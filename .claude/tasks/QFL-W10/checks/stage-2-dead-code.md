# Dead code — QFL-W10, этап 2 «Форма клуба картинкой»

База сравнения: рабочее дерево vs `df8a348` (`git diff df8a348` + untracked из `git status --short`).
Контекст: backend + сгенерированный Dart-клиент.

Итог: **0 удалить / 0 под вопросом.**

## Проверено

1. **`_stand_media_base` (удалена из `backend/apps/providers/mock.py`, заменена на публичную `stand_media.media_base_url()`).**
   Grep по всему репозиторию (`.py`, `.md`, `.dart`, `Makefile`) — совпадения только в
   исторических отчётах `.claude/tasks/QFL-W9/checks/stage-7-*.md` (архив прошлой недели,
   вне области этого дифа). В коде, тестах и `.claude/tasks/QFL-W10/*` ссылок нет. Оба
   call-сайта (`_with_stand_photos`, `_with_stand_logo`) переведены на `stand_media.media_base_url()`.

2. **`from django.conf import settings` в `mock.py`.**
   Удалён этим же дифом. `grep -n "settings" backend/apps/providers/mock.py` — пусто, других
   использований не осталось, импорт не осиротел бы, если бы его забыли убрать, но он и не
   забыт.

3. **`KITS_SUBDIR` (новая константа в `stand_media.py`).**
   Используется в `backend/apps/providers/management/commands/seed_team_kit_images.py:94,119`.
   Живая.

4. **`kit_path()` (новая функция в `stand_media.py`).**
   Используется в `seed_team_kit_images.py:110` (продакшен-путь) и в
   `backend/tests/test_stand_media.py:136,313,400` (тесты нового поведения). Живая.

5. **`KitImageUrlMixin` (новый сериалайзер-миксин в `catalog/serializers.py`).**
   Подмешан в `TeamShortSerializer` и `TeamSerializer`, поле `kit_image_url` добавлено в оба
   `fields`-кортежа; упомянут в `STAGES.md` как часть решения этапа. Живой.

6. **Команда `seed_team_kit_images` + цель `seed-kit-images` в Makefile.**
   Команда зарегистрирована как management command, вызывается из нового таргета
   `Makefile:36-37`, таргет добавлен в `.PHONY` (`Makefile:90`), задокументирован в
   `.env.example` (переменная `QFL_CLUB_KIT_IMAGES_ENABLED`) и `TEST-PLAN.md`. Импорты внутри
   самой команды (`shutil`, `Path`, `settings`, `CommandError`, `Team`, `stand_media`,
   `get_provider`) — все использованы в теле. Живая.

7. **`QFL_CLUB_KIT_IMAGES_ENABLED` (новая настройка).**
   Читается в `catalog/serializers.py:123` (гейт `kit_image_url`) и `config/api_views.py:66`
   (поле `/config/`), покрыта тестом `test_api_reference.py:469,473`, задокументирована в
   `.env.example`. Живая.

8. **`kit_image_url` (новое поле модели `Team`, миграция `0009_team_kit_image_url.py`).**
   Поле редактируется в `TeamAdmin.fields` (`catalog/admin.py`), отдаётся сериалайзерами,
   пишется командой `seed_team_kit_images`. Миграция минимальна (`AddField`), без хвостов.
   Живое.

9. **Dart-модели (`team.dart`, `team_short.dart`, `config.dart`) — новые поля
   `kitImageUrl` / `clubKitImagesEnabled`.**
   Чисто аддитивные изменения сгенерированного клиента вслед за OpenAPI-схемой
   (`docs/openapi.yaml`), не заменяют и не осиротят ничего существующего. Потребление этих
   полей во Flutter-виджетах — вне области этого этапа (backend + клиент), поэтому
   «неиспользуемое поле в UI» не считается сиротой на этом этапе.

10. **Недостижимые ветки в изменённых функциях `_with_stand_photos` / `_with_stand_logo`
    (`mock.py`).**
    Просмотрены построчно после замены на `stand_media.media_base_url()` — структура
    `if not base: return ...` сохранена без изменений, новых ранних `return`/`raise`,
    оставляющих хвост мёртвым, нет.

## Под вопросом

Пусто — все находки подтверждены за разумное время.

## Осознанно оставлено

- Упоминания `_stand_media_base` в `.claude/tasks/QFL-W9/checks/stage-7-pro-review.md` и
  `stage-7-dead-code.md` — архивные отчёты прошлого этапа/недели, документируют состояние
  кода на момент своего прогона, не редактируются задним числом.
- Поля `kitImageUrl` / `clubKitImagesEnabled` в сгенерированных Dart-моделях без потребителя
  в UI — публичный контракт клиента (генерируется из `docs/openapi.yaml` через `make
  gen-api`), а не осиротевший символ; потребление — следующий этап того же тикета.
