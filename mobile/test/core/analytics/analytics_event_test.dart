import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/analytics/analytics_event.dart';

/// Список §9 целиком: пятнадцать событий, их имена и параметры.
///
/// Тест на имена нужен потому, что опечатка в имени события не ломает ничего,
/// кроме отчёта, который смотрят раз в неделю: приложение работает, экран
/// работает, а воронка молча считает не то. Здесь же проверяется, что в
/// параметры не попал `bool`: Firebase принимает только строки и числа
/// (`firebase_analytics` роняет assert), и увидеть это иначе можно было бы
/// только на живом устройстве.
void main() {
  final events = <AnalyticsEvent>[
    AnalyticsEvent.appOpen(isAuthenticated: true),
    AnalyticsEvent.onboardingCompleted(language: 'kk'),
    AnalyticsEvent.languageSelected(language: 'ru'),
    AnalyticsEvent.registrationCompleted(),
    AnalyticsEvent.squadCreated(),
    AnalyticsEvent.squadSaved(round: 3, isFirst: true),
    AnalyticsEvent.transferMade(round: 3, transfers: 2, cost: 4),
    AnalyticsEvent.captainChanged(round: 3),
    AnalyticsEvent.chipUsed(chip: 'wildcard', round: 3),
    AnalyticsEvent.leagueCreated(),
    AnalyticsEvent.leagueJoined(via: LeagueJoinSource.link),
    AnalyticsEvent.inviteShared(surface: ShareSurface.squad),
    AnalyticsEvent.pointsScreenOpened(isOwn: true),
    AnalyticsEvent.pushReceived(category: 'fantasy_deadline'),
    AnalyticsEvent.pushOpened(category: 'fantasy_deadline'),
  ];

  test('имена событий — ровно те пятнадцать, что перечисляет §9', () {
    expect(
      [for (final event in events) event.name],
      [
        'app_open',
        'onboarding_completed',
        'language_selected',
        'registration_completed',
        'squad_created',
        'squad_saved',
        'transfer_made',
        'captain_changed',
        'chip_used',
        'league_created',
        'league_joined',
        'invite_shared',
        'points_screen_opened',
        'push_received',
        'push_opened',
      ],
    );
  });

  test('параметры — только строки и числа, `bool` Firebase не принимает', () {
    for (final event in events) {
      for (final entry in event.parameters.entries) {
        expect(
          entry.value,
          anyOf(isA<String>(), isA<num>()),
          reason: '${event.name}.${entry.key}',
        );
      }
    }
  });

  test('флаги уходят строкой, чтобы стать измерением, а не метрикой', () {
    expect(
      AnalyticsEvent.appOpen(isAuthenticated: true).parameters,
      {'is_authenticated': 'true'},
    );
    expect(
      AnalyticsEvent.appOpen(isAuthenticated: false).parameters,
      {'is_authenticated': 'false'},
    );
  });

  test('неизвестный тур в параметры не попадает вовсе', () {
    // Тур приезжает асинхронно, и `null` в отчёте выглядел бы туром с номером
    // «ноль» — параметра лучше не быть, чем врать.
    expect(
      AnalyticsEvent.squadSaved(round: null, isFirst: false).parameters,
      {'is_first': 'false'},
    );
    expect(AnalyticsEvent.captainChanged(round: null).parameters, isEmpty);
  });

  test('трансферы несут и число замен, и их цену в очках', () {
    expect(
      AnalyticsEvent.transferMade(round: 3, transfers: 2, cost: 4).parameters,
      {'round': 3, 'transfers': 2, 'cost': 4},
    );
  });
}
