import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/router/push_navigation.dart';

void main() {
  /// Журнал вызовов навигации: `go` и `push` по порядку.
  List<String> run(String location) {
    final calls = <String>[];
    navigateFromPush(
      location,
      go: (value) => calls.add('go $value'),
      push: (value) async {
        calls.add('push $value');
        return null;
      },
    );
    return calls;
  }

  test('матч: вкладка «Матчтар», затем экран матча поверх неё', () {
    expect(run('/matches/42'), ['go /matches', 'push /matches/42']);
  });

  test('адрес с запросом тоже считается матчем', () {
    expect(run('/matches/42?tab=lineups'), [
      'go /matches',
      'push /matches/42?tab=lineups',
    ]);
  });

  test('адреса внутри оболочки открываются как раньше', () {
    expect(run('/fantasy/team'), ['go /fantasy/team']);
    expect(run('/matches'), ['go /matches']);
  });
}
