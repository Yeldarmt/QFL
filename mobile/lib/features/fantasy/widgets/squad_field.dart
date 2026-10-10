import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/football/points_format.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/theme/app_colors.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/theme/hex_color.dart';
import 'package:qfl/core/widgets/armband.dart';
import 'package:qfl/core/widgets/bench_order_mark.dart';
import 'package:qfl/core/widgets/club_kit.dart';
import 'package:qfl/core/widgets/notice_card.dart';
import 'package:qfl/core/widgets/position_label.dart';
import 'package:qfl/core/widgets/section_title.dart';
import 'package:qfl/features/fantasy/data/price_catalog.dart';
import 'package:qfl/features/fantasy/data/round_breakdown.dart';
import 'package:qfl/features/fantasy/data/round_opponents.dart';
import 'package:qfl/features/fantasy/data/squad_draft.dart';
import 'package:qfl/features/fantasy/data/squad_layout.dart';
import 'package:qfl/features/fantasy/data/squad_points.dart';
import 'package:qfl/features/fantasy/data/squad_problem_label.dart';
import 'package:qfl/features/fantasy/squad_view_providers.dart';
import 'package:qfl/features/fantasy/widgets/opponent_label.dart';
import 'package:qfl/features/fantasy/widgets/player_price_label.dart';
import 'package:qfl/features/fantasy/widgets/squad_rows.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Правка состава: кто ждёт пары для обмена и что делать с перетаскиванием.
///
/// Отдельный объект, а не четыре параметра поля: `null` вместо него — это и
/// есть режим чтения, и одна проверка на `null` честнее четырёх согласованных
/// между собой флагов.
///
/// Тапа здесь больше нет: с этапа 4 недели 10 тап открывает панель игрока и
/// живёт на самом поле (`SquadField.onPlayer`) — панель открывается и на
/// закрытом туре, когда правки нет вовсе.
@immutable
class SquadEditing {
  /// Создаёт режим правки.
  const SquadEditing({
    required this.selectedId,
    required this.canSwap,
    required this.onSwap,
  });

  /// Игрок, которому ищут пару для обмена; `null` — обмен не начат.
  final int? selectedId;

  /// Можно ли менять местами этих двоих.
  final bool Function(int a, int b) canSwap;

  /// Перетаскивание или второй тап завершились обменом двух игроков.
  final void Function(int a, int b) onSwap;
}

/// Поле состава: старт по амплуа и скамейка (§8).
///
/// Пустой состав рисуется тем же полем, а не отдельным экраном: у нового
/// пользователя это первое, что он видит, и «команда не собрана» на месте
/// поля показывает, ЧТО именно предстоит собрать, — тогда как отдельная
/// заглушка объясняла бы это словами вместо картинки.
class SquadField extends StatelessWidget {
  /// Создаёт поле по раскладке [layout].
  const SquadField({
    required this.layout,
    required this.isLocked,
    this.mode = SquadViewMode.pitch,
    this.opponents = RoundOpponents.empty,
    this.prices = PriceCatalog.empty,
    this.points = SquadPoints.empty,
    this.header = const [],
    this.onPlayer,
    this.editing,
    this.problem,
    this.isSaveRefused = false,
    super.key,
  });

  /// Раскладка состава.
  final SquadLayout layout;

  /// Чем показан состав: газоном или списком.
  ///
  /// Параметром поля, а не вторым виджетом экрана: плашки, заголовок с числом
  /// игроков и пустое состояние у обоих представлений одни и те же, и второй
  /// контейнер повторил бы их — а повторённая плашка «сохранение отклонено»
  /// однажды осталась бы только в одном из видов.
  final SquadViewMode mode;

  /// Соперники клубов в этом туре — подпись под фамилией на карточке.
  ///
  /// Полем поля, а не строкой состава: соперник — факт ТУРА, а не игрока
  /// (контракт этапа 1 недели 10), и пятнадцать карточек читают один и тот же
  /// разбор пар. По умолчанию соперников нет: справочник клубов у нового
  /// пользователя доезжает не мгновенно, и до него карточка обходится без
  /// строки, а не показывает пустую скобку.
  final RoundOpponents opponents;

  /// Цены игроков серии; пустой каталог — цен на карточках нет.
  ///
  /// Каталогом, а не ценой в строке состава: цена принадлежит серии, а не
  /// игроку (`SquadPlayer` её не несёт вовсе), и пятнадцать карточек читают
  /// один и тот же прайс-лист. Пустой каталог — рабочее состояние: «Моя
  /// команда» цен не показывает вовсе, а на экране трансферов прайс-лист
  /// может ещё не доехать, и тогда карточка обходится без строки.
  final PriceCatalog prices;

  /// Очки тура по игрокам; пустой каталог — поле без очков.
  ///
  /// Строка очков встаёт на карточке на место соперника, как на поле очков
  /// FPL: тур уже сыгран или идёт, и «с кем играет» сменилось на «сколько
  /// набрал» (этап 6a).
  final SquadPoints points;

  /// Что стоит над составом в той же прокрутке — итог тура на поле очков.
  ///
  /// Внутри прокрутки, а не над ней: итог с пятью строками слагаемых занял бы
  /// пол-экрана над газоном и не уезжал бы вместе с ним.
  final List<Widget> header;

  /// Дедлайн тура прошёл: состав уже зафиксирован.
  final bool isLocked;

  /// Тап по карточке игрока; `null` — карточка не нажимается.
  ///
  /// Отдельно от [editing], а не внутри него: панель игрока открывается и на
  /// закрытом туре, где правки нет вовсе (решение 3 kickoff этапа 4 недели
  /// 10), — а во время обмена тот же тап выбирает второго игрока. Что именно
  /// значит тап, решает экран: поле о начатом обмене знает только выделением.
  final void Function(SquadPlayer player)? onPlayer;

  /// Правка состава; `null` — поле только показывает.
  final SquadEditing? editing;

  /// Почему состав нельзя сохранить; `null` — можно.
  final SquadProblem? problem;

  /// Сохранение отклонено, а правки остались на экране.
  ///
  /// Не «есть несохранённое»: пока человек правит состав, о несохранённости
  /// говорит кнопка в шапке, и вторая плашка про то же была бы шумом.
  final bool isSaveRefused;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final problem = this.problem;

    return ListView(
      // Своя позиция прокрутки у каждого представления. Без ключа `ListView`
      // у поля и у списка — один и тот же элемент дерева, то есть одна
      // прокрутка на двоих: поле, прокрученное к скамейке, открывало список с
      // середины — на обрезанной строке и без заголовка (найдено прогоном на
      // эмуляторе). Высота содержимого у них разная, и общий отступ попадает
      // в произвольное место.
      key: PageStorageKey(mode),
      // Пустой состав помещается в экран целиком, и без этой физики список не
      // прокручивался бы вовсе — а `RefreshIndicator` слушает именно прокрутку,
      // то есть обновление жестом не работало бы ровно там, где оно нужнее
      // всего: у только что заведённой команды.
      physics: const AlwaysScrollableScrollPhysics(),
      // Сверху половина шага — но только когда над списком есть переключатель
      // Поле/Список: он держит своё поле, и полный шаг здесь складывался с
      // ним, отрывая переключатель от состава на 24 точки. У пустого состава
      // переключателя нет, и полный шаг снова наш: экран рисует его ровно при
      // `!layout.isEmpty` (`fantasy_screen.dart`), а `round` и `assembly` в
      // том условии уже проверены тем, что мы вообще рисуемся. Снизу
      // складывать не с чем — там конец прокрутки.
      padding: EdgeInsets.fromLTRB(
        0,
        layout.isEmpty ? AppSpacing.lg : AppSpacing.sm,
        0,
        AppSpacing.lg,
      ),
      children: [
        ...header,
        // Замок важнее наследования, и это не приоритет показа, а
        // правдивость: плашка наследования обещает «если не менять, останется
        // так» — после дедлайна менять уже нечего, и обещание становится
        // неправдой ровно в тот момент, когда человек на него смотрит.
        if (isLocked)
          _Notice(icon: Icons.lock_outline, text: l10n.fantasyRoundLocked)
        else if (layout.isInherited)
          _Notice(icon: Icons.history, text: l10n.fantasyInherited),
        // Отдельно от замка и вместе с ним: тур закрылся, пока человек правил
        // состав, и его правки на экране остались — сказать, что они не
        // сохранены, обязаны мы, а не он сам догадаться.
        if (isSaveRefused)
          _Notice(
            icon: Icons.sync_problem_outlined,
            text: l10n.fantasyUnsavedNotice,
            isAlert: true,
          ),
        if (problem != null)
          _Notice(
            icon: Icons.error_outline,
            text: problem.label(l10n),
            isAlert: true,
          ),
        SectionTitle(
          title: l10n.fantasyStartersTitle,
          trailing: l10n.fantasySquadCount(layout.filled, squadSize),
        ),
        if (layout.isEmpty)
          const _EmptySquad()
        // Список рисует те же пятнадцать и правит тот же черновик: это
        // представление, а не второй экран (решение kickoff этапа 5 недели
        // 10), поэтому и заголовок над ним остаётся общим.
        else if (mode == SquadViewMode.list)
          SquadRows(
            layout: layout,
            opponents: opponents,
            prices: prices,
            selectedId: editing?.selectedId,
            onPlayer: onPlayer,
          )
        else ...[
          // Отбивка от строки «Негізгі құрам 15/15»: `SectionTitle` нижнего
          // поля не держит намеренно — в списках (лиги, настройки пушей)
          // строка под заголовком стоит вплотную правильно. Газон — не строка
          // списка, а плоскость своего цвета, и вплотную к заголовку он
          // читался бы его продолжением. Здесь, а не в `margin` самого газона:
          // тот же `_Pitch` рисует пустое поле сборки, где над ним уже стоит
          // своя отбивка.
          const SizedBox(height: AppSpacing.sm),
          _Pitch(
            lines: [
              for (final (_, players) in layout.starters)
                [
                  for (final player in players)
                    (width) => _playerSlot(player, width: width),
                ],
            ],
          ),
          const SizedBox(height: AppSpacing.lg),
          SectionTitle(title: l10n.fantasyBenchTitle),
          _BenchRow(players: layout.bench, slotOf: _playerSlot),
        ],
      ],
    );
  }

  /// Карточка игрока: в режиме правки её можно тащить и на неё можно ронять.
  Widget _playerSlot(
    SquadPlayer player, {
    int? benchOrder,
    double width = AppSizes.squadSlot,
  }) {
    final editing = this.editing;
    final id = player.player.id;
    Widget slot(SlotHighlight highlight) => SquadSlot(
      player: player,
      opponents: opponents.of(player.club?.id),
      price: prices[id],
      points: points[id],
      isCaptain: layout.captainId == id,
      isViceCaptain: layout.viceCaptainId == id,
      benchOrder: benchOrder,
      highlight: highlight,
      onTap: onPlayer == null ? null : () => onPlayer!(player),
      width: width,
    );

    if (editing == null) return slot(SlotHighlight.none);
    return _EditableSlot(
      playerId: id,
      editing: editing,
      slot: (highlight) => slot(
        // Выделение тапом переживает подсветку цели: пока карточку тащат на
        // выбранную, она остаётся выбранной.
        editing.selectedId == id && highlight == SlotHighlight.none
            ? SlotHighlight.selected
            : highlight,
      ),
    );
  }
}

/// Карточка, которую можно перетащить и на которую можно уронить другую.
///
/// Перетаскивание — по длинному нажатию, а не по касанию: карточки лежат в
/// прокручиваемом списке, и жест, начинающийся сразу, отобрал бы у него
/// прокрутку. У длинного нажатия есть цена — его нет ни у скринридера, ни на
/// web-прогоне, — и поэтому та же перестановка делается двумя тапами
/// (решение kickoff этапа 4b).
class _EditableSlot extends StatelessWidget {
  const _EditableSlot({
    required this.playerId,
    required this.editing,
    required this.slot,
  });

  final int playerId;
  final SquadEditing editing;

  /// Чем нарисовать карточку в заданном состоянии подсветки.
  final Widget Function(SlotHighlight) slot;

  @override
  Widget build(BuildContext context) {
    final idle = slot(SlotHighlight.none);

    return DragTarget<int>(
      onWillAcceptWithDetails: (details) =>
          editing.canSwap(details.data, playerId),
      onAcceptWithDetails: (details) => editing.onSwap(details.data, playerId),
      builder: (context, candidates, rejected) => LongPressDraggable<int>(
        data: playerId,
        feedback: Material(color: Colors.transparent, child: idle),
        childWhenDragging: Opacity(opacity: 0.3, child: idle),
        child: candidates.isEmpty ? idle : slot(SlotHighlight.dropTarget),
      ),
    );
  }
}

/// Плашка над полем: наследование, закрытый тур, несохранённое, отказ схемы.
class _Notice extends StatelessWidget {
  const _Notice({required this.icon, required this.text, this.isAlert = false});

  final IconData icon;
  final String text;

  /// Плашка про непорядок, а не про состояние: другой цвет.
  final bool isAlert;

  @override
  Widget build(BuildContext context) {
    // Поверхность, цвет текста и иконок — общей плашкой ядра; здесь остаётся
    // только форма содержимого: знак слева, строка справа.
    return NoticeCard(
      isAlert: isAlert,
      margin: const EdgeInsets.fromLTRB(
        AppSpacing.lg,
        0,
        AppSpacing.lg,
        AppSpacing.lg,
      ),
      child: Row(
        children: [
          Icon(icon),
          const SizedBox(width: AppSpacing.sm),
          Expanded(child: Text(text)),
        ],
      ),
    );
  }
}

/// Поле без игроков: из чего состав собирается.
class _EmptySquad extends StatelessWidget {
  const _EmptySquad();

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return Padding(
      padding: const EdgeInsets.all(AppSpacing.lg),
      child: Column(
        children: [
          Text(
            l10n.fantasySquadEmptyTitle,
            style: theme.textTheme.titleMedium,
          ),
          const SizedBox(height: AppSpacing.sm),
          Text(
            l10n.fantasySquadEmptyBody,
            textAlign: TextAlign.center,
            // Без перекраски: `StatusView` — общее пустое состояние
            // приложения — рисует пояснение обычным `bodySmall`, и два пустых
            // экрана в двух тапах друг от друга не должны различаться цветом.
            style: theme.textTheme.bodySmall,
          ),
          const SizedBox(height: AppSpacing.lg),
          // Места показываются по составу (2-5-5-3), а не по стартовой схеме:
          // схему выбирают вместе с игроками, а размер состава задан §4.1 и
          // известен до первого выбора. Газон тот же, что у собранного
          // состава: пустое поле показывает, ЧТО предстоит собрать, и другой
          // фон превращал бы его в заглушку.
          _Pitch(
            lines: [
              for (final (_, count) in squadScheme)
                [
                  for (var slot = 0; slot < count; slot++)
                    (width) => SquadSlot(width: width),
                ],
            ],
          ),
        ],
      ),
    );
  }
}

/// Ширина карточки в линии из [count] мест при доступных [maxWidth].
///
/// Считается, а не берётся константой, потому что линия обязана оставаться
/// ОДНОЙ строкой: пятеро защитников по 96 точек не встают ни в экран 360, ни в
/// холст шеринга, а `Wrap` переносит лишнего молча — без исключения и без
/// видимой разницы с границей между линиями. Раскладка FPL при этом врёт:
/// человек читает схему по расположению, и разорванная линия показывает не ту
/// схему, которой он играет (найдено pro-review этапа 5 недели 9).
///
/// [cap] — предел ширины: на поле это размер карточки, на холсте шеринга он
/// свой и меньше (`squad_share_card.dart`).
double slotWidthFor(
  double maxWidth,
  int count, {
  double cap = AppSizes.squadSlot,
  double gap = AppSpacing.sm,
}) => count <= 0 ? cap : math.min(cap, (maxWidth - gap * (count - 1)) / count);

/// Газон: линии состава на зелёном поле с разметкой (§8, раскладка FPL).
///
/// Подписей амплуа на нём нет (решение 2 kickoff этапа 5) — линии читаются
/// расположением, как на настоящем поле. Амплуа при этом не потеряно: его
/// произносит скринридеру каждая карточка (`_FilledSlot`), и это не украшение,
/// а единственное место, где оно теперь звучит.
class _Pitch extends StatelessWidget {
  const _Pitch({required this.lines});

  /// Линии от ворот к атаке; каждая — строители карточек по ширине места.
  ///
  /// Строителями, а не готовыми виджетами: ширину карточки знает только сама
  /// линия — она считается от того, сколько места осталось на экране.
  final List<List<Widget Function(double width)>> lines;

  @override
  Widget build(BuildContext context) => Container(
    margin: const EdgeInsets.symmetric(horizontal: AppSpacing.lg),
    decoration: BoxDecoration(
      color: AppColors.pitch,
      borderRadius: BorderRadius.circular(AppRadius.md),
    ),
    // Разметка рисуется ПОД карточками и обрезается по тому же радиусу:
    // штрафная у верхнего края иначе вылезала бы за скруглённый угол.
    child: ClipRRect(
      borderRadius: BorderRadius.circular(AppRadius.md),
      child: CustomPaint(
        painter: const _PitchMarkings(),
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: AppSpacing.md),
          child: Column(
            children: [
              for (final slots in lines)
                Padding(
                  padding: const EdgeInsets.symmetric(
                    horizontal: AppSpacing.sm,
                    vertical: AppSpacing.sm,
                  ),
                  child: _Line(slots: slots),
                ),
            ],
          ),
        ),
      ),
    ),
  );
}

/// Линия поля: карточки одного амплуа по центру, все в одну строку.
class _Line extends StatelessWidget {
  const _Line({required this.slots});

  final List<Widget Function(double width)> slots;

  @override
  Widget build(BuildContext context) => LayoutBuilder(
    builder: (context, constraints) {
      final width = slotWidthFor(constraints.maxWidth, slots.length);

      // Одним рядом одной высоты: двухстрочная фамилия или две строки
      // соперников у одной карточки не должны делать её выше соседних. Ряд
      // тянет все карточки до самой высокой (`IntrinsicHeight` + `stretch`).
      // `Wrap` тут не нужен: ширина считается так, что линия всегда в одну
      // строку (`slotWidthFor`).
      return IntrinsicHeight(
        child: _FillHeight(
          child: Row(
            mainAxisAlignment: MainAxisAlignment.center,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              for (final (index, slot) in slots.indexed) ...[
                if (index > 0) const SizedBox(width: AppSpacing.sm),
                slot(width),
              ],
            ],
          ),
        ),
      );
    },
  );
}

/// Разметка поля: штрафная у ворот, круг и линия по центру.
///
/// Рисованием, а не картинкой: §11 запрещает лишние зависимости ради того,
/// что решается двадцатью строками, а ассет пришлось бы держать под каждую
/// плотность экрана.
class _PitchMarkings extends CustomPainter {
  const _PitchMarkings();

  /// Толщина линии разметки: тоньше волоса не будет видно, толще — спорит с
  /// карточками.
  static const _lineWidth = 1.5;

  @override
  void paint(Canvas canvas, Size size) {
    final line = Paint()
      ..color = AppColors.pitchLine
      ..style = PaintingStyle.stroke
      ..strokeWidth = _lineWidth;

    // Штрафная площадь у ворот — сверху, потому что поле развёрнуто от своих
    // ворот к чужим: вратарь стоит первой линией.
    final penaltyWidth = size.width * 0.5;
    canvas.drawRect(
      Rect.fromLTWH(
        (size.width - penaltyWidth) / 2,
        0,
        penaltyWidth,
        size.height * 0.12,
      ),
      line,
    );
    // Центральная линия и круг — на середине поля, а не состава: середина
    // холста и середина схемы 2-5-5-3 не совпадают, и круг, привязанный к
    // линиям, ездил бы вместе с ними.
    final middle = size.height / 2;
    canvas
      ..drawLine(Offset(0, middle), Offset(size.width, middle), line)
      ..drawCircle(Offset(size.width / 2, middle), size.width * 0.14, line);
  }

  @override
  bool shouldRepaint(_PitchMarkings oldDelegate) => false;
}

/// Линия поля с подписью амплуа: экран СБОРА состава (`AssemblyField`).
///
/// На поле собранного состава подписей больше нет — там линии читаются
/// расположением на газоне (решение 2 kickoff этапа 5 недели 9), и линию рисует
/// приватный `_Line` выше. Здесь подпись остаётся: собираемый состав ещё не
/// схема, места на линиях пустые, и без подписи непонятно, кого на них искать.
class PositionRow extends StatelessWidget {
  /// Создаёт линию поля.
  const PositionRow({required this.position, required this.slots, super.key});

  /// Амплуа линии — её подпись.
  final PositionEnum position;

  /// Места линии: занятые карточками и свободные.
  final List<Widget> slots;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.symmetric(
      horizontal: AppSpacing.lg,
      vertical: AppSpacing.sm,
    ),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        PositionLabel(position: position),
        const SizedBox(height: AppSpacing.sm),
        LayoutBuilder(
          builder: (context, constraints) {
            // Рядами по столько карточек, сколько влезает, и каждый ряд —
            // одной высоты, как линия на поле (`_Line`): двухстрочная фамилия
            // не делает свою карточку выше соседних. `Wrap` так не умеет —
            // высоту строки он берёт у каждой карточки свою.
            final perRow = math.max(
              1,
              ((constraints.maxWidth + AppSpacing.sm) /
                      (AppSizes.squadSlot + AppSpacing.sm))
                  .floor(),
            );
            return Column(
              children: [
                for (var start = 0; start < slots.length; start += perRow) ...[
                  if (start > 0) const SizedBox(height: AppSpacing.sm),
                  IntrinsicHeight(
                    child: _FillHeight(
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          for (final (index, slot)
                              in slots.skip(start).take(perRow).indexed) ...[
                            if (index > 0) const SizedBox(width: AppSpacing.sm),
                            slot,
                          ],
                        ],
                      ),
                    ),
                  ),
                ],
              ],
            );
          },
        ),
      ],
    ),
  );
}

/// Скамейка в порядке автозамен.
class _BenchRow extends StatelessWidget {
  const _BenchRow({required this.players, required this.slotOf});

  final List<SquadPlayer> players;

  /// Как нарисовать карточку запасного: в режиме правки её можно тащить.
  final Widget Function(SquadPlayer player, {int? benchOrder, double width})
  slotOf;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.symmetric(
      horizontal: AppSpacing.lg,
      vertical: AppSpacing.sm,
    ),
    // Скамейка считает ширину тем же правилом, что и линии поля: четыре
    // карточки по 96 точек не встают в экран 360, и скамейка из четверых
    // рвалась бы на 3+1 — читаясь как две разные скамейки.
    child: LayoutBuilder(
      builder: (context, constraints) {
        final width = slotWidthFor(constraints.maxWidth, benchSize);

        // Два ряда одной ширины, а не колонка «подпись + карточка» в каждом
        // месте: «Жартылай қорғаушы» переносится на две строки, и при
        // подписи внутри колонки карточка этого места стояла бы ниже
        // соседних. В верхнем ряду подписи выравниваются по высоте самой
        // длинной, в нижнем карточки тянутся до самой высокой.
        //
        // Амплуа подписано над карточкой, как в FPL (`17.14.40.jpg`):
        // скамейка смешивает линии, и без подписи непонятно, кто из четверых
        // вратарь. На газоне подписей нет по обратной причине — там линии
        // читаются расположением (решение 2 kickoff этапа 5 недели 9).
        Widget row(List<Widget> cells) => Row(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            for (final (index, cell) in cells.indexed) ...[
              if (index > 0) const SizedBox(width: AppSpacing.sm),
              SizedBox(width: width, child: cell),
            ],
          ],
        );

        return Column(
          children: [
            if (players.isNotEmpty) ...[
              IntrinsicHeight(
                child: row([
                  for (final player in players)
                    // К низу: подпись прижата к своей карточке.
                    Align(
                      alignment: Alignment.bottomCenter,
                      child: PositionLabel(position: player.player.position),
                    ),
                  // У пустых мест подписи нет: амплуа места, на котором
                  // никого нет, — обещание, которого состав не давал.
                  for (var slot = players.length; slot < benchSize; slot++)
                    const SizedBox.shrink(),
                ]),
              ),
              const SizedBox(height: AppSpacing.xs),
            ],
            IntrinsicHeight(
              child: _FillHeight(
                child: row([
                  for (final (index, player) in players.indexed)
                    slotOf(player, benchOrder: index + 1, width: width),
                  // Скамейка добирается пустыми местами до четырёх:
                  // неполный состав виден как неполный, а не как скамейка из
                  // двух человек.
                  for (var slot = players.length; slot < benchSize; slot++)
                    SquadSlot(width: width),
                ]),
              ),
            ),
          ],
        );
      },
    ),
  );
}

/// Признак «карточка стоит в ряду, который тянет её по высоте».
///
/// Ряд растягивает карточки до самой высокой, и лишнюю высоту занимает полоса
/// с фамилией (`Expanded`). Вне такого ряда (сбор состава, холст шеринга)
/// высота не ограничена, и `Expanded` там бросил бы исключение — поэтому
/// признак едет вниз по дереву, а не проверяется ограничениями:
/// `LayoutBuilder` не поддерживает `IntrinsicHeight`, который и считает высоту
/// ряда.
class _FillHeight extends InheritedWidget {
  const _FillHeight({required super.child});

  static bool of(BuildContext context) =>
      context.dependOnInheritedWidgetOfExactType<_FillHeight>() != null;

  @override
  bool updateShouldNotify(_FillHeight oldWidget) => false;
}

/// Чем выделена карточка на поле.
enum SlotHighlight {
  /// Обычная.
  none,

  /// Выбрана тапом и ждёт второго игрока, с кем поменяться.
  selected,

  /// На неё сейчас тащат другого игрока.
  dropTarget,
}

/// Место на поле: игрок или пустой слот.
class SquadSlot extends StatelessWidget {
  /// Создаёт место; без [player] — пустое.
  const SquadSlot({
    this.player,
    this.opponents = const [],
    this.price,
    this.points,
    this.isCaptain = false,
    this.isViceCaptain = false,
    this.benchOrder,
    this.highlight = SlotHighlight.none,
    this.onTap,
    this.width = AppSizes.squadSlot,
    this.isRasterized = false,
    this.isCompact = false,
    super.key,
  });

  /// Игрок на этом месте; `null` — место свободно.
  final SquadPlayer? player;

  /// С кем играет клуб игрока в этом туре; пусто — строки соперника нет.
  ///
  /// Списком, а не одним соперником: в сдвоенном туре клуб играет дважды, и
  /// показать один из двух матчей значило бы соврать о туре (контракт этапа 1
  /// недели 10). Пустой список — и «матча нет», и «справочник ещё не доехал»:
  /// в обоих случаях подписывать нечем.
  final List<Opponent> opponents;

  /// Цена игрока в серии; `null` — карточка цену не показывает.
  ///
  /// Показывают её трансферы, где цена и есть предмет выбора (снимок
  /// `17.17.50.jpg`), а «Моя команда» — нет: там решают о расстановке и
  /// повязке, и пятнадцать чисел на газоне отвлекали бы от неё.
  final PlayerPrice? price;

  /// Очки игрока за тур; `null` — карточка показывает соперника, а не очки.
  final SlotPoints? points;

  /// На игроке повязка капитана.
  ///
  /// Признаком снаружи, а не флагом строки состава: в режиме правки повязка
  /// живёт в несохранённом составе, и `player.isCaptain` показывал бы ту,
  /// что лежит на сервере.
  final bool isCaptain;

  /// На игроке повязка вице-капитана.
  final bool isViceCaptain;

  /// Какой по счёту выйдет на замену (§4.1); `null` — игрок в старте.
  final int? benchOrder;

  /// Выделение карточки.
  final SlotHighlight highlight;

  /// Тап по карточке; `null` — правка недоступна, карточка не нажимается.
  final VoidCallback? onTap;

  /// Ширина карточки.
  ///
  /// Параметром, а не константой: на холсте шеринга линия из пяти защитников
  /// в 312 точек не помещается карточками по 96, и ширина там считается от
  /// холста (`squad_share_card.dart`). Способ показа при этом остаётся один и
  /// тот же — тот же виджет, а не вторая вёрстка того же состава.
  final double width;

  /// Карточка попадёт в снимок для шеринга, а не только на экран.
  ///
  /// Прокидывается в картинку формы: на web платформенный слой в растр не
  /// входит (`ClubKit.isRasterized`).
  final bool isRasterized;

  /// Карточка стоит на холсте фиксированной высоты, а не в прокручиваемом
  /// поле: фамилия ужимается в одну строку, отступы — в минимальные.
  ///
  /// Высота холста шеринга — 450 точек на четыре линии и рамку (`ShareCard`),
  /// и полноразмерная карточка в неё не входит. Способ показа при этом тот же:
  /// форма, фамилия, соперник — меняются только поля, число строк и доля,
  /// которую занимает футболка (`AppSizes.squadSlotKitRatioCompact`).
  final bool isCompact;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final player = this.player;
    final benchOrder = this.benchOrder;
    final radius = BorderRadius.circular(AppRadius.sm);
    final club = player?.club;
    // Заливка — цвет формы клуба, и он приходит непустым всегда: цепочку
    // «форма → фирменный цвет → нейтральный» разрешает бэкенд (§4.1, этап 4).
    // Свободное место клуба не имеет вовсе и остаётся на цвете темы.
    final kit = clubColor(context, club?.kitPrimaryColor);
    final trim = parseHexColor(club?.kitSecondaryColor);

    // `Material` + `InkWell`, а не `GestureDetector`, как во всех нажимаемых
    // местах приложения: отклик на касание, роль кнопки у скринридера и
    // системный звук нажатия приезжают вместе с ними, а голый жест не даёт
    // ничего из этого — и это главное касание экрана.
    // Одним узлом для скринридера: фамилия, амплуа, повязка и очередь замены
    // читаются вместе, а не четырьмя касаниями. Слияние стоит НАД `Material`
    // намеренно — под ним узел нажатия остаётся без подписи, и карточка
    // звучит пустой кнопкой (найдено тестом семантики этого этапа).
    return MergeSemantics(
      child: Material(
        color: player == null
            ? theme.colorScheme.surfaceContainerHighest
            : theme.colorScheme.surfaceContainer,
        borderRadius: radius,
        child: InkWell(
          onTap: onTap,
          borderRadius: radius,
          child: Container(
            width: width,
            // Свободное место в ряду с игроками тянется до их высоты
            // (`_FillHeight`), и подпись встаёт по центру, а не к верху.
            alignment: player == null && _FillHeight.of(context)
                ? Alignment.center
                : null,
            // Рамка рисуется ПОВЕРХ содержимого, а не под ним: карточка
            // залита непрозрачным цветом тех же габаритов, и фоновая рамка
            // оказалась бы под заливкой — то есть невидимой. Заодно она не
            // ужимает содержимое, как сделала бы рамка в `decoration`.
            foregroundDecoration: BoxDecoration(
              borderRadius: radius,
              border: switch (highlight) {
                SlotHighlight.none when player == null => Border.all(
                  color: theme.colorScheme.outlineVariant,
                ),
                SlotHighlight.none => null,
                SlotHighlight.selected ||
                SlotHighlight.dropTarget => Border.all(
                  color: theme.colorScheme.primary,
                  width: 2,
                ),
              },
            ),
            // Обрезка по тому же радиусу: заливка формы и полоса отделки
            // идут от края до края, и без неё углы были бы прямыми.
            child: ClipRRect(
              borderRadius: radius,
              child: player == null
                  ? Padding(
                      padding: const EdgeInsets.all(AppSpacing.sm),
                      child: Text(
                        l10n.fantasySlotEmpty,
                        textAlign: TextAlign.center,
                        // Без перекраски: `labelSmall` уже покрашен
                        // во вторичный цвет в типографике.
                        style: theme.textTheme.labelSmall,
                      ),
                    )
                  : _FilledSlot(
                      player: player,
                      opponents: opponents,
                      price: price,
                      points: points,
                      kit: kit,
                      trim: trim,
                      isCaptain: isCaptain,
                      isViceCaptain: isViceCaptain,
                      benchOrder: benchOrder,
                      isRasterized: isRasterized,
                      isCompact: isCompact,
                      width: width,
                    ),
            ),
          ),
        ),
      ),
    );
  }
}

/// Занятое место: форма клуба, фамилия на цвете формы, соперник и бейджи.
///
/// Раскладка идёт сверху вниз четырьмя полосами, как на снимке FPL
/// (`17.14.40.jpg`): футболка, фамилия, отделка, соперник. Фотографии игрока
/// на карточке НЕТ — форма встала на её место (решение 1 kickoff этапа 3
/// недели 10), и именно поэтому вторая строка текста поместилась в ту же
/// высоту: она заняла место, освободившееся от фото. Лицо игрока при этом не
/// потеряно — его показывает панель игрока, куда ведёт тап по карточке.
///
/// Повязка и номер замены стоят В УГЛАХ плитки с формой, поверх картинки, как
/// в FPL (`17.14.40.jpg`, требование с приёмки этапа 3 недели 10): повязка
/// справа сверху, очередь автозамены — слева, в противоположном углу. Строки
/// под отделкой, где они жили раньше, больше нет ни у одной карточки — и это
/// не только вид: она занимала около 48 точек высоты, из-за которых с холста
/// шеринга ушёл соперник.
///
/// Читаемость поверх произвольного клубного цвета держит сам бейдж, а не место
/// под ним: `Armband.onKit` обводит заливку контуром, иначе жёлтая повязка на
/// жёлтой форме «Кайрата» пропала бы — цвет повязки и есть фирменный цвет
/// приложения (`AppColors.accent`).
class _FilledSlot extends StatelessWidget {
  const _FilledSlot({
    required this.player,
    required this.opponents,
    required this.price,
    required this.points,
    required this.kit,
    required this.trim,
    required this.isCaptain,
    required this.isViceCaptain,
    required this.benchOrder,
    required this.isRasterized,
    required this.isCompact,
    required this.width,
  });

  final SquadPlayer player;
  final List<Opponent> opponents;
  final PlayerPrice? price;
  final SlotPoints? points;
  final Color kit;
  final Color? trim;
  final bool isCaptain;
  final bool isViceCaptain;
  final int? benchOrder;
  final bool isRasterized;
  final bool isCompact;
  final double width;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final benchOrder = this.benchOrder;

    // Амплуа звучит именно здесь: подписей линий на газоне больше нет
    // (решение 2 kickoff этапа 5 недели 9). Слияние узлов — на уровне
    // `SquadSlot`, поэтому фамилия, амплуа, соперник, повязка и очередь
    // замены читаются одним касанием, а не пятью.
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        // Цена — над футболкой, как в FPL (`17.17.50.jpg`): на трансферах по
        // ней принимают решение, и стоять она обязана там, куда падает взгляд
        // первым, — до фамилии, а не под ней.
        //
        // Цифра глазам, подпись — скринридеру: «4,5» вслух не значит ничего.
        if (price case final price?)
          Container(
            width: double.infinity,
            color: theme.colorScheme.surfaceContainerHighest,
            padding: const EdgeInsets.symmetric(horizontal: AppSpacing.xs),
            // Без перекраски: `labelSmall` уже покрашен во вторичный цвет в
            // типографике.
            child: PlayerPriceLabel(
              price: price.price,
              style: theme.textTheme.labelSmall,
            ),
          ),
        Stack(
          children: [
            ClubKit(
              // Клуб замороженный, серии: карточка красится формой того клуба,
              // за который игрок заявлен в этом составе, а не текущего из
              // справочника (`SquadPlayer.club`).
              imageUrl: player.club?.kitImageUrl ?? '',
              color: kit,
              // От ширины карточки, а не числом: на холсте шеринга место
              // считается от холста и бывает уже 96 (пятеро защитников в
              // 312 точек), и фиксированная футболка вылезла бы за карточку.
              height:
                  width *
                  (isCompact
                      ? AppSizes.squadSlotKitRatioCompact
                      : AppSizes.squadSlotKitRatio),
              isRasterized: isRasterized,
            ),
            // Повязка и очередь замены показываются обе, а не одна вместо
            // другой: в несохранённом составе повязка может оказаться на
            // запасном (правка идёт до проверки схемы), и спрятать очередь
            // значило бы скрыть, каким по счёту он выйдет. Углы разные,
            // поэтому они не спорят за одно место.
            if (isCaptain || isViceCaptain)
              Positioned(
                top: AppSpacing.xs,
                right: AppSpacing.xs,
                child: isCaptain
                    ? const _CaptainArmband()
                    : const _ViceCaptainArmband(),
              ),
            if (benchOrder != null)
              Positioned(
                top: AppSpacing.xs,
                left: AppSpacing.xs,
                // Цифра на карточке, слово — скринридеру: «2» вслух не
                // говорит ничего, а очередь автозамен — правило, а не
                // украшение.
                child: Semantics(
                  label: l10n.fantasyBenchOrderSemantics(benchOrder),
                  child: ExcludeSemantics(
                    child: BenchOrderMark(order: benchOrder, onKit: true),
                  ),
                ),
              ),
          ],
        ),
        _NameBand(
          color: kit,
          isCompact: isCompact,
          fill: _FillHeight.of(context),
          child: Semantics(
            label: l10n.fantasySlotSemantics(
              player.player.lastName,
              player.player.position.label(l10n),
            ),
            child: ExcludeSemantics(
              child: _LastName(
                // Фамилия, а не полное имя: карточка узкая, а различает
                // игроков именно она (`PlayerShort.lastName`).
                name: player.player.lastName,
                isCompact: isCompact,
                // Цвет — от заливки, а не из темы: форма бывает и почти
                // чёрной, и белой (`readableOn`, тот же приём, что у
                // монограммы клуба).
                style: theme.textTheme.labelMedium?.copyWith(
                  color: readableOn(kit),
                ),
              ),
            ),
          ),
        ),
        // Полоса отделки: второй цвет формы. Он приходит отличным от первого
        // — бэкенд разводит их сам, — поэтому полоса видна всегда.
        Container(height: AppSizes.squadSlotTrim, color: trim ?? kit),
        // Соперник — под отделкой, на цвете темы, а не на заливке: это факт
        // тура, а не клуба, и на произвольном клубном цвете его пришлось бы
        // красить от фона, как фамилию. Пустого списка здесь не бывает по
        // недосмотру: и «матча в туре нет», и «справочник не доехал» — это
        // отсутствие строки, а не скобка без названия.
        //
        // На холсте шеринга строка ВЕРНУЛАСЬ, и это перемер этапа 4 недели 10,
        // а не смена вкуса. Три числа одного и того же теста: со строкой
        // бейджей под отделкой холст переполнялся на 48 точек (этап 3), после
        // переезда повязок в угол плитки — на 4,2, а с нулевыми вертикальными
        // полями компактной карточки не переполняется вовсе.
        //
        // СДВОЕННЫЙ тур — исключение, и тоже по замеру: второй соперник
        // переносится под первого и добавляет 28 точек, которых на холсте нет.
        // Холст тогда обходится без подписи — ровно как без справочника. Ужать
        // строку до одной, показав один матч из двух, нельзя: это было бы
        // враньё о туре, а не экономия места.
        if (points case final points?)
          _PointsBand(points: points)
        else if (opponents.isNotEmpty && !(isCompact && opponents.length > 1))
          Padding(
            padding: EdgeInsets.symmetric(
              horizontal: AppSpacing.xs,
              vertical: isCompact ? 0 : AppSpacing.xs,
            ),
            // `Wrap`, а не `Text`: в сдвоенном туре соперников двое, и второй
            // переносится под первого сам — на 96 точках два матча в строку
            // не встают.
            child: Wrap(
              alignment: WrapAlignment.center,
              spacing: AppSpacing.xs,
              children: [
                for (final opponent in opponents)
                  OpponentLabel(
                    opponent: opponent,
                    isTight: true,
                    // Без перекраски: `labelSmall` уже покрашен во вторичный
                    // цвет в типографике.
                    style: theme.textTheme.labelSmall,
                  ),
              ],
            ),
          ),
      ],
    );
  }
}

/// Очки игрока под отделкой — на месте строки соперника.
///
/// Автозамена — стрелкой рядом с числом, а не перестановкой карточек: состав
/// стоит, как был заморожен на дедлайне (решение kickoff этапа 6a), и сумма
/// чисел зачёта сходится с итогом тура без пересчёта на клиенте. Угол плитки
/// для метки не годится — у запасного там уже номер очереди замены.
class _PointsBand extends StatelessWidget {
  const _PointsBand({required this.points});

  final SlotPoints points;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final value = points.value;
    // Приглушение — тем же вторичным цветом, что и строка не попавшего в
    // зачёт в списке расшифровки (`PlayerPointsTile`).
    final color = points.isDimmed ? theme.colorScheme.onSurfaceVariant : null;
    final note = switch (points.subRole) {
      SubRole.cameOn => l10n.pointsCameOn,
      SubRole.wentOff => l10n.pointsWentOff,
      null => points.isDimmed ? l10n.pointsNotCounted : null,
    };

    return Semantics(
      label: [
        if (value == null)
          l10n.pointsNotCountedYet
        else
          l10n.fantasySlotPointsSemantics(value),
        ?note,
      ].join(', '),
      child: ExcludeSemantics(
        child: Padding(
          padding: const EdgeInsets.symmetric(
            horizontal: AppSpacing.xs,
            vertical: AppSpacing.xs,
          ),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              if (points.subRole case final role?)
                Icon(
                  role == SubRole.cameOn
                      ? Icons.arrow_upward
                      : Icons.arrow_downward,
                  size: AppSizes.squadSlotPointsIcon,
                  color: role == SubRole.cameOn
                      ? theme.colorScheme.primary
                      : theme.colorScheme.error,
                ),
              Text(
                value == null
                    ? l10n.valueMissing
                    : plainPoints(value, l10n.localeName),
                style: theme.textTheme.labelLarge?.copyWith(color: color),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Полоса с фамилией на цвете формы.
///
/// В ряду, который тянет карточки по высоте, занимает всю лишнюю высоту и
/// ставит фамилию по центру: карточка с короткой фамилией не заканчивается
/// пустотой снизу, а низ полосы остаётся на одной линии с соседними.
class _NameBand extends StatelessWidget {
  const _NameBand({
    required this.color,
    required this.isCompact,
    required this.fill,
    required this.child,
  });

  final Color color;
  final bool isCompact;
  final bool fill;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    final band = Container(
      width: double.infinity,
      color: color,
      alignment: fill ? Alignment.center : null,
      padding: EdgeInsets.symmetric(
        horizontal: AppSpacing.xs,
        vertical: isCompact ? AppSpacing.xs : AppSpacing.sm,
      ),
      child: child,
    );

    return fill ? Expanded(child: band) : band;
  }
}

/// Фамилия на карточке: слово не рвётся посреди слова.
///
/// Фамилия из одного слова — одна строка, которая при нехватке места
/// ужимается (`FittedBox`), а не переносится по буквам («Мухаметханов»).
/// Фамилия из нескольких слов («Килама Килама») переносится по пробелу в две
/// строки; на компактной карточке (холст шеринга) места на две строки нет, и
/// она тоже ужимается в одну.
class _LastName extends StatelessWidget {
  const _LastName({
    required this.name,
    required this.isCompact,
    required this.style,
  });

  final String name;
  final bool isCompact;
  final TextStyle? style;

  @override
  Widget build(BuildContext context) {
    final wraps = !isCompact && name.trim().contains(' ');
    if (wraps) {
      return Text(
        name,
        textAlign: TextAlign.center,
        maxLines: 2,
        overflow: TextOverflow.ellipsis,
        style: style,
      );
    }

    return FittedBox(
      fit: BoxFit.scaleDown,
      child: Text(
        name,
        textAlign: TextAlign.center,
        maxLines: 1,
        softWrap: false,
        style: style,
      ),
    );
  }
}

/// Повязка капитана — та же, что в расшифровке очков.
class _CaptainArmband extends StatelessWidget {
  const _CaptainArmband();

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    return Armband(
      short: l10n.fantasyCaptainShort,
      full: l10n.fantasyCaptain,
      onKit: true,
    );
  }
}

/// Повязка вице-капитана.
class _ViceCaptainArmband extends StatelessWidget {
  const _ViceCaptainArmband();

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    return Armband(
      short: l10n.fantasyViceCaptainShort,
      full: l10n.fantasyViceCaptain,
      onKit: true,
    );
  }
}
