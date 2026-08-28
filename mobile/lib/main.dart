import 'package:flutter/material.dart';

void main() {
  runApp(const QflApp());
}

/// Корень приложения.
///
/// Каркас недели 3: тема, локализация и навигация приезжают на этапе 3,
/// экраны — на этапах 4–7. Пока экрана нет, показывать пользователю нечего.
class QflApp extends StatelessWidget {
  /// Создаёт корневой виджет.
  const QflApp({super.key});

  @override
  Widget build(BuildContext context) => const MaterialApp(
        title: 'QFL',
        home: Scaffold(body: SizedBox.shrink()),
      );
}
