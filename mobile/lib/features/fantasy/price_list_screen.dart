import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/money/money.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/data_age_banner.dart';
import 'package:qfl/core/widgets/load_failure_view.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/features/catalog/catalog_providers.dart';
import 'package:qfl/features/fantasy/data/price_list_repository.dart';
import 'package:qfl/features/fantasy/my_team_providers.dart';
import 'package:qfl/features/fantasy/price_list_providers.dart';
import 'package:qfl/features/fantasy/widgets/price_filter_chips.dart';
import 'package:qfl/features/fantasy/widgets/price_list_row.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Амплуа, которые предлагает лист фильтров прайс-листа, в порядке линий
/// состава (§4.1) — тот же порядок, что на скамейке и в составе.
const List<PositionEnum> _positions = [
  PositionEnum.gk,
  PositionEnum.def,
  PositionEnum.mid,
  PositionEnum.fwd,
];

/// Потолок цены, когда бюджет серии ещё не загружен: временная граница
/// ползунка листа фильтров, не значение контракта.
const _fallbackMaxPrice = Money.fromTenths(1500);

/// Прайс-лист своим экраном: все амплуа без ограничения по линии состава
/// (неделя 12b, долг решений недель 11–12).
///
/// В отличие от `showPlayerPicker` — справочная витрина, не шаг сборки
/// состава: открывается сама по себе (с дома фэнтези и кнопкой экрана
/// трансферов), без действия «выбрать» и без бюджета/лимита клуба в
/// контексте (kickoff этапа 2 — решение пользователя, экран не привязан к
/// сборке состава).
class PriceListScreen extends StatelessWidget {
  /// Создаёт полноэкранный прайс-лист.
  const PriceListScreen({super.key});

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text(AppL10n.of(context).priceListTitle)),
    // Публичная справочная витрина, как и сетка FDR рядом (§4.5): бэкенд
    // (`PlayerPriceListView`) сам открыт всем, аккаунт экрану не нужен.
    body: const _Body(),
  );
}

class _Body extends ConsumerStatefulWidget {
  const _Body();

  @override
  ConsumerState<_Body> createState() => _BodyState();
}

class _BodyState extends ConsumerState<_Body> {
  PriceFilter _filter = wholePriceList;
  String _search = '';

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final prices = ref.watch(pricesProvider(_filter));

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(
            AppSpacing.lg,
            AppSpacing.sm,
            AppSpacing.lg,
            0,
          ),
          child: TextField(
            onChanged: (value) => setState(() => _search = value),
            decoration: InputDecoration(
              isDense: true,
              prefixIcon: const Icon(Icons.search),
              hintText: l10n.fantasyPriceListSearchHint,
              border: const OutlineInputBorder(),
            ),
          ),
        ),
        _FilterBar(
          filter: _filter,
          onChanged: (filter) => setState(() => _filter = filter),
        ),
        if (prices.value?.isStale ?? false)
          DataAgeBanner(fetchedAt: prices.value!.fetchedAt),
        Expanded(
          child: switch (prices) {
            AsyncData(:final value) => _PriceList(
              prices: value.value,
              search: _search,
            ),
            AsyncError(:final error) => LoadFailureView(
              error: error,
              onRetry: () => ref.invalidate(pricesProvider(_filter)),
            ),
            _ => const Center(child: CircularProgressIndicator()),
          },
        ),
      ],
    );
  }
}

/// Список строк, суженный именем — клиентской фильтрацией уже загруженного
/// прайс-листа.
///
/// Контракт `/api/v1/fantasy/players/` параметра поиска не даёт (только
/// `position/team/max_price/sort`, kickoff этапа 2, см. STAGES.md недели
/// 12b): клиентский поиск здесь не нарушает §11 — прецедент есть в самом
/// контракте, `PlayerPriceListView` сознательно отдаёт весь список без
/// пагинации и тем же приёмом фильтрует на клиенте справочник клубов.
class _PriceList extends StatelessWidget {
  const _PriceList({required this.prices, required this.search});

  final List<PlayerPrice> prices;
  final String search;

  @override
  Widget build(BuildContext context) {
    final query = search.trim().toLowerCase();
    final filtered = query.isEmpty
        ? prices
        : [
            for (final price in prices)
              if (price.player.name.toLowerCase().contains(query)) price,
          ];

    if (filtered.isEmpty) {
      return StatusView(
        icon: Icons.search_off,
        title: AppL10n.of(context).fantasyPickEmpty,
      );
    }

    return ListView.builder(
      itemCount: filtered.length,
      itemBuilder: (context, index) {
        final price = filtered[index];
        return _PriceListItem(key: ValueKey(price.player.id), price: price);
      },
    );
  }
}

/// Строка прайс-листа с ближайшими турами клуба — своим виджетом, а не
/// вызовом провайдера прямо в `itemBuilder`: так пересчёт календаря одного
/// игрока перестраивает только его строку, а не список целиком.
class _PriceListItem extends ConsumerWidget {
  const _PriceListItem({required this.price, super.key});

  final PlayerPrice price;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final calendar = ref.watch(
      playerCalendarProvider(
        PlayerCalendarKey(playerId: price.player.id, clubId: price.club?.id),
      ),
    );

    return PriceListRow(price: price, upcoming: calendar.fixtures);
  }
}

/// Строка чипов над списком: лист фильтров и порядок.
class _FilterBar extends StatelessWidget {
  const _FilterBar({required this.filter, required this.onChanged});

  final PriceFilter filter;
  final ValueChanged<PriceFilter> onChanged;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final hasActiveFilters =
        filter.position != null ||
        filter.clubId != null ||
        filter.maxPrice != null;

    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      padding: const EdgeInsets.symmetric(
        horizontal: AppSpacing.lg,
        vertical: AppSpacing.sm,
      ),
      child: Row(
        spacing: AppSpacing.sm,
        children: [
          FilterChip(
            avatar: const Icon(Icons.tune),
            label: Text(l10n.fantasyPriceListFilters),
            selected: hasActiveFilters,
            onSelected: (_) => showModalBottomSheet<void>(
              context: context,
              isScrollControlled: true,
              useSafeArea: true,
              builder: (context) =>
                  _FilterSheet(filter: filter, onChanged: onChanged),
            ),
          ),
          SortFilterChip(
            sort: filter.sort,
            onChanged: (sort) => onChanged(filter.copyWith(sort: sort)),
          ),
        ],
      ),
    );
  }
}

/// Лист фильтров: позиция, клуб и потолок цены (скриншот `08.18.13`) — те же
/// три параметра, что и у листа выбора игрока, плюс позиция, которую там
/// задаёт место на поле, а не пользователь.
class _FilterSheet extends ConsumerStatefulWidget {
  const _FilterSheet({required this.filter, required this.onChanged});

  final PriceFilter filter;
  final ValueChanged<PriceFilter> onChanged;

  @override
  ConsumerState<_FilterSheet> createState() => _FilterSheetState();
}

class _FilterSheetState extends ConsumerState<_FilterSheet> {
  late Money _ceiling;
  late double _maxPriceTenths;

  /// Фильтр, как его видит лист: родитель получает каждое изменение, но сам
  /// лист строится один раз, и строка клуба иначе показывала бы прежнее
  /// значение после выбора.
  late PriceFilter _filter;

  @override
  void initState() {
    super.initState();
    _filter = widget.filter;
    _ceiling = ref.read(seriesBudgetProvider) ?? _fallbackMaxPrice;
    _maxPriceTenths = (widget.filter.maxPrice ?? _ceiling).tenths.toDouble();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final filter = _filter;
    void onChanged(PriceFilter next) {
      setState(() => _filter = next);
      widget.onChanged(next);
    }

    final clubs = ref.watch(teamsProvider).value?.value ?? const <Team>[];
    final atCeiling = _maxPriceTenths >= _ceiling.tenths;

    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(
          AppSpacing.lg,
          AppSpacing.md,
          AppSpacing.sm,
          AppSpacing.lg,
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Semantics(
                    header: true,
                    child: Text(
                      l10n.fantasyPriceListFilters,
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                  ),
                ),
                TextButton(
                  onPressed: () {
                    // Сортировка — отдельный контрол вне этого листа (чип в
                    // `_FilterBar`), и «Тазалау» здесь про позицию/клуб/потолок
                    // цены (см. описание ключа в ARB): сбросить её тоже значило
                    // бы незаметно откатить выбор, который человек не трогал.
                    onChanged(PriceFilter(sort: filter.sort));
                    Navigator.of(context).pop();
                  },
                  child: Text(l10n.fantasyPriceListFiltersClear),
                ),
                IconButton(
                  onPressed: Navigator.of(context).pop,
                  tooltip: l10n.fantasyCancelSelection,
                  icon: const Icon(Icons.close),
                ),
              ],
            ),
            const SizedBox(height: AppSpacing.sm),
            Wrap(
              spacing: AppSpacing.sm,
              runSpacing: AppSpacing.xs,
              children: [
                ChoiceChip(
                  label: Text(l10n.fantasyFilterPositionAll),
                  selected: filter.position == null,
                  // Прямой конструктор, а не `copyWith`: у него нет
                  // `resetPosition` — позицию по договору задаёт место на
                  // поле (`showPlayerPicker`), а не пользователь, и заводить
                  // сброс в общем контракте ради одного нового экрана значило
                  // бы разрешить то, что документация класса запрещает.
                  onSelected: (_) => onChanged(
                    PriceFilter(
                      clubId: filter.clubId,
                      maxPrice: filter.maxPrice,
                      sort: filter.sort,
                    ),
                  ),
                ),
                for (final position in _positions)
                  ChoiceChip(
                    label: Text(position.label(l10n)),
                    selected: filter.position == position,
                    onSelected: (_) =>
                        onChanged(filter.copyWith(position: position)),
                  ),
              ],
            ),
            const SizedBox(height: AppSpacing.md),
            ClubFilterRow(
              clubs: clubs,
              selected: filter.clubId,
              onChanged: (clubId) => onChanged(
                clubId == null
                    ? filter.copyWith(resetClub: true)
                    : filter.copyWith(clubId: clubId),
              ),
            ),
            const SizedBox(height: AppSpacing.md),
            Text(
              atCeiling
                  ? l10n.fantasyPriceListMaxPriceUnlimited
                  : l10n.fantasyPriceListMaxPriceLabel(
                      Money.fromTenths(_maxPriceTenths.round()).format(
                        l10n.localeName,
                      ),
                    ),
            ),
            Slider(
              max: _ceiling.tenths.toDouble(),
              value: _maxPriceTenths > _ceiling.tenths.toDouble()
                  ? _ceiling.tenths.toDouble()
                  : _maxPriceTenths,
              // Значение фильтра меняется по отпусканию, а не на каждый пиксель
              // перетаскивания: иначе каждый кадр жеста уходил бы отдельным
              // запросом прайс-листа на бэкенд.
              onChanged: (value) => setState(() => _maxPriceTenths = value),
              onChangeEnd: (value) => onChanged(
                value >= _ceiling.tenths
                    ? filter.copyWith(resetMaxPrice: true)
                    : filter.copyWith(
                        maxPrice: Money.fromTenths(value.round()),
                      ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
