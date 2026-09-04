import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/auth/session_providers.dart';
import 'package:qfl/core/push/push_controller.dart';
import 'package:qfl/core/push/push_providers.dart';
import 'package:qfl/core/settings/push_preferences.dart';
import 'package:qfl/core/settings/settings_providers.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/notice_card.dart';
import 'package:qfl/features/catalog/catalog_providers.dart';
import 'package:qfl/features/profile/widgets/club_sheet.dart';
import 'package:qfl/features/profile/widgets/favorite_club_selector.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Тихие часы по умолчанию — ночь, а не пустая пара.
///
/// Свитч без готовых границ потребовал бы двух тапов по пикерам прежде, чем
/// начать работать, и первый из них — вопрос «а с какого часа у меня ночь».
const int _defaultQuietStart = 22 * 60;
const int _defaultQuietEnd = 8 * 60;

/// Настройки пушей: шесть категорий §2.4, тихие часы и клуб гостя.
///
/// **Экран живёт и без разрешения на пуши.** Человек, отказавший в разрешении,
/// не зарегистрирован вовсе — `push_token` в контракте обязателен, а взять его
/// неоткуда (решение 7 kickoff этапа 6). Пустые тумблеры в этом случае были бы
/// враньём: настройки у него есть, они просто никуда не уезжают. Поэтому
/// состояние показывается строкой наверху, тумблеры остаются рабочими, а
/// правки копятся в зеркале и уедут при первой удачной регистрации.
///
/// Источник истины — бэкенд (`Device.push_settings`, `quiet_hours_*`), но
/// экран его не ждёт: он читает зеркало, которое наполняется из ответа
/// регистрации (`pushPreferencesFrom`). Спиннер во весь экран ради локального
/// чтения означал бы пустой экран при каждом открытии в метро.
class PushSettingsScreen extends ConsumerWidget {
  /// Создаёт экран настроек пушей.
  const PushSettingsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final status = ref.watch(pushControllerProvider);
    final preferences = ref.watch(pushPreferencesProvider);
    final hasAccount = ref.watch(sessionProvider);

    return Scaffold(
      appBar: AppBar(title: Text(l10n.pushSettingsTitle)),
      // Заголовки секций — своим `Text`, а не `SectionTitle` из ядра: тот
      // несёт собственные поля по бокам и рассчитан на список без отступов, а
      // здесь тот же ListView с полями, что и в профиле.
      body: ListView(
        padding: const EdgeInsets.all(AppSpacing.lg),
        children: [
          if (status == PushStatus.denied || status == PushStatus.unavailable)
            const _SystemOffNotice(),
          Text(
            l10n.pushSettingsCategoriesTitle,
            style: theme.textTheme.titleMedium,
          ),
          // Дедлайн — один тумблер на два ключа контракта: §2.4 называет его
          // одним пунктом, а два переключателя обещали бы комбинацию «за сутки
          // выключено, за час включено», которую человек не задумывал
          // (решение 1 kickoff этапа 7). Ключи при этом остаются разными —
          // склеить их в контракте значило бы `/api/v2`.
          _CategoryTile(
            title: l10n.pushCategoryDeadline,
            note: l10n.pushCategoryDeadlineNote,
            value:
                preferences.isOn(PushCategoryKey.deadline24h) ||
                preferences.isOn(PushCategoryKey.deadline1h),
            requiresAccount: PushCategoryKey.deadline24h.requiresAccount,
            hasAccount: hasAccount,
            onChanged: (on) => _save(
              context,
              ref,
              preferences.withCategories({
                PushCategoryKey.deadline24h: on,
                PushCategoryKey.deadline1h: on,
              }),
            ),
          ),
          _CategoryTile(
            title: l10n.pushCategoryPoints,
            value: preferences.isOn(PushCategoryKey.myPlayersPoints),
            requiresAccount: PushCategoryKey.myPlayersPoints.requiresAccount,
            hasAccount: hasAccount,
            onChanged: (on) => _save(
              context,
              ref,
              preferences.withCategories({
                PushCategoryKey.myPlayersPoints: on,
              }),
            ),
          ),
          _CategoryTile(
            title: l10n.pushCategoryGoals,
            value: preferences.isOn(PushCategoryKey.favoriteTeamGoals),
            requiresAccount: PushCategoryKey.favoriteTeamGoals.requiresAccount,
            hasAccount: hasAccount,
            onChanged: (on) => _save(
              context,
              ref,
              preferences.withCategories({
                PushCategoryKey.favoriteTeamGoals: on,
              }),
            ),
          ),
          // Клуб стоит прямо под своим тумблером: без выбранного клуба он
          // ничего не включает. У вошедшего клуб живёт в профиле, у гостя — в
          // самом устройстве, и бэкенд читает второй только при `user IS NULL`
          // (`apps/devices/models.py`), поэтому строки две, а не одна.
          if (hasAccount)
            const FavoriteClubSelector()
          else
            const _DeviceClubRow(),
          _CategoryTile(
            title: l10n.pushCategoryMatchStartEnd,
            value: preferences.isOn(PushCategoryKey.matchStartEnd),
            requiresAccount: PushCategoryKey.matchStartEnd.requiresAccount,
            hasAccount: hasAccount,
            onChanged: (on) => _save(
              context,
              ref,
              preferences.withCategories({PushCategoryKey.matchStartEnd: on}),
            ),
          ),
          _CategoryTile(
            title: l10n.pushCategoryLineups,
            value: preferences.isOn(PushCategoryKey.lineups),
            requiresAccount: PushCategoryKey.lineups.requiresAccount,
            hasAccount: hasAccount,
            onChanged: (on) => _save(
              context,
              ref,
              preferences.withCategories({PushCategoryKey.lineups: on}),
            ),
          ),
          const Divider(),
          const SizedBox(height: AppSpacing.lg),
          Text(l10n.pushQuietHoursTitle, style: theme.textTheme.titleMedium),
          const _QuietHours(),
        ],
      ),
    );
  }
}

/// Сохраняет [next] и жалуется, только если жаловаться есть на что.
///
/// Отказ показывается снеком лишь при живом пуш-слое: при `denied` наверху уже
/// висит строка «пуши выключены», и второе сообщение о том же было бы шумом на
/// каждый тап.
Future<void> _save(
  BuildContext context,
  WidgetRef ref,
  PushPreferences next,
) async {
  final messenger = ScaffoldMessenger.of(context);
  final l10n = AppL10n.of(context);

  final saved = await ref
      .read(pushControllerProvider.notifier)
      .savePreferences(next);
  if (saved || !context.mounted) return;
  // Статус читается ПОСЛЕ отправки, а не до неё: экран открывается раньше,
  // чем `PushController.start()` дошёл до конца, и на входе статус мог быть
  // ещё `idle` — жалоба на несохранённость называла бы тогда неверную
  // причину (пуш-слой просто не успел подняться).
  if (ref.read(pushControllerProvider) != PushStatus.ready) return;

  messenger.showSnackBar(
    SnackBar(content: Text(l10n.pushSettingsSaveFailed)),
  );
}

/// Тумблер категории.
class _CategoryTile extends StatelessWidget {
  const _CategoryTile({
    required this.title,
    required this.value,
    required this.requiresAccount,
    required this.hasAccount,
    required this.onChanged,
    this.note,
  });

  final String title;
  final String? note;
  final bool value;
  final bool requiresAccount;
  final bool hasAccount;
  final ValueChanged<bool> onChanged;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    // Категории фэнтези гостю показываются, но не переключаются: §4.5 обещает
    // справочную часть без аккаунта, а дедлайн и очки адресуются человеку, и
    // адресовать их гостю не на что (`ADDRESSED_CATEGORIES`). Прятать их
    // вовсе значило бы обещать, что пушей всего три.
    final blocked = requiresAccount && !hasAccount;
    final note = blocked ? l10n.accountRequiredTitle : this.note;

    return SwitchListTile(
      contentPadding: EdgeInsets.zero,
      title: Text(title),
      subtitle: note == null ? null : Text(note),
      // Показывается реальное состояние категории, а не «включено» по факту
      // блокировки: у гостя оно обычно и есть «включено» (ждёт аккаунта), но
      // человек, выключивший категорию под аккаунтом и вышедший, увидит её
      // выключенной — `detach` настройки устройства не чистит намеренно.
      value: value,
      onChanged: blocked ? null : onChanged,
    );
  }
}

/// Клуб гостя — тот, что живёт в самом устройстве (`Device.favorite_team`).
class _DeviceClubRow extends ConsumerWidget {
  const _DeviceClubRow();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final preferences = ref.watch(pushPreferencesProvider);
    final teams = ref.watch(teamsProvider).value?.value ?? const <Team>[];

    return ClubRow(
      club: teams
          .where((team) => team.id == preferences.favoriteTeam)
          .firstOrNull,
      // Клубы ещё не загружены — выбирать не из чего (то же правило, что в
      // профиле): пустой лист был бы обещанием, что список вот-вот появится.
      onTap: teams.isEmpty
          ? null
          : () async {
              final chosen = await chooseClub(context, teams);
              if (chosen == null || !context.mounted) return;
              await _save(
                context,
                ref,
                preferences.withFavoriteTeam(chosen.teamId),
              );
            },
    );
  }
}

/// Тихие часы: пара границ или ничего.
class _QuietHours extends ConsumerWidget {
  const _QuietHours();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final materialL10n = MaterialLocalizations.of(context);
    final preferences = ref.watch(pushPreferencesProvider);
    final start = preferences.quietStartMinutes;
    final end = preferences.quietEndMinutes;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SwitchListTile(
          contentPadding: EdgeInsets.zero,
          // Имя у свитча своё: заголовок секции стоит прямо над ним, и второй
          // «Тыныш сағаттар» подряд читался бы как сбой вёрстки (решение 2
          // kickoff этапа 7 так его и называет — «не беспокоить ночью»).
          title: Text(l10n.pushQuietHoursSwitch),
          value: preferences.hasQuietHours,
          onChanged: (on) => _save(
            context,
            ref,
            on
                // Границы задаются ТОЛЬКО парой: одну сериализатор отклоняет,
                // потому что интервала она не задаёт.
                ? preferences.withQuietHours(
                    start: _defaultQuietStart,
                    end: _defaultQuietEnd,
                  )
                : preferences.withoutQuietHours(),
          ),
        ),
        if (start != null && end != null) ...[
          ListTile(
            contentPadding: EdgeInsets.zero,
            title: Text(l10n.pushQuietHoursFrom),
            trailing: Text(
              materialL10n.formatTimeOfDay(_timeOf(start)),
              style: theme.textTheme.titleMedium,
            ),
            onTap: () => _pick(
              context,
              ref,
              initial: start,
              apply: (picked) =>
                  preferences.withQuietHours(start: picked, end: end),
            ),
          ),
          ListTile(
            contentPadding: EdgeInsets.zero,
            title: Text(l10n.pushQuietHoursTo),
            trailing: Text(
              materialL10n.formatTimeOfDay(_timeOf(end)),
              style: theme.textTheme.titleMedium,
            ),
            onTap: () => _pick(
              context,
              ref,
              initial: end,
              apply: (picked) =>
                  preferences.withQuietHours(start: start, end: picked),
            ),
          ),
        ],
        const SizedBox(height: AppSpacing.sm),
        // Исключение называется прямо: пуш за час до дедлайна пробивает тишину
        // (`URGENT_CATEGORIES`), и человек, увидевший его ночью, иначе решил
        // бы, что тихие часы не работают.
        Text(
          l10n.pushQuietHoursNote,
          style: theme.textTheme.bodySmall?.copyWith(
            color: theme.colorScheme.onSurfaceVariant,
          ),
        ),
      ],
    );
  }

  Future<void> _pick(
    BuildContext context,
    WidgetRef ref, {
    required int initial,
    required PushPreferences Function(int picked) apply,
  }) async {
    final picked = await showTimePicker(
      context: context,
      initialTime: _timeOf(initial),
    );
    if (picked == null || !context.mounted) return;
    await _save(context, ref, apply(picked.hour * 60 + picked.minute));
  }
}

TimeOfDay _timeOf(int minutes) =>
    TimeOfDay(hour: minutes ~/ 60, minute: minutes % 60);

/// Строка состояния: пушей на этом устройстве нет.
class _SystemOffNotice extends StatelessWidget {
  const _SystemOffNotice();

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return NoticeCard(
      margin: const EdgeInsets.only(bottom: AppSpacing.lg),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            l10n.pushSettingsSystemOffTitle,
            style: theme.textTheme.titleSmall,
          ),
          const SizedBox(height: AppSpacing.xs),
          Text(l10n.pushSettingsSystemOffBody),
        ],
      ),
    );
  }
}
