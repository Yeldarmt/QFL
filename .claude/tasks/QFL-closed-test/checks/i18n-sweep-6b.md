# i18n-sweep, этап 6b (QFL-closed-test)

Механизм: Flutter gen-l10n, ARB kk (шаблон) / ru / en, `AppL10n.of(context)`.

Находок класса хардкод / динамический ключ / формат без локали / склейка / плюрализация: нет.

| # | Находка | file:line | Класс | Фикс |
|---|---------|-----------|-------|------|
| 1 | en `clubBattleHowItWorks` звучит калькой с ru ("faces its opponent from the KPL calendar", "You pick the club... a change takes effect") | app_en.arb:1164 | текст (низкая) | "Each round your club plays an opponent from the KPL fixture list. A club's score is the average points of its fans. Pick your club in your profile; a change applies from the next round." |
| 2 | Allowlist `copied` в arb_completeness_test: `standingsSegmentTable` и `fantasyFilterClubTitle` в общем списке, т.е. разрешены и для en (там строки различаются, так что тест не ослаблен по факту) | arb_completeness_test.dart:144 | замечание (инфо) | при желании перенести в ветку `language == ru` |

Сводка по языкам: kk 504 ключа, ru 504, en 504; +4 новых ключа в каждом, `standingsSegmentTable` изменён во всех трёх.
Осознанно не переводится: `standingsSegmentTable` kk=ru="Турнир", `fantasyFilterClubTitle` kk=ru="Клуб".
