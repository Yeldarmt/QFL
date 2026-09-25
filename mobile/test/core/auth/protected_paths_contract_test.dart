import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/auth/protected_paths.dart';
import 'package:yaml/yaml.dart';

/// Список защищённых путей против САМОГО контракта, а не против памяти.
///
/// Соседний `protected_paths_test.dart` проверяет список по выписанному от руки
/// перечню — то есть ловит только то, о чём вспомнили. Здесь источник другой:
/// `docs/openapi.yaml`, который §11 объявляет источником правды контракта.
/// drf-spectacular отмечает открытую всем операцию вторым вариантом
/// безопасности — пустым `{}`; у операции с `IsAuthenticated` остаётся один
/// `jwtAuth`. Этой разницы довольно, чтобы спросить контракт напрямую.
///
/// Заведён на stage-check этапа 3 недели 12, когда две новые точки битвы
/// клубов не попали в список: экран показывал «сервер не ответил» на живом
/// стенде, и ни один из четырёх чекеров этого не увидел — в виджет-тестах
/// бэкенд подменён, и заголовков там нет вовсе. Тот же класс ошибки уже
/// случался на неделе 6 с регистрацией устройства.
void main() {
  /// Схема лежит вне пакета: контракт общий на бэкенд и оба клиента.
  final schema = File('../docs/openapi.yaml');

  test('каждая защищённая точка контракта уходит с токеном', () {
    expect(
      schema.existsSync(),
      isTrue,
      reason: 'не найден ${schema.path} — сверять список не с чем',
    );

    final paths = (loadYaml(schema.readAsStringSync()) as YamlMap)['paths']!
        as YamlMap;
    final missing = <String>[];
    final extra = <String>[];
    var checked = 0;

    for (final entry in paths.entries) {
      final template = entry.key as String;
      final operations = entry.value as YamlMap;

      for (final operation in operations.values) {
        if (operation is! YamlMap) continue;
        final security = operation['security'];
        if (security is! YamlList) continue;

        // Аноним допущен, если среди вариантов есть пустой: у публичной
        // операции это `- {}` рядом с `- jwtAuth: []`.
        final allowsAnonymous = security.any(
          (variant) => variant is YamlMap && variant.isEmpty,
        );
        final path = _concrete(template);
        checked++;

        if (!allowsAnonymous && !requiresAccount(path)) {
          missing.add('$template остался бы без Authorization');
        }
        if (allowsAnonymous && requiresAccount(path)) {
          extra.add('$template получил бы лишний Authorization');
        }
      }
    }

    // Схема разобрана, а не молча пропущена: без этой проверки поломка разбора
    // дала бы зелёный тест на нулевом числе операций.
    expect(checked, greaterThan(20), reason: 'схема разобрана не полностью');
    expect([...missing, ...extra], isEmpty);
  });
}

/// Шаблон пути контракта с подставленными идентификаторами.
///
/// Числа, потому что все параметры путей API — целые (`{round}`, `{id}`,
/// `{team}`), и шаблоны списка защищённых путей ждут именно `\d+`.
String _concrete(String template) =>
    template.replaceAll(RegExp(r'\{[^}]+\}'), '25');
