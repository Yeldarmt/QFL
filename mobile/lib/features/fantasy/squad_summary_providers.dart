import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/money/money.dart';
import 'package:qfl/features/fantasy/data/transfer_preview.dart';
import 'package:qfl/features/fantasy/my_team_providers.dart';
import 'package:qfl/features/fantasy/price_list_providers.dart';
import 'package:qfl/features/fantasy/squad_assembly_providers.dart';
import 'package:qfl/features/fantasy/squad_draft_providers.dart';

/// Что показывает шапка «Моей команды» с учётом несохранённого.
///
/// Шапка §8 держит бюджет и трансферы на виду **всегда**, и «всегда» включает
/// момент, когда человек только выбирает игрока: цифры обязаны меняться на
/// глазах, а не после сохранения. Оба ответа собираются здесь, а не в шапке:
/// они складываются из трёх источников (команда с сервера, черновик и
/// прайс-лист), и виджету такие склейки не место (§11).

/// Остаток бюджета с учётом несохранённых правок; `null` — считать не по чему.
///
/// `null` значит «прайс-лист или серия ещё не загружены», и тогда экран
/// показывает остаток, посчитанный сервером: он верен для сохранённого
/// состава, просто не знает про несохранённое.
final draftBudgetLeftProvider = Provider<Money?>((ref) {
  final budget = ref.watch(seriesBudgetProvider);
  if (budget == null) return null;

  // Сбор идёт — деньги считаются по выбранным: цены человек только что видел
  // в прайс-листе, и они лежат в самом наборе.
  final assembly = ref.watch(squadAssemblyProvider);
  if (assembly != null) return assembly.remaining(budget);

  final draft = ref.watch(squadDraftProvider);
  if (draft == null) return null;
  final spent = ref.watch(priceCatalogProvider).spentOn(draft.playerIds);
  return spent == null ? null : budget - spent;
});

/// Во что обойдётся правка, если сохранить её сейчас; `null` — считать нечего.
///
/// Считается только у собранного состава: пока состав собирается, трансферов
/// нет по определению — сравнивать не с чем, и движок на пустом прошлом
/// составе их не пишет (`transfers.record_transfers`).
final transferPreviewProvider = Provider<TransferPreview?>((ref) {
  final team = ref.watch(myTeamProvider).value;
  final draft = ref.watch(squadDraftProvider);
  if (team == null || draft == null) return null;

  return TransferPreview.of(
    squad: draft.playerIds,
    baseline: team.transferBaseline,
    free: team.freeTransfers,
    isWildcard: isWildcard(team.chip),
  );
});
