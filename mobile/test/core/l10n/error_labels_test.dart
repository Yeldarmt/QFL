import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/l10n/error_labels.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Все машинные коды отказа, которые бросает бэкенд.
///
/// Список снят с кода: `grep default_code=` и `code="…"` по `backend/apps` и
/// `backend/config` (kickoff этапа 1 недели 6). Он здесь не для красоты —
/// это единственное место, которое поймает расхождение между реестром сервера
/// и подписями клиента. Завёл бэкенд новый отказ, не завели подпись —
/// пользователь увидит общую фразу вместо причины, и узнать об этом иначе
/// можно только от него самого.
const _backendCodes = [
  // Состав (§4.1).
  'squad_size',
  'squad_bench',
  'squad_duplicate',
  'squad_scheme',
  'squad_invalid',
  'formation_invalid',
  'player_not_in_series',
  'budget_exceeded',
  'club_limit',
  // Команда и тур.
  'team_not_found',
  'team_exists',
  'squad_hidden',
  'round_not_found',
  'round_foreign_series',
  'round_locked',
  'series_not_started',
  // Фишки (§4.1).
  'chip_unavailable',
  'chip_spent',
  // Лиги (§4.4).
  'league_code_invalid',
  'league_foreign_series',
  'league_full',
  'league_not_found',
  // Вход (§4.5).
  'phone_invalid',
  'sms_quota_exceeded',
  'code_expired',
  'code_invalid',
  'apple_token_invalid',
  // Разбор параметров запроса.
  'invalid_parameter',
  // Ставка на адрес. Единственный код в списке, который объявили не мы:
  // его отдаёт `Throttled` из DRF, а наш обработчик кладёт в общий конверт
  // (`config/exceptions.py` берёт код у готового ответа, а не у исключения).
  // Своя подпись ему нужна затем, что от квоты номера он отличается и
  // причиной, и тем, что делать пользователю.
  'throttled',
];

/// Запасные коды сервера: означают дефект, а не действие пользователя.
const _fallbackCodes = [
  'error',
  'domain_error',
  'fantasy_error',
  'account_error',
];

ApiDomainError _refusal(String code) =>
    ApiDomainError(code: code, statusCode: 400);

void main() {
  group('подписи кодов отказа', () {
    late Map<String, AppL10n> locales;

    setUpAll(() async {
      locales = {
        for (final code in ['kk', 'ru', 'en'])
          code: await AppL10n.delegate.load(Locale(code)),
      };
    });

    test('у каждого кода бэкенда есть своя подпись в каждой локали', () {
      for (final entry in locales.entries) {
        final l10n = entry.value;
        final generic = l10n.errorGeneric;

        for (final code in _backendCodes) {
          final label = _refusal(code).label(l10n);

          expect(
            label,
            isNot(generic),
            reason: 'код «$code» в локали ${entry.key} не имеет своей подписи',
          );
          expect(label, isNotEmpty, reason: '$code / ${entry.key}');
        }
      }
    });

    test('подписи различаются между собой', () {
      // Две одинаковые подписи на разные коды означают, что причину отказа
      // пользователь всё равно не различит.
      for (final entry in locales.entries) {
        // Подпись → код, который её занял. Сообщение об ошибке собирается
        // из уже накопленного: `reason` вычисляется до самой проверки, и
        // поиск дубля «на месте» падал бы на каждом проходящем коде.
        final seen = <String, String>{};
        for (final code in _backendCodes) {
          final label = _refusal(code).label(entry.value);
          expect(
            seen.containsKey(label),
            isFalse,
            reason: 'в локали ${entry.key} «$code» повторяет подпись '
                '«${seen[label]}»',
          );
          seen[label] = code;
        }
      }
    });

    test('перевод не забыт: подписи трёх локалей не совпадают между собой', () {
      // Скопированная из русского казахская строка — самая частая форма
      // «перевода», которую не ловит проверка полноты ARB.
      for (final code in _backendCodes) {
        final kk = _refusal(code).label(locales['kk']!);
        final ru = _refusal(code).label(locales['ru']!);
        final en = _refusal(code).label(locales['en']!);

        expect(kk, isNot(ru), reason: 'kk повторяет ru у «$code»');
        expect(kk, isNot(en), reason: 'kk повторяет en у «$code»');
        expect(ru, isNot(en), reason: 'ru повторяет en у «$code»');
      }
    });

    test('запасные коды сервера подписываются общей фразой', () {
      for (final entry in locales.entries) {
        for (final code in _fallbackCodes) {
          expect(
            _refusal(code).label(entry.value),
            entry.value.errorGeneric,
            reason: '$code / ${entry.key}',
          );
        }
      }
    });

    test('незнакомый код не молчит и не показывает сам себя', () {
      // Две живые версии приложения: сервер уже завёл отказ, клиент о нём
      // ещё не знает. Машинный код пользователю ничего не сообщает.
      final l10n = locales['kk']!;
      final label = _refusal('sudden_new_refusal').label(l10n);

      expect(label, l10n.errorGeneric);
      expect(label, isNot(contains('sudden_new_refusal')));
    });

    test('подпись не содержит машинного кода ни у одного отказа', () {
      for (final entry in locales.entries) {
        for (final code in [..._backendCodes, ..._fallbackCodes]) {
          expect(
            _refusal(code).label(entry.value),
            isNot(contains(code)),
            reason: '$code / ${entry.key}',
          );
        }
      }
    });
  });
}
