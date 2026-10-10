import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/time/league_time.dart';

/// Текущий момент.
///
/// Провайдером, а не прямым `DateTime.now()` в вызывающем: пауза повтора кода
/// на экране входа измеряется настенными часами, и без подмены её обратный
/// отсчёт нельзя проверить тестом — `tester.pump(Duration(seconds: 61))`
/// двигает таймеры теста, но не `DateTime.now()`, поэтому кнопка в тесте не
/// оживала бы никогда. Ждать минуту в тесте — не проверка, а её отсутствие.
///
/// Форматированию времени матчей это не нужно (там момент приходит из ответа
/// бэкенда), поэтому `LeagueTime` часы не спрашивает.
final clockProvider = Provider<DateTime Function()>((ref) => DateTime.now);

/// Часовой пояс лиги.
///
/// Приходит из `/config/.timezone`, в коде не зашит: лига может сменить его
/// без релиза приложения. Пока конфиг не доехал, показывается время
/// устройства — старт ждёт конфиг не дольше двух секунд (`StartupGate`), дальше
/// экраны живут без него (решение от 2026-08-29, потолок — этап 6c
/// QFL-closed-test).
final leagueTimeProvider = Provider<LeagueTime>(
  (ref) => LeagueTime.forZone(ref.watch(configProvider).value?.value.timezone),
);
