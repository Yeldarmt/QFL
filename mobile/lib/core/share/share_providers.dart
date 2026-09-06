import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/analytics/analytics_providers.dart';
import 'package:qfl/core/share/card_renderer.dart';
import 'package:qfl/core/share/share_channel.dart';
import 'package:qfl/core/share/share_service.dart';

/// Рендерер карточек. Подменяется в тестах: снимок требует настоящих кадров.
final cardRendererProvider = Provider<CardRenderer>(
  (ref) => const CardRenderer(),
);

/// Канал системного листа. Подменяется в тестах: платформенного канала там нет.
final shareChannelProvider = Provider<ShareChannel>(
  (ref) => const SystemShareChannel(),
);

/// Сервис шеринга карточкой.
final shareServiceProvider = Provider<ShareService>(
  (ref) => ShareService(
    renderer: ref.watch(cardRendererProvider),
    channel: ref.watch(shareChannelProvider),
    analytics: ref.watch(analyticsProvider),
  ),
);
