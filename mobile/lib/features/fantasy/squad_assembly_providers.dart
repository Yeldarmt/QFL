import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/navigation/unsaved_changes.dart';
import 'package:qfl/features/fantasy/data/price_catalog.dart';
import 'package:qfl/features/fantasy/data/squad_assembly.dart';
import 'package:qfl/features/fantasy/my_team_providers.dart';
import 'package:qfl/features/fantasy/price_list_providers.dart';
import 'package:qfl/features/fantasy/squad_draft_providers.dart';

/// Состав, который пользователь собирает прямо сейчас; `null` — собирать
/// нечего: состав уже есть либо открытого тура нет.
///
/// Отдельно от `squadDraftProvider`, потому что это другое состояние экрана, а
/// не другое значение того же: у собираемого состава нет ни старта, ни
/// скамейки, ни повязок, и сохранить его нельзя, пока он не полон. Переход
/// между ними односторонний: пятнадцатый выбранный уезжает в черновик
/// (`SquadDraftController.assemble`), и с этого момента состав правится, а не
/// собирается.
final squadAssemblyProvider =
    NotifierProvider<SquadAssemblyController, SquadAssembly?>(
      SquadAssemblyController.new,
    );

/// Сбор состава из прайс-листа (§4.1).
class SquadAssemblyController extends Notifier<SquadAssembly?> {
  /// Выбранные, переживающие пересборку провайдера.
  SquadAssembly _assembly = const SquadAssembly.empty();

  /// Команда, которой принадлежит сбор.
  int? _teamId;

  @override
  SquadAssembly? build() {
    final team = ref.watch(myTeamProvider).value;
    // Собранное принадлежит команде: выход и вход другим номером роняет
    // команду (`MyTeamController`), и без этой проверки следующий пользователь
    // получил бы чужой недособранный состав.
    if (team?.id != _teamId) {
      _teamId = team?.id;
      _assembly = const SquadAssembly.empty();
      _forgetUnsaved();
    }

    // Черновик появился — значит, состав либо пришёл с сервера, либо только
    // что собран здесь: сбор в обоих случаях закончен.
    if (ref.watch(squadDraftProvider) != null) return null;
    // Писать состав некуда: сервер принимает его только в открытый тур.
    if (team?.round == null) return null;
    // Собирают только с нуля. Состав, пришедший с сервера неполным, собой не
    // подменяется: пятнадцать — единственная длина, которую сервер принимает
    // (`SquadWriteSerializer`), то есть неполный состав в базе означал бы, что
    // разошлись контракт и база, — и спрятать его за пустым полем значило бы
    // спрятать расхождение от того единственного, кто его видит.
    if (team?.squad?.rows.isNotEmpty ?? false) return null;
    return _assembly;
  }

  /// Почему [incoming] нельзя взять сейчас; `null` — можно.
  ///
  /// [replacing] — кого он сменит на своём месте: набор проверяется БЕЗ него,
  /// иначе занятое место читалось бы как «мест этого амплуа нет», а деньги
  /// ушедшего считались бы потраченными.
  PickRefusal? refusalFor(PlayerPrice incoming, {int? replacing}) =>
      _base(replacing)
          ?.refuse(incoming, budget: ref.read(seriesBudgetProvider));

  /// Берёт игрока [incoming] в состав, сменив на его месте [replacing].
  ///
  /// Возвращает причину отказа; `null` — взят. Пятнадцатый выбранный
  /// заканчивает сбор: состав расставляется схемой по умолчанию и уезжает в
  /// черновик, откуда его правят и сохраняют.
  PickRefusal? pick(PlayerPrice incoming, {int? replacing}) {
    final base = _base(replacing);
    if (base == null) return null;

    final budget = ref.read(seriesBudgetProvider);
    final refusal = base.refuse(incoming, budget: budget);
    if (refusal != null) return refusal;

    final next = base.add(incoming, budget: budget);
    if (!next.isFull) {
      _assembly = next;
      state = next;
      _rememberUnsaved();
      return null;
    }

    // Сбор закончен: собранное уезжает в черновик, а здесь остаётся пусто —
    // иначе отказ от правок вернул бы экран к пятнадцати уже перечисленным
    // игрокам, которых на сервере нет.
    _assembly = const SquadAssembly.empty();
    ref.read(squadDraftProvider.notifier).assemble(next.arrange());
    return null;
  }

  /// Набор, к которому примеряется приход: без того, кого он сменяет.
  SquadAssembly? _base(int? replacing) {
    final assembly = state;
    if (assembly == null) return null;
    return replacing == null ? assembly : assembly.remove(replacing);
  }

  /// Убирает игрока [playerId] из собираемого состава.
  void drop(int playerId) {
    final assembly = state;
    if (assembly == null) return;

    _assembly = assembly.remove(playerId);
    state = _assembly;
    if (_assembly.isEmpty) {
      ref.read(unsavedChangesProvider.notifier).set(unsaved: false);
    } else {
      _rememberUnsaved();
    }
  }

  /// Возвращает сбор к пустому полю.
  void discard() {
    _assembly = const SquadAssembly.empty();
    ref.read(unsavedChangesProvider.notifier).set(unsaved: false);
    ref.invalidateSelf();
  }

  /// Недособранный состав — тоже несохранённое: уход в соседний таб теряет
  /// выбранных так же, как теряет перестановки, и спрашивается о нём тем же
  /// диалогом (`unsavedChangesProvider`, этап 4b).
  void _rememberUnsaved() => ref
      .read(unsavedChangesProvider.notifier)
      .set(unsaved: true, onDiscard: discard);

  /// Снимает флаг, когда сбор исчез не по воле человека (смена команды).
  ///
  /// Отложено на конец кадра: менять чужой провайдер во время `build` Riverpod
  /// запрещает.
  void _forgetUnsaved() {
    unawaited(
      Future.microtask(() {
        if (ref.mounted) {
          ref.read(unsavedChangesProvider.notifier).set(unsaved: false);
        }
      }),
    );
  }
}
