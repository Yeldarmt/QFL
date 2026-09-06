import 'package:flutter/foundation.dart';

/// Категории пушей с отдельными тумблерами (§2.4).
///
/// Ключи повторяют реестр бэкенда (`apps/devices/push_categories.py`) — в
/// OpenAPI их нет: `push_settings` описан как «карта строка → флаг», и
/// сгенерировать этот список было неоткуда. Расхождение при этом не молчит:
/// неизвестный ключ сериализатор отклоняет кодом 400
/// (`apps/devices/serializers.py::validate_push_settings`), то есть опечатка
/// видна на первом же сохранении, а не по недошедшему пушу.
enum PushCategoryKey {
  /// Напоминание о дедлайне тура за сутки.
  deadline24h('deadline_24h'),

  /// Напоминание о дедлайне тура за час. Тихие часы его не глушат
  /// (`URGENT_CATEGORIES`): отложить последнее предупреждение некуда.
  deadline1h('deadline_1h'),

  /// Очки моих игроков (§4.3).
  myPlayersPoints('my_players_points'),

  /// Гол в матче любимого клуба.
  favoriteTeamGoals('favorite_team_goals'),

  /// Старт и конец матча.
  matchStartEnd('match_start_end'),

  /// Объявленные составы.
  lineups('lineups');

  const PushCategoryKey(this.key);

  /// Ключ категории в `Device.push_settings`.
  final String key;

  /// Нужен ли аккаунт, чтобы такой пуш вообще было кому адресовать.
  ///
  /// Зеркало `ADDRESSED_CATEGORIES` бэкенда: дедлайн и очки бессмысленны без
  /// фэнтези-команды, а её нет без аккаунта. Остальные три справочные — §2.4 и
  /// §4.5 требуют, чтобы они приходили и гостю.
  bool get requiresAccount =>
      this == deadline24h || this == deadline1h || this == myPlayersPoints;
}

/// Локальное зеркало настроек пушей устройства.
///
/// **Зачем зеркало, если источник истины — бэкенд.** Две причины, и вторая
/// весомее первой. Первая: экран настроек обязан показывать состояние сразу,
/// а не спиннер во весь экран, пока идёт регистрация. Вторая: тело регистрации
/// собирается из этого зеркала, потому что сгенерированный клиент кладёт в
/// запрос ВСЕ поля модели (`includeIfNull`), и без зеркала каждый старт
/// приложения слал бы пустые `quiet_hours_*` и `favorite_team`, затирая
/// сохранённое (`apps/devices/services.py:81` пишет присланное как есть).
///
/// Отсутствие ключа категории означает «включено» — то же правило, что у
/// бэкенда (`resolve_push_settings`): так добавление седьмой категории не
/// требует ни миграции, ни правки сохранённого зеркала.
@immutable
class PushPreferences {
  /// Создаёт зеркало настроек.
  const PushPreferences({
    this.categories = const {},
    this.quietStartMinutes,
    this.quietEndMinutes,
    this.favoriteTeam,
  });

  /// Читает зеркало из хранилища.
  ///
  /// Мусор от прошлой версии приложения не должен выдавать себя за настройки:
  /// нечитаемое значение любого поля отбрасывается, а не подставляется молча.
  factory PushPreferences.fromJson(Map<String, Object?> json) {
    final categories = json['categories'];
    return PushPreferences(
      categories: categories is Map
          ? {
              for (final entry in categories.entries)
                if (entry.key is String && entry.value is bool)
                  entry.key! as String: entry.value! as bool,
            }
          : const {},
      quietStartMinutes: _minutes(json['quiet_start']),
      quietEndMinutes: _minutes(json['quiet_end']),
      favoriteTeam: json['favorite_team'] is int
          ? json['favorite_team']! as int
          : null,
    );
  }

  /// Тумблеры, которые человек менял. Чего здесь нет — включено.
  final Map<String, bool> categories;

  /// Начало тихих часов — минуты от полуночи по времени устройства.
  final int? quietStartMinutes;

  /// Конец тихих часов — минуты от полуночи по времени устройства.
  final int? quietEndMinutes;

  /// Любимый клуб ГОСТЯ: у вошедшего клуб живёт в профиле (`models.py:44`).
  final int? favoriteTeam;

  /// Включена ли категория. Ключа нет — включена.
  bool isOn(PushCategoryKey category) => categories[category.key] ?? true;

  /// Заданы ли тихие часы.
  ///
  /// Только парой: одна граница интервала не задаёт, и сериализатор такую
  /// пару отклоняет (`apps/devices/serializers.py::validate`).
  bool get hasQuietHours =>
      quietStartMinutes != null && quietEndMinutes != null;

  /// Ставит тумблеры [values] поверх нынешних.
  PushPreferences withCategories(Map<PushCategoryKey, bool> values) =>
      _copy(categories: {
        ...categories,
        for (final entry in values.entries) entry.key.key: entry.value,
      });

  /// Задаёт тихие часы.
  PushPreferences withQuietHours({required int start, required int end}) =>
      _copy(quietStartMinutes: start, quietEndMinutes: end);

  /// Снимает тихие часы: обе границы уходят пустыми.
  PushPreferences withoutQuietHours() =>
      _copy(clearQuietHours: true);

  /// Задаёт любимый клуб устройства; `null` — снимает выбор.
  PushPreferences withFavoriteTeam(int? team) =>
      _copy(favoriteTeam: team, clearFavoriteTeam: team == null);

  /// Кладёт зеркало в хранилище.
  Map<String, Object?> toJson() => {
        'categories': categories,
        'quiet_start': quietStartMinutes,
        'quiet_end': quietEndMinutes,
        'favorite_team': favoriteTeam,
      };

  PushPreferences _copy({
    Map<String, bool>? categories,
    int? quietStartMinutes,
    int? quietEndMinutes,
    bool clearQuietHours = false,
    int? favoriteTeam,
    bool clearFavoriteTeam = false,
  }) =>
      PushPreferences(
        categories: categories ?? this.categories,
        quietStartMinutes: clearQuietHours
            ? null
            : quietStartMinutes ?? this.quietStartMinutes,
        quietEndMinutes:
            clearQuietHours ? null : quietEndMinutes ?? this.quietEndMinutes,
        favoriteTeam:
            clearFavoriteTeam ? null : favoriteTeam ?? this.favoriteTeam,
      );

  @override
  bool operator ==(Object other) =>
      other is PushPreferences &&
      mapEquals(other.categories, categories) &&
      other.quietStartMinutes == quietStartMinutes &&
      other.quietEndMinutes == quietEndMinutes &&
      other.favoriteTeam == favoriteTeam;

  @override
  int get hashCode => Object.hash(
        Object.hashAllUnordered(
          categories.entries.map((e) => Object.hash(e.key, e.value)),
        ),
        quietStartMinutes,
        quietEndMinutes,
        favoriteTeam,
      );
}

/// Разбирает время контракта («22:00», «22:00:00») в минуты от полуночи.
///
/// Возвращает `null` на всём, что временем не является: пустое поле в ответе —
/// законный случай (тихих часов нет), а битое значение лучше показать как
/// «не задано», чем свести к полуночи.
int? minutesFromApiTime(String? value) {
  if (value == null) return null;
  final parts = value.split(':');
  if (parts.length < 2) return null;
  final hour = int.tryParse(parts[0]);
  final minute = int.tryParse(parts[1]);
  if (hour == null || minute == null) return null;
  if (hour < 0 || hour > 23 || minute < 0 || minute > 59) return null;
  return hour * 60 + minute;
}

/// Собирает время контракта из минут от полуночи.
String apiTimeFromMinutes(int minutes) {
  final hour = (minutes ~/ 60).toString().padLeft(2, '0');
  final minute = (minutes % 60).toString().padLeft(2, '0');
  return '$hour:$minute';
}

int? _minutes(Object? value) => value is int && value >= 0 && value < 1440
    ? value
    : null;
