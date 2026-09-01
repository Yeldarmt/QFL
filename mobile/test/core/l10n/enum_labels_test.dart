import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/l10n/app_language.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/l10n/app_l10n.dart';

void main() {
  group('подписи кодов бэкенда', () {
    late Map<AppLanguage, AppL10n> l10ns;

    setUpAll(() async {
      l10ns = {
        for (final language in AppLanguage.values)
          language: await AppL10n.delegate.load(Locale(language.code)),
      };
    });

    /// Подписи всех значений перечисления во всех трёх локалях.
    void expectLabelled<T>(
      List<T> values,
      String Function(T value, AppL10n l10n) label,
    ) {
      for (final entry in l10ns.entries) {
        for (final value in values) {
          final text = label(value, entry.value);
          expect(
            text,
            isNotEmpty,
            reason: 'пустая подпись для $value на ${entry.key.code}',
          );
          // Ключ ARB вместо подписи — то, что видно пользователю, когда
          // строку забыли перевести; подпись не должна выглядеть как ключ.
          expect(
            text,
            isNot(matches(RegExp(r'^[a-z][a-zA-Z]+$'))),
            reason: 'подпись похожа на ключ ARB: $value → $text',
          );
        }
      }
    }

    test('статусы матча подписаны на всех языках', () {
      expectLabelled(StatusEnum.values, (value, l10n) => value.label(l10n));
    });

    test('амплуа подписаны на всех языках', () {
      expectLabelled(PositionEnum.values, (value, l10n) => value.label(l10n));
    });

    test('события матча подписаны на всех языках', () {
      expectLabelled(EventTypeEnum.values, (value, l10n) => value.label(l10n));
    });

    test('типы газона подписаны на всех языках', () {
      expectLabelled(FieldTypeEnum.values, (value, l10n) => value.label(l10n));
    });

    test('виды турнира подписаны на всех языках', () {
      expectLabelled(
        TournamentKindEnum.values,
        (value, l10n) => value.label(l10n),
      );
    });

    test('неизвестный код даёт фолбэк, а не пустоту и не ключ', () {
      // Код, которого нет в приложении, генератор сводит к `$unknown` и
      // теряет исходную строку (`json == null`) — показать сам код нечем,
      // поэтому проверяется именно фолбэк из ARB.
      expect(StatusEnum.fromJson('shootout').json, isNull);

      for (final entry in l10ns.entries) {
        final l10n = entry.value;
        expect(StatusEnum.$unknown.label(l10n), l10n.unknownCode);
        expect(PositionEnum.$unknown.label(l10n), l10n.unknownCode);
        expect(EventTypeEnum.$unknown.label(l10n), l10n.unknownCode);
        expect(FieldTypeEnum.$unknown.label(l10n), l10n.unknownCode);
        expect(TournamentKindEnum.$unknown.label(l10n), l10n.unknownCode);
        expect(l10n.unknownCode, isNotEmpty);
      }
    });

    test('подписи различаются между языками, а не копируют казахские', () {
      // Локаль, целиком унаследованная от шаблона, — типичный итог «перевод
      // добавим потом»: ключи на месте, интерфейс казахский на всех языках.
      final kk = l10ns[AppLanguage.kk]!;
      final ru = l10ns[AppLanguage.ru]!;
      final en = l10ns[AppLanguage.en]!;

      expect(
        StatusEnum.finished.label(kk),
        isNot(StatusEnum.finished.label(ru)),
      );
      expect(
        StatusEnum.finished.label(ru),
        isNot(StatusEnum.finished.label(en)),
      );
      expect(PositionEnum.gk.label(kk), isNot(PositionEnum.gk.label(ru)));
    });
  });
}
