import 'package:drift/drift.dart';
import 'package:drift_flutter/drift_flutter.dart';

part 'cache_database.g.dart';

/// Ответы бэкенда, сохранённые, чтобы экран открывался без сети (§3.4).
///
/// Тело ответа лежит целиком, а не разложенным по колонкам (решение kickoff
/// этапа 4): модели генерируются из `docs/openapi.yaml`, и таблица с теми же
/// полями стала бы второй схемой, расходящейся с контрактом при каждой
/// перегенерации клиента. Выборок, которых нет в API, экраны не делают —
/// «матчи тура» это запрос `?round=`, а не `WHERE`.
class CachedResponses extends Table {
  /// Запрос, ответ на который сохранён: путь, параметры и язык ответа.
  TextColumn get key => text()();

  /// Тело ответа как JSON.
  TextColumn get body => text()();

  /// Когда ответ пришёл — по часам клиента.
  DateTimeColumn get fetchedAt => dateTime()();

  @override
  Set<Column<Object>> get primaryKey => {key};
}

/// База офлайн-кеша.
@DriftDatabase(tables: [CachedResponses])
class CacheDatabase extends _$CacheDatabase {
  /// Открывает базу приложения.
  ///
  /// Готовый [executor] передают тесты — им нужна база в памяти, а не файл в
  /// каталоге приложения.
  CacheDatabase([QueryExecutor? executor])
      : super(executor ?? openCacheDatabase());

  @override
  int get schemaVersion => 1;

  @override
  MigrationStrategy get migration => MigrationStrategy(
        onUpgrade: (migrator, from, to) async {
          // Это кеш, а не хранилище: пересобрать его дешевле, чем писать
          // миграцию, а данные вернутся первым же удачным запросом. Схема
          // здесь меняется при каждой правке контракта, и миграция под чужой
          // JSON всё равно ничего не сохранила бы.
          for (final table in allTables) {
            await migrator.deleteTable(table.actualTableName);
          }
          await migrator.createAll();
        },
      );

  /// Сохранённый ответ или `null`, если такого запроса в кеше нет.
  Future<CachedResponse?> readResponse(String key) =>
      (select(cachedResponses)..where((row) => row.key.equals(key)))
          .getSingleOrNull();

  /// Кладёт ответ в кеш, затирая предыдущий с тем же ключом.
  Future<void> writeResponse(CachedResponse response) =>
      into(cachedResponses).insertOnConflictUpdate(response);

  /// Убирает ответ — им пользуются, когда тело не разобралось.
  Future<void> deleteResponse(String key) =>
      (delete(cachedResponses)..where((row) => row.key.equals(key))).go();
}

/// Открывает базу кеша на текущей платформе.
///
/// В браузере SQLite — это WebAssembly, и его неоткуда взять, кроме как
/// загрузить: `sqlite3.wasm` и `drift_worker.js` лежат в `mobile/web/` рядом
/// с `index.html` (решение kickoff этапа 4 — без них офлайн на web не
/// проверяется ничем, кроме сборки на устройстве, а её на этой машине нет).
QueryExecutor openCacheDatabase() => driftDatabase(
      name: 'qfl_cache',
      web: DriftWebOptions(
        sqlite3Wasm: Uri.parse('sqlite3.wasm'),
        driftWorker: Uri.parse('drift_worker.js'),
      ),
    );
