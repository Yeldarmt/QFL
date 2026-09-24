import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/theme/hex_color.dart';
import 'package:qfl/core/widgets/scale_badge.dart';
import 'package:qfl/features/fantasy/data/round_opponent_label.dart';
import 'package:qfl/features/fantasy/data/round_opponents.dart';
import 'package:qfl/features/fantasy/fixture_difficulty_providers.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Соперник тура: короткая подпись глазам, название клуба целиком — вслух,
/// плашка со сложностью матча рядом.
///
/// Виджетом, а не тремя копиями пары `Semantics` + `ExcludeSemantics`:
/// соперника
/// показывают карточка на газоне, строка списка и панель игрока, и связка
/// «код на экране, имя клуба скринридеру» в каждой из них была переписана
/// руками. Забыть её на четвёртом месте — значит прочитать вслух «АСТ» по
/// буквам. Сложность (FDR, неделя 11) приехала ровно сюда же и по той же
/// причине: критерий приёмки требует одинаковых числа и цвета во всех трёх
/// местах, а три места — это три расхождения.
class OpponentLabel extends ConsumerWidget {
  /// Создаёт подпись соперника.
  const OpponentLabel({
    required this.opponent,
    this.style,
    this.isTight = false,
    super.key,
  });

  /// Соперник клуба в этом туре.
  final Opponent opponent;

  /// Стиль подписи; `null` — стиль по умолчанию для своего места.
  final TextStyle? style;

  /// Подпись стоит в тесноте карточки места (96 точек).
  ///
  /// Тогда она центрируется и ужимается в одну строку. В списке и в панели
  /// места хватает, и ужимать нечего.
  final bool isTight;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppL10n.of(context);
    final level = ref.watch(fixtureDifficultyProvider)[opponent.difficulty];

    final label = Semantics(
      label: opponent.semanticsLabel(l10n),
      child: ExcludeSemantics(
        child: Text(
          opponent.label(l10n),
          style: style,
          textAlign: isTight ? TextAlign.center : null,
          maxLines: isTight ? 1 : null,
          overflow: isTight ? TextOverflow.ellipsis : null,
        ),
      ),
    );

    // Шкала не настроена или таблицы сезона ещё нет — соперник показывается
    // ровно как прежде. Это состояние законное, а не сбой: серия стартует
    // раньше, чем таблица набирается.
    if (level == null) return label;

    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        // В тесноте карточки подпись ужимается, а плашка — нет: число из одной
        // цифры дороже трёх букв названия, которые и так сокращены.
        if (isTight) Flexible(child: label) else label,
        const SizedBox(width: AppSpacing.xs),
        _DifficultyBadge(level: level),
      ],
    );
  }
}

/// Плашка сложности: число уровня на его цвете.
///
/// Тонкой обёрткой над общим `ScaleBadge`: сам знак — тот же, что показывает
/// форму клуба в таблице, а своё здесь только то, откуда берутся цвет и слово.
class _DifficultyBadge extends StatelessWidget {
  const _DifficultyBadge({required this.level});

  final FixtureDifficultyLevel level;

  @override
  Widget build(BuildContext context) {
    // Цвет приходит из БД и законно бывает неразобранным — тогда знак стоит
    // нейтральным, а не пропадает: число само по себе уже говорит о сложности.
    final background =
        parseHexColor(level.color) ??
        Theme.of(context).colorScheme.surfaceContainerHighest;

    return ScaleBadge(
      value: '${level.level}',
      color: background,
      semanticsLabel: AppL10n.of(context).fantasyOpponentDifficulty(level.name),
    );
  }
}
