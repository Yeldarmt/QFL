import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/auth/account_guard.dart';
import 'package:qfl/core/l10n/error_labels.dart';
import 'package:qfl/core/money/money.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/time/time_providers.dart';
import 'package:qfl/core/widgets/busy_filled_button.dart';
import 'package:qfl/core/widgets/load_failure_view.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/features/fantasy/data/pick_refusal_label.dart';
import 'package:qfl/features/fantasy/data/price_catalog.dart';
import 'package:qfl/features/fantasy/data/round_lock.dart';
import 'package:qfl/features/fantasy/data/transfer_diff.dart';
import 'package:qfl/features/fantasy/my_team_providers.dart';
import 'package:qfl/features/fantasy/price_list_providers.dart';
import 'package:qfl/features/fantasy/squad_draft_providers.dart';
import 'package:qfl/features/fantasy/squad_summary_providers.dart';
import 'package:qfl/features/fantasy/squad_view_providers.dart';
import 'package:qfl/features/fantasy/widgets/player_panel_sheet.dart';
import 'package:qfl/features/fantasy/widgets/player_picker_sheet.dart';
import 'package:qfl/features/fantasy/widgets/squad_field.dart';
import 'package:qfl/features/fantasy/widgets/squad_view_switch.dart';
import 'package:qfl/features/fantasy/widgets/transfer_confirm_sheet.dart';
import 'package:qfl/features/fantasy/widgets/transfers_header.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Трансферы: тот же состав, но с ценами и с шагом подтверждения (§4.1).
///
/// Отдельным экраном, а не режимом «Моей команды» (нарезка недели 11, снимок
/// `17.17.50.jpg`): замена игрока — решение о деньгах и очках, и принимают его
/// по ценам всех пятнадцати сразу, а не по одной карточке. На «Моей команде»
/// замены больше нет вовсе (решение kickoff этапа 1): два входа в одно
/// действие пришлось бы объяснять, а цена трансфера видна была бы в двух
/// местах.
///
/// Состав здесь тот же самый — `squadDraftProvider`, — и это главное: правка,
/// начатая на трансферах, видна на «Моей команде» и наоборот, а сохранение
/// одно на оба экрана.
class TransfersScreen extends StatelessWidget {
  /// Создаёт экран трансферов.
  const TransfersScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);

    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.transfersTitle),
        actions: [
          // Второй вход в полноэкранный прайс-лист (kickoff этапа 2 недели
          // 12b, первый — с дома): здесь уже листают игроков через
          // `showPlayerPicker`, и справочная витрина без ограничения по
          // амплуа — соседнее действие, а не отдельный поход через дом.
          IconButton(
            onPressed: () => context.push(AppRoutes.fantasyPriceList),
            tooltip: l10n.fantasyPriceListTitle,
            icon: const Icon(Icons.list_alt_outlined),
          ),
        ],
      ),
      // Как и «Моя команда», экран требует аккаунта (§4.5).
      body: const AccountGuard(child: _Transfers()),
    );
  }
}

class _Transfers extends ConsumerWidget {
  const _Transfers();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppL10n.of(context);

    return switch (ref.watch(myTeamProvider)) {
      // Команды нет — трансферам не из чего исходить. Форму заведения здесь
      // НЕ показываем, в отличие от «Моей команды»: команда заводится там, и
      // вторая форма того же означала бы два места, где она создаётся.
      AsyncData(value: null) => StatusView(
        icon: Icons.groups_outlined,
        title: l10n.transfersNoTeamTitle,
        body: l10n.transfersNoTeamBody,
      ),
      AsyncData(:final value?) => _Board(team: value),
      AsyncError(:final error) => LoadFailureView(
        error: error,
        onRetry: () => ref.invalidate(myTeamProvider),
      ),
      _ => const Center(child: CircularProgressIndicator()),
    };
  }
}

/// Поле с ценами, шапка и подтверждение правки.
///
/// `StatefulWidget` ради заморозки и хода сохранения — по тем же причинам, по
/// которым они есть у «Моей команды»: дедлайн может пройти при открытом
/// экране, и тур закрывается без перезагрузки.
class _Board extends ConsumerStatefulWidget {
  const _Board({required this.team});

  final MyTeam team;

  @override
  ConsumerState<_Board> createState() => _BoardState();
}

class _BoardState extends ConsumerState<_Board> {
  late bool _isLocked;
  bool _isSaving = false;

  /// Сохранение отклонено, а правки остались на экране.
  bool _saveFailed = false;

  @override
  void initState() {
    super.initState();
    _isLocked = _lockedNow();
  }

  @override
  void didUpdateWidget(_Board oldWidget) {
    super.didUpdateWidget(oldWidget);
    // Приехал другой тур — прежняя заморозка к нему не относится.
    if (oldWidget.team.round?.id != widget.team.round?.id) {
      _isLocked = _lockedNow();
      _saveFailed = false;
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final round = widget.team.round;
    if (round == null) {
      return StatusView(
        icon: Icons.event_busy_outlined,
        title: l10n.fantasyNoRoundTitle,
        body: l10n.fantasyNoRoundBody,
      );
    }

    final draft = ref.watch(squadDraftProvider);
    // Черновика нет — состав ещё не собран: `SquadDraft.of` не строится, пока
    // в нём не одиннадцать и четверо. Трансферов у такого состава не бывает
    // по определению — менять пока не на что, — и собирают его на «Моей
    // команде», а не здесь: сбор и замена это разные действия, и второй вход
    // в сбор означал бы второе место, где он живёт.
    if (draft == null) {
      return StatusView(
        icon: Icons.checklist_outlined,
        title: l10n.transfersNoSquadTitle,
        body: l10n.transfersNoSquadBody,
        action: FilledButton(
          onPressed: () => context.go(AppRoutes.fantasyTeam),
          child: Text(l10n.transfersGoToSquad),
        ),
      );
    }

    final editable = _isLocked ? null : draft;
    final preview = ref.watch(transferPreviewProvider);
    final diff = ref.watch(transferDiffProvider);
    final isDirty = draft.isDirty;
    final problem = isDirty ? draft.problem : null;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        TransfersHeader(
          round: round,
          freeTransfers: widget.team.freeTransfers,
          preview: preview,
          // Бюджет сервера — запасной путь: он верен для сохранённого состава
          // и не знает лишь о несохранённом (`draftBudgetLeftProvider` не
          // считает, пока не доехал прайс-лист).
          budgetLeft:
              ref.watch(draftBudgetLeftProvider) ??
              Money.parse(widget.team.budgetLeft),
          onDeadlinePassed: _onDeadlinePassed,
        ),
        SquadViewSwitch(
          mode: ref.watch(squadViewModeProvider),
          onChanged: ref.read(squadViewModeProvider.notifier).show,
        ),
        Expanded(
          child: RefreshIndicator(
            onRefresh: ref.read(myTeamProvider.notifier).refresh,
            child: SquadField(
              layout: draft.layout,
              isLocked: _isLocked,
              mode: ref.watch(squadViewModeProvider),
              opponents: ref.watch(roundOpponentsProvider),
              // Цены — главное отличие этого поля от поля «Моей команды»:
              // по ним здесь и принимают решение (снимок `17.17.50.jpg`).
              prices: ref.watch(priceCatalogProvider),
              problem: problem,
              isSaveRefused: _saveFailed && isDirty,
              onPlayer: _onPlayer,
              // Перестановок тут нет: старт и скамейку правят на «Моей
              // команде», а здесь меняют игрока на игрока. Поэтому поле
              // получает только тап, без `editing`.
            ),
          ),
        ),
        // Кнопка подтверждения — внизу, как в FPL (`Next` на снимке), а не в
        // шапке, как сохранение на «Моей команде»: здесь она завершает
        // последовательность «выбрал — увидел цену — подтвердил», а не висит
        // над ней.
        //
        // На открытом туре она стоит ВСЕГДА и гаснет, когда подтверждать
        // нечего, — как на снимке и как записано в критериях приёмки. Прятать
        // её было бы хуже: человек, сделавший замену, не знает заранее, где
        // появится кнопка, и ищет её глазами вместо того, чтобы нажать.
        // Погашенная она при этом обещает не действие, а условие — то же
        // самое делает кнопка сохранения на «Моей команде» при отказе схемы.
        if (editable != null)
          SafeArea(
            top: false,
            child: Padding(
              padding: const EdgeInsets.all(AppSpacing.lg),
              child: BusyFilledButton(
                label: l10n.transfersNext,
                // Гаснет в трёх случаях: правок нет, схема сломана (почему
                // именно — объясняет плашка над полем) или дифф ещё не по
                // чему посчитать.
                onPressed: isDirty && problem == null && diff != null
                    ? () => _confirm(diff)
                    : null,
                isBusy: _isSaving,
              ),
            ),
          ),
      ],
    );
  }

  /// Тап по игроку: открыть его панель с заменой.
  ///
  /// Обмена местами здесь нет, поэтому тап значит ровно одно — в отличие от
  /// «Моей команды», где тот же жест то открывает панель, то завершает
  /// начатый обмен.
  Future<void> _onPlayer(SquadPlayer player) {
    final playerId = player.player.id;

    return showPlayerPanel(
      context,
      player: player,
      // Навигация — на контексте ЭКРАНА, а не панели: панель к этому моменту
      // уже закрывается вместе со своим контекстом.
      onProfile: () => context.push(AppRoutes.player(playerId)),
      actions: _isLocked
          ? null
          : PlayerPanelActions.transfers(onReplace: () => _replace(player)),
    );
  }

  /// Открывает прайс-лист линии, чтобы поменять выбранного игрока.
  ///
  /// Замена, а не покупка: у собранного состава свободных мест нет, и
  /// пришедший занимает место ушедшего — вместе с его ролью в старте или
  /// очередью на скамейке.
  Future<void> _replace(SquadPlayer outgoing) {
    final notifier = ref.read(squadDraftProvider.notifier);
    final id = outgoing.player.id;

    return showPlayerPicker(
      context,
      position: outgoing.player.position,
      refuse: (price) => notifier.refusalFor(price, replacing: id),
      onPick: (price) => _tellRefusal(notifier.replace(id, price)),
      affordable: ref.read(affordableProvider(id)),
      replacing: outgoing.player.lastName,
    );
  }

  /// Показывает цену правки и, если человек согласен, записывает состав.
  Future<void> _confirm(TransferDiff diff) async {
    if (_isSaving) return;
    if (!await showTransferConfirm(context, diff: diff)) return;
    if (!mounted) return;
    await _save();
  }

  Future<void> _save() async {
    final l10n = AppL10n.of(context);
    // Отправитель сообщений берётся ДО запроса: перечитывание команды после
    // сохранения может увести экран в состояние отказа загрузки, и тогда
    // этого виджета уже нет — а сказать «состав сохранён» всё равно надо.
    final messenger = ScaffoldMessenger.of(context);

    setState(() => _isSaving = true);
    try {
      await ref.read(squadDraftProvider.notifier).save();
      messenger.showSnackBar(SnackBar(content: Text(l10n.fantasySaved)));
      if (!mounted) return;
      setState(() => _saveFailed = false);
    } on ApiException catch (error) {
      if (!mounted) return;
      setState(() {
        _saveFailed = true;
        // Тур закрылся, пока состав правили: экран уходит в режим чтения, а
        // правки остаются на виду с плашкой.
        if (error case ApiDomainError(code: 'round_locked')) _isLocked = true;
      });
      _tell(apiErrorLabel(error, l10n, fallback: l10n.fantasySaveFailed));
    } finally {
      if (mounted) setState(() => _isSaving = false);
    }
  }

  /// Показывает причину отказа выбора; `null` — отказа не было.
  void _tellRefusal(PickRefusal? refusal) {
    if (refusal != null) _tell(refusal.label(AppL10n.of(context)));
  }

  void _onDeadlinePassed() => setState(() => _isLocked = true);

  void _tell(String message) => ScaffoldMessenger.of(
    context,
  ).showSnackBar(SnackBar(content: Text(message)));

  /// Тур закрыт прямо сейчас.
  bool _lockedNow() =>
      roundLockedNow(widget.team.round, ref.read(clockProvider)());
}
