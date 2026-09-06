import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/analytics/analytics_event.dart';
import 'package:qfl/core/analytics/analytics_providers.dart';
import 'package:qfl/core/navigation/unsaved_changes.dart';
import 'package:qfl/features/fantasy/data/price_catalog.dart';
import 'package:qfl/features/fantasy/data/squad_draft.dart';
import 'package:qfl/features/fantasy/my_team_providers.dart';
import 'package:qfl/features/fantasy/price_list_providers.dart';

/// Состав, который пользователь правит прямо сейчас; `null` — править нечего.
///
/// Черновик держится здесь, а не в состоянии виджета, по двум причинам, и обе
/// внешние по отношению к экрану: спросить «есть ли несохранённое» должна
/// нижняя навигация перед сменой таба, а сохранение — это запрос, то есть
/// репозиторий (§11: логики в виджетах не держим).
final squadDraftProvider = NotifierProvider<SquadDraftController, SquadDraft?>(
  SquadDraftController.new,
);

/// Правка состава: перестановки, повязки, сохранение.
class SquadDraftController extends Notifier<SquadDraft?> {
  /// Черновик, переживающий пересборку: правки не принадлежат кадру экрана.
  SquadDraft? _draft;

  /// Команда, которой принадлежит черновик.
  int? _teamId;

  @override
  SquadDraft? build() {
    final team = ref.watch(myTeamProvider).value;
    // Приехала другая команда — правки к ней не относятся ни в каком смысле.
    // Случай не выдуманный: выход и вход другим номером роняет команду
    // (`MyTeamController`), и без этой проверки следующий пользователь получил
    // бы чужой состав с живой кнопкой «сохранить».
    if (team?.id != _teamId) {
      _teamId = team?.id;
      _draft = null;
      _forgetUnsaved();
    }

    final edited = _draft;
    // Начатая правка переживает перечитывание ТОЙ ЖЕ команды. «Потянуть вниз»
    // человек делает, чтобы забрать сдвинутый дедлайн, а не чтобы стереть свой
    // состав, и молча заменить его серверным значило бы наказать за жест.
    if (edited != null && edited.isDirty) return edited;
    // Тура нет — правки нет: писать состав некуда, сервер принимает его только
    // в открытый тур.
    return _draft = team?.round == null ? null : SquadDraft.of(team?.squad);
  }

  /// Снимает флаг несохранённого, когда черновик исчез не по воле человека.
  ///
  /// Отложено на конец кадра: менять чужой провайдер во время `build` Riverpod
  /// запрещает, а узнать о смене команды раньше здесь негде.
  void _forgetUnsaved() {
    unawaited(
      Future.microtask(() {
        if (ref.mounted) {
          ref.read(unsavedChangesProvider.notifier).set(unsaved: false);
        }
      }),
    );
  }

  /// Меняет игроков [a] и [b] местами; возвращает причину отказа, если схема
  /// §4.1 такой перестановки не допускает.
  SquadProblem? swap(int a, int b) {
    final draft = state;
    if (draft == null) return null;

    final outcome = draft.swap(a, b);
    if (outcome.refusal == null) _apply(outcome.draft);
    return outcome.refusal;
  }

  /// Ставит на состав только что собранные [rows] (`SquadAssembly.arrange`).
  ///
  /// Переход от сбора к правке: с этого момента пятнадцать выбранных живут как
  /// обычный черновик — с перестановками, повязками и кнопкой сохранения.
  void assemble(List<SquadPlayer> rows) => _apply(SquadDraft.assembled(rows));

  /// Меняет игрока [outgoing] на [incoming] — трансфер (§4.1).
  ///
  /// Возвращает причину отказа; `null` — замена принята. Отказ считается по
  /// прайс-листу (деньги, лимит клуба, амплуа), и считается ЗДЕСЬ, а не в
  /// экране: то же правило применяет сбор состава, и две копии однажды
  /// разошлись бы в том, четвёртого игрока клуба запрещать или пятого.
  PickRefusal? replace(int outgoing, PlayerPrice incoming) {
    final refusal = refusalFor(incoming, replacing: outgoing);
    if (refusal != null) return refusal;

    final draft = state;
    if (draft != null) _apply(draft.replace(outgoing, incoming));
    return null;
  }

  /// Почему [incoming] нельзя поставить вместо [replacing]; `null` — можно.
  ///
  /// Тем же правилом, что применяет [replace]: список прайс-листа красит
  /// строки этим ответом, и вторая копия правила однажды показала бы
  /// доступным того, кого замена не примет.
  PickRefusal? refusalFor(PlayerPrice incoming, {required int replacing}) {
    final draft = state;
    if (draft == null) return null;

    return refuseToPick(
      incoming: incoming,
      // Набор БЕЗ выбывающего: правило одно на замену и на добавление, и
      // уходящий игрок ни в деньгах, ни в лимите клуба уже не участвует.
      squad: draft.playerIds..remove(replacing),
      catalog: ref.read(priceCatalogProvider),
      budget: ref.read(seriesBudgetProvider),
      // Место ровно одно и ровно того амплуа, которое освободил ушедший:
      // защитник, заменённый полузащитником, ломает схему §4.1 (2-5-5-3), и
      // такой состав сервер отклонит кодом `squad_scheme`.
      quotaLeft: incoming.position == draft.positionOf(replacing) ? 1 : 0,
    );
  }

  /// Назначает игрока [playerId] капитаном.
  void setCaptain(int playerId) {
    final draft = state;
    if (draft == null) return;

    // Событие уходит по жесту человека, а не при сохранении, и только когда
    // капитан действительно сменился: повторный выбор того же игрока — это
    // закрытое меню, а не смена капитана, и в отчёте он был бы шумом.
    if (draft.captainId != playerId) {
      ref.read(analyticsProvider).send(
            AnalyticsEvent.captainChanged(
              round: ref.read(myTeamProvider).value?.round?.round,
            ),
          );
    }
    _apply(draft.withCaptain(playerId));
  }

  /// Назначает игрока [playerId] вице-капитаном.
  void setViceCaptain(int playerId) {
    final draft = state;
    if (draft != null) _apply(draft.withViceCaptain(playerId));
  }

  /// Возвращает состав к тому, что лежит на сервере.
  void discard() {
    _draft = null;
    ref.read(unsavedChangesProvider.notifier).set(unsaved: false);
    ref.invalidateSelf();
  }

  /// Отправляет состав на сервер и перечитывает команду.
  ///
  /// Перечитывает, а не собирает новое состояние из ответа: `SquadUpdated`
  /// отдаёт цену трансферов и остаток бюджета, но не состав, и склейка
  /// «локальные правки плюс два поля ответа» была бы вторым источником правды
  /// рядом с тем, который и так читается без кеша.
  ///
  /// Отказ не глотает: экран показывает его подписью кода и **оставляет
  /// правки на месте** — потерять их молча хуже, чем показать неудачу.
  Future<void> save() async {
    final draft = state;
    if (draft == null || !draft.isDirty || draft.problem != null) return;

    // Команда читается ДО отправки: после неё состав у команды уже есть, и
    // «первое ли это сохранение» отличить будет нечем.
    final team = ref.read(myTeamProvider).value;
    final updated =
        await ref.read(myTeamRepositoryProvider).setSquad(draft.toWrite());
    _report(team: team, outcome: updated.transfers);
    _draft = null;
    ref.read(unsavedChangesProvider.notifier).set(unsaved: false);
    await ref.read(myTeamProvider.notifier).refresh();
    // Пересборка нужна явно: модели контракта сравниваются по значению, и
    // команда, вернувшаяся с сервера ТОЙ ЖЕ, слушателей не будит — черновик
    // остался бы на экране вместе с кнопкой сохранения уже сохранённого.
    ref.invalidateSelf();
  }

  /// Отправляет события §9 о сохранённом составе.
  ///
  /// Число трансферов берётся из ответа сервера, а не из предпросмотра на
  /// экране: считает их всё равно движок (`transfers.record_transfers`), и
  /// расхождение клиентской оценки с начисленным штрафом в отчёте выглядело
  /// бы правкой правил начисления, которой не было.
  void _report({required MyTeam? team, required TransferOutcome outcome}) {
    final round = team?.round?.round;
    final analytics = ref.read(analyticsProvider);

    [
      AnalyticsEvent.squadSaved(round: round, isFirst: team?.squad == null),
      // Сбор команды с нуля трансферами не считается — ни здесь, ни в движке:
      // сравнивать было не с чем, и штрафа за него нет.
      if (outcome.transfers > 0)
        AnalyticsEvent.transferMade(
          round: round,
          transfers: outcome.transfers,
          cost: outcome.cost,
        ),
    ].forEach(analytics.send);
  }

  void _apply(SquadDraft draft) {
    _draft = draft;
    state = draft;
    ref
        .read(unsavedChangesProvider.notifier)
        .set(unsaved: draft.isDirty, onDiscard: discard);
  }
}
