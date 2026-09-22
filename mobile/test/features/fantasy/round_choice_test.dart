import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/features/fantasy/data/round_choice.dart';

/// Какой тур экран очков открывает первым.
///
/// Таблицей значений, без единого кадра: это правило показа, как `scaleFor`
/// у обратного отсчёта.
FantasyRoundShort _round(int number, DateTime deadline) =>
    FantasyRoundShort(
      id: number,
      round: number,
      deadlineAt: deadline,
      fixtures: const [],
    );

void main() {
  final now = DateTime.utc(2026, 9, 15, 12);

  group('roundToShow', () {
    test('открывается последний сыгранный, а не следующий по расписанию', () {
      // Именно это отличает экран очков от «Моей команды»: после дедлайна
      // текущим туром серии становится СЛЕДУЮЩИЙ, и открывать очки на нём
      // значило бы показывать пустую расшифровку тура, который ещё не играли.
      final rounds = [
        _round(25, DateTime.utc(2026, 9, 1, 12)),
        _round(26, DateTime.utc(2026, 9, 8)),
        _round(27, DateTime.utc(2026, 9, 22)),
      ];

      expect(roundToShow(rounds, now)!.round, 26);
    });

    test('порядок берётся из списка, а не из номеров туров', () {
      // В сезоне-2026 тур 23 играется между 28-м и 29-м, и бэкенд отдаёт
      // список по дедлайну (`series.rounds_of`). Сортировать его заново здесь
      // значило бы вернуть тот порядок, от которого бэкенд как раз ушёл.
      final rounds = [
        _round(28, DateTime.utc(2026, 9, 1, 12)),
        _round(23, DateTime.utc(2026, 9, 8)),
        _round(29, DateTime.utc(2026, 9, 22)),
      ];

      expect(roundToShow(rounds, now)!.round, 23);
    });

    test('пока не сыгран ни один тур, открывается первый по расписанию', () {
      final rounds = [
        _round(25, DateTime.utc(2026, 10, 1, 12)),
        _round(26, DateTime.utc(2026, 10, 8)),
      ];

      expect(roundToShow(rounds, now)!.round, 25);
    });

    test('в туре, чей дедлайн наступил ровно сейчас, очки уже считаются', () {
      final rounds = [
        _round(25, now),
        _round(26, DateTime.utc(2026, 10, 1, 12)),
      ];

      expect(roundToShow(rounds, now)!.round, 25);
    });

    test('серия без туров не открывает ничего', () {
      expect(roundToShow(const [], now), isNull);
    });
  });
}
