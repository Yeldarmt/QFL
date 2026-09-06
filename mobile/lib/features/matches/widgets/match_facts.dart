import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/external_link_button.dart';
import 'package:qfl/core/widgets/fact_row.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Факты матча: стадион, судья, посещаемость и внешние ссылки (§2.1, §3.5).
///
/// Пустые факты не рисуются вовсе — как в карточке клуба (§2.3): прочерк на
/// месте судьи читается как сбой приложения, хотя данных просто нет.
/// Название стадиона приходит на языке источника: `name_kk` пуст у всех
/// восемнадцати стадионов — то же следствие, что уже принято по городу клуба.
class MatchFacts extends StatelessWidget {
  /// Создаёт блок фактов.
  const MatchFacts({required this.match, required this.isOffline, super.key});

  /// Матч, о котором факты.
  final MatchDetail match;

  /// Показан кеш, а сеть недоступна.
  ///
  /// Внешние ссылки в этом состоянии скрыты: открывать их нечем, и кнопка,
  /// ведущая в ошибку браузера, хуже, чем её отсутствие.
  final bool isOffline;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final stadium = match.stadium.name;
    final referee = match.referee;
    final attendance = match.attendance;
    final ticketUrl = match.ticketUrl;
    final protocolUrl = match.protocolUrl;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (stadium.isNotEmpty)
          FactRow(label: l10n.matchFactStadium, value: stadium),
        if (referee != null && referee.isNotEmpty)
          FactRow(label: l10n.matchFactReferee, value: referee),
        if (attendance != null)
          FactRow(
            label: l10n.matchFactAttendance,
            // Разряды расставляет локаль: в русской записи это неразрывный
            // пробел, в английской — запятая, и склеивать их в коде значило
            // бы решать за локаль.
            value: NumberFormat.decimalPattern(l10n.localeName)
                .format(attendance),
          ),
        if (match.isFreeEntry ?? false)
          Padding(
            padding: const EdgeInsets.symmetric(
              horizontal: AppSpacing.lg,
              vertical: AppSpacing.sm,
            ),
            child: Text(
              l10n.matchFreeEntry,
              style: Theme.of(context).textTheme.bodyMedium,
            ),
          ),
        if (!isOffline) ...[
          // Отступы и выравнивание — здесь, а не внутри кнопки: в списке фактов
          // ссылка стоит слева по ширине текста, на экране блокировки — во всю
          // ширину, и раскладка принадлежит месту, а не кнопке.
          if (ticketUrl != null && ticketUrl.isNotEmpty)
            _LinkRow(
              child: ExternalLinkButton(
                label: l10n.matchTickets,
                url: ticketUrl,
                icon: Icons.confirmation_number_outlined,
              ),
            ),
          if (protocolUrl != null && protocolUrl.isNotEmpty)
            _LinkRow(
              child: ExternalLinkButton(
                label: l10n.matchProtocol,
                url: protocolUrl,
                icon: Icons.description_outlined,
              ),
            ),
        ],
      ],
    );
  }
}

/// Ссылка наружу в списке фактов: по ширине текста и слева, как было до того,
/// как раскладка переехала из самой кнопки сюда.
class _LinkRow extends StatelessWidget {
  const _LinkRow({required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.lg,
          vertical: AppSpacing.xs,
        ),
        child: Align(
          alignment: AlignmentDirectional.centerStart,
          child: child,
        ),
      );
}
