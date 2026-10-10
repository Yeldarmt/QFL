import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/l10n/app_language.dart';

/// Ключи локали без метаданных (`@ключ` и `@@locale`).
Set<String> keysOf(AppLanguage language) {
  final file = File('lib/l10n/arb/app_${language.code}.arb');
  final json = jsonDecode(file.readAsStringSync()) as Map<String, dynamic>;
  return json.keys.where((key) => !key.startsWith('@')).toSet();
}

Map<String, String> stringsOf(AppLanguage language) {
  final file = File('lib/l10n/arb/app_${language.code}.arb');
  final json = jsonDecode(file.readAsStringSync()) as Map<String, dynamic>;
  return {
    for (final entry in json.entries)
      if (!entry.key.startsWith('@')) entry.key: entry.value as String,
  };
}

void main() {
  group('ARB', () {
    test('у каждого языка приложения есть свой файл', () {
      for (final language in AppLanguage.values) {
        expect(
          File('lib/l10n/arb/app_${language.code}.arb').existsSync(),
          isTrue,
          reason: 'нет локали ${language.code}',
        );
      }
    });

    test('состав ключей совпадает во всех локалях', () {
      // Недостающий ключ `gen-l10n` молча заменяет строкой из шаблона, то есть
      // казахской: русский интерфейс начинает говорить по-казахски местами,
      // и заметно это только глазами на нужном экране.
      final template = keysOf(AppLanguage.kk);

      for (final language in AppLanguage.values) {
        expect(
          keysOf(language),
          template,
          reason: 'состав ключей ${language.code} разошёлся с шаблоном kk',
        );
      }
    });

    test('шаблонная локаль описывает каждый ключ', () {
      // Описание — единственное, что объясняет переводчику и следующему
      // разработчику, где строка появляется и почему звучит именно так.
      final file = File('lib/l10n/arb/app_kk.arb');
      final json = jsonDecode(file.readAsStringSync()) as Map<String, dynamic>;

      for (final key in keysOf(AppLanguage.kk)) {
        final meta = json['@$key'] as Map<String, dynamic>?;
        expect(
          meta?['description'],
          isNotNull,
          reason: 'ключ $key без описания',
        );
      }
    });

    test('русская и английская локали переведены, а не скопированы', () {
      final kk = stringsOf(AppLanguage.kk);

      for (final language in [AppLanguage.ru, AppLanguage.en]) {
        final strings = stringsOf(language);
        final copied = strings.entries
            .where((entry) => entry.value == kk[entry.key])
            .map((entry) => entry.key)
            .toSet();

        // Часть строк совпадает с казахскими законно: бренд и названия языков
        // на себе самих — а в русском ещё и заимствования, которые в обоих
        // языках пишутся одинаково. Всё остальное совпадать не должно.
        expect(
          copied.difference({
            'appTitle',
            'languageNameKk',
            'languageNameRu',
            'languageNameEn',
            // Минута матча — это число со штрихом: обозначение международное,
            // переводить в нём нечего.
            'matchMinute',
            // Минута и статус через точку-разделитель: порядок и знак те же,
            // переводится только подставляемый статус.
            'matchLiveStatusLine',
            // «Фэнтези» — заимствование, в kk и ru пишется одинаково.
            'pushChannelFantasyName',
            // Подпись экрана загрузки — то же заимствование «фэнтези-футбол».
            'launchTagline',
            // Тире вместо отсутствующего значения — типографика, не текст.
            'valueMissing',
            // Буквы формы последних матчей: международная запись, одинаковая
            // во всех локалях (решение kickoff этапа 5 — в казахском «жеңіс»
            // и «жеңіліс» начинаются одинаково, однобуквенное сокращение
            // получилось бы неоднозначным).
            'formLetterWin',
            'formLetterDraw',
            'formLetterLoss',
            // Счёт матча — две цифры и разделитель: переводить нечего, но
            // строка живёт в ARB, чтобы разделитель не оказался склейкой
            // в коде.
            'matchScore',
            // Лига и сезон в подвале профиля — по той же причине: оба значения
            // приходят готовыми (название бэкенд уже локализовал), в строке
            // локали живёт только разделитель.
            'leagueSeasonSummary',
            // Пример номера в пустом поле входа: цифры, код страны и
            // пробелы. Живёт в ARB, потому что формат номера локализуем в
            // принципе, но для трёх наших локалей он один и тот же.
            'signInPhoneHint',
            // Счётчик состава — два числа и косая черта. Живёт в ARB по той
            // же причине, что и счёт матча: разделитель не должен оказаться
            // склейкой в коде.
            'fantasySquadCount',
            // Строка лиги: участники и место, между ними та же точка. Третий
            // шаблон этого вида — заведён, когда i18n-sweep нашёл здесь
            // склейку в коде.
            'leagueCardSummary',
            // Подзаголовок панели игрока: амплуа и клуб через запятую. Оба
            // значения приходят уже локализованными, в строке живёт один
            // разделитель — тот же случай, что и три шаблона выше.
            'fantasyPanelSubtitle',
            // Карточка места скринридеру: фамилия и амплуа через запятую.
            // Оба значения приходят готовыми (амплуа — из `position.label`,
            // то есть уже локализованное), в строке живёт только запятая.
            'fantasySlotSemantics',
            // Футбольные заимствования, которые в казахском и русском пишутся
            // одинаково: «форма» игрока и «дисквалификация». Так их пишет и
            // казахскоязычная спортивная пресса, и КФФ; переводить их
            // описательно («ойын пішіні») значило бы завести в интерфейсе
            // термин, которого болельщик в новостях не встречает.
            'fantasyPickFormLabel',
            'availabilityStatusSuspended',
            // Название фишки §4.1: имя собственное, принятое в фэнтези-футболе
            // во всём мире. Переводить его значило бы завести четвёртое слово
            // для того, что игроки знают под одним.
            'fantasyChipWildcard',
            // «Турнир» и «Клуб» — слова, которые в казахском и русском
            // пишутся одинаково (первый — решение kickoff этапа 6b, чтобы
            // «Таблица» не повторялась на экране трижды).
            'standingsSegmentTable',
            'fantasyFilterClubTitle',
            if (language == AppLanguage.en) ...{
              // Сокращения колонок таблицы: у лиги казахских нет, поэтому в
              // казахской локали стоят международные — те же, что в
              // английской (решение kickoff этапа 5).
              'standingsColumnPlayed',
              'standingsColumnWins',
              'standingsColumnDraws',
              'standingsColumnLosses',
              'standingsColumnGoalsFor',
              'standingsColumnGoalsAgainst',
              'standingsColumnGoalDifference',
              'standingsColumnPoints',
            },
            if (language == AppLanguage.ru) ...{
              'profileAccountSectionTitle', // аккаунт
              'profilePhoneTitle', // телефон
              'standingsColumnClub', // клуб
              'standingsColumnForm', // форма
              'teamTitle', // клуб
              'eventGoal', // гол
              'navFantasy', // фэнтези
              'navProfile', // профиль
              'profileTitle',
              'tournamentKindLeague', // лига
              'tournamentKindCup', // кубок
              'playerLegionnaire', // легионер
              'matchTitle', // матч
              'matchFactStadium', // стадион
              'lineupFormation', // схема
              'lineupCaptain', // капитан
              'fantasyBudgetLabel', // бюджет
              // Повязки фэнтези. Отдельно от `lineupCaptain`, хотя слово то
              // же: там капитан МАТЧА из заявки клуба, здесь — капитан
              // фэнтези, чьи очки удваиваются (§4.1). Понятия разные, и
              // сойтись им позволено только в этих двух локалях.
              'fantasyCaptain', // капитан
              'fantasyViceCaptain', // вице-капитан
              'fantasyCaptainShort', // К
              'fantasyViceCaptainShort', // ВК
              // Сокращения минут и секунд в казахском и русском совпадают.
              'fantasyCountdownMinutes',
              // Подписи расшифровки очков (§4.3). «Гол» и «минут» — те же
              // слова в обоих языках, «капитан» и «фишка» — заимствования,
              // уже принятые в казахском интерфейсе (fantasyCaptain,
              // fantasyChipPlayedToast выше по файлу).
              'ruleGoal', // гол
              'rulePlayed60', // 60+ минут
              'pointsCaptainBonus', // капитан ×N
              'pointsChipPlayed', // фишка
              // Лиги (§4.4). «Мини-лига» и «лига» — те же заимствования, что
              // и `tournamentKindLeague` выше; «команда» — что и
              // `fantasyTeamNameLabel`; «тур» в казахском интерфейсе стоит с
              // недели 3 (`roundLabel` — «{round}-тур»).
              'leagueKindMini', // мини-лига
              'leagueTitleFallback', // лига
              'leagueColumnTeam', // команда
              'leagueColumnRound', // тур
            },
          }),
          isEmpty,
          reason: 'в ${language.code} остались казахские строки',
        );
      }
    });
  });
}
