# deps-audit — этап 6c (иконка и заставка)

База: HEAD `f7aafee`, этап незакоммичен. Отчёт сохранён оркестратором по тексту агента (агент файл не записал).

Зависимостей добавлено: 0 — `pubspec.yaml` / `pubspec.lock` в дифе не менялись.
Дельта веса (сырые PNG): Android mipmap +27 460 Б (API < 26, обязательны), iOS LaunchImage +25 968 Б, AppIcon ×3 — 192 871 Б (в `Assets.car` сжимается, не мерялось). `--analyze-size` не снимали.

## Находки

| # | Ассет | Что | Предложение | Severity |
|---|---|---|---|---|
| 1 | `ios/Runner/Assets.xcassets/LaunchImage.imageset/LaunchImage{,@2x,@3x}.png` | три растра при наличии SVG-исходника | один PDF/SVG-imageset с «Preserve Vector Data» (проверить сборкой), ~26 КБ | low |

## Проверено и чисто

- `AppIcon.png` 1024×1024, `hasAlpha: no`; `-dark`/`-tinted` с альфой — штатно для iOS 18.
- Все ассеты со ссылками: AppIcon ×3 — `Contents.json`; LaunchImage ×3 — imageset + `LaunchScreen.storyboard` (96×96); mipmap ×5 — манифест `@mipmap/ic_launcher` + `mipmap-anydpi-v26/ic_launcher.xml`; `ic_launcher_*`, `splash_mark`, `splash_icon`, `qfl_background` — используются.
- Размеры mipmap по плотностям 48/72/96/144/192.
- Удалённые `Icon-App-*.png` (17), `values-night/styles.xml`, `drawable-v21/launch_background.xml` — ссылок не осталось.
- Новых шрифтов нет; `launch_screen.dart` задаёт `fontWeight` и `FontVariation.weight(800)` на уже подключённом Inter.
- `mobile/tool/brand/` не в assets pubspec, Dart-импортов нет; `render.sh` — headless Chrome + `sips`, dev-инструменты macOS.
- CLAUDE.md «логотипы/внешние изображения»: знак собственный, без символики КФФ/клубов/госгерба.
