import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Кнопка «поделиться» в шапке экрана: гаснет на время снимка, объясняет отказ.
///
/// Общая у состава и у итога тура, потому что общего у них ровно это: обе
/// собирают свою карточку и обе на время сборки обязаны погаснуть — снимок
/// занимает два кадра, и второй тап открыл бы второй лист поверх первого.
/// Чем именно делятся, знает [onShare]; кнопка про это не знает ничего.
class ShareIconButton extends ConsumerStatefulWidget {
  /// Создаёт кнопку, отдающую действие [onShare].
  const ShareIconButton({required this.onShare, super.key});

  /// Собрать карточку и открыть лист; `false` — не получилось.
  final Future<bool> Function() onShare;

  @override
  ConsumerState<ShareIconButton> createState() => _ShareIconButtonState();
}

class _ShareIconButtonState extends ConsumerState<ShareIconButton> {
  bool _isSharing = false;

  @override
  Widget build(BuildContext context) => IconButton(
    onPressed: _isSharing ? null : _share,
    icon: const Icon(Icons.ios_share_outlined),
    tooltip: AppL10n.of(context).shareAction,
  );

  Future<void> _share() async {
    final l10n = AppL10n.of(context);
    final messenger = ScaffoldMessenger.of(context);

    setState(() => _isSharing = true);
    try {
      if (!await widget.onShare()) {
        messenger.showSnackBar(SnackBar(content: Text(l10n.shareFailed)));
      }
    } finally {
      // Экран мог уйти, пока собиралась картинка: состояние живёт дольше
      // кадра, на котором его завели.
      if (mounted) setState(() => _isSharing = false);
    }
  }
}
