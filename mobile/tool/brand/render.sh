#!/usr/bin/env bash
# Растровые иконки и картинка заставки из SVG-исходников этой папки.
#
# Запускать вручную после правки знака: `mobile/tool/brand/render.sh`.
# Рисует headless Chrome, уменьшает `sips` — оба есть на маке разработчика,
# зависимость в проект не добавляется. Векторные слои Android
# (`res/drawable/ic_launcher_*.xml`, `splash_mark.xml`) правятся руками
# вместе с SVG: геометрия та же, viewBox 100 → 108 dp адаптивной иконки.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
mobile="$(cd "$here/../.." && pwd)"
chrome="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

render() { # <svg> <png 1024>
  "$chrome" --headless --disable-gpu --hide-scrollbars \
    --default-background-color=00000000 --window-size=1024,1024 \
    --screenshot="$2" "file://$here/$1" 2>/dev/null
}

resize() { # <src> <side> <dst>
  sips -z "$2" "$2" "$1" --out "$3" >/dev/null
}

for name in icon icon_dark icon_tinted icon_legacy splash_mark; do
  render "$name.svg" "$tmp/$name.png"
done

# iOS: одна картинка 1024 на все размеры плюс тёмная и тонированная (iOS 18).
# Основная обязана быть без альфа-канала — App Store отклоняет иконку с ним,
# поэтому она проходит через JPEG.
ios="$mobile/ios/Runner/Assets.xcassets"
sips -s format jpeg "$tmp/icon.png" --out "$tmp/icon.jpg" >/dev/null
sips -s format png "$tmp/icon.jpg" --out "$ios/AppIcon.appiconset/AppIcon.png" >/dev/null
cp "$tmp/icon_dark.png" "$ios/AppIcon.appiconset/AppIcon-dark.png"
cp "$tmp/icon_tinted.png" "$ios/AppIcon.appiconset/AppIcon-tinted.png"

# Знак системной заставки iOS — 96 pt.
resize "$tmp/splash_mark.png" 96 "$ios/LaunchImage.imageset/LaunchImage.png"
resize "$tmp/splash_mark.png" 192 "$ios/LaunchImage.imageset/LaunchImage@2x.png"
resize "$tmp/splash_mark.png" 288 "$ios/LaunchImage.imageset/LaunchImage@3x.png"

# Android < 8: адаптивных иконок нет, launcher берёт PNG 48 dp.
res="$mobile/android/app/src/main/res"
for pair in mdpi:48 hdpi:72 xhdpi:96 xxhdpi:144 xxxhdpi:192; do
  resize "$tmp/icon_legacy.png" "${pair#*:}" "$res/mipmap-${pair%%:*}/ic_launcher.png"
done
