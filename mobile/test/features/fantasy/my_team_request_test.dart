// Тела запросов «Моей команды» — те, что уходят на сервер НА САМОМ ДЕЛЕ.
//
// Зачем отдельно от тестов экранов. Экраны ходят через поддельный репозиторий,
// то есть проверяют, что и когда приложение решило отправить, но не то, во что
// это превратил сгенерированный клиент. Правка эмблемы на этом и погорела:
// `toJson` у `freezed` пишет ВСЕ поля модели, незаполненное поле уезжало как
// `"name": null`, и DRF отвечал 400 — экранные тесты зеленели, а на устройстве
// эмблема не сохранялась ни разу (найдено живым прогоном, этап 7 недели 9).
//
// Здесь подменяется только транспорт: модель, сериализация и клиент —
// настоящие, ровно те, что собираются `make gen-api`.

import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_client.dart';
import 'package:qfl/features/fantasy/data/my_team_repository.dart';

import '../../support/recording_adapter.dart';

void main() {
  late RecordingAdapter adapter;
  late MyTeamRepository repository;

  setUp(() {
    adapter = RecordingAdapter(body: _myTeamResponse);
    final dio = createDio(baseUrl: 'http://test.local')
      ..httpClientAdapter = adapter;
    repository = MyTeamRepository(api: QflApi(dio, baseUrl: 'http://test.local'));
  });

  Map<String, Object?> lastBody() =>
      (jsonDecode(jsonEncode(adapter.lastRequest.data)) as Map)
          .cast<String, Object?>();

  test('правка эмблемы уходит без единого null в теле', () async {
    await repository.setEmblem(
      name: 'Менің командам',
      symbol: EmblemSymbolEnum.star,
      color: EmblemColorEnum.crimson,
    );

    final body = lastBody();
    expect(
      body.entries.where((entry) => entry.value == null),
      isEmpty,
      reason:
          'DRF отвечает 400 на любое null-поле тела PATCH: для него «поля нет» '
          'и «поле равно null» — разные вещи',
    );
  });

  test('правка эмблемы шлёт символ, цвет и имя команды', () async {
    await repository.setEmblem(
      name: 'Менің командам',
      symbol: EmblemSymbolEnum.star,
      color: EmblemColorEnum.crimson,
    );

    expect(lastBody(), {
      'name': 'Менің командам',
      'emblem_symbol': 'star',
      'emblem_color': 'crimson',
    });
    expect(adapter.lastRequest.method, 'PATCH');
  });
}

/// Ответ `PATCH /fantasy/my-team/` — им же отвечает `GET`.
const _myTeamResponse = <String, Object?>{
  'id': 7,
  'name': 'Менің командам',
  'series': 1,
  'budget_left': '12.5',
  'chips_used': <String, int>{},
  'round': null,
  'squad': null,
  'free_transfers': null,
  'transfer_baseline': null,
  'chip': null,
  'emblem_symbol': 'star',
  'emblem_color': 'crimson',
};
