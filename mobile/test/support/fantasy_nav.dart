import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/core/router/app_routes.dart';

/// Открывает таб «Фэнтези» — то есть дом (§8, гейт 1 недели 11).
Future<void> openFantasyTab(WidgetTester tester) async {
  await tester.tap(find.text('Фэнтези').last);
  await tester.pumpAndSettle();
}

/// Открывает «Мою команду» тем же путём, что и пользователь: через дом.
///
/// Одним помощником на всю фичу, а не копией в каждом наборе: корень таба уже
/// переставляли (неделя 11), и восемь копий этой пары тапов пришлось бы
/// править восемь раз.
///
/// Кнопка зависит от состояния дома: у заведённой команды это «Құрамды
/// таңдау», у незаведённой — приглашение «Команда құру». Обе ведут на один
/// экран, и тест не должен знать, какая из них сейчас на месте.
///
/// Когда дом нарисоваться не может — сеть отключена, загрузка команды
/// отказала, — кнопок на нём нет вовсе, и помощник уходит на состав адресом.
/// Это не обход проверки: такие наборы проверяют поведение САМОЙ «Моей
/// команды» в отказе, а путь к ней у них — предусловие, а не предмет.
Future<void> openMyTeam(WidgetTester tester) async {
  await openFantasyTab(tester);

  final pickSquad = find.widgetWithText(FilledButton, 'Құрамды таңдау');
  final createTeam = find.widgetWithText(FilledButton, 'Команда құру');
  final entry = pickSquad.evaluate().isNotEmpty
      ? pickSquad
      : createTeam.evaluate().isNotEmpty
      ? createTeam
      : null;

  if (entry == null) {
    GoRouter.of(
      tester.element(find.byType(Scaffold).first),
    ).go(AppRoutes.fantasyTeam);
  } else {
    await tester.tap(entry);
  }
  await tester.pumpAndSettle();
}
