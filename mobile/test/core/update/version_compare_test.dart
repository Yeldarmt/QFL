import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/update/app_version.dart';

void main() {
  bool required(String current, String minimum) =>
      isUpdateRequired(current: current, minimum: minimum);

  test('версия старее минимальной требует обновления', () {
    expect(required('1.0.0', '1.0.1'), isTrue);
    expect(required('1.0.9', '1.1.0'), isTrue);
    expect(required('1.9.9', '2.0.0'), isTrue);
  });

  test('равная и более новая версия не блокируются', () {
    // Критерий приёмки этапа: равенство блокировки не даёт. Проверяется на
    // дефолтах, которыми проект и живёт сегодня, — `QFL_MIN_APP_VERSION`
    // равен `1.0.0`, версия сборки тоже.
    expect(required('1.0.0', '1.0.0'), isFalse);
    expect(required('1.0.1', '1.0.0'), isFalse);
    expect(required('2.0.0', '1.9.9'), isFalse);
  });

  test('числа сравниваются как числа, а не как строки', () {
    // Строковое сравнение сказало бы, что «1.10.0» старее «1.9.0», и человек
    // с самой свежей сборкой упёрся бы в экран обновления.
    expect(required('1.10.0', '1.9.0'), isFalse);
    expect(required('1.9.0', '1.10.0'), isTrue);
  });

  test('недостающая часть версии значит ноль', () {
    expect(required('1.0', '1.0.1'), isTrue);
    expect(required('1.0', '1.0.0'), isFalse);
    expect(required('1.0.1', '1.0'), isFalse);
  });

  test('номер сборки и предрелизный суффикс на сравнение не влияют', () {
    // `pubspec.yaml` держит версию как `1.0.0+1`, а `/config/` про номер
    // сборки не знает вовсе.
    expect(required('1.0.0+42', '1.0.0'), isFalse);
    expect(required('1.0.0-beta', '1.0.0'), isFalse);
    expect(required('1.0.0+1', '1.0.1'), isTrue);
  });

  test('неразобранная версия никого не запирает', () {
    // `QFL_MIN_APP_VERSION` — свободная строка в настройках деплоя, и опечатка
    // в ней не имеет права заблокировать приложение у всех разом. Ошибка в
    // сторону «пустим» здесь дешевле ошибки в сторону «заблокируем».
    expect(required('1.0.0', 'скоро'), isFalse);
    expect(required('1.0.0', ''), isFalse);
    expect(required('1.0.0', '1.0.x'), isFalse);
    expect(required('1.0.0', '-1'), isFalse);
    expect(required('', '9.9.9'), isFalse);
  });
}
