import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/l10n/app_language.dart';
import 'package:qfl/core/settings/settings_store.dart';
import 'package:shared_preferences/shared_preferences.dart';

Future<SettingsStore> storeWith(Map<String, Object> values) async {
  SharedPreferences.setMockInitialValues(values);
  return SettingsStore(await SharedPreferences.getInstance());
}

void main() {
  group('SettingsStore', () {
    test('пустое хранилище не выдаёт язык по умолчанию за выбор', () async {
      final store = await storeWith({});

      // Различать «выбора не было» и «выбран казахский» обязательно: язык по
      // умолчанию тоже казахский, и без различия предложение сменить язык
      // показывалось бы каждый запуск.
      expect(store.language, isNull);
      expect(store.languagePromptSeen, isFalse);
    });

    test('выбранный язык читается обратно', () async {
      final store = await storeWith({});

      await store.setLanguage(AppLanguage.ru);

      expect(store.language, AppLanguage.ru);
    });

    test('незнакомый код из старой версии не считается выбором', () async {
      // `AppLanguage.fromCode` свёл бы такой код к казахскому и выдал мусор
      // за осознанный выбор — предложение сменить язык больше не показалось
      // бы, хотя пользователь ничего не выбирал.
      final store = await storeWith({'settings.language': 'tr'});

      expect(store.language, isNull);
    });

    test('отметка о показанном предложении сохраняется', () async {
      final store = await storeWith({});

      await store.markLanguagePromptSeen();

      expect(store.languagePromptSeen, isTrue);
    });
  });
}
