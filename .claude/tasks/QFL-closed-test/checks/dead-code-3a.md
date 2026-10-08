# dead-code, QFL-closed-test, этап 3a

Итог: 0 удалить / 0 под вопросом. Осиротевшего дифом кода нет.

Смотрел: match_header.dart (Wrap -> две строки), squad_field.dart (Wrap -> Row/IntrinsicHeight, _BenchRow), push_host.dart (_go), match_screen.dart (ConsumerStatefulWidget), ARB-ключи, тесты. `flutter analyze` по затронутым путям: No issues found.

## Осознанно оставлено
- ARB `matchMinute`: в шапке последний call-site убран, но живёт в match_lineups.dart:194, match_timeline.dart:56, match_card.dart:131; запись в arb_completeness_test - исключение для международного обозначения.
- `PositionLabel`, `SquadSlot`, `slotWidthFor` в squad_field.dart: используются в новых рядах скамейки/линии.
- Новые ключи matchLiveStatusLine, timelineEmptyLiveBody, pushChannelMatchName/FantasyName: по 1 call-site, во всех трёх ARB.
- Новые файлы notification_channels.dart, push_navigation.dart: подключены (push_host, push_providers, тесты); осиротеть не могли.
- `_FillHeight`, `_NameBand`, `_LastName`: по call-site внутри squad_field.dart.
- Тесты: удалены только два expect по '16′'/'55′' (заменены новым форматом), хелперов не осиротело.
