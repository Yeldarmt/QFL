#!/bin/sh
# Кладёт в собранное приложение плист Firebase, выписанный на bundle ID этой сборки.
#
# Плистов два, оба вне git: `GoogleService-Info.plist` — приложение `kz.qfl.qfl`,
# `GoogleService-Info-dev.plist` — бета закрытого теста `kz.qfl.qfl.beta` на чужом Team ID
# (QFL-closed-test, этап 4). Выбор по bundle ID, а не по Debug/Release: бета собирается и
# отладочной на устройство, и релизной в TestFlight, а Firebase с чужим BUNDLE_ID молча не
# выдаёт FCM-токен — пуши не доходят без единой ошибки. Поэтому несовпадение здесь валит сборку.
set -eu

dest="${TARGET_BUILD_DIR}/${UNLOCALIZED_RESOURCES_FOLDER_PATH}/GoogleService-Info.plist"

for candidate in "${SRCROOT}"/Runner/GoogleService-Info*.plist; do
  [ -f "$candidate" ] || continue
  bundle_id=$(/usr/libexec/PlistBuddy -c "Print BUNDLE_ID" "$candidate" 2>/dev/null || true)
  if [ "$bundle_id" = "$PRODUCT_BUNDLE_IDENTIFIER" ]; then
    cp "$candidate" "$dest"
    echo "Firebase: $(basename "$candidate") → $PRODUCT_BUNDLE_IDENTIFIER"
    exit 0
  fi
done

echo "error: нет плиста Firebase для $PRODUCT_BUNDLE_IDENTIFIER в ios/Runner/GoogleService-Info*.plist (deploy/README.md, «Сборки приложения для закрытого теста»)" >&2
exit 1
