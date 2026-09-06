import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/settings/push_preferences.dart';
import 'package:qfl/core/settings/settings_store.dart';
import 'package:shared_preferences/shared_preferences.dart';

Future<SettingsStore> _storeWith(Map<String, Object> values) async {
  SharedPreferences.setMockInitialValues(values);
  return SettingsStore(await SharedPreferences.getInstance());
}

void main() {
  group('PushPreferences', () {
    test('категории, которой нет в записи, считаются включёнными', () {
      const preferences = PushPreferences();

      // То же правило, что у бэкенда (`resolve_push_settings`): хранится
      // только изменённое, а седьмая категория завтра приезжает включённой,
      // без миграции сохранённого зеркала.
      for (final category in PushCategoryKey.values) {
        expect(preferences.isOn(category), isTrue, reason: category.key);
      }
    });

    test('выключенная категория не трогает соседние', () {
      final preferences = const PushPreferences().withCategories({
        PushCategoryKey.lineups: false,
      });

      expect(preferences.isOn(PushCategoryKey.lineups), isFalse);
      expect(preferences.isOn(PushCategoryKey.matchStartEnd), isTrue);
      expect(preferences.categories, {'lineups': false});
    });

    test('тихие часы снимаются обеими границами сразу', () {
      final set = const PushPreferences().withQuietHours(
        start: 22 * 60,
        end: 8 * 60,
      );

      expect(set.hasQuietHours, isTrue);
      // Одна граница без второй интервала не задаёт, и сериализатор такую
      // пару отклоняет — значит снимать обязательно обе.
      final cleared = set.withoutQuietHours();
      expect(cleared.quietStartMinutes, isNull);
      expect(cleared.quietEndMinutes, isNull);
      expect(cleared.hasQuietHours, isFalse);
    });

    test('клуб снимается явным null, а не остаётся прежним', () {
      final chosen = const PushPreferences().withFavoriteTeam(7);

      expect(chosen.favoriteTeam, 7);
      expect(chosen.withFavoriteTeam(null).favoriteTeam, isNull);
    });

    test('фэнтези-категории требуют аккаунта, справочные — нет', () {
      // Зеркало `ADDRESSED_CATEGORIES` бэкенда. Разъедется — гость увидит
      // тумблер, который ничего не включает, или наоборот не увидит тот,
      // который работает и без аккаунта (§4.5).
      expect(
        PushCategoryKey.values.where((c) => c.requiresAccount).toSet(),
        {
          PushCategoryKey.deadline24h,
          PushCategoryKey.deadline1h,
          PushCategoryKey.myPlayersPoints,
        },
      );
    });
  });

  group('время контракта', () {
    test('разбирается и собирается обратно', () {
      expect(minutesFromApiTime('22:00:00'), 22 * 60);
      expect(minutesFromApiTime('08:30'), 8 * 60 + 30);
      expect(apiTimeFromMinutes(8 * 60 + 5), '08:05');
    });

    test('пустое и битое время — это «не задано», а не полночь', () {
      expect(minutesFromApiTime(null), isNull);
      expect(minutesFromApiTime(''), isNull);
      expect(minutesFromApiTime('25:00'), isNull);
      expect(minutesFromApiTime('вечером'), isNull);
    });
  });

  group('SettingsStore', () {
    test('настройки пушей переживают перезапуск', () async {
      final store = await _storeWith({});
      final preferences = const PushPreferences()
          .withCategories({PushCategoryKey.favoriteTeamGoals: false})
          .withQuietHours(start: 23 * 60, end: 7 * 60)
          .withFavoriteTeam(7);

      await store.setPushPreferences(preferences);

      expect(store.pushPreferences, preferences);
    });

    test('пустое хранилище отдаёт настройки по умолчанию', () async {
      final store = await _storeWith({});

      expect(store.pushPreferences, const PushPreferences());
    });

    test('битая запись от прошлой версии не роняет старт', () async {
      final store = await _storeWith({'settings.push': '{не json'});

      // Зеркало перечитается из ответа бэкенда при первой регистрации.
      expect(store.pushPreferences, const PushPreferences());
    });
  });
}
