# Dead code — QFL-W7, этап 2 «Контракт устройства /devices/ и Sentry»

База: `git diff 0dd8d20` (untracked + modified, рабочее дерево). Этап преимущественно
аддитивный (оживление `Device`), поэтому смотрел не на осиротевшие символы (удалений почти
нет), а на обратный класс — новое, у чего нет ни одного вызова из продакшн-кода.

## Итог: 0 удалить / 1 под вопросом (не подтверждён как мёртвый — это заявленное решение) / список ниже

| # | Что | Где | Почему мог быть сиротой | Как проверено | Уверенность |
|---|-----|-----|--------------------------|----------------|-------------|
| 1 | `deactivate_device()` | `backend/apps/devices/services.py:121` | Нет вызовов ни из вьюх, ни из urls.py — вызывается только из `backend/tests/test_devices_services.py` (3 места) | `grep -rn "deactivate_device" --include="*.py" .` по всему репо → только тесты и определение. Эндпоинта под него нет ни в `apps/devices/urls.py`, ни в `api_urls.py`. Докстрока функции сама объясняет: «Эндпоинта у этого нет и не должно быть — о мёртвом токене узнаёт отправитель пушей (этап 3 недели 7)» | Подтверждаю заявленное — это единственный такой символ в дифе (см. ниже разбор остальных) |

Больше кандидатов «добавлено, но не вызывается» не нашёл — расписываю проверку по каждому
из перечисленных мест, чтобы не полагаться на утверждение без grep:

- `push_categories.py::PushCategory` — используется в тестах (`test_devices_api.py`) и как
  источник значений в `known_categories()`/`resolve_push_settings()`.
- `push_categories.py::known_categories` — вызывается в `serializers.py:73,77`
  (`validate_push_settings`).
- `push_categories.py::resolve_push_settings` — вызывается в `serializers.py:134`
  (`DeviceSerializer.to_representation`).
- `config/sentry.py::init_sentry` — вызывается в `config/settings/dev.py:33` и
  `config/settings/prod.py:24` (оба подключены `SENTRY_DSN/SENTRY_ENVIRONMENT/SENTRY_TRACES_SAMPLE_RATE`
  из `base.py`, добавлены тем же дифом).
- `config/sentry.py::scrub_event` — передаётся как `before_send`/`before_send_transaction` в
  `init_sentry()` (не прямой вызов, но это точка использования — sentry_sdk дергает колбэк сам).
- `config/sentry.py::drop_secret_logs` — передаётся как `before_breadcrumb` там же.
- `SECRET_KEYS`, `SECRET_LOGGER_PREFIXES`, `MASK` — используются внутри `_scrub`/`drop_secret_logs`
  в том же файле; `MASK` дополнительно импортируется в `tests/test_sentry_scrub.py` для ассертов.
- `apps/devices/checks.py::check_monitoring_config` — регистрируется в `apps/devices/apps.py:12`
  (`register(check_monitoring_config)` внутри `AppConfig.ready()`), т.е. вызывается Django-чеклистом
  на старте, плюс покрыт тестами.
- `DeviceRegistrationSerializer` — используется как `request=` в `views.py:43` и напрямую
  инстанцируется в `views.py:52`.
- `DeviceSerializer` — базовый класс для представления ответа, используется в `views.py:45,46,63,82,93`.
- `DeviceTokenSerializer` — тело `DeviceDetachView`, `views.py:81,85`.
- `DeviceRegisterView`, `DeviceDetachView` — обе подключены в `apps/devices/urls.py:18-19`,
  которые в свою очередь включены в `backend/config/api_urls.py` (`path("", include("apps.devices.urls"))`).

Как проверял (команды): `grep -rn "<имя>" --include="*.py" .` по всему репозиторию для каждого
символа выше плюс чтение diff `config/settings/{base,dev,prod}.py` и `config/api_urls.py`
целиком — все точки подключения увидены глазами, не только по grep.

## Mobile: сгенерированный клиент — проверка на промежуточную версию контракта

Проверял `mobile/lib/api/` на следы промежуточного состояния (один сериализатор на
запрос+ответ, до разделения на `DeviceRegistrationSerializer`/`DeviceSerializer`).

- Untracked модели в дереве: `device.dart`, `device_registration.dart`, `device_token.dart`,
  `platform_enum.dart` (плюс их `.g.dart`/`.freezed.dart`, которые в `.gitignore` по
  `mobile/.gitignore:53-54` — не коммитятся, но физически лежат в рабочем дереве и я их прочитал).
- `mobile/lib/api/clients/v1_client.dart` (diff от `0dd8d20`) содержит ровно два метода —
  `v1DevicesCreate(DeviceRegistration) → Device` и `v1DevicesDetachCreate(DeviceToken) → Device` —
  что соответствует финальному, разделённому контракту, а не промежуточному «одна модель на всё».
- `mobile/lib/api/export.dart` экспортирует те же три модели + `platform_enum.dart`, лишних
  экспортов (например, единого `device_write.dart` или подобного) нет.
- `docs/openapi.yaml` содержит схемы `Device` (1209), `DeviceRegistration` (1260),
  `DeviceToken` (1296) — три схемы, что бьётся с текущими Dart-моделями 1:1.
- Сгенерированный `v1_client.g.dart` (не в git, но в рабочем дереве) ссылается только на
  `Device`/`DeviceRegistration`/`DeviceToken` — никаких упоминаний одной общей модели.
- `find mobile -iname "*device*"` — ничего лишнего сверх ожидаемого набора (плюс кэш
  `.dart_tool/build/generated/.../device*` — это build-артефакт инкрементального рантайма
  build_runner, а не осиротевший исходник).

Вывод: промежуточной версии клиента в дереве не осталось, регенерация в этом же этапе прошла
консистентно.

## Под вопросом

- Ничего не осталось под вопросом сверх пункта 1 (который явлется заявленным решением, а не
  находкой) — все остальные добавленные символы нашли call-site в проверке выше.

## Осознанно оставлено

- `apps/devices/services.py::deactivate_device` — вызывается только из
  `backend/tests/test_devices_services.py`. Заявлено оркестратором и подтверждено мной как
  единственный такой случай в дифе: эндпоинта нет намеренно (kickoff-решение №7), деактивация
  токена управляется отправителем пушей от FCM, который появится на этапе 3 этой же недели.
  Не удалять.
