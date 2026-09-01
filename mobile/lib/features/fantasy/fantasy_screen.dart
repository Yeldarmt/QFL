import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/auth/account_guard.dart';
import 'package:qfl/core/l10n/error_labels.dart';
import 'package:qfl/core/time/countdown.dart';
import 'package:qfl/core/time/time_providers.dart';
import 'package:qfl/core/widgets/load_failure_view.dart';
import 'package:qfl/core/widgets/scrollable_status.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/features/fantasy/data/squad_draft.dart';
import 'package:qfl/features/fantasy/data/squad_layout.dart';
import 'package:qfl/features/fantasy/data/squad_problem_label.dart';
import 'package:qfl/features/fantasy/my_team_providers.dart';
import 'package:qfl/features/fantasy/squad_draft_providers.dart';
import 'package:qfl/features/fantasy/widgets/squad_field.dart';
import 'package:qfl/features/fantasy/widgets/squad_selection_bar.dart';
import 'package:qfl/features/fantasy/widgets/team_creation_form.dart';
import 'package:qfl/features/fantasy/widgets/team_header.dart';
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
    appBar: AppBar(title: Text(AppL10n.of(context).navFantasy)),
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
    final l10n = AppL10n.of(context);
    final round = widget.team.round;
    final draft = ref.watch(squadDraftProvider);
    // Одна переменная вместо флага рядом с составом: `null` здесь означает
    // «править нечем или уже нельзя», и проверять два согласованных между собой
    // значения ниже не приходится.
    final editable = _isLocked ? null : draft;
    final isDirty = editable?.isDirty ?? false;
    final problem = isDirty ? editable?.problem : null;
    final selected = editable == null ? null : _selectedOf(editable);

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
        ),
        if (selected != null && editable != null)
          SquadSelectionBar(
            player: selected,
            isStarter: editable.isStarter(selected.player.id),
            onCaptain: () => _armband(selected.player.id, captain: true),
            onViceCaptain: () => _armband(selected.player.id, captain: false),
            onCancel: () => setState(() => _selectedId = null),
          ),
        Expanded(
          // Обновление жестом — как на пяти соседних экранах. Здесь оно нужнее
          // прочих: кеша у команды нет по решению kickoff, и «потянуть вниз»
          // остаётся единственным способом забрать со стороны сервера сдвинутый
          // дедлайн или состав, унаследованный заморозкой тура.
          child: RefreshIndicator(
            onRefresh: ref.read(myTeamProvider.notifier).refresh,
            child: round == null
                ? ScrollableStatus(
                    child: StatusView(
                      icon: Icons.event_busy_outlined,
                      title: l10n.fantasyNoRoundTitle,
                      body: l10n.fantasyNoRoundBody,
                    ),
                  )
                : SquadField(
                    layout: draft?.layout ?? SquadLayout.of(widget.team.squad),
                    isLocked: _isLocked,
                    problem: problem,
                    // Плашка держится, только пока правки на экране и вправду
                    // есть: вернул человек состав руками — сообщать больше не о
                    // чем, и висящая плашка сама стала бы неправдой.
                    isSaveRefused: _saveFailed && (draft?.isDirty ?? false),
                    editing: editable == null
                        ? null
                        : SquadEditing(
                            selectedId: _selectedId,
                            canSwap: editable.canSwap,
                            onTap: _onTap,
                            onSwap: _swap,
                          ),
                  ),
          ),
        ),
      ],
    );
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

  /// Тап по игроку: выбрать его или обменять с уже выбранным.
  void _onTap(int playerId) {
    final draft = ref.read(squadDraftProvider);
    if (draft == null) return;
    // Выбранный читается ЧЕРЕЗ состав, а не сырым полем: состав мог смениться
    // под открытым экраном (перечитывание, отказ от правок, другой тур), и
    // тогда `_selectedId` указывает на игрока, которого в нём больше нет —
    // обмен с ним уронил бы `firstWhere`.
    final selected = _selectedOf(draft)?.player.id;

    // Повторный тап снимает выделение, а тап по второму из старта переносит
    // его: двое из старта местами не меняются — мест у старта нет.
    if (selected == null || !draft.canSwap(selected, playerId)) {
      setState(() => _selectedId = selected == playerId ? null : playerId);
      return;
    }
    _swap(selected, playerId);
  }

  /// Меняет двоих местами, показывая отказ схемы подсказкой.
  void _swap(int a, int b) {
    final refusal = ref.read(squadDraftProvider.notifier).swap(a, b);
    setState(() => _selectedId = null);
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
      _tell(switch (error) {
        final ApiDomainError domain => domain.label(l10n),
        _ => l10n.fantasySaveFailed,
      });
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
  bool _lockedNow() {
    final round = widget.team.round;
    if (round == null) return false;
    return remainingUntil(round.deadlineAt, ref.read(clockProvider)()) ==
        Duration.zero;
  }
}
