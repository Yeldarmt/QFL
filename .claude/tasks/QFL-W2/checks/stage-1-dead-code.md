# Dead-code — QFL-W2, этап 1

База: `git diff main` (uncommitted + untracked). Диф этапа: удалён `backend/scripts/_rsc.py`,
`apps/providers/scraper.py` → `apps/providers/kff/provider.py`, добавлены `apps/providers/kff/{client,rsc}.py`.

## Результат: 0 удалить / 1 под вопросом

Осиротевших символов, файлов или ключей от этого дифа не найдено. Единственный пункт —
неиспользуемый параметр конструктора нового класса, помечен «под вопросом», не «удалить»
(добавленная, а не осиротевшая возможность; удалять чужой DI-паттерн без запроса не стал).

| # | Что | Где | Почему осиротело | Как проверено | Уверенность |
|---|-----|-----|------------------|---------------|-------------|
| — | нет находок для «удалить» | — | — | — | — |

## Под вопросом

1. **`client: httpx.Client | None = None`** — параметр конструктора `KffClient`
   (`backend/apps/providers/kff/client.py:86`). Используется только внутри самого класса
   (`_request_once`: `client = self._client or httpx.Client(...)`), но ни одного вызова
   `KffClient(client=...)` в репозитории нет: `grep -rn "client=" --include="*.py"` даёт только
   `sleep=waits.append` в `tests/test_kff_client.py`. Тесты мокают сеть через `respx.mock` на
   уровне транспорта httpx, а не инъекцией клиента — ветка `self._client is not None` (и
   парное `if self._client is None: client.close()`) сейчас не проходится ни продакшен-, ни
   тест-кодом. Не включаю в «удалить»: это стандартный DI-сшив по образцу уже принятого `sleep`
   параметра того же конструктора, мог быть добавлен намеренно под будущий тест/переиспользование
   httpx.Client между запросами — решение по нему нужно у автора этапа, а не от чекера.

## Осознанно оставлено

- **`apps.providers.kff.rsc.cache_keys`/`flight`/`json_after`/`dict_after` без продакшен-потребителя
  в `ScraperProvider`.** `apps/providers/kff/provider.py` (`ScraperProvider`) на этом этапе — всё ещё
  шесть заглушек `NotImplementedError`/`NotSupportedByProviderError`, клиент и разбор RSC не
  вызывает. Ожидаемо: по `.claude/tasks/QFL-W2/STAGES.md` этап 1 — «HTTP-клиент источника и разбор
  RSC в рантайме», реализация шести методов `ScraperProvider` на этом клиенте — предмет этапа 2
  («ScraperProvider — шесть методов §5.1», `status: todo`). Модуль used-но тестами
  (`tests/test_kff_rsc.py`, `tests/test_kff_client.py`) и dev-скриптами
  (`scripts/probe_source.py`, `scripts/build_mock_fixtures.py`, `scripts/audit_event_types.py`) —
  не мёртв, просто ещё не подключён к продакшен-пути внутри этого же тикета.
- **`probe_source.extract_next_data`** (Pages Router `__NEXT_DATA__`) — вызывается в `main()`
  (`scripts/probe_source.py:99`), веток не теряет; докстрока прямо объясняет: у kffleague.kz сейчас
  этого формата нет, функция — защитный код на случай отката сайта на Pages Router. Не дотягивает
  до «недостижимо»: путь реально исполняется при каждом запуске скрипта, просто обычно возвращает
  `None`.
- **`BASE_URL` в `scripts/probe_source.py` дублирует значение в `apps/providers/kff/client.py`.**
  Не дубль поведения: `probe_source.py` явно документирует независимость от рантайм-политики
  («копий этой политики в скриптах нет намеренно: две копии разъезжаются») — здесь дублируется только
  URL-литерал для CLI (`--robots`/`--sitemap`), не логика (rate limit/robots-guard/ретраи живут
  только в `client.py`). Используется в обоих местах:
  `scripts/probe_source.py` (main) и импортируется в `scripts/audit_event_types.py`
  (`from scripts.probe_source import BASE_URL, CACHE_DIR, fetch`) — не осиротевшая константа.
- **`hashlib`, `os`, `typing.TYPE_CHECKING` в `probe_source.py`** — все используются:
  `hashlib.sha256` в `cache_path()`, `os.environ.setdefault` в `_client()`,
  `TYPE_CHECKING` держит импорт `KffClient` только для аннотации `_client() -> KffClient`
  без реального импорта Django-зависимого модуля на верхнем уровне скрипта.
- **`ProviderError`, `NotSupportedByProviderError`, `ProviderUnavailableError` (вернулась в этом
  этапе), `DisallowedPathError`, `SourceUnreachableError`, `RscFormatError`** — у всех есть
  потребитель и тест: `ProviderUnavailableError` — `apps/providers/kff/client.py` (базовый класс
  `DisallowedPathError`/`SourceUnreachableError`, поднимается напрямую при HTTP-ошибках/редиректах)
  + `tests/test_kff_client.py` (10+ `pytest.raises`); `NotSupportedByProviderError` —
  `apps/providers/kff/provider.py:52` + `tests/test_providers.py:73`; `RscFormatError` —
  `apps/providers/kff/rsc.py` (4 места) + `tests/test_kff_rsc.py` (3 теста на форматные ошибки).
  Ни один класс не осиротел.
- **`MAX_REDIRECTS`, `DEFAULT_CACHE_TTL_SEC`, `BREAKER_CACHE_KEY`, `BREAKER_OPEN_KEY`,
  `BREAKER_THRESHOLD`, `BREAKER_COOLDOWN_SEC` в `client.py`** — все используются внутри
  `KffClient`/`cache_ttl_for` (`grep` по файлу подтверждает каждое имя минимум дважды: объявление +
  использование); `BREAKER_THRESHOLD` дополнительно импортирован в `tests/test_kff_client.py`.
- **`backend/scripts/__init__.py`** (новый файл) — не декоративный: докстрока и `STAGES.md`
  объясняют, что скрипты теперь запускаются как `python -m scripts.probe_source ...` из корня
  `/app`, а импорты рантайма (`apps.providers.kff.*`) работают без правки `sys.path` только если
  `scripts/` — пакет. Нужен.
- **`backend/tests/fixtures/rsc/match_slice.txt`** — читается в `tests/test_kff_rsc.py:9`
  (`FIXTURE = Path(...) / "fixtures" / "rsc" / "match_slice.txt"`), используется во всех тестах
  модуля. Не мёртв.
- **Упоминания `scripts/_rsc.py` и `apps/providers/scraper.py`, оставшиеся в
  `.claude/tasks/QFL-W1/**` и `.claude/tasks/QFL-W2/{STAGES,FEATURE-MAP}.md`** — это
  журнал/план задачи (markdown, не код), описывающий состояние ДО переезда; не код-ссылки на
  удалённые модули, апдейтить их — не задача dead-code чекера.
- **`backend/.probe-cache/`** (десятки `.html`/`.json`/`.txt` файлов) — не отслеживается git
  (`.gitignore:56: .probe-cache/`), в диф не входит, это личный дисковый кеш пробника у
  исполнителя этапа. Вне области проверки: не часть репозитория.

## Что смотрел, но не нашёл проблем

- Второй разбор `flight`/`json_after`/`cache_keys`/`dict_after` где-либо кроме
  `apps/providers/kff/rsc.py`: `scripts/build_mock_fixtures.py` и `scripts/audit_event_types.py`
  импортируют `flight`/`json_after` из рантайм-модуля (`from apps.providers.kff.rsc import ...`);
  локальная функция `dict_after` в `build_mock_fixtures.py` — не копия разбора (тонкая обёртка над
  импортированным `json_after` с `SystemExit` вместо исключения для CLI), и не тронута этим дифом
  (`git diff main -- scripts/build_mock_fixtures.py` меняет только 2 строки: докстроку запуска и
  путь импорта) — пре-существующий код, вне скоупа «осиротело из-за этой задачи».
- Остаточные импорты `from _rsc import ...` или `apps.providers.scraper` в коде (`.py`) — 0 хитов
  по всему репозиторию; единственные совпадения — markdown-журналы задачи.
