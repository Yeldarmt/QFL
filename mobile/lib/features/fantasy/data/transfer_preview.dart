import 'package:flutter/foundation.dart';
import 'package:qfl/api/export.dart';

/// Во сколько очков обходится трансфер сверх бесплатных (§4.1).
///
/// Повторяет `backend/apps/fantasy/transfers.py:41` (`TRANSFER_PENALTY`).
/// Дубль осознанный и разрешённый §11 «для UX»: цену человек обязан видеть ДО
/// подтверждения, а сервер называет её только в ответе на `PUT`, то есть уже
/// после. Источник истины при этом не переезжает: `SquadUpdated.transfers`
/// приходит с сервера, и разойдись числа — увидит их пользователь, а не мы,
/// поэтому равенство формул проверяется тестом по контракту
/// (`test_fantasy_my_team_api.py::test_transfer_baseline_lets_the_client…`).
const int transferPenalty = 4;

/// Что будет стоить правка состава, если сохранить её сейчас.
///
/// Считается по двум полям «Моей команды»: `freeTransfers` — бесплатные **на
/// входе** в тур, `transferBaseline` — набор, против которого движок считает
/// дифф. Оба не двигаются правками самого тура, поэтому предпросмотр не зависит
/// от того, в каком порядке человек менял игроков, — ровно как и расчёт на
/// сервере (`free_transfers_for`).
@immutable
class TransferPreview {
  /// Создаёт предпросмотр.
  const TransferPreview({
    required this.transfers,
    required this.cost,
    required this.freeLeft,
  });

  /// Предпросмотр для набора [squad]; `null` — считать нечего.
  ///
  /// Нечего — это когда открытого тура нет (`baseline` и `free` пусты) или
  /// прайс-лист ещё не подсказал состав. Ноль вместо `null` обещал бы, что
  /// правка бесплатна.
  static TransferPreview? of({
    required Set<int> squad,
    required List<int>? baseline,
    required int? free,
    required bool isWildcard,
  }) {
    if (baseline == null || free == null) return null;
    // Сбор команды — не пятнадцать трансферов: сравнивать не с чем, и движок
    // на пустом прошлом составе трансферов не пишет вовсе
    // (`transfers.record_transfers`).
    if (baseline.isEmpty) {
      return TransferPreview(transfers: 0, cost: 0, freeLeft: free);
    }

    final made = squad.difference(baseline.toSet()).length;
    return TransferPreview(
      transfers: made,
      // Wildcard отменяет штраф и не тратит накопленные бесплатные
      // (`price_transfers`): тур с ним стоит ноль при любом числе замен.
      cost: isWildcard ? 0 : transferPenalty * (made - free).clamp(0, made),
      freeLeft: isWildcard ? free : (free - made).clamp(0, free),
    );
  }

  /// Сколько трансферов насчитает движок.
  final int transfers;

  /// Во сколько очков они обойдутся.
  final int cost;

  /// Сколько бесплатных останется после сохранения.
  final int freeLeft;

  /// Правка бесплатна.
  bool get isFree => cost == 0;

  @override
  bool operator ==(Object other) =>
      other is TransferPreview &&
      other.transfers == transfers &&
      other.cost == cost &&
      other.freeLeft == freeLeft;

  @override
  int get hashCode => Object.hash(transfers, cost, freeLeft);

  @override
  String toString() =>
      'TransferPreview(transfers: $transfers, cost: $cost, '
      'freeLeft: $freeLeft)';
}

/// Фишка тура, отменяющая штраф за трансферы (§4.1).
bool isWildcard(ChipEnum? chip) => chip == ChipEnum.wildcard;
