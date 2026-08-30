import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/qfl_api.dart';
import 'package:qfl/core/api/api_client.dart';
import 'package:qfl/core/settings/settings_providers.dart';

/// Клиент API приложения.
///
/// Язык подставляется функцией, а не значением: заголовок `Accept-Language`
/// должен брать текущий выбор на каждом запросе, иначе после переключения
/// языка справочные данные продолжали бы приходить на старом.
final apiProvider = Provider<QflApi>(
  (ref) => createApiClient(currentLanguage: () => ref.read(languageProvider)),
);
