import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/analytics/analytics_event.dart';
import 'package:qfl/core/analytics/analytics_providers.dart';
import 'package:qfl/core/l10n/app_language.dart';
import 'package:qfl/core/settings/push_preferences.dart';
import 'package:qfl/core/settings/settings_store.dart';

/// Хранилище настроек.
///
/// Значения нет до старта: `SharedPreferences` открываются асинхронно, и
/// провайдер переопределяется в `main` готовым экземпляром. Так экраны читают
/// настройки синхронно и не показывают спиннер ради локального чтения.
final settingsStoreProvider = Provider<SettingsStore>(
  (ref) => throw StateError(
    'settingsStoreProvider переопределяется в main() (lib/main.dart)',
  ),
);

/// Текущий язык интерфейса.
final languageProvider =
    NotifierProvider<LanguageController, AppLanguage>(LanguageController.new);

/// Язык интерфейса и его сохранение.
class LanguageController extends Notifier<AppLanguage> {
  @override
  AppLanguage build() =>
      // Выбора не было — казахский, независимо от языка системы (§3.1).
      ref.read(settingsStoreProvider).language ?? AppLanguage.fallback;

  /// Переключает язык и запоминает выбор.
  ///
  /// Интерфейс меняется сразу: локаль читается из этого же провайдера, а не
  /// из системы, поэтому перезапуск не нужен.
  Future<void> change(AppLanguage language) async {
    final store = ref.read(settingsStoreProvider);
    state = language;
    ref
        .read(analyticsProvider)
        .send(AnalyticsEvent.languageSelected(language: language.code));
    await store.setLanguage(language);
  }
}

/// Нужно ли предложить сменить язык — то есть первый ли это запуск (§3.1).
final languagePromptPendingProvider =
    NotifierProvider<LanguagePromptController, bool>(
  LanguagePromptController.new,
);

/// Показ предложения сменить язык при первом запуске.
class LanguagePromptController extends Notifier<bool> {
  @override
  bool build() => !ref.read(settingsStoreProvider).languagePromptSeen;

  /// Отмечает предложение показанным — больше оно не появится.
  Future<void> markSeen() async {
    final store = ref.read(settingsStoreProvider);
    state = false;
    // Первый запуск пройден ровно здесь: предложение языка — единственный шаг
    // онбординга, который у приложения есть (§3.1). Событие уходит и когда
    // язык сменили, и когда предложение просто закрыли: воронка §9 считает
    // дошедших до приложения, а не выбравших другой язык.
    ref.read(analyticsProvider).send(
          AnalyticsEvent.onboardingCompleted(
            language: ref.read(languageProvider).code,
          ),
        );
    await store.markLanguagePromptSeen();
  }
}

/// Последнее известное состояние настроек пушей.
///
/// Живёт в настройках, а не в пуш-слое, хотя правит его пуш-слой: тело
/// регистрации собирается из него (`deviceRegistration`), и обратная
/// зависимость замкнула бы `core/settings` → `core/push` → `core/settings` —
/// тот же цикл, который pro-review этапа 6 уже разводил у роутера.
final pushPreferencesProvider =
    NotifierProvider<PushPreferencesController, PushPreferences>(
  PushPreferencesController.new,
);

/// Хранение настроек пушей. Отправкой на бэкенд занимается `PushController`.
class PushPreferencesController extends Notifier<PushPreferences> {
  @override
  PushPreferences build() => ref.read(settingsStoreProvider).pushPreferences;

  /// Запоминает [preferences] локально.
  Future<void> set(PushPreferences preferences) async {
    if (preferences == state) return;
    state = preferences;
    await ref.read(settingsStoreProvider).setPushPreferences(preferences);
  }
}
