// Постпроцессор схемы перед генерацией Dart-клиента.
//
// Зачем. `docs/openapi.yaml` — источник правды контракта и остаётся OpenAPI
// 3.1 (§6.1). Но одну 3.1-конструкцию swagger_parser 1.44.1 не переваривает:
// ссылку на именованную схему-`null`. drf-spectacular описывает nullable enum
// как `oneOf: [{$ref: FieldTypeEnum}, {$ref: NullEnum}]`, где `NullEnum` —
// это `{type: 'null'}`. Генератор такой `$ref` не резолвит и выдаёт
// sealed-класс с `throw UnimplementedError()` в fromJson, то есть заведомо
// нерабочий код. Тот же `null`, записанный ИНЛАЙНОМ — `oneOf: [{$ref:
// Tournament}, {type: 'null'}]` — генератор понимает и даёт правильный
// `Tournament?`; проверено на схеме недели 3.
//
// Поэтому скрипт разворачивает ссылки на схемы-`null` в инлайновый вид. Схему
// он при этом не упрощает и не понижает до 3.0: контракт, который отдаётся
// наружу, не меняется — правка живёт только во временном файле, из которого
// генерируется клиент.
//
// Схемы ищутся по ФОРМЕ (тело ровно `type: 'null'`), а не по имени
// `NullEnum`: имя придумывает drf-spectacular, и на его постоянство
// закладываться нечем.
//
// Запуск: dart run tool/normalize_openapi.dart <вход.yaml> <выход.yaml>

import 'dart:io';

import 'package:yaml/yaml.dart';
import 'package:yaml_edit/yaml_edit.dart';

void main(List<String> args) {
  if (args.length != 2) {
    stderr.writeln(
      'Запуск: dart run tool/normalize_openapi.dart <вход.yaml> <выход.yaml>',
    );
    exit(64);
  }

  final input = File(args[0]);
  if (!input.existsSync()) {
    stderr.writeln(
      'Схема не найдена: ${args[0]} — сначала выполните make schema',
    );
    exit(66);
  }

  final source = input.readAsStringSync();
  final document = loadYaml(source);
  if (document is! YamlMap) {
    stderr.writeln('Схема ${args[0]} не является YAML-картой');
    exit(65);
  }

  final nullSchemas = _findNullSchemaNames(document);
  final editor = YamlEditor(source);

  var inlined = 0;
  for (final path in _findRefsTo(document, nullSchemas)) {
    editor.update(path, {'type': 'null'});
    inlined++;
  }

  // Сами схемы-`null` после разворачивания ссылок не нужны, и без них
  // генератор не создаёт лишних моделей-заглушек.
  for (final name in nullSchemas) {
    editor.remove(['components', 'schemas', name]);
  }

  // Каталог вывода создаём сами: он лежит в `mobile/build/`, которая
  // гитигнорена, и на свежем клоне или чистом CI-раннере её не существует.
  File(args[1])
    ..parent.createSync(recursive: true)
    ..writeAsStringSync(editor.toString());
  stdout.writeln(
    'Схема нормализована: ${args[1]} '
    '(схем-null: ${nullSchemas.length}, ссылок развёрнуто: $inlined)',
  );
}

/// Имена схем из `components.schemas`, тело которых — ровно `type: 'null'`.
Set<String> _findNullSchemaNames(YamlMap document) {
  final schemas = (document['components'] as YamlMap?)?['schemas'];
  if (schemas is! YamlMap) return {};

  return {
    for (final entry in schemas.entries)
      if (_isNullSchema(entry.value)) entry.key as String,
  };
}

bool _isNullSchema(dynamic schema) =>
    schema is YamlMap && schema.length == 1 && schema['type'] == 'null';

/// Пути ко всем узлам вида `{$ref: '#/components/schemas/<имя из names>'}`.
///
/// Обходится весь документ, а не только `components.schemas`: такая ссылка
/// может стоять и в теле ответа, и в параметре — от того, где именно она
/// стоит, поведение генератора не зависит.
List<List<Object>> _findRefsTo(YamlNode root, Set<String> names) {
  if (names.isEmpty) return [];

  final targets = {for (final name in names) '#/components/schemas/$name'};
  final found = <List<Object>>[];

  void walk(dynamic node, List<Object> path) {
    if (node is YamlMap) {
      if (targets.contains(node[r'$ref'])) {
        found.add(path);
        return;
      }
      for (final entry in node.entries) {
        walk(entry.value, [...path, entry.key as Object]);
      }
    } else if (node is YamlList) {
      for (var i = 0; i < node.length; i++) {
        walk(node[i], [...path, i]);
      }
    }
  }

  walk(root, []);
  return found;
}
