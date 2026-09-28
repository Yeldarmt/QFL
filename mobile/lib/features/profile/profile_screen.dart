import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/auth/session_providers.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/l10n/app_language.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/settings/settings_providers.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/features/profile/profile_providers.dart';
import 'package:qfl/features/profile/widgets/favorite_club_selector.dart';
import 'package:qfl/features/profile/widgets/language_selector.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Профиль.
///
/// Язык интерфейса и аккаунт: телефон входа и выход. Переключатель языка стоит
/// здесь с недели 3 именно с расчётом на этот блок, поэтому переезжать ему не
/// пришлось.
///
/// Гостю блок аккаунта не показывается — и второй кнопки «войти» здесь тоже
/// нет (решение kickoff этапа 3 недели 6). Вход в систему один: его открывают
/// табы фэнтези и лиг, которые аккаунт и требуют (§4.5). Кнопка в профиле
/// была бы вторым входом в тот же экран, но из места, где аккаунт ни для чего
/// не нужен.
class ProfileScreen extends ConsumerWidget {
  /// Создаёт экран профиля.
  const ProfileScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return Scaffold(
      appBar: AppBar(title: Text(l10n.profileTitle)),
      body: ListView(
        padding: const EdgeInsets.all(AppSpacing.lg),
        children: [
          Text(l10n.languageSectionTitle, style: theme.textTheme.titleMedium),
          const SizedBox(height: AppSpacing.md),
          const LanguageSelector(),
          const SizedBox(height: AppSpacing.xl),
          const _AccountSection(),
          const Divider(),
          ListTile(
            contentPadding: EdgeInsets.zero,
            leading: const Icon(Icons.notifications_outlined),
            title: Text(l10n.pushSettingsTitle),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.go(AppRoutes.pushSettings),
          ),
          const Divider(),
          ListTile(
            contentPadding: EdgeInsets.zero,
            leading: const Icon(Icons.text_fields_outlined),
            title: Text(l10n.glyphProbeTitle),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.go(AppRoutes.glyphProbe),
          ),
          const Divider(),
          const SizedBox(height: AppSpacing.lg),
          const _ServerConfigLine(),
        ],
      ),
    );
  }
}

/// Аккаунт: телефон входа и выход. Гостю — пусто.
class _AccountSection extends ConsumerWidget {
  const _AccountSection();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    if (!ref.watch(sessionProvider)) return const SizedBox.shrink();

    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final me = ref.watch(meProvider).value;
    final phone = me?.phone;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          l10n.profileAccountSectionTitle,
          style: theme.textTheme.titleMedium,
        ),
        const SizedBox(height: AppSpacing.md),
        // Уровень стоит первым в блоке: это единственная строка профиля,
        // которая говорит об игре, а не о настройках входа.
        if (me?.level case final level?) _LevelTile(level: level),
        // Номер появляется, когда придёт ответ: ни спиннера, ни ошибки —
        // профиль обязан выглядеть законченным и без сети, а выйти из
        // аккаунта нужно тем более (выход целиком локальный).
        if (phone != null)
          ListTile(
            contentPadding: EdgeInsets.zero,
            leading: const Icon(Icons.phone_outlined),
            title: Text(phone),
            subtitle: Text(l10n.profilePhoneTitle),
          ),
        // Любимый клуб стоит в блоке аккаунта, а не рядом с языком: язык —
        // локальная настройка, живущая и без входа, а клуб принадлежит
        // профилю на сервере (§4.5) и вместе с ним исчезает у гостя.
        const FavoriteClubSelector(),
        ListTile(
          contentPadding: EdgeInsets.zero,
          leading: const Icon(Icons.logout_outlined),
          title: Text(l10n.profileSignOut),
          // Без диалога подтверждения (решение kickoff этапа 3): повторный
          // вход стоит SMS (§6.3), но спрашивать на каждом выходе дороже
          // редкого случайного нажатия — а выход ничего не удаляет, состав и
          // лиги остаются на сервере.
          onTap: ref.read(sessionProvider.notifier).signOut,
        ),
        const SizedBox(height: AppSpacing.lg),
      ],
    );
  }
}

/// Уровень аккаунта: название ступени, сколько до следующей и сумма очков.
///
/// Уровень выводится из набранных очков и новой экономики не заводит
/// (`PROPOSALS.md` §3) — поэтому и живёт строкой в профиле, а не своим
/// экраном: показывать здесь нечего, кроме этих трёх чисел.
///
/// Слово «уровень» несёт подпись под названием: «Аңыз» само по себе уровнем
/// не выглядит.
///
/// **Название выбирается из трёх полей контракта, а не берётся готовым из
/// `name`** — единственное такое место в приложении, и вот почему. Обычно
/// сервер отдаёт название уже на языке запроса, а провайдер данных зависит от
/// языка и перезапрашивает ответ при переключении. Профиль так не умеет:
/// `meProvider` намеренно не кеширует ответ (в нём личные данные) и зависит
/// только от сессии, а переключатель языка стоит на этом же экране — значит
/// смена языка обязана менять подпись сразу и без сети. Взять готовое `name`
/// означало бы показывать казахскую ступень на русском интерфейсе до
/// следующего запроса профиля (найдено на прогоне этапа 5).
class _LevelTile extends ConsumerWidget {
  const _LevelTile({required this.level});

  final AccountLevel level;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final next = level.nextPointsFrom;
    final name = AppLanguage.pickName(
      nameKk: level.nameKk,
      nameRu: level.nameRu,
      nameEn: level.nameEn,
      language: ref.watch(languageProvider),
    );

    return ListTile(
      contentPadding: EdgeInsets.zero,
      leading: const Icon(Icons.military_tech_outlined),
      title: Text(name),
      // Верхняя ступень — законный конец лестницы, а не ошибка: «осталось N»
      // там сказать нечего, и пустая подпись выглядела бы недогрузкой.
      subtitle: Text(
        next == null
            ? l10n.profileLevelTop
            : l10n.profileLevelToNext(next - level.totalPoints),
      ),
      trailing: Text(
        l10n.profileLevelPoints(level.totalPoints),
        style: theme.textTheme.titleMedium,
      ),
    );
  }
}

/// Строка о лиге и сезоне из `/config/`.
///
/// Единственное место недели 3, где виден ответ бэкенда: пока экраны данных не
/// написаны, эта строка показывает, что клиент ходит в API и что старт им не
/// гейтится — интерфейс уже нарисован, а строка появляется, когда придёт ответ.
class _ServerConfigLine extends ConsumerWidget {
  const _ServerConfigLine();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final config = ref.watch(configProvider);

    // Ни спиннера, ни сообщения об ошибке: строка служебная, и до ответа
    // (как и при недоступном бэкенде) экран должен выглядеть законченным.
    return config.maybeWhen(
      data: (data) {
        // `name` бэкенд отдаёт уже на языке запроса (`apps/models_base.py:89`),
        // поэтому строка заодно показывает, что `Accept-Language` доехал:
        // после переключения языка название лиги меняется вместе с интерфейсом.
        final title = data.value.tournament?.name;
        final season = data.value.currentSeason;
        if (title == null || season == null) return const SizedBox.shrink();
        return Text(
          AppL10n.of(context).leagueSeasonSummary(title, season),
          style: theme.textTheme.bodySmall,
        );
      },
      orElse: () => const SizedBox.shrink(),
    );
  }
}
