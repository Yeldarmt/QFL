import 'package:qfl/api/export.dart';

/// Разделитель фамилии и инициала: «Жумаханов А.».
const _initialSuffix = '.';

/// Имя игрока для узкой колонки: «Фамилия И.».
///
/// Пустое имя — одна фамилия; пустая фамилия — полное имя игрока как пришло,
/// потому что «И.» без фамилии никого не называет. Фамилия и имя — в форме
/// источника, а не локализованное `name`: так же подписано поле состава
/// (`squad_field.dart`), и один игрок не должен зваться по-разному на поле и в
/// составе матча.
String playerShortName(PlayerShort player) {
  final last = player.lastName.trim();
  if (last.isEmpty) return player.name;
  final first = player.firstName.trim();
  if (first.isEmpty) return last;
  // `characters` не нужен: инициал — первая руна, а не кодовая единица, иначе
  // имя на суррогатной паре превратилось бы в половину символа.
  final initial = String.fromCharCode(first.runes.first).toUpperCase();
  return '$last $initial$_initialSuffix';
}
