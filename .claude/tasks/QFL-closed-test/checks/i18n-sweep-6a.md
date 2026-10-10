# i18n-sweep, QFL-closed-test, этап 6a

Механизм: mobile ARB (`mobile/lib/l10n/arb/`, kk/ru/en), gen_l10n.

Находок нет (хардкод, неполная локаль, динамический ключ, формат без локали, склейка, плюрализация).

Смотрел: squad_field.dart (_PointsBand), round_points_body.dart, fantasy_screen.dart (_NoOpenRound), squad_points.dart, round_choice.dart, points_screen.dart, matches/*, три ARB, setup_standing_zones.py (только цвет), сгенерированные app_l10n*.dart.

## Языки
- ключ `fantasySlotPointsSemantics`: kk +1, ru +1, en +1 (с @-описанием и placeholder int); сгенерирован во всех трёх, используется в squad_field.dart:1128.
- Остальные ключи (pointsCameOn/WentOff/NotCounted/NotCountedYet, roundLabel) уже есть во всех трёх.

## Плюрализация
- ru: one/few/many/other заданы полностью (1 очко, 2 очка, 5 очков, дробные -> очка). Корректно; ICU берёт модуль, отрицательные тоже.
- en: one/other, корректно.
- kk: только `other{{points} ұпай}`. Валидно (форма не меняется после числа). Стилистическое отличие: остальные kk-плюралы проекта пишут `one{..}other{..}` с одинаковым текстом (fantasyTransferCost и др.). Не дефект; по желанию выровнять.

## Осознанно не переводится
- Прочерк «—» на карточке без очков: типографский знак, не слова; вслух заменяется pointsNotCountedYet.
- Число очков глазами через plainPoints(value, l10n.localeName) - локаль передана.
- Имена зон в setup_standing_zones.py не менялись (только цвет #C9A227).
- Тест-данные и doc-комментарии на русском.
