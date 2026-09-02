import 'package:flutter/foundation.dart';
import 'package:intl/intl.dart';

/// Деньги фэнтези: цена игрока, бюджет серии, остаток бюджета.
///
/// Бэкенд отдаёт их **строкой**, а не числом: это `DecimalField` Django, и DRF
/// сериализует его строкой намеренно — чтобы точность не терялась по дороге
/// (`docs/openapi.yaml`: `type: string, format: decimal`). Разбирать её в
/// `double` и складывать пятнадцать раз значило бы получить `99.99999999999999`
/// там, где бюджет ровно `100.0`, и кнопку «сохранить», которая не нажимается
/// без видимой причины.
///
/// Отдельного типа для десятичных в Dart нет, но он здесь и не нужен: контракт
/// фиксирует **ровно один знак** после запятой (`decimal_places=1`,
/// `pattern: ^-?\d{0,5}(?:\.\d{0,1})?$`), поэтому вся арифметика — это целые
/// десятые. Пакет ради этого не берётся (§11: не добавлять зависимость, если
/// задача решается двадцатью строками).
///
/// Единицы измерения тип не знает и не показывает: «млн условных единиц» (§4.1)
/// — подпись экрана из ARB, а не часть значения.
@immutable
class Money implements Comparable<Money> {
  /// Создаёт сумму из целых десятых.
  const Money.fromTenths(this.tenths);

  /// Разбирает десятичную строку контракта: `«12.5»`, `«100.0»`, `«0»`.
  ///
  /// Бросает [FormatException] на всём остальном — как `int.parse`. Строка
  /// приходит от бэкенда по описанному в схеме формату, и молчаливый ноль
  /// вместо непонятного значения показал бы пользователю неверный бюджет
  /// вместо честной ошибки разбора.
  factory Money.parse(String source) =>
      tryParse(source) ??
      (throw FormatException('Не сумма контракта: «$source»'));

  /// Разбирает строку; `null` — строка не того вида.
  static Money? tryParse(String source) {
    final match = _pattern.firstMatch(source.trim());
    if (match == null) return null;

    final sign = match[1] == '-' ? -1 : 1;
    final whole = int.parse(match[2]!);
    // Дробная часть необязательна: «100» и «100.0» — одна и та же сумма.
    final fraction = int.parse(match[3] ?? '0');

    return Money.fromTenths(sign * (whole * 10 + fraction));
  }

  /// Ноль.
  static const zero = Money.fromTenths(0);

  /// Целая часть, знак и один знак дробной части — форма из схемы.
  static final _pattern = RegExp(r'^(-?)(\d+)(?:\.(\d))?$');

  /// Сумма в десятых. Единственное поле: всё остальное считается из него.
  final int tenths;

  /// Отрицательная ли сумма — перерасход бюджета.
  bool get isNegative => tenths < 0;

  /// Сложение.
  Money operator +(Money other) => Money.fromTenths(tenths + other.tenths);

  /// Вычитание.
  Money operator -(Money other) => Money.fromTenths(tenths - other.tenths);

  /// Строго меньше.
  bool operator <(Money other) => tenths < other.tenths;

  /// Меньше или равно.
  bool operator <=(Money other) => tenths <= other.tenths;

  /// Строго больше.
  bool operator >(Money other) => tenths > other.tenths;

  /// Больше или равно.
  bool operator >=(Money other) => tenths >= other.tenths;

  @override
  int compareTo(Money other) => tenths.compareTo(other.tenths);

  @override
  bool operator ==(Object other) => other is Money && other.tenths == tenths;

  @override
  int get hashCode => tenths.hashCode;

  /// Сумма для показа на языке [locale].
  ///
  /// Разделитель дробной части задаёт локаль, а не код: в казахском и русском
  /// это запятая, в английском — точка. Знак после запятой всегда один — иначе
  /// «100» и «100,0» стояли бы в одном списке рядом.
  String format(String locale) =>
      NumberFormat.decimalPatternDigits(locale: locale, decimalDigits: 1)
          .format(tenths / 10);

  /// Каноническая форма контракта — для отправки на бэкенд и для отладки.
  @override
  String toString() {
    final sign = isNegative ? '-' : '';
    final abs = tenths.abs();
    return '$sign${abs ~/ 10}.${abs % 10}';
  }
}

/// Сумма списка — например, цена всех пятнадцати против бюджета серии.
extension MoneySum on Iterable<Money> {
  /// Складывает суммы; пустой список даёт [Money.zero].
  Money sum() => fold(Money.zero, (total, item) => total + item);
}
