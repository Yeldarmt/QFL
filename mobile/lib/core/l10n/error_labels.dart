import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Подписи машинных кодов отказа, которые бэкенд кладёт в конверт ошибки.
///
/// Код нужен именно машинный: сообщения отказов на сервере русские, а интерфейс
/// по умолчанию казахский (§3.1), поэтому `detail` пользователю не показывается
/// вовсе — он для логов и разбора инцидентов. Подпись собирает клиент, и это
/// единственный способ показать причину на языке интерфейса
/// (`backend/apps/fantasy/errors.py:8-11` объявляет тот же договор со стороны
/// сервера).
///
/// Перевод кода в подпись — явный `switch`, как в `enum_labels.dart`. Ключ
/// локали НЕ склеивается из кода (`'error_$code'`): такой ключ не проверяется
/// ни компилятором, ни `gen-l10n`, и опечатка всплывает у пользователя, а не на
/// сборке. Цена приёма — эта простыня; выгода — незаведённый ключ ловится
/// сборкой.
///
/// Реестр выверен по коду бэкенда на kickoff этапа 1 недели 6
/// (`grep default_code=` и `code="…"` по `backend/apps` и `backend/config`),
/// а не по памяти: прежний счёт в плане недели расходился с действительным.
extension ApiDomainErrorLabel on ApiDomainError {
  /// Подпись отказа на текущем языке.
  ///
  /// Незнакомый код — не повод молчать: показывается общая подпись, а сам код
  /// пользователю не выводится, он ему ничего не сообщает. Такое случается при
  /// двух живых версиях приложения, когда сервер уже завёл новый отказ.
  String label(AppL10n l10n) => knownLabel(l10n) ?? l10n.errorGeneric;

  /// Своя подпись этого кода или `null`, если код нам незнаком.
  ///
  /// Отличать «код назван и понят» от «код есть, но мы его не знаем» нужно не
  /// для текста — [label] в обоих случаях скажет общее, — а для того, чтобы
  /// экран решил, предлагать ли повтор. Понятый отказ повторять бессмысленно:
  /// «серия ещё не началась» не изменится от второй попытки. С незнакомым
  /// наоборот — мы не знаем, изменится ли, и отнимать кнопку, показывая при
  /// этом текст «попробуйте ещё раз», значит обещать невозможное.
  ///
  /// Найдено pro-review всей ветки на живом пути: глобальный обработчик
  /// бэкенда заворачивает в конверт `{code}` ЛЮБОЙ отказ, включая обычный 404,
  /// и `/teams/0` — штатный фоллбэк роутера для битой ссылки на клуб — давал
  /// экран без выхода.
  String? knownLabel(AppL10n l10n) => switch (code) {
    // Состав: пятнадцать, скамейка, схема, бюджет, клубы (§4.1).
    'squad_size' => l10n.errorSquadSize,
    'squad_bench' => l10n.errorSquadBench,
    'squad_duplicate' => l10n.errorSquadDuplicate,
    'squad_scheme' => l10n.errorSquadScheme,
    'squad_invalid' => l10n.errorSquadInvalid,
    'formation_invalid' => l10n.errorFormationInvalid,
    'player_not_in_series' => l10n.errorPlayerNotInSeries,
    'budget_exceeded' => l10n.errorBudgetExceeded,
    'club_limit' => l10n.errorClubLimit,

    // Команда и тур.
    'team_not_found' => l10n.errorTeamNotFound,
    'team_exists' => l10n.errorTeamExists,
    'squad_hidden' => l10n.errorSquadHidden,
    'round_not_found' => l10n.errorRoundNotFound,
    'round_foreign_series' => l10n.errorRoundForeignSeries,
    'round_locked' => l10n.errorRoundLocked,
    'series_not_started' => l10n.errorSeriesNotStarted,

    // Фишки (§4.1).
    'chip_unavailable' => l10n.errorChipUnavailable,
    'chip_spent' => l10n.errorChipSpent,

    // Лиги (§4.4).
    'league_code_invalid' => l10n.errorLeagueCodeInvalid,
    'league_foreign_series' => l10n.errorLeagueForeignSeries,
    'league_full' => l10n.errorLeagueFull,
    'league_not_found' => l10n.errorLeagueNotFound,

    // Вход (§4.5).
    'phone_invalid' => l10n.errorPhoneInvalid,
    'sms_quota_exceeded' => l10n.errorSmsQuotaExceeded,
    'code_expired' => l10n.errorCodeExpired,
    'code_invalid' => l10n.errorCodeInvalid,
    'apple_token_invalid' => l10n.errorAppleTokenInvalid,
    'telegram_token_invalid' => l10n.errorTelegramTokenInvalid,
    // Ставка на адрес, а не на номер: `sms_quota_exceeded` выше считает
    // сам телефон (три кода в час), а этот код приходит от throttle DRF
    // `sms_code` — пять запросов в час с одного адреса, ответ 429. Разные
    // подписи потому, что действие пользователя разное: квоту номера он
    // исчерпал сам, ставку адреса можно исчерпать чужими запросами из
    // общего Wi-Fi, и «слишком часто ВЫ запрашивали» тогда неправда.
    'throttled' => l10n.errorThrottled,

    // Разбор параметров запроса.
    'invalid_parameter' => l10n.errorInvalidParameter,

    // Запасные коды сервера: `error` — отказ без своего класса,
    // остальные три — базы иерархий, до которых доходит только то, что
    // забыли уточнить. Все означают дефект, а не действие пользователя,
    // и подписываются одинаково.
    // Запасные коды сервера тоже дают `null`, а не общую подпись: они
    // означают дефект на стороне сервера, а не действие пользователя, —
    // то есть повтор как раз может помочь.
    'error' || 'domain_error' || 'fantasy_error' || 'account_error' => null,
    _ => null,
  };

  /// Пройдёт ли этот отказ сам, если просто подождать.
  ///
  /// Исключение из правила «понятый отказ повторять нечего» ([knownLabel]):
  /// ограничение частоты снимается временем и ничем больше, поэтому кнопку
  /// повтора у такого отказа отнимать нельзя — именно ожидание и повтор
  /// человеку и остаются.
  ///
  /// Долг недели 6, снятый на этапе 1 недели 7. Дело не в экране входа, где у
  /// повтора своя пауза: ставки `anon` (120/мин) и `user` (300/мин) стоят на
  /// ВСЁМ API (`backend/config/settings/base.py:176-183`), а за NAT оператора
  /// квоту `anon` делят разные люди — то есть 429 достаёт таблицу и матчи в
  /// день тура, и там экран оставался без выхода.
  ///
  /// Список именно из ставок, а не «всё, что похоже на временное»:
  /// `round_locked` тоже про время, но ожидание там делает хуже, а не лучше.
  ///
  /// `sms_quota_exceeded` здесь сознательно НЕТ, хотя он тоже снимается
  /// временем. Две причины, и обе нашёл pro-review этапа: до этого экрана он не
  /// доезжает вовсе (квоту номера показывает форма входа своим механизмом), а
  /// если однажды доедет — окажется хуже, чем без него. Это доменный отказ
  /// (`apps/accounts/errors.py:28`), а не `Throttled` DRF, поэтому `Retry-After`
  /// он не несёт: человек получил бы активную кнопку и ни слова о том, что
  /// ждать придётся до суток (`QFL_SMS_PER_PHONE_DAY`).
  bool get waitHelps => switch (code) {
    // Ставка адреса или пользователя — 429 от DRF, с `Retry-After`.
    'throttled' => true,
    _ => false,
  };

  /// Сколько ждать до повтора, словами, или `null` — если сервер не сказал.
  ///
  /// Источник один — заголовок `Retry-After`, разобранный в [retryAfter]. Своей
  /// догадки здесь нет намеренно: назвать паузу, которую сервер не называл,
  /// значит обещать за него.
  ///
  /// Остаток округляется ВВЕРХ, в отличие от отсчёта до дедлайна, где он
  /// обрезается вниз. Причина обратная той же: там заниженный остаток отнимал
  /// бы у человека время на правку состава, здесь заниженная пауза приведёт
  /// его к повтору раньше срока — то есть ко второму такому же отказу.
  String? retryDelayLabel(AppL10n l10n) {
    final wait = retryAfter;
    if (wait == null) return null;

    final seconds =
        (wait.inMilliseconds / Duration.millisecondsPerSecond).ceil();
    if (seconds < Duration.secondsPerMinute) {
      return l10n.errorRetryAfterSeconds(seconds);
    }
    return l10n.errorRetryAfterMinutes(
      (seconds / Duration.secondsPerMinute).ceil(),
    );
  }
}

/// Подпись отказа запроса на языке интерфейса.
///
/// Доменный отказ говорит за себя машинным кодом, всё остальное — сеть,
/// пятисотка, неразобранный ответ — общей подписью: пользователю в этих
/// случаях сказать нечего, кроме «не получилось». [fallback] позволяет экрану
/// сказать это своими словами («Құрам сақталмады»), когда общая подпись
/// слишком обща.
///
/// Здесь, а не в каждом экране: один и тот же `switch` уже разошёлся бы между
/// сохранением состава и включением фишки — а это один и тот же вопрос «что
/// показать человеку, когда запрос не прошёл».
String apiErrorLabel(ApiException error, AppL10n l10n, {String? fallback}) =>
    switch (error) {
      final ApiDomainError domain => domain.label(l10n),
      _ => fallback ?? l10n.errorGeneric,
    };

/// Что показать под полем ввода, когда запрос не прошёл.
///
/// Порядок не произволен и разошёлся бы, будь он выписан в каждой форме.
/// Сообщение сервера о САМОМ поле идёт первым: оно конкретнее подписи кода
/// («не более 64 символов» против «неверный состав»), и обычный валидатор DRF
/// приезжает именно им — доменного кода у него нет вовсе. Дальше подпись
/// доменного кода, и только потом [fallback]: «400» пользователю не говорит
/// ничего.
///
/// Здесь, а не в форме, потому что форм с полями ввода в приложении уже
/// четыре — вход по телефону, заведение команды, создание мини-лиги и
/// вступление по коду, — и однажды они уже расходились: `fields` читала одна
/// из двух (докстрока [ApiFieldMessage]).
String? formFieldError(
  ApiException? failure,
  AppL10n l10n, {
  required String field,
  required String fallback,
}) {
  if (failure == null) return null;
  if (failure.fieldMessage(field) case final message?) return message;
  return apiErrorLabel(failure, l10n, fallback: fallback);
}
