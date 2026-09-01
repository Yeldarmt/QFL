import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Есть ли на открытом экране правка, которую уход потеряет.
///
/// Общий флаг, а не поле экрана фэнтези: спрашивает его нижняя навигация
/// (`AppShell`), а она про фэнтези ничего не знает и знать не должна — иначе
/// каждый следующий экран с черновиком (трансферы этапа 5, создание лиги
/// этапа 7) тянул бы в оболочку ещё одну свою зависимость.
///
/// Флаг, а не сам черновик: оболочке нужно ровно «спрашивать ли перед
/// уходом», а что именно не сохранено, знает только сам экран. Ставит его тот
/// же контроллер, который держит черновик, — из своих методов, а не из
/// `build` виджета.
final unsavedChangesProvider = NotifierProvider<UnsavedChanges, bool>(
  UnsavedChanges.new,
);

/// Держатель флага несохранённых правок.
class UnsavedChanges extends Notifier<bool> {
  VoidCallback? _onDiscard;

  @override
  bool build() => false;

  /// Сообщает, есть ли на экране несохранённая правка.
  ///
  /// [onDiscard] — чем экран выбросит правку, если пользователь подтвердит
  /// уход. Без него оболочка сняла бы вопрос, а черновик остался бы жить: на
  /// возврате человек увидел бы правки, от которых только что отказался.
  void set({required bool unsaved, VoidCallback? onDiscard}) {
    _onDiscard = unsaved ? onDiscard : null;
    state = unsaved;
  }

  /// Пользователь подтвердил уход: правка выбрасывается.
  void discard() {
    final onDiscard = _onDiscard;
    _onDiscard = null;
    state = false;
    onDiscard?.call();
  }
}
