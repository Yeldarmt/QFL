import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/auth/account_guard.dart';
import 'package:qfl/core/auth/session_providers.dart';
import 'package:qfl/core/l10n/error_labels.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/time/time_providers.dart';
import 'package:qfl/core/widgets/load_failure_view.dart';
import 'package:qfl/core/widgets/scrollable_status.dart';
import 'package:qfl/core/widgets/section_title.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/features/fantasy/data/pick_refusal_label.dart';
import 'package:qfl/features/fantasy/data/price_catalog.dart';
import 'package:qfl/features/fantasy/data/round_choice.dart';
import 'package:qfl/features/fantasy/data/round_lock.dart';
import 'package:qfl/features/fantasy/data/squad_draft.dart';
import 'package:qfl/features/fantasy/data/squad_layout.dart';
import 'package:qfl/features/fantasy/data/squad_problem_label.dart';
import 'package:qfl/features/fantasy/my_team_providers.dart';
import 'package:qfl/features/fantasy/price_list_providers.dart';
import 'package:qfl/features/fantasy/round_points_providers.dart';
import 'package:qfl/features/fantasy/squad_assembly_providers.dart';
import 'package:qfl/features/fantasy/squad_draft_providers.dart';
import 'package:qfl/features/fantasy/squad_summary_providers.dart';
import 'package:qfl/features/fantasy/squad_view_providers.dart';
import 'package:qfl/features/fantasy/widgets/assembly_field.dart';
import 'package:qfl/features/fantasy/widgets/chips_sheet.dart';
import 'package:qfl/features/fantasy/widgets/player_panel_sheet.dart';
import 'package:qfl/features/fantasy/widgets/player_picker_sheet.dart';
import 'package:qfl/features/fantasy/widgets/round_points_body.dart';
import 'package:qfl/features/fantasy/widgets/squad_field.dart';
import 'package:qfl/features/fantasy/widgets/squad_view_switch.dart';
import 'package:qfl/features/fantasy/widgets/team_creation_form.dart';
import 'package:qfl/features/fantasy/widgets/team_emblem_sheet.dart';
import 'package:qfl/features/fantasy/widgets/team_header.dart';
import 'package:qfl/features/share/squad_share_button.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// «Моя команда» — ключевой экран продукта (§8).
///
/// Четыре состояния, и все четыре — ответ по существу, а не ошибка: команды
/// ещё нет, открытого тура нет, состав не собран, состав на поле. Пятое —
/// отказ загрузки — показывается `LoadFailureView`, который отличает офлайн
/// от отказа по правилу («серия ещё не началась»).
class FantasyScreen extends ConsumerWidget {
  /// Создаёт экран фэнтези.
  const FantasyScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) => Scaffold(
    appBar: AppBar(
      title: Text(AppL10n.of(context).fantasyMyTeamTitle),
      actions: [
        // Поделиться можно только собранным составом открытого тура: у пустого
        // поля картинка показала бы одиннадцать пустых мест, а без открытого
        // тура ей нечего поставить в шапку.
        if (ref.watch(myTeamProvider).value case final team?
            when team.round != null && (team.squad?.rows.isNotEmpty ?? false))
          SquadShareButton(team: team),
        // Вход в трансферы — из шапки, рядом с очками: это соседний экран
        // того же состава, а не действие над ним. С поля он не открывается
        // намеренно — на поле правят расстановку, а не покупают игроков.
        if (ref.watch(sessionProvider))
          IconButton(
            onPressed: () => context.push(AppRoutes.fantasyTransfers),
            icon: const Icon(Icons.swap_horiz),
            tooltip: AppL10n.of(context).transfersTitle,
          ),
        // Вход в расшифровку очков — из шапки, а не строкой в поле состава:
        // поле занято открытым туром, а очки смотрят за сыгранный, и путать
        // эти два тура на одном экране нельзя.
        //
        // Гостю иконки нет: за ней тот же `AccountGuard`, то есть она вела бы
        // из требования аккаунта в требование аккаунта на уровень глубже.
        if (ref.watch(sessionProvider))
          IconButton(
            onPressed: () => context.push(AppRoutes.fantasyPoints),
            icon: const Icon(Icons.scoreboard_outlined),
            tooltip: AppL10n.of(context).pointsTitle,
          ),
      ],
    ),
    // Фэнтези требует аккаунта (§4.5): заголовок и нижняя навигация
    // остаются, содержимое подменяется приглашением войти.
    body: const AccountGuard(child: _MyTeam()),
  );
}

class _MyTeam extends ConsumerWidget {
  const _MyTeam();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final team = ref.watch(myTeamProvider);

    return switch (team) {
      // Команды нет — это не пустое состояние, а форма: с неё начинают все.
      AsyncData(value: null) => const TeamCreationForm(),
      AsyncData(:final value?) => _Team(team: value),
      AsyncError(:final error) => LoadFailureView(
        error: error,
        onRetry: () => ref.invalidate(myTeamProvider),
      ),
      _ => const Center(child: CircularProgressIndicator()),
    };
  }
}

/// Команда с шапкой и полем.
///
/// `StatefulWidget` ради флага заморозки: дедлайн может пройти, пока экран
/// открыт, и тогда тур закрывается **без перезагрузки** — сервер об этом не
/// спрашивают, момент известен и так. Перечитывать команду в эту секунду было
/// бы хуже: на слабой сети экран замер бы с открытым туром ровно тогда, когда
/// он уже закрыт.
///
/// Здесь же — выбранный тапом игрок и ход сохранения. Сам состав живёт в
/// `squadDraftProvider`: он переживает уход в соседний таб, а выделение — нет.
class _Team extends ConsumerStatefulWidget {
  const _Team({required this.team});

  final MyTeam team;

  @override
  ConsumerState<_Team> createState() => _TeamState();
}

class _TeamState extends ConsumerState<_Team> {
  late bool _isLocked;
  int? _selectedId;
  bool _isSaving = false;

  /// Сохранение отклонено, а правки остались на экране.
  ///
  /// Отдельно от «есть правки»: пока человек их набирает, о несохранённости
  /// говорит кнопка в шапке. Плашка нужна там, где кнопка уже не поможет, —
  /// после отказа, и особенно после `round_locked`, когда экран уходит в
  /// режим чтения вместе с правками, которых сервер не принял.
  bool _saveFailed = false;

  @override
  void initState() {
    super.initState();
    // Начальное состояние берётся у часов, а не только у отсчёта: экран,
    // открытый после дедлайна, обязан быть закрытым с первого кадра, а
    // перехода, о котором сообщил бы отсчёт, здесь не будет вовсе.
    _isLocked = _lockedNow();
  }

  @override
  void didUpdateWidget(_Team oldWidget) {
    super.didUpdateWidget(oldWidget);
    // Приехал другой тур — прежняя заморозка к нему не относится.
    if (oldWidget.team.round?.id != widget.team.round?.id) {
      _isLocked = _lockedNow();
      _selectedId = null;
      _saveFailed = false;
    }
  }

  @override
  Widget build(BuildContext context) {
    final round = widget.team.round;
    final draft = ref.watch(squadDraftProvider);
    // Состав ещё собирается: пятнадцати нет, значит нет ни старта, ни
    // скамейки, ни повязок — поле показывает места по амплуа, а не схему.
    // После дедлайна сбора нет вовсе: писать состав уже некуда.
    final assembly = _isLocked ? null : ref.watch(squadAssemblyProvider);
    // Одна переменная вместо флага рядом с составом: `null` здесь означает
    // «править нечем или уже нельзя», и проверять два согласованных между собой
    // значения ниже не приходится.
    final editable = _isLocked ? null : draft;
    final isDirty = editable?.isDirty ?? false;
    final problem = isDirty ? editable?.problem : null;
    final selected = editable == null ? null : _selectedOf(editable);
    final layout = draft?.layout ?? SquadLayout.of(widget.team.squad);

    return Column(
      // Иначе шапка и панель выбора съёживаются до ширины своего содержимого и
      // встают по центру, тогда как всё остальное на экране выровнено по левому
      // полю: `Column` по умолчанию центрирует.
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // Шапка стоит над прокруткой: §8 требует держать бюджет, трансферы и
        // отсчёт на виду всегда, а не до первого движения пальцем.
        TeamHeader(
          team: widget.team,
          onDeadlinePassed: _onDeadlinePassed,
          isDirty: isDirty,
          isSaving: _isSaving,
          // Отказ схемы гасит кнопку, а не прячет её: спрятанная кнопка
          // сохранения читается как «правок нет», хотя они есть.
          onSave: problem == null ? _save : null,
          onChips: _isLocked || round == null
              ? null
              : () => showChipsSheet(context),
          // Эмблема правится и после дедлайна, в отличие от фишек и состава:
          // она не участвует в туре, и запирать её вместе с ними значило бы
          // придумать правило, которого в §4.1 нет.
          onEmblem: () => showTeamEmblemSheet(context),
          budgetLeft: ref.watch(draftBudgetLeftProvider),
        ),
        // Переключатель — только у собранного состава: пока тура нет, состав
        // собирается или поле пусто, списком показывать нечего. На закрытом
        // туре он остаётся: список — такое же чтение, как поле.
        if (round != null && assembly == null && !layout.isEmpty)
          SquadViewSwitch(
            mode: ref.watch(squadViewModeProvider),
            onChanged: ref.read(squadViewModeProvider.notifier).show,
          ),
        // Начатый обмен объясняется строкой, а не молчаливой рамкой на
        // карточке: тап теперь открывает панель, и человек, нажавший «Орнын
        // ауыстыру», обязан узнать, что от него ждут второго игрока.
        if (selected != null && editable != null)
          _SwapHint(onCancel: () => setState(() => _selectedId = null)),
        Expanded(
          // Обновление жестом — как на пяти соседних экранах. Здесь оно нужнее
          // прочих: кеша у команды нет по решению kickoff, и «потянуть вниз»
          // остаётся единственным способом забрать со стороны сервера сдвинутый
          // дедлайн или состав, унаследованный заморозкой тура.
          child: RefreshIndicator(
            onRefresh: _refresh,
            child: round == null
                ? const _NoOpenRound()
                : assembly != null
                ? AssemblyField(assembly: assembly, onSlot: _onAssemblySlot)
                : SquadField(
                    layout: layout,
                    isLocked: _isLocked,
                    mode: ref.watch(squadViewModeProvider),
                    opponents: ref.watch(roundOpponentsProvider),
                    problem: problem,
                    // Плашка держится, только пока правки на экране и вправду
                    // есть: вернул человек состав руками — сообщать больше не о
                    // чем, и висящая плашка сама стала бы неправдой.
                    isSaveRefused: _saveFailed && (draft?.isDirty ?? false),
                    // Тап живёт на поле, а не в правке: панель игрока
                    // открывается и на закрытом туре, где правки нет вовсе.
                    onPlayer: _onPlayer,
                    editing: editable == null
                        ? null
                        : SquadEditing(
                            selectedId: _selectedId,
                            canSwap: editable.canSwap,
                            onSwap: _swap,
                          ),
                  ),
          ),
        ),
      ],
    );
  }

  /// Обновление жестом: команда и, если открытого тура нет, очки
  /// замороженного — на экране сейчас именно они.
  Future<void> _refresh() async {
    final played = widget.team.round == null
        ? _lastPlayed(ref, ref.read(fantasySeriesProvider).value?.value.rounds)
        : null;
    await Future.wait([
      ref.read(myTeamProvider.notifier).refresh(),
      if (played != null)
        ref
            .read(roundPointsProvider((round: played, team: null)).notifier)
            .refresh(),
    ]);
  }

  /// Выбранный игрок; `null` — не выбран или уже уехал из состава.
  SquadPlayer? _selectedOf(SquadDraft draft) {
    final selectedId = _selectedId;
    if (selectedId == null) return null;
    for (final row in [...draft.starters, ...draft.bench]) {
      if (row.player.id == selectedId) return row;
    }
    return null;
  }

  /// Тап по игроку: выбрать второго для обмена или открыть его панель.
  ///
  /// Два разных действия на одном жесте, и различает их НАЧАТЫЙ обмен, а не
  /// состояние карточки: пока обмена нет, тап показывает игрока, а пока
  /// обмен идёт, следующий тап его и завершает. Иначе обмену понадобился бы
  /// свой жест — а длинное нажатие уже занято перетаскиванием, и ни
  /// скринридеру, ни web-прогону оно не доступно.
  Future<void> _onPlayer(SquadPlayer player) async {
    final draft = ref.read(squadDraftProvider);
    final editable = _isLocked ? null : draft;
    final playerId = player.player.id;

    // Выбранный читается ЧЕРЕЗ состав, а не сырым полем: состав мог смениться
    // под открытым экраном (перечитывание, отказ от правок, другой тур), и
    // тогда `_selectedId` указывает на игрока, которого в нём больше нет —
    // обмен с ним уронил бы `firstWhere`.
    final selected = editable == null ? null : _selectedOf(editable)?.player.id;
    if (selected == null) {
      await _openPanel(player, editable);
      return;
    }

    // Повторный тап отменяет обмен, а тап по второму из старта переносит его:
    // двое из старта местами не меняются — мест у старта нет.
    if (!editable!.canSwap(selected, playerId)) {
      setState(() => _selectedId = selected == playerId ? null : playerId);
      return;
    }
    _swap(selected, playerId);
  }

  /// Открывает панель игрока; [editable] — `null`, значит панель без действий.
  Future<void> _openPanel(SquadPlayer player, SquadDraft? editable) {
    final playerId = player.player.id;

    return showPlayerPanel(
      context,
      player: player,
      // Навигация — на контексте ЭКРАНА, а не панели: панель к этому моменту
      // уже закрывается, и её собственный контекст разбирается вместе с ней.
      onProfile: () => context.push(AppRoutes.player(playerId)),
      actions: editable == null
          ? null
          : PlayerPanelActions.squad(
              isStarter: editable.isStarter(playerId),
              onCaptain: () => _armband(playerId, captain: true),
              onViceCaptain: () => _armband(playerId, captain: false),
              // Обмен панель только начинает: второго выбирают на поле —
              // глазами, по амплуа и месту в линии.
              onSwap: () => setState(() => _selectedId = playerId),
              // Переход, а не действие: трансфер делается на своём экране
              // (решение kickoff этапа 1 недели 11). Панель ведёт туда, а не
              // гасит кнопку, — иначе человек, пришедший менять игрока,
              // упирался бы в тупик и уходил искать вход сам.
              onTransfers: () => context.push(AppRoutes.fantasyTransfers),
            ),
    );
  }

  /// Меняет двоих местами, показывая отказ схемы подсказкой.
  void _swap(int a, int b) {
    final refusal = ref.read(squadDraftProvider.notifier).swap(a, b);
    setState(() => _selectedId = null);
    if (refusal != null) _tell(refusal.label(AppL10n.of(context)));
  }

  /// Тап по месту на поле, пока состав собирается.
  ///
  /// Свободное место открывает прайс-лист своей линии, занятое — его же
  /// заменой, с возможностью просто убрать игрока: недособранный состав это
  /// позволяет, а собранный — уже нет, там игрок меняется на игрока.
  Future<void> _onAssemblySlot(PositionEnum position, PlayerPrice? picked) {
    final notifier = ref.read(squadAssemblyProvider.notifier);
    final id = picked?.player.id;

    return showPlayerPicker(
      context,
      position: position,
      refuse: (price) => notifier.refusalFor(price, replacing: id),
      onPick: (price) => _tellRefusal(notifier.pick(price, replacing: id)),
      affordable: ref.read(affordableProvider(id)),
      replacing: picked?.player.lastName,
      onRemove: id == null ? null : () => notifier.drop(id),
    );
  }

  /// Показывает причину отказа выбора; `null` — отказа не было.
  void _tellRefusal(PickRefusal? refusal) {
    if (refusal != null) _tell(refusal.label(AppL10n.of(context)));
  }

  /// Отдаёт повязку выбранному игроку.
  void _armband(int playerId, {required bool captain}) {
    final notifier = ref.read(squadDraftProvider.notifier);
    if (captain) {
      notifier.setCaptain(playerId);
    } else {
      notifier.setViceCaptain(playerId);
    }
    setState(() => _selectedId = null);
  }

  Future<void> _save() async {
    if (_isSaving) return;
    final l10n = AppL10n.of(context);
    // Отправитель сообщений берётся ДО запроса: перечитывание команды после
    // сохранения может увести экран в состояние отказа загрузки, и тогда этого
    // виджета уже нет — а сказать «состав сохранён» всё равно надо, сохранён он
    // по-настоящему.
    final messenger = ScaffoldMessenger.of(context);

    setState(() {
      _isSaving = true;
      _selectedId = null;
    });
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
        // правки остаются на виду с плашкой. Отклонять каждое следующее
        // касание сервером — худший способ сообщить, что тур уже не открыт.
        if (error case ApiDomainError(code: 'round_locked')) _isLocked = true;
      });
      _tell(apiErrorLabel(error, l10n, fallback: l10n.fantasySaveFailed));
    } finally {
      if (mounted) setState(() => _isSaving = false);
    }
  }

  void _onDeadlinePassed() => setState(() {
    _isLocked = true;
    _selectedId = null;
  });

  void _tell(String message) => ScaffoldMessenger.of(
    context,
  ).showSnackBar(SnackBar(content: Text(message)));

  /// Тур закрыт прямо сейчас.
  ///
  /// Тура нет — считается открытым: экран в этом случае показывает «нет
  /// открытого тура», и замок поверх него был бы вторым объяснением одного
  /// состояния.
  bool _lockedNow() =>
      roundLockedNow(widget.team.round, ref.read(clockProvider)());
}

/// Полоса под шапкой: идёт обмен, ждём второго игрока.
///
/// Заняла место полосы действий, но делает другое: та была единственным путём
/// к повязке и несла кнопки, а эта только объясняет начатый обмен. Кнопок в
/// ней нет — все они уехали в панель игрока (гейт 3 недели 10), — кроме
/// отмены: выйти из обмена, не совершив его, человек обязан уметь.
class _SwapHint extends StatelessWidget {
  const _SwapHint({required this.onCancel});

  /// Выйти из обмена, оставив состав как есть.
  final VoidCallback onCancel;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return Material(
      // Той же ролью, что `DataAgeBanner` и `NoticeCard`: в теме
      // `surfaceContainerHigh` и `surfaceContainerHighest` сегодня ведут на
      // один `AppColors.surfaceRaised`, и первая же смена палитры развела бы
      // плашки молча — репозиторий уже ловил это однажды (докстринг
      // `NoticeCard`).
      color: theme.colorScheme.surfaceContainerHighest,
      child: Padding(
        padding: const EdgeInsets.only(left: AppSpacing.lg),
        child: Row(
          children: [
            Expanded(
              child: Text(
                l10n.fantasySwapHint,
                style: theme.textTheme.bodySmall,
              ),
            ),
            // Крестиком в углу, а не кнопкой с надписью: слово «отмена» рядом
            // с подсказкой читалось бы как отказ от подсказки, а не от обмена.
            IconButton(
              onPressed: onCancel,
              tooltip: l10n.fantasyCancelSelection,
              icon: const Icon(Icons.close),
            ),
          ],
        ),
      ),
    );
  }
}

/// Номер последнего замороженного тура; `null` — серия не загружена или
/// дедлайна не прошло ещё ни у одного тура.
int? _lastPlayed(WidgetRef ref, List<FantasyRoundShort>? rounds) =>
    rounds == null
    ? null
    : lastPlayedRound(rounds, ref.read(clockProvider)())?.round;

/// Открытого тура нет: замороженный состав последнего тура с очками или,
/// если тур ещё не играли ни разу, «Ашық тур жоқ» (этап 6a).
///
/// Раньше здесь было только «Ашық тур жоқ», и весь тур 1 тестер не видел
/// свою команду нигде: поле есть только у открытого тура, а расшифровка —
/// списком (user-review 3a, 2026-10-08).
class _NoOpenRound extends ConsumerWidget {
  const _NoOpenRound();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppL10n.of(context);
    final series = ref.watch(fantasySeriesProvider);
    final rounds = series.value?.value.rounds;
    if (rounds == null) {
      // Серия не пришла — это отказ загрузки, а не «тура нет»: молча показанное
      // «Ашық тур жоқ» спрятало бы поле, которое на самом деле есть.
      return switch (series) {
        AsyncError(:final error) => ScrollableStatus(
          child: LoadFailureView(
            error: error,
            onRetry: () => ref.invalidate(fantasySeriesProvider),
          ),
        ),
        _ => const Center(child: CircularProgressIndicator()),
      };
    }

    final played = lastPlayedRound(rounds, ref.watch(clockProvider)())?.round;
    if (played == null) {
      return ScrollableStatus(
        child: StatusView(
          icon: Icons.event_busy_outlined,
          title: l10n.fantasyNoRoundTitle,
          body: l10n.fantasyNoRoundBody,
        ),
      );
    }

    final query = (round: played, team: null);
    // Тот же живой опрос, что у «Тур қорытындысы»: тикает только в `live` и
    // только пока экран открыт.
    ref.watch(liveRoundPointsProvider(query));
    return switch (ref.watch(roundPointsProvider(query))) {
      AsyncData(:final value) => RoundPointsBody(
        breakdown: value,
        // Номер тура над итогом: шапка команды тура не называет, а без него
        // поле читалось бы составом на следующий тур.
        header: [SectionTitle(title: l10n.roundLabel(played))],
      ),
      AsyncError(:final error) => ScrollableStatus(
        child: LoadFailureView(
          error: error,
          onRetry: () => ref.invalidate(roundPointsProvider(query)),
        ),
      ),
      _ => const Center(child: CircularProgressIndicator()),
    };
  }
}
