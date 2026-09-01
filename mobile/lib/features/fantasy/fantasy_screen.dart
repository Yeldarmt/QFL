import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/auth/account_guard.dart';
import 'package:qfl/core/time/countdown.dart';
import 'package:qfl/core/time/time_providers.dart';
import 'package:qfl/core/widgets/load_failure_view.dart';
import 'package:qfl/core/widgets/scrollable_status.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/features/fantasy/data/squad_layout.dart';
import 'package:qfl/features/fantasy/my_team_providers.dart';
import 'package:qfl/features/fantasy/widgets/squad_field.dart';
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
/// `StatefulWidget` ради одного флага: дедлайн может пройти, пока экран
/// открыт, и тогда тур закрывается **без перезагрузки** — сервер об этом не
/// спрашивают, момент известен и так. Перечитывать команду в эту секунду было
/// бы хуже: на слабой сети экран замер бы с открытым туром ровно тогда, когда
/// он уже закрыт.
class _Team extends ConsumerStatefulWidget {
  const _Team({required this.team});

  final MyTeam team;

  @override
  ConsumerState<_Team> createState() => _TeamState();
}

class _TeamState extends ConsumerState<_Team> {
  late bool _isLocked;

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
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final round = widget.team.round;

    return Column(
      children: [
        // Шапка стоит над прокруткой: §8 требует держать бюджет, трансферы и
        // отсчёт на виду всегда, а не до первого движения пальцем.
        TeamHeader(
          team: widget.team,
          onDeadlinePassed: () => setState(() => _isLocked = true),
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
                    layout: SquadLayout.of(widget.team.squad),
                    isLocked: _isLocked,
                  ),
          ),
        ),
      ],
    );
  }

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
