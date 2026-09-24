import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/config/config_provider.dart';

/// Шкала сложности соперника из `/config/`: уровень по его номеру.
///
/// Цвета и подписи приходят с бэкенда по той же причине, что и зоны таблицы
/// (§2.2, §4.4): администратор двигает пороги и правит подписи без релиза
/// приложения. Само число сложности клиент не считает — оно приезжает у пары
/// тура, — а здесь лежит только то, чем его красят и как называют вслух.
///
/// Картой, а не списком: у плашки на руках номер уровня, и перебор пяти строк
/// на каждую карточку поля был бы поиском там, где есть ключ. Конфиг
/// кешируется, поэтому в офлайне шкала остаётся при тех же цветах, что и
/// зоны таблицы.
final fixtureDifficultyProvider = Provider<Map<int, FixtureDifficultyLevel>>(
  (ref) => {
    for (final level
        in ref.watch(configProvider).value?.value.fixtureDifficulty ??
            const <FixtureDifficultyLevel>[])
      level.level: level,
  },
);
