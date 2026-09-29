import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/money/money.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/data_age_banner.dart';
import 'package:qfl/core/widgets/load_failure_view.dart';
import 'package:qfl/core/widgets/notice_card.dart';
import 'package:qfl/core/widgets/scrollable_status.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/features/catalog/catalog_providers.dart';
import 'package:qfl/features/fantasy/data/price_catalog.dart';
import 'package:qfl/features/fantasy/data/price_list_repository.dart';
import 'package:qfl/features/fantasy/price_list_providers.dart';
import 'package:qfl/features/fantasy/widgets/price_filter_chips.dart';
import 'package:qfl/features/fantasy/widgets/price_list_row.dart';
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
                  return PriceListRow(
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
          ClubFilterChip(
            clubs: clubs,
            selected: filter.clubId,
            onChanged: (clubId) => onChanged(
              clubId == null
                  ? filter.copyWith(resetClub: true)
                  : filter.copyWith(clubId: clubId),
            ),
          ),
          SortFilterChip(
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
