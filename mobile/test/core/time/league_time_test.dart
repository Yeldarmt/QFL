import 'package:flutter_test/flutter_test.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:qfl/core/time/league_time.dart';

void main() {
  // В приложении данные локалей подгружает flutter_localizations вместе с
  // Material-переводами; в тесте виджетов нет, поэтому инициализируем сами.
  setUpAll(initializeDateFormatting);

  // 14:00 по Алматы — момент, который бэкенд отдаёт как 09:00 UTC.
  final kickoff = DateTime.utc(2026, 3, 7, 9);

  group('время лиги', () {
    test('Asia/Almaty — это UTC+5 круглый год', () {
      // Казахстан с 1 марта 2024 года в одном поясе и часы не переводит,
      // поэтому фиксированное смещение верно и зимой, и летом.
      final leagueTime = LeagueTime.forZone('Asia/Almaty');

      expect(leagueTime.formatTime(kickoff, 'ru'), '14:00');
      expect(
        leagueTime.formatTime(DateTime.utc(2026, 7, 7, 9), 'ru'),
        '14:00',
      );
    });

    test('матч показывается по часам лиги, а не устройства', () {
      // Тот же момент времени: в поясе лиги 14:00, в UTC — 09:00. Пока
      // приложение не знает пояса, оно честно показывает время устройства.
      expect(LeagueTime.forZone('UTC').formatTime(kickoff, 'ru'), '09:00');
      expect(
        LeagueTime.forZone('Asia/Almaty').toLeagueZone(kickoff).hour,
        14,
      );
    });

    test('незнакомая зона не выдумывает смещение, а берёт часы устройства', () {
      // Лига может сменить пояс на тот, которого нет в таблице: показать
      // время устройства честнее, чем показать неверный час лиги.
      final deviceHour = kickoff.toLocal().hour;

      expect(
        LeagueTime.forZone('Europe/Berlin').toLeagueZone(kickoff).hour,
        deviceHour,
      );
      expect(LeagueTime.forZone(null).toLeagueZone(kickoff).hour, deviceHour);
    });

    test('день и время собирает локаль, а не склейка строк', () {
      // Порядок частей и название месяца различаются по языкам — поэтому
      // формат берётся из локали целиком.
      final leagueTime = LeagueTime.forZone('Asia/Almaty');

      final kk = leagueTime.formatDayAndTime(kickoff, 'kk');
      final en = leagueTime.formatDayAndTime(kickoff, 'en');

      expect(kk, contains('14:00'));
      expect(en, contains('14:00'));
      expect(kk, isNot(en));
    });

    test('только день и месяц — без часа матча', () {
      // Заголовок колонки тура сетки FDR (неделя 12b) несёт день, но не час:
      // в колонке несколько матчей сразу, и общее время сбило бы с толку.
      final leagueTime = LeagueTime.forZone('Asia/Almaty');

      final kk = leagueTime.formatDate(kickoff, 'kk');
      final en = leagueTime.formatDate(kickoff, 'en');

      expect(kk, isNot(contains(':')));
      expect(en, isNot(contains(':')));
      expect(kk, isNot(en));
    });
  });
}
