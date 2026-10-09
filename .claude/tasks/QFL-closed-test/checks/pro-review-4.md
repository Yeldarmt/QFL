# pro-review этап 4 (stage mode, база HEAD 80a545f, 26 изменённых + 4 новых файла)
Находок critical/major/minor: 0. Nit: 1. Отброшено при перепроверке: 3.
Nit: mobile/lib/features/auth/sign_in_controller.dart:~215 — signInWithTelegram проверяет clientId до isBusy (раньше после); поведение эквивалентно, правка не нужна.
AC-4.3 PASS — Runner использует $(QFL_BUNDLE_ID) (project.pbxproj:502,687,710), Debug/Release.xcconfig = kz.qfl.qfl, beta только в .example и gitignored Beta.local.xcconfig (mobile/.gitignore:76); DEVELOPMENT_TEAM в трекаемых файлах нет (git grep).
AC-4.5 PASS — flutter analyze: No issues; flutter test: +727 ~1.
AC-4.6 (статика) PASS — Runner.entitlements:6 $(QFL_APS_ENVIRONMENT); Debug.xcconfig:10 development; Release.xcconfig:14 production, :17 [config=Profile] development; Profile базируется на Release.xcconfig (pbxproj:490).
AC-4.7 PASS — apple_auth.dart:~57 canceled -> null; sign_in_controller.dart (_signInExternally) null -> без ошибки; AppleSignInFailed -> externalFailed -> ARB signInAppleFailed; тесты sign_in_apple_test.dart (отмена, отказ SDK, apple_token_invalid) зелёные.
AC-4.8 PASS по статике — api_views.py:79 bool(settings.QFL_APPLE_CLIENT_IDS); docs/openapi.yaml +apple_sign_in_enabled (+required); lib/api/models/config.dart; backend/tests/test_accounts_apple.py TestAppleButtonVisibility. Backend lint/type/pytest мной не запускались (нет ruff/python в окружении агента).
Telegram: поведение не изменилось (telegramFailed -> externalFailed.telegram, тот же текст ARB, отмена молча, isBusy-защита сохранена).
pbxproj: кроме CocoaPods-интеграции (Pods-фазы, Pods-RunnerTests xcconfig, удаление SwiftPM-ссылки) — только замена bundle ID у Runner.
Порядок кнопок: телефон -> «немесе» -> Apple -> Telegram, тест проверяет телефон выше Apple.
Вердикт: Approve.
