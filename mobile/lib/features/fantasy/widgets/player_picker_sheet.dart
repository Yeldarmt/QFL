import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/football/points_format.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/money/money.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/club_logo.dart';
import 'package:qfl/core/widgets/data_age_banner.dart';
import 'package:qfl/core/widgets/fact_row.dart';
import 'package:qfl/core/widgets/load_failure_view.dart';
import 'package:qfl/core/widgets/notice_card.dart';
import 'package:qfl/core/widgets/scrollable_status.dart';
import 'package:qfl/core/widgets/section_title.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/features/catalog/catalog_providers.dart';
import 'package:qfl/features/catalog/widgets/season_stats_table.dart';
import 'package:qfl/features/fantasy/data/pick_refusal_label.dart';
import 'package:qfl/features/fantasy/data/price_catalog.dart';
import 'package:qfl/features/fantasy/data/price_list_repository.dart';
import 'package:qfl/features/fantasy/price_list_providers.dart';
import 'package:qfl/features/fantasy/widgets/form_sparkline.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Открывает прайс-лист линии [position] и ждёт выбора (§6.3).
///
/// Единственный вход в выбор игрока — место на поле (решение kickoff этапа 5),
/// поэтому амплуа задаёт вызывающий и менять его нельзя: место в составе
/// принадлежит линии, и защитник, заменённый полузащитником, ломает схему §4.1.
///
/// [refuse] отвечает, почему игрока нельзя взять, — правило считается моделью
/// состава (`refuseToPick`), а лист только рисует ответ. Снимком на момент
/// открытия: выбор закрывает лист, то есть пересчитывать отказы по ходу
/// нечему.
///
/// [affordable] — остаток бюджета: по нему работает фильтр «по карману».
/// `null` — бюджет неизвестен (серия не загружена), и фильтра нет.
Future<void> showPlayerPicker(
  BuildContext context, {
  required PositionEnum position,
  required PickRefusal? Function(PlayerPrice) refuse,
  required void Function(PlayerPrice) onPick,
  Money? affordable,
  String? replacing,
  VoidCallback? onRemove,
}) => showModalBottomSheet<void>(
  context: context,
  isScrollControlled: true,
  useSafeArea: true,
  builder: (context) => _PlayerPicker(
    position: position,
    refuse: refuse,
    onPick: onPick,
    affordable: affordable,
    replacing: replacing,
    onRemove: onRemove,
  ),
);

class _PlayerPicker extends ConsumerStatefulWidget {
  const _PlayerPicker({
    required this.position,
    required this.refuse,
    required this.onPick,
    this.affordable,
    this.replacing,
    this.onRemove,
  });

  final PositionEnum position;
  final PickRefusal? Function(PlayerPrice) refuse;
  final void Function(PlayerPrice) onPick;
  final Money? affordable;
  final String? replacing;
  final VoidCallback? onRemove;

  @override
  ConsumerState<_PlayerPicker> createState() => _PlayerPickerState();
}

class _PlayerPickerState extends ConsumerState<_PlayerPicker> {
  late PriceFilter _filter = PriceFilter(position: widget.position);

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final prices = ref.watch(pricesProvider(_filter));

    return DraggableScrollableSheet(
      // Лист занимает почти весь экран: выбор игрока — это листание длинного
      // списка, а не подтверждение в две строки.
      expand: false,
      initialChildSize: 0.9,
      maxChildSize: 0.95,
      builder: (context, controller) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          _Header(
            title: widget.replacing == null
                ? l10n.fantasyPickTitle
                : l10n.fantasyPickReplaceTitle(widget.replacing!),
            subtitle: widget.position.label(l10n),
            onRemove: widget.onRemove,
          ),
          _Filters(
            filter: _filter,
            affordable: widget.affordable,
            onChanged: (filter) => setState(() => _filter = filter),
          ),
          if (prices.value?.isStale ?? false)
            DataAgeBanner(fetchedAt: prices.value!.fetchedAt),
          // Пустой статус готовности значит «сведений нет», а не «здоров», и
          // сказать об этом обязана витрина: молчание, прочитанное как
          // здоровье, стоит пользователю очков тура. Одной плашкой на список,
          // а не прочерком в каждой строке (решение kickoff этапа 6 недели 8)
          // — причина у всех строк одна, и двадцать два прочерка читались бы
          // шумом вместо предупреждения.
          if (ref.watch(fantasySeriesProvider).value?.value.injuriesSupported ==
              false)
            NoticeCard(
              margin: const EdgeInsets.fromLTRB(
                AppSpacing.lg,
                0,
                AppSpacing.lg,
                AppSpacing.sm,
              ),
              child: Row(
                spacing: AppSpacing.sm,
                children: [
                  const Icon(Icons.help_outline),
                  Expanded(child: Text(l10n.fantasyPickInjuriesUnknown)),
                ],
              ),
            ),
          Expanded(
            child: switch (prices) {
              AsyncData(:final value) when value.value.isEmpty =>
                ScrollableStatus(
                  // Контроллер листа отдаётся и пустому состоянию: без него
                  // лист перестаёт закрываться потягиванием вниз ровно тогда,
                  // когда в нём ничего нет.
                  controller: controller,
                  child: StatusView(
                    icon: Icons.search_off,
                    title: l10n.fantasyPickEmpty,
                  ),
                ),
              AsyncData(:final value) => ListView.builder(
                controller: controller,
                itemCount: value.value.length,
                itemBuilder: (context, index) {
                  final price = value.value[index];
                  return _PlayerRow(
                    // Ключ по игроку, а не по номеру строки: развёрнутая
                    // карточка живёт состоянием строки, и без ключа она
                    // осталась бы на позиции, а не на игроке. Сегодня это не
                    // видно — смена порядка гонит список через `AsyncLoading`
                    // и сбрасывает разворот у всех сразу, — но ровно этим
                    // молчанием и опасно: переход на обновление без
                    // промежуточного лоадера превратил бы строку в «раскрылась
                    // не та карточка».
                    key: ValueKey(price.player.id),
                    price: price,
                    refusal: widget.refuse(price),
                    onPick: () {
                      Navigator.of(context).pop();
                      widget.onPick(price);
                    },
                  );
                },
              ),
              AsyncError(:final error) => LoadFailureView(
                error: error,
                onRetry: () => ref.invalidate(pricesProvider(_filter)),
              ),
              _ => const Center(child: CircularProgressIndicator()),
            },
          ),
        ],
      ),
    );
  }
}

/// Шапка листа: зачем он открыт и как из него выйти.
class _Header extends StatelessWidget {
  const _Header({required this.title, required this.subtitle, this.onRemove});

  final String title;
  final String subtitle;
  final VoidCallback? onRemove;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return Padding(
      padding: const EdgeInsets.fromLTRB(
        AppSpacing.lg,
        AppSpacing.md,
        AppSpacing.sm,
        0,
      ),
      child: Row(
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                // Заголовком листа его объявляет `Semantics`, а не размер
                // шрифта: скринридер иначе читает его обычной строкой и не
                // даёт перейти к нему жестом «следующий заголовок» — так же,
                // как в листе выбора языка.
                Semantics(
                  header: true,
                  child: Text(title, style: theme.textTheme.titleMedium),
                ),
                Text(
                  subtitle,
                  style: theme.textTheme.labelMedium?.copyWith(
                    color: theme.colorScheme.onSurfaceVariant,
                  ),
                ),
              ],
            ),
          ),
          if (onRemove case final onRemove?)
            TextButton(
              onPressed: () {
                Navigator.of(context).pop();
                onRemove();
              },
              child: Text(l10n.fantasyPickRemove),
            ),
          IconButton(
            onPressed: Navigator.of(context).pop,
            tooltip: l10n.fantasyCancelSelection,
            icon: const Icon(Icons.close),
          ),
        ],
      ),
    );
  }
}

/// Фильтры и порядок прайс-листа — все три уезжают на бэкенд.
class _Filters extends ConsumerWidget {
  const _Filters({
    required this.filter,
    required this.onChanged,
    this.affordable,
  });

  final PriceFilter filter;
  final ValueChanged<PriceFilter> onChanged;
  final Money? affordable;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppL10n.of(context);
    // Клубы берутся из общего справочника приложения, а не собираются из
    // прайс-листа: порядок в нём задан бэкендом по языку интерфейса, а
    // отсортировать названия на казахском средствами Dart нельзя.
    final clubs = ref.watch(teamsProvider).value?.value ?? const <Team>[];

    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      padding: const EdgeInsets.symmetric(
        horizontal: AppSpacing.lg,
        vertical: AppSpacing.sm,
      ),
      child: Row(
        spacing: AppSpacing.sm,
        children: [
          _ClubFilter(
            clubs: clubs,
            selected: filter.clubId,
            onChanged: (clubId) => onChanged(
              clubId == null
                  ? filter.copyWith(resetClub: true)
                  : filter.copyWith(clubId: clubId),
            ),
          ),
          _SortFilter(
            sort: filter.sort,
            onChanged: (sort) => onChanged(filter.copyWith(sort: sort)),
          ),
          if (affordable case final affordable?)
            FilterChip(
              label: Text(l10n.fantasyFilterAffordable),
              selected: filter.maxPrice != null,
              onSelected: (selected) => onChanged(
                selected
                    ? filter.copyWith(maxPrice: affordable)
                    : filter.copyWith(resetMaxPrice: true),
              ),
            ),
        ],
      ),
    );
  }
}

/// Выбор клуба: все или один.
class _ClubFilter extends StatelessWidget {
  const _ClubFilter({
    required this.clubs,
    required this.selected,
    required this.onChanged,
  });

  final List<Team> clubs;
  final int? selected;
  final ValueChanged<int?> onChanged;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final club = clubs.where((team) => team.id == selected).firstOrNull;

    return MenuAnchor(
      menuChildren: [
        MenuItemButton(
          onPressed: () => onChanged(null),
          child: Text(l10n.fantasyFilterClubAll),
        ),
        for (final team in clubs)
          MenuItemButton(
            onPressed: () => onChanged(team.id),
            child: Text(team.name),
          ),
      ],
      builder: (context, controller, child) => FilterChip(
        label: Text(club?.name ?? l10n.fantasyFilterClubAll),
        selected: selected != null,
        avatar: const Icon(Icons.expand_more),
        onSelected: (_) =>
            controller.isOpen ? controller.close() : controller.open(),
      ),
    );
  }
}

/// Выбор порядка: по цене в обе стороны или по фамилии.
class _SortFilter extends StatelessWidget {
  const _SortFilter({required this.sort, required this.onChanged});

  /// Порядки, которые шит предлагает.
  ///
  /// Все, что знает контракт: каждое поле, по которому здесь сортируют, в
  /// строке видно — иначе список перестраивался бы без видимой пользователю
  /// причины. Порядок пунктов меню — парами «больше сверху / меньше сверху»,
  /// от денег к игре: цену человек держит в голове всегда, остальным
  /// пользуется, когда выбирает между двумя по карману.
  static const List<Sort> _offered = [
    Sort.minusPrice,
    Sort.price,
    Sort.minusPoints,
    Sort.points,
    Sort.minusForm,
    Sort.form,
    Sort.minusOwnership,
    Sort.ownership,
    Sort.name,
  ];

  final Sort sort;
  final ValueChanged<Sort> onChanged;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    String label(Sort sort) => switch (sort) {
      Sort.minusPrice => l10n.fantasySortPriceDesc,
      Sort.price => l10n.fantasySortPriceAsc,
      Sort.minusPoints => l10n.fantasySortPointsDesc,
      Sort.points => l10n.fantasySortPointsAsc,
      Sort.minusForm => l10n.fantasySortFormDesc,
      Sort.form => l10n.fantasySortFormAsc,
      Sort.minusOwnership => l10n.fantasySortOwnershipDesc,
      Sort.ownership => l10n.fantasySortOwnershipAsc,
      Sort.name => l10n.fantasySortName,
      Sort.$unknown => l10n.unknownCode,
    };

    return MenuAnchor(
      menuChildren: [
        for (final option in _offered)
          MenuItemButton(
            onPressed: () => onChanged(option),
            child: Text(label(option)),
          ),
      ],
      // Порядок задан всегда, поэтому «выбрано» здесь не про фильтрацию:
      // подсвечивать нечего, чип только открывает меню.
      builder: (context, controller, child) => FilterChip(
        label: Text(label(sort)),
        avatar: const Icon(Icons.swap_vert),
        onSelected: (_) =>
            controller.isOpen ? controller.close() : controller.open(),
      ),
    );
  }
}

/// Строка прайс-листа: кого можно взять, за сколько, в какой он форме и
/// почему нельзя.
///
/// Тап по строке берёт игрока, разворот — по отдельной кнопке (решение kickoff
/// этапа 6 недели 8). Наоборот было бы дороже там, где дороже всего: состав
/// собирается пятнадцатью выборами подряд, и лишний жест на каждом стоит
/// больше, чем экономит на редком заглядывании в статистику.
class _PlayerRow extends StatefulWidget {
  const _PlayerRow({
    required this.price,
    required this.refusal,
    required this.onPick,
    super.key,
  });

  final PlayerPrice price;
  final PickRefusal? refusal;
  final VoidCallback onPick;

  @override
  State<_PlayerRow> createState() => _PlayerRowState();
}

class _PlayerRowState extends State<_PlayerRow> {
  bool _expanded = false;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final price = widget.price;
    final club = price.club;
    final refusal = widget.refusal;
    final missesRound = price.availability?.status.missesRound ?? false;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // Нажатие висит на `InkWell` вокруг строки, а не на `ListTile.onTap`:
        // показателей в строке стало больше, чем помещается в подзаголовок
        // плитки (она считает высоту по трём строкам текста и обрезает
        // остальное), и они вынесены под неё. Разворот в область нажатия не
        // входит — иначе чтение статистики заканчивалось бы покупкой.
        InkWell(
          onTap: refusal == null ? widget.onPick : null,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              ListTile(
                // Недоступный игрок остаётся в списке недоступным, а не
                // исчезает из него: по цене того, кого не потянуть, человек
                // понимает, кого надо продать. `enabled` здесь только про вид
                // и про скринридер — нажатие уже снято выше.
                enabled: refusal == null,
                isThreeLine: missesRound,
                // `ClubLogo`, а не голая монограмма: логотип приходит
                // ссылкой в `PlayerPrice.club`, и рубильник §5.2 знает
                // только он. Монограмму он показывает сам — выключенным
                // флагом, пустой ссылкой и не загрузившейся картинкой.
                leading: ClubLogo(
                  name: club?.name ?? price.player.lastName,
                  logoUrl: club?.logoUrl ?? '',
                  colorHex: club?.primaryColor,
                  size: AppSizes.clubLogoRow,
                ),
                title: Text(price.player.name),
                subtitle: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      refusal == null ? club?.name ?? '' : refusal.label(l10n),
                      style: refusal == null
                          ? null
                          : theme.textTheme.bodySmall?.copyWith(
                              color: theme.colorScheme.error,
                            ),
                    ),
                    if (missesRound) const _MissesRound(),
                  ],
                ),
                // Цена и шеврон стоят рядом, а не друг под другом: плитка
                // отводит хвосту высоту своих строк, и кнопка под ценой в неё
                // не помещается (переполнение на 12 пикселей).
                trailing: Row(
                  mainAxisSize: MainAxisSize.min,
                  spacing: AppSpacing.xs,
                  children: [
                    Text(
                      Money.parse(price.price).format(l10n.localeName),
                      style: theme.textTheme.titleSmall,
                    ),
                    IconButton(
                      // Разворот остаётся живым и у недоступного игрока:
                      // «почему нельзя» и «стоит ли продавать своего ради
                      // него» — вопросы, на которые отвечает как раз карточка.
                      onPressed: () => setState(() => _expanded = !_expanded),
                      tooltip: _expanded
                          ? l10n.fantasyPickCollapse
                          : l10n.fantasyPickExpand,
                      icon: Icon(
                        _expanded ? Icons.expand_less : Icons.expand_more,
                      ),
                    ),
                  ],
                ),
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(
                  AppSpacing.lg,
                  0,
                  AppSpacing.lg,
                  AppSpacing.xs,
                ),
                child: _Metrics(price: price),
              ),
            ],
          ),
        ),
        if (_expanded) _PlayerCard(price: price),
      ],
    );
  }
}

/// Пометка «пропускает тур» — до выбора, а не после сохранения состава.
///
/// Только дисквалификация (`missesRound`): она означает пропуск наверняка.
/// Травма и «под вопросом» — сведения о риске, и показывать их тем же знаком
/// значило бы отговаривать от игрока, который выйдет в основе; их человек
/// читает в развороте вместе с источником сведений.
class _MissesRound extends StatelessWidget {
  const _MissesRound();

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return Row(
      spacing: AppSpacing.xs,
      children: [
        Icon(
          Icons.block,
          size: AppSizes.rowMarkIcon,
          color: theme.colorScheme.error,
        ),
        // Подпись переносится, а не обрезается: на ширине телефона строка
        // «Турды өткізеді» вместе со знаком не влезает в подзаголовок рядом с
        // ценой и шевроном (переполнение на 41 пиксель), а пометка про
        // пропущенный тур — последнее, что стоит прятать за многоточием.
        Expanded(
          child: Text(
            l10n.fantasyPickMissesRound,
            style: theme.textTheme.bodySmall?.copyWith(
              color: theme.colorScheme.error,
            ),
          ),
        ),
      ],
    );
  }
}

/// Очки, форма и владение в строке списка.
/// Показатели строки: очки за тур, форма и доля владения.
///
/// Иконка со значением, без словесной подписи — решение заказчика от
/// 2026-09-17, принятое просмотром обоих видов на телефоне. Со подписями
/// строка выходила вдвое выше, и на экран помещалось 4,5 игрока вместо 5,5:
/// три казахские подписи в строку телефона не встают («Таңдау үлесі» вдвое
/// длиннее «Ұпай»), и значения уезжали на вторую строку под каждым числом.
/// Подпись при этом не потеряна — её несёт `Semantics` (см. `_Metric`).
///
/// Под плиткой, а не в её подзаголовке: там на показатели остаётся 159
/// пикселей из 411 (логотип слева, цена с шевроном справа), и три значения в
/// них не помещаются — тест ширины телефона поймал переполнение на 42 пикселя.
class _Metrics extends StatelessWidget {
  const _Metrics({required this.price});

  final PlayerPrice price;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final locale = l10n.localeName;
    final points = price.points;
    final form = price.formAverage;
    final ownership = price.ownership;

    return Row(
      spacing: AppSpacing.lg,
      children: [
        // Прочерк, а не ноль: «не выходил на поле» и «сыграл и не заработал» —
        // разные утверждения, и контракт различает их намеренно.
        _Metric(
          icon: Icons.sports_score,
          label: l10n.fantasyPickPointsLabel,
          value: points == null
              ? l10n.valueMissing
              : plainPoints(points, locale),
        ),
        _Metric(
          icon: Icons.show_chart,
          label: l10n.fantasyPickFormLabel,
          value: form == null ? l10n.valueMissing : averagePoints(form, locale),
        ),
        _Metric(
          icon: Icons.groups_outlined,
          label: l10n.fantasyPickOwnershipLabel,
          value: ownership == null
              ? l10n.valueMissing
              : _ownershipShare(ownership, locale),
        ),
      ],
    );
  }
}

/// Показатель строки: иконка со значением.
///
/// Подпись уходит в `Semantics`, а не исчезает: без неё скринридер прочитал бы
/// «12,3 %», не сказав, чья это доля, — иконку он озвучить не может. Текстом на
/// экране подписи не стоят по решению заказчика о высоте строки (см.
/// `_Metrics`), и берутся они по-прежнему из ARB, а не склеиваются здесь.
class _Metric extends StatelessWidget {
  const _Metric({
    required this.icon,
    required this.label,
    required this.value,
  });

  final IconData icon;
  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Semantics(
      label: label,
      value: value,
      excludeSemantics: true,
      child: Row(
        spacing: AppSpacing.xs,
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(
            icon,
            size: AppSizes.rowMarkIcon,
            color: theme.colorScheme.onSurfaceVariant,
          ),
          Text(value, style: theme.textTheme.labelMedium),
        ],
      ),
    );
  }
}

/// Доля владения: «12,3 %».
///
/// Через `decimalPercentPattern`, а не склейкой числа со знаком процента:
/// и сам знак, и пробел перед ним, и разделитель дробной части зависят от
/// языка, а склейка зашила бы русский вид во все три локали.
String _ownershipShare(double share, String locale) =>
    NumberFormat.decimalPercentPattern(
      locale: locale,
      decimalDigits: 1,
    ).format(share / 100);

/// Разворот строки: на чём стоит статус, форма по турам и статистика сезона.
class _PlayerCard extends StatelessWidget {
  const _PlayerCard({required this.price});

  final PlayerPrice price;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final availability = price.availability;
    final stats = price.seasonStats;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // Источник статуса едет пометкой рядом со значением: «отметил
        // администратор» и «сообщил источник» — утверждения разной надёжности,
        // и §4.3 требует показывать, на чём стоит то, что система говорит об
        // игроке. Заметки администратора здесь нет намеренно: она одноязычна и
        // в казахском интерфейсе приехала бы на языке ввода.
        if (availability != null)
          FactRow(
            label: l10n.fantasyPickAvailabilityLabel,
            value: availability.status.label(l10n),
            badge: availability.origin.label(l10n),
          ),
        SectionTitle(title: l10n.fantasyPickFormChart),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: AppSpacing.lg),
          // Рисунок озвучить нечем, поэтому у него подпись заголовка секции:
          // без неё скринридер доходит до пустого места посреди карточки.
          child: Semantics(
            label: l10n.fantasyPickFormChart,
            child: FormSparkline(points: price.form),
          ),
        ),
        if (stats == null)
          Padding(
            padding: const EdgeInsets.all(AppSpacing.lg),
            child: Text(l10n.fantasyPickNoStats),
          )
        else
          // Амплуа берётся из строки прайс-листа, а не из справочника игрока:
          // серия его замораживает, и набор показателей обязан совпасть с тем,
          // по которому считается состав.
          SeasonStatsTable(stats: stats, position: price.position),
        const SizedBox(height: AppSpacing.sm),
      ],
    );
  }
}
