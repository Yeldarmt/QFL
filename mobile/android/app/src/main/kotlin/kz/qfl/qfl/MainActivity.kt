package kz.qfl.qfl

import android.app.NotificationChannel
import android.app.NotificationManager
import android.os.Build
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, NOTIFICATION_CHANNELS)
            .setMethodCallHandler { call, result ->
                if (call.method == "sync") {
                    // Имена приходят только из ARB: своего текста здесь нет,
                    // поэтому без них канал не создаётся, а Dart получает ошибку.
                    val match = call.argument<String>("match")
                    val fantasy = call.argument<String>("fantasy")
                    if (match == null || fantasy == null) {
                        result.error("missing_names", "match and fantasy names are required", null)
                    } else {
                        syncChannels(match = match, fantasy = fantasy)
                        result.success(null)
                    }
                } else {
                    result.notImplemented()
                }
            }
    }

    // Идентификаторы совпадают с backend/apps/devices/push_categories.py.
    // Повторный createNotificationChannel с тем же id обновляет только имя:
    // важность после создания меняет лишь пользователь.
    private fun syncChannels(match: String, fantasy: String) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return
        val manager = getSystemService(NotificationManager::class.java) ?: return
        manager.createNotificationChannel(
            NotificationChannel(CHANNEL_MATCH, match, NotificationManager.IMPORTANCE_HIGH),
        )
        manager.createNotificationChannel(
            NotificationChannel(CHANNEL_FANTASY, fantasy, NotificationManager.IMPORTANCE_DEFAULT),
        )
        // Запасной канал FCM («Miscellaneous») остался у установок до своих каналов и висел бы
        // в настройках пустым. Если FCM понадобится снова, он создаст его сам.
        manager.deleteNotificationChannel(CHANNEL_FCM_FALLBACK)
    }

    private companion object {
        const val NOTIFICATION_CHANNELS = "kz.qfl.qfl/notification_channels"
        const val CHANNEL_MATCH = "qfl_match"
        const val CHANNEL_FANTASY = "qfl_fantasy"
        const val CHANNEL_FCM_FALLBACK = "fcm_fallback_notification_channel"
    }
}
