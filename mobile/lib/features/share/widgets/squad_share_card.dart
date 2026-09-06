import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/armband.dart';
import 'package:qfl/core/widgets/club_logo.dart';
import 'package:qfl/features/fantasy/data/price_catalog.dart';
import 'package:qfl/features/fantasy/data/squad_layout.dart';
import 'package:qfl/features/share/widgets/share_card.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Карточка состава для шеринга: стартовые одиннадцать на холсте.
///
/// Скамейки на ней нет (решение 3 kickoff): пятнадцать карточек на 360 точках
/// делают фамилии нечитаемыми в превью мессенджера, а скамейкой не хвастаются.
class SquadShareCard extends StatelessWidget {
  /// Создаёт карточку состава [layout] команды [teamName] за тур [round].
  const SquadShareCard({
    required this.layout,
    required this.round,
    required this.teamName,
    required this.catalog,
    super.key,
  });

  /// Раскладка состава — та же, по которой рисуется поле на экране.
  final SquadLayout layout;

  /// Номер тура.
  final int round;

  /// Название команды.
  final String teamName;

  /// Прайс-лист серии: клуб игрока приходит только оттуда.
  ///
  /// `SquadPlayer` клуба не несёт вовсе (`PlayerShort` — имя, фамилия, амплуа),
  /// и логотип на карточке существует ровно потому, что состав соединяется с
  /// прайс-листом — тем же соединением, которым экран считает лимит «три из
  /// одного клуба». Каталог пуст (прайс-лист ещё не доехал) — карточка
  /// рисуется фамилиями, без пустых квадратов на месте клубов.
  final PriceCatalog catalog;

  /// Ссылки на логотипы состава — их ждёт рендерер перед снимком.
  Iterable<String> get logoUrls => [
    for (final (_, players) in layout.starters)
      for (final player in players)
        if (catalog[player.player.id]?.club case final club?) club.logoUrl,
  ];

  @override
  Widget build(BuildContext context) => ShareCard(
    round: round,
    teamName: teamName,
    child: Column(
      mainAxisAlignment: MainAxisAlignment.spaceEvenly,
      children: [
        for (final (_, players) in layout.starters)
          _Line(
            players: players,
            captainId: layout.captainId,
            viceCaptainId: layout.viceCaptainId,
            catalog: catalog,
          ),
      ],
    ),
  );
}

/// Линия поля: игроки одного амплуа по центру холста.
class _Line extends StatelessWidget {
  const _Line({
    required this.players,
    required this.captainId,
    required this.viceCaptainId,
    required this.catalog,
  });

  final List<SquadPlayer> players;
  final int? captainId;
  final int? viceCaptainId;
  final PriceCatalog catalog;

  @override
  Widget build(BuildContext context) => LayoutBuilder(
    builder: (context, constraints) {
      // Ширина места считается, а не задаётся: линия из пяти защитников в
      // 312 точек холста по 68 не помещается, и `Wrap` перенёс бы пятого на
      // свою строку — состав на картинке выглядел бы схемой, которой команда
      // не играет.
      final gaps = AppSpacing.sm * (players.length - 1);
      final width = math.min(
        _maxSlot,
        (constraints.maxWidth - gaps) / players.length,
      );

      return Wrap(
        alignment: WrapAlignment.center,
        spacing: AppSpacing.sm,
        children: [
          for (final player in players)
            SizedBox(
              width: width,
              child: _Slot(
                player: player,
                club: catalog[player.player.id]?.club,
                isCaptain: player.player.id == captainId,
                isViceCaptain: player.player.id == viceCaptainId,
              ),
            ),
        ],
      );
    },
  );
}

/// Игрок на холсте: клуб, фамилия, повязка.
class _Slot extends StatelessWidget {
  const _Slot({
    required this.player,
    required this.club,
    required this.isCaptain,
    required this.isViceCaptain,
  });

  final SquadPlayer player;
  final TeamShort? club;
  final bool isCaptain;
  final bool isViceCaptain;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final club = this.club;

    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        if (club != null)
          // Тот же `ClubLogo`, что на экранах, — вместе с рубильником
          // `club_logos_enabled` (§5.2, решение 6 kickoff): выключенный
          // рубильник обязан гасить логотипы и на картинке.
          ClubLogo(
            name: club.name,
            logoUrl: club.logoUrl,
            colorHex: club.primaryColor,
            size: _logoSize,
            // Картинка снимается, а не показывается: на web HTML-элемент в
            // растр не входит, и клетка клуба вышла бы пустой.
            isRasterized: true,
          ),
        const SizedBox(height: AppSpacing.xs),
        Text(
          // Фамилия, а не полное имя, — как на поле состава: различает
          // игроков именно она, а места на холсте столько же.
          player.player.lastName,
          textAlign: TextAlign.center,
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
          style: theme.textTheme.labelMedium,
        ),
        if (isCaptain)
          Armband(short: l10n.fantasyCaptainShort, full: l10n.fantasyCaptain)
        else if (isViceCaptain)
          Armband(
            short: l10n.fantasyViceCaptainShort,
            full: l10n.fantasyViceCaptain,
          ),
      ],
    );
  }
}

/// 68 — предельная ширина места в линии: столько, чтобы четверо вставали в
/// холст без сжатия (4×68 + 3×8 = 296 при 312 доступных), а пятеро ужимались
/// расчётом в `_Line`.
///
/// Приватной константой, а не токеном `AppSizes`: тот собирает размеры, общие
/// для НЕСКОЛЬКИХ экранов (`app_spacing.dart:37`), а этот живёт внутри одного
/// холста и меняется вместе с ним.
const _maxSlot = 68.0;

/// Логотип клуба на холсте — меньше, чем в строке списка: здесь он подпись к
/// фамилии, а не самостоятельный знак.
const _logoSize = 28.0;
