import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/time/league_time.dart';

/// Часовой пояс лиги.
///
/// Приходит из `/config/.timezone`, в коде не зашит: лига может сменить его
/// без релиза приложения. Пока конфиг не доехал, показывается время
/// устройства — старт экранами конфига не гейтится (решение от 2026-08-29).
final leagueTimeProvider = Provider<LeagueTime>(
  (ref) => LeagueTime.forZone(ref.watch(configProvider).value?.value.timezone),
);
