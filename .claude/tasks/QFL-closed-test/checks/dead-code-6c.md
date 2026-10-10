# dead-code, QFL-closed-test, этап 6c (иконка и заставка)

База: HEAD f7aafee, диф этапа незакоммичен (tracked + untracked). Тул `unused_code` не использовался (ассеты и XML, не Dart-символы), работа грепом.

Итог: 0 удалить / 1 под вопросом.

## Находки на удаление
Нет.

## Под вопросом
| # | Что | Где | Почему | Как проверено |
|---|-----|-----|--------|---------------|
| 1 | `STAGES.md.bak` (untracked) | .claude/tasks/QFL-closed-test/STAGES.md.bak | Не сирота дифа, а артефакт правки журнала; в .gitignore нет, при `git add -A` попадёт в коммит | `git status`; начало совпадает с STAGES.md на HEAD. Не удалял и не сверял целиком, убрать/не добавлять решает оркестратор |

## Проверено, сирот нет
| Что | Как проверено |
|---|---|
| iOS `Icon-App-*.png` (удалены) | Contents.json теперь ссылается только на AppIcon/-dark/-tinted; pbxproj держит лишь `ASSETCATALOG_COMPILER_APPICON_NAME = AppIcon`; grep по `Icon-App` в mobile/ (без build/Pods) — 0 ссылок |
| Android `drawable-v21/launch_background.xml`, `values-night/styles.xml` (удалены) | grep `drawable-v21`, `values-night` — 0; манифест ссылается на `@style/LaunchTheme`, `@style/NormalTheme`, `@mipmap/ic_launcher`; все стили определены в `values/styles.xml` и `values-v31/styles.xml` |
| `drawable/launch_background.xml` | используется `LaunchTheme` в values/styles.xml |
| `splash_mark.xml` | ссылка из `launch_background.xml` |
| `splash_icon.xml` | ссылка из `values-v31/styles.xml` (`windowSplashScreenAnimatedIcon`) |
| `ic_launcher_background/foreground/monochrome.xml` | ссылки из `mipmap-anydpi-v26/ic_launcher.xml` |
| `mipmap-*/ic_launcher.png` | манифест `@mipmap/ic_launcher`, фолбэк для Android < 8; рендерятся `render.sh` из `icon_legacy.svg` |
| `qfl_background` (values/colors.xml) | launch_background, обе NormalTheme, values-v31 LaunchTheme |
| `mobile/tool/brand/*.svg` (6 шт.) | `render.sh` перебирает `icon icon_dark icon_tinted icon_legacy splash_mark`; `icon.svg` читает цикл рендера как `icon` (и JPEG-ветка), все 6 задействованы |
| iOS LaunchImage (3 PNG) и LaunchScreen.storyboard | storyboard `image="LaunchImage"`, 96x96; render.sh пишет 96/192/288 |
| `LaunchImage.imageset/README.md` | стандартный текст шаблона Flutter, ссылок на удалённое нет, не менялся |
| `LaunchScreen`, `StartupGate`, `StartupGate.patience` | `app.dart` использует StartupGate, он использует LaunchScreen; тест startup_gate_test.dart; упоминания в config_provider/update_providers — только комментарии, актуальные |
| `_CentreMarkings` константы (captionY, _centreY, _circleRadius, _boxWidth, _boxDepth, _lineWidth, _ballRadius, _pulseSpread) | все читаются в launch_screen.dart; `AppColors.pitchLine` существует и используется |
| ARB `launchTagline` (kk/ru/en) | используется в launch_screen.dart; добавлен в исключения arb_completeness_test; сгенерированные app_l10n*.dart в .gitignore |

## Осознанно оставлено
- Дубль знака в SVG, векторных XML и Dart-рисовании: намеренно (комментарий в render.sh), каждый слой используется на своей платформе или экране.
- Комментарий в config_provider/update_providers про гейт обновлён диффом, устаревших формулировок не осталось.
- Мёртвого кода внутри изменённых функций нет: `StartupGate.build` — ранний `return` при `_lifted`, ветки достижимы.
