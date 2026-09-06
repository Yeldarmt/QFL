import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/analytics/analytics_event.dart';
import 'package:qfl/core/config/app_config.dart';
import 'package:qfl/core/share/share_providers.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/club_logo.dart';
import 'package:qfl/features/leagues/data/league_title.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Отступ карточки лиги в списке.
///
/// Отсюда его берёт и приглашающий блок «заведите мини-лигу»: он стоит в том
/// же списке и обязан стоять по той же сетке, а два литерала разъехались бы.
const leagueCardMargin = EdgeInsets.symmetric(
  horizontal: AppSpacing.lg,
  vertical: AppSpacing.xs,
);

/// Строка списка «Мои лиги»: подпись, размер, место и код приглашения (§4.4).
///
/// Код показан прямо в строке, а не за отдельным экраном: приглашать друзей —
/// то, ради чего мини-лига заведена (§2.1 называет это главным механизмом
/// роста), и спрятанный за вторым касанием код звали бы реже. Копируется он
/// одним нажатием — диктовать восемь знаков голосом никто не станет.
class LeagueCard extends StatelessWidget {
  /// Создаёт строку лиги.
  const LeagueCard({required this.league, required this.onTap, super.key});

  /// Лига, которую показывает строка.
  final League league;

  /// Открыть таблицу лиги.
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final code = league.inviteCode;

    return Card(
      margin: leagueCardMargin,
      child: Column(
        children: [
          ListTile(
            onTap: onTap,
            leading: _Emblem(league: league),
            title: Text(league.title(l10n)),
            subtitle: Text(
              l10n.leagueCardSummary(
                l10n.leagueMembers(league.membersCount),
                l10n.leagueMyPlace(league.myPlace),
              ),
            ),
            trailing: const Icon(Icons.chevron_right),
          ),
          if (code != null) _InviteCode(code: code),
        ],
      ),
    );
  }
}

/// Знак лиги: логотип клуба у клубной, иконка вида — у остальных.
///
/// Логотип идёт через `ClubLogo`, а не картинкой напрямую: он знает про
/// рубильник `club_logos_enabled` (§5.2) и про монограмму, когда логотипа нет.
class _Emblem extends StatelessWidget {
  const _Emblem({required this.league});

  final League league;

  @override
  Widget build(BuildContext context) => switch (league.kind) {
    // Своей обёртки размера у логотипа нет намеренно: `ClubLogo` задаёт
    // `width`/`height` сам, и `SizedBox` вокруг него был бы мёртвым — как у
    // остальных пяти мест, где он вызывается.
    LeagueKindEnum.club => switch (league.club) {
      final club? => ClubLogo(
        name: club.name,
        logoUrl: club.logoUrl,
        colorHex: club.primaryColor,
        size: AppSizes.clubLogoRow,
      ),
      null => const Icon(Icons.shield_outlined),
    },
    LeagueKindEnum.global => const Icon(Icons.public),
    _ => const Icon(Icons.groups_outlined),
  };
}

/// Код приглашения с двумя способами его отдать.
///
/// Кнопок две, и это не дубль: код отдельно нужен, когда его вводят руками или
/// диктуют, а приглашение целиком — когда отправляют сообщением. Первая кладёт
/// код в буфер и подтверждает это снеком, вторая открывает системный лист —
/// подтверждать его нечем и незачем, лист человек видит сам.
class _InviteCode extends StatelessWidget {
  const _InviteCode({required this.code});

  final String code;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return Padding(
      padding: const EdgeInsets.only(
        left: AppSpacing.lg,
        right: AppSpacing.sm,
        bottom: AppSpacing.sm,
      ),
      child: Row(
        children: [
          Expanded(
            child: Text(
              l10n.leagueInviteCode(code),
              style: theme.textTheme.bodySmall?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
          ),
          IconButton(
            onPressed: () => _copy(context, l10n),
            icon: const Icon(Icons.copy_outlined),
            tooltip: l10n.leagueCopyCode,
          ),
          _ShareInviteButton(code: code),
        ],
      ),
    );
  }

  Future<void> _copy(BuildContext context, AppL10n l10n) async {
    final messenger = ScaffoldMessenger.of(context);
    await Clipboard.setData(ClipboardData(text: code));
    // Подтверждение обязательно: буфер обмена — единственное действие в
    // приложении, у которого нет видимого следствия, и без снека человек
    // нажимает копирование второй раз, не зная, сработало ли первое.
    messenger.showSnackBar(SnackBar(content: Text(l10n.leagueCodeCopied)));
  }
}

/// Кнопка приглашения: открывает системный лист с текстом и кодом лиги.
///
/// Буфером обмена она была до этого этапа — пока в приложении не было пакета
/// шеринга (`stage-8-pro-review` недели 6 отметил расхождение иконки с
/// действием). Ссылка внутри текста при этом по-прежнему не кликается: домена
/// нет, и код рядом с ней остаётся единственным работающим путём для друга.
class _ShareInviteButton extends ConsumerWidget {
  const _ShareInviteButton({required this.code});

  final String code;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppL10n.of(context);

    return IconButton(
      onPressed: () => _share(context, ref, l10n),
      icon: const Icon(Icons.ios_share_outlined),
      tooltip: l10n.leagueShareInvite,
    );
  }

  Future<void> _share(BuildContext context, WidgetRef ref, AppL10n l10n) async {
    final messenger = ScaffoldMessenger.of(context);
    final link = '${AppConfig.inviteLinkBase}$code';
    final isShared = await ref
        .read(shareServiceProvider)
        .shareText(
          l10n.leagueInviteMessage(code, link),
          surface: ShareSurface.league,
        );
    if (!isShared) {
      messenger.showSnackBar(SnackBar(content: Text(l10n.shareFailed)));
    }
  }
}
