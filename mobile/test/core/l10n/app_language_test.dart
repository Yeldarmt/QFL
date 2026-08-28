import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/l10n/app_language.dart';

void main() {
  group('AppLanguage.fromCode', () {
    test('узнаёт все три языка приложения', () {
      expect(AppLanguage.fromCode('kk'), AppLanguage.kk);
      expect(AppLanguage.fromCode('ru'), AppLanguage.ru);
      expect(AppLanguage.fromCode('en'), AppLanguage.en);
    });

    test('игнорирует регистр и региональный суффикс', () {
      expect(AppLanguage.fromCode('KK'), AppLanguage.kk);
      expect(AppLanguage.fromCode('kk-KZ'), AppLanguage.kk);
      expect(AppLanguage.fromCode('ru_RU'), AppLanguage.ru);
      expect(AppLanguage.fromCode('en-US'), AppLanguage.en);
    });

    test('незнакомый язык сводит к казахскому, а не к английскому', () {
      // §2.3: язык по умолчанию казахский. Телефон с турецкой или китайской
      // локалью обязан получить казахский интерфейс, а не английский.
      expect(AppLanguage.fromCode('tr'), AppLanguage.kk);
      expect(AppLanguage.fromCode('zh-Hans'), AppLanguage.kk);
      expect(AppLanguage.fromCode(''), AppLanguage.kk);
    });
  });

  test('казахский объявлен языком по умолчанию', () {
    expect(AppLanguage.fallback, AppLanguage.kk);
    expect(AppLanguage.values.first, AppLanguage.kk);
  });

  test('код языка совпадает с суффиксом полей name_kk / name_ru / name_en', () {
    // Бэкенд отдаёт локализованные названия явными полями (CLAUDE.md), и клиент
    // выбирает поле по этому же коду — разъедься они, выбор молча сломается.
    expect(AppLanguage.values.map((l) => l.code), ['kk', 'ru', 'en']);
  });
}
