import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/features/fantasy/data/round_opponents.dart';
import 'package:qfl/features/fantasy/data/squad_layout.dart';
import 'package:qfl/features/fantasy/widgets/squad_field.dart';
import 'package:qfl/features/share/widgets/share_card.dart';

/// Карточка состава для шеринга: стартовые одиннадцать на холсте.
///
/// Скамейки на ней нет (решение 3 kickoff): пятнадцать карточек на 360 точках
/// делают фамилии нечитаемыми в превью мессенджера, а скамейкой не хвастаются.
///
/// Места рисует `SquadSlot` — тот же виджет, что и поле на экране (решение 3
/// kickoff этапа 5 недели 9). Раньше здесь была своя вёрстка с логотипом
/// клуба, и «тем же способом» держалось на том, что две вёрстки не разошлись;
/// теперь клуб виден цветом формы, как на поле, а логотип с холста ушёл —
/// вместе с соединением с прайс-листом, из которого он брался.
class SquadShareCard extends StatelessWidget {
  /// Создаёт карточку состава [layout] команды [teamName] за тур [round].
  const SquadShareCard({
    required this.layout,
    required this.round,
    required this.teamName,
    required this.emblemSymbol,
    required this.emblemColor,
    this.opponents = RoundOpponents.empty,
    super.key,
  });

  /// Раскладка состава — та же, по которой рисуется поле на экране.
  final SquadLayout layout;

  /// Номер тура.
  final int round;

  /// Название команды.
  final String teamName;

  /// Символ эмблемы команды.
  final EmblemSymbolEnum emblemSymbol;

  /// Цвет эмблемы команды.
  final EmblemColorEnum emblemColor;

  /// Соперники клубов в туре — та же подпись, что на поле экрана.
  ///
  /// Холст обязан повторять экран: состав без соперников был бы уже другой
  /// картинкой, чем та, которую человек видел, когда нажимал «поделиться».
  final RoundOpponents opponents;

  /// Ссылки на картинки состава — их ждёт рендерер перед снимком.
  ///
  /// Незагруженная картинка попадает в растр пустым местом, а не заливкой
  /// цветом формы: снимок делается один раз, и второго шанса дорисовать у
  /// него нет.
  ///
  /// Ждать теперь нужно форму, а не фото: фотографии с карточки ушли, их
  /// место заняла футболка (решение 1 kickoff этапа 3 недели 10). Цвет формы
  /// ждать по-прежнему не нужно — он приезжает строкой контракта и непуст
  /// всегда; логотипов на холсте нет с недели 9.
  ///
  /// Множеством, а не списком: §4.1 разрешает троих из одного клуба, и форма
  /// у них одна и та же — ждать её трижды значило бы трижды её и грузить.
  Iterable<String> get imageUrls {
    final urls = <String>{};
    for (final (_, players) in layout.starters) {
      for (final player in players) {
        final url = player.club?.kitImageUrl ?? '';
        if (url.isNotEmpty) urls.add(url);
      }
    }
    return urls;
  }

  @override
  Widget build(BuildContext context) => ShareCard(
    round: round,
    teamName: teamName,
    emblemSymbol: emblemSymbol,
    emblemColor: emblemColor,
    child: Column(
      mainAxisAlignment: MainAxisAlignment.spaceEvenly,
      children: [
        for (final (_, players) in layout.starters)
          _Line(
            players: players,
            opponents: opponents,
            captainId: layout.captainId,
            viceCaptainId: layout.viceCaptainId,
          ),
      ],
    ),
  );
}

/// Линия поля: игроки одного амплуа по центру холста.
class _Line extends StatelessWidget {
  const _Line({
    required this.players,
    required this.opponents,
    required this.captainId,
    required this.viceCaptainId,
  });

  final List<SquadPlayer> players;
  final RoundOpponents opponents;
  final int? captainId;
  final int? viceCaptainId;

  @override
  Widget build(BuildContext context) => LayoutBuilder(
    builder: (context, constraints) {
      // Ширина места считается тем же правилом, что и на поле экрана
      // (`slotWidthFor`): линия обязана остаться одной строкой, иначе состав
      // на картинке выглядел бы схемой, которой команда не играет.
      final width = slotWidthFor(
        constraints.maxWidth,
        players.length,
        cap: _maxSlot,
      );

      return Wrap(
        alignment: WrapAlignment.center,
        spacing: AppSpacing.sm,
        children: [
          for (final player in players)
            SquadSlot(
              player: player,
              opponents: opponents.of(player.club?.id),
              isCaptain: player.player.id == captainId,
              isViceCaptain: player.player.id == viceCaptainId,
              width: width,
              // Картинка снимается, а не показывается: на web HTML-элемент в
              // растр не входит, и фото вышло бы пустой клеткой.
              isRasterized: true,
              // Холст фиксированной высоты: 450 точек на четыре линии.
              isCompact: true,
            ),
        ],
      );
    },
  );
}

/// 68 — предельная ширина места в линии: столько, чтобы четверо вставали в
/// холст без сжатия (4×68 + 3×8 = 296 при 312 доступных), а пятеро ужимались
/// расчётом в `_Line`.
///
/// Приватной константой, а не токеном `AppSizes`: тот собирает размеры, общие
/// для НЕСКОЛЬКИХ экранов (`app_spacing.dart:37`), а этот живёт внутри одного
/// холста и меняется вместе с ним.
const _maxSlot = 68.0;
