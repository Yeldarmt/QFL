import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/auth/session_providers.dart';
import 'package:qfl/core/auth/token_store.dart';
import 'package:qfl/core/navigation/unsaved_changes.dart';
import 'package:qfl/features/fantasy/data/my_team_repository.dart';
import 'package:qfl/features/fantasy/my_team_providers.dart';
import 'package:qfl/features/fantasy/squad_draft_providers.dart';

/// Состав из пятнадцати: 1-4-4-2 в старте, по одному на линию на скамейке.
List<SquadPlayer> _rows() {
  PositionEnum position(int id) => switch (id) {
    <= 2 => PositionEnum.gk,
    <= 7 => PositionEnum.def,
    <= 12 => PositionEnum.mid,
    _ => PositionEnum.fwd,
  };
  SquadPlayer row(int id, {required bool starter, int? order}) => SquadPlayer(
    player: PlayerShort(
      id: id,
      name: 'Игрок Номер$id',
      firstName: 'Игрок',
      lastName: 'Номер$id',
      position: position(id),
      photoUrlAvatar: '',
    ),
    club: null,
    isStarter: starter,
    benchOrder: order,
    isCaptain: id == 8,
    isViceCaptain: id == 13,
  );

  return [
    for (final id in [1, 3, 4, 5, 6, 8, 9, 10, 11, 13, 14])
      row(id, starter: true),
    for (final (index, id) in [2, 7, 12, 15].indexed)
      row(id, starter: false, order: index + 1),
  ];
}

MyTeam _team(int id) => MyTeam(
  id: id,
  name: 'Команда $id',
  series: 1,
  budgetLeft: '12.5',
  chipsUsed: const {},
  round: FantasyRoundShort(
    id: 78,
    round: 25,
    deadlineAt: DateTime.utc(2026, 9, 5),
    fixtures: const [],
  ),
  squad: Squad(rows: _rows(), isInherited: false),
  freeTransfers: 1,
  // Базовый набор — тот же состав: правок в туре ещё не делали.
  transferBaseline: const [1, 3, 4, 5, 6, 8, 9, 10, 11, 13, 14, 2, 7, 12, 15],
  chip: null,
  emblemSymbol: EmblemSymbolEnum.shield,
  emblemColor: EmblemColorEnum.gold,
);

/// Репозиторий, отдающий команды по очереди: так выглядит смена аккаунта.
class _Repository implements MyTeamRepository {
  _Repository(this._teams);

  final List<MyTeam> _teams;
  int _call = 0;

  @override
  Future<MyTeam?> fetchMyTeam() async =>
      _teams[(_call++).clamp(0, _teams.length - 1)];

  @override
  Future<MyTeam> createTeam(String name) => throw UnimplementedError();

  @override
  Future<MyTeam> setEmblem({
    required String name,
    required EmblemSymbolEnum symbol,
    required EmblemColorEnum color,
  }) => throw UnimplementedError();

  @override
  Future<SquadUpdated> setSquad(SquadWrite squad) => throw UnimplementedError();

  @override
  Future<MyTeam> playChip(ChipEnum chip) => throw UnimplementedError();

  @override
  Future<MyTeam> cancelChip() => throw UnimplementedError();
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  /// Контейнер с подменённым репозиторием, вошедшим пользователем и прогретой
  /// командой.
  Future<ProviderContainer> container(List<MyTeam> teams) async {
    // Хранилище токенов подменяется всегда: без входа команду вообще не
    // читают, а `tokenStoreProvider` без подмены падает намеренно.
    FlutterSecureStorage.setMockInitialValues({
      'auth.access': 'a1',
      'auth.refresh': 'r1',
    });
    final container = ProviderContainer(
      overrides: [
        tokenStoreProvider.overrideWithValue(await TokenStore.open()),
        myTeamRepositoryProvider.overrideWithValue(_Repository(teams)),
      ],
    );
    addTearDown(container.dispose);
    await container.read(myTeamProvider.future);
    return container;
  }

  test('правка переживает перечитывание ТОЙ ЖЕ команды', () async {
    // «Потянуть вниз» человек делает, чтобы забрать сдвинутый дедлайн, а не
    // чтобы стереть свой состав.
    final ref = await container([_team(7), _team(7)]);
    ref.read(squadDraftProvider.notifier).swap(12, 9);
    expect(ref.read(squadDraftProvider)!.isDirty, isTrue);

    await ref.read(myTeamProvider.notifier).refresh();

    final draft = ref.read(squadDraftProvider)!;
    expect(draft.isDirty, isTrue);
    expect(draft.starters.map((row) => row.player.id), contains(12));
  });

  test('правка НЕ переезжает на другую команду', () async {
    // Сценарий — выход и вход другим номером. Сервер берёт команду от токена,
    // поэтому уцелевший черновик отправил бы состав одного пользователя в
    // команду другого.
    final ref = await container([_team(7), _team(8)]);
    ref.read(squadDraftProvider.notifier).swap(12, 9);
    expect(ref.read(unsavedChangesProvider), isTrue);

    await ref.read(myTeamProvider.notifier).refresh();

    final draft = ref.read(squadDraftProvider)!;
    expect(draft.isDirty, isFalse, reason: 'черновик прежней команды выброшен');
    expect(draft.starters.map((row) => row.player.id), isNot(contains(12)));
    // Флаг тоже снят: иначе оболочка спрашивала бы про правку, которой нет.
    await Future<void>.delayed(Duration.zero);
    expect(ref.read(unsavedChangesProvider), isFalse);
  });

  test('выход из аккаунта роняет команду вместе с правкой', () async {
    final ref = await container([_team(7)]);
    ref.read(squadDraftProvider.notifier).swap(12, 9);

    await ref.read(sessionProvider.notifier).signOut();
    await ref.read(myTeamProvider.future);

    expect(ref.read(myTeamProvider).value, isNull);
    expect(ref.read(squadDraftProvider), isNull);
  });
}
