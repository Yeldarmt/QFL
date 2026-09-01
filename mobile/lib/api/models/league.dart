// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'league_kind_enum.dart';
import 'team_short.dart';

part 'league.freezed.dart';
part 'league.g.dart';

/// Лига в списке «Мои лиги» (§6.3).
///
/// Имя приходит ТОЛЬКО у мини-лиги, и это не экономия полей. Подпись общей и клубной лиги —.
/// строка интерфейса, а строки интерфейса живут в ARB и переводятся (§3.1: казахский по.
/// умолчанию); отдай их сервер — в казахском интерфейсе появилось бы русское «Общая лига»,.
/// которое неоткуда перевести. Клиент собирает подпись сам: по `kind` — из локалей, по.
/// `club` — из названий клуба, которые в ответе уже на трёх языках.
///
/// Код приглашения виден каждому участнику, а не только владельцу: приглашать друзей в.
/// мини-лигу — то, ради чего она заведена (§2.1, главный механизм роста), и право звать.
/// только у создателя означало бы, что лига перестаёт расти, как только он закрыл экран.
@Freezed()
abstract class League with _$League {
  const factory League({
    required int id,
    required LeagueKindEnum kind,
    required String? name,
    required TeamShort? club,
    @JsonKey(name: 'invite_code')
    required String? inviteCode,
    @JsonKey(name: 'members_count')
    required int membersCount,

    /// Место команды в этой лиге по сумме очков за серию.
    @JsonKey(name: 'my_place')
    required int myPlace,
  }) = _League;
  
  factory League.fromJson(Map<String, Object?> json) => _$LeagueFromJson(json);
}
