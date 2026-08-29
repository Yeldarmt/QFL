import 'package:flutter/material.dart';
import 'package:qfl/core/widgets/coming_soon_view.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Клуб: карточка, состав и календарь — этап 6.
///
/// Роут заведён уже сейчас и адресуем: таблица открывает клуб по нему, на
/// неделе 7 по нему же придёт диплинк из пуша, а на этапе 6 заглушка
/// заменяется экраном, не трогая навигацию.
class TeamScreen extends StatelessWidget {
  /// Создаёт экран клуба.
  const TeamScreen({required this.teamId, super.key});

  /// Идентификатор клуба из адреса.
  final int teamId;

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: Text(AppL10n.of(context).teamTitle)),
        body: const ComingSoonView(icon: Icons.shield_outlined),
      );
}
