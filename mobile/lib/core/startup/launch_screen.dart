import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_colors.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/theme/app_typography.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Экран загрузки после системной заставки: центр поля во весь экран.
///
/// Продолжает знак «Алаң-Ф» (`mobile/tool/brand/`): средняя линия и
/// центральный круг — та же буква «Ф», что на иконке, мяч на центральной
/// точке пульсирует, пока `StartupGate` ждёт конфиг. Надпись лежит поверх
/// средней линии и прерывает её фоном экрана.
class LaunchScreen extends StatefulWidget {
  /// Создаёт экран загрузки.
  const LaunchScreen({super.key});

  @override
  State<LaunchScreen> createState() => _LaunchScreenState();
}

class _LaunchScreenState extends State<LaunchScreen>
    with SingleTickerProviderStateMixin {
  late final AnimationController _pulse = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 1600),
  );

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    // «Уменьшить движение» в системе — мяч стоит: пульс здесь украшение, а
    // не единственный признак того, что приложение живо.
    if (MediaQuery.disableAnimationsOf(context)) {
      _pulse.stop();
    } else if (!_pulse.isAnimating) {
      _pulse.repeat();
    }
  }

  @override
  void dispose() {
    _pulse.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final theme = Theme.of(context);

    return Scaffold(
      body: Stack(
        fit: StackFit.expand,
        children: [
          CustomPaint(
            painter: _CentreMarkings(
              pulse: _pulse,
              ball: theme.colorScheme.primary,
            ),
          ),
          Align(
            alignment: const Alignment(0, _CentreMarkings.captionY),
            child: ColoredBox(
              color: theme.scaffoldBackgroundColor,
              child: Padding(
                padding: const EdgeInsets.symmetric(
                  horizontal: AppSpacing.md,
                  vertical: AppSpacing.sm,
                ),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text(
                      l10n.appTitle,
                      style: AppTypography.launchTitle,
                    ),
                    const SizedBox(height: AppSpacing.xs),
                    Text(
                      l10n.launchTagline,
                      style: AppTypography.launchTagline,
                    ),
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Разметка центра поля и мяч на центральной точке.
///
/// Пропорции — с экрана загрузки на холсте знака (`Alan.dc.html`): круг —
/// 0,29 ширины, его центр — на 0,41 высоты, края штрафных — у верхнего и
/// нижнего края. Рисованием, как и разметка поля состава (`squad_field.dart`):
/// картинка пришлась бы на каждую плотность и пропорцию экрана.
class _CentreMarkings extends CustomPainter {
  _CentreMarkings({required this.pulse, required this.ball})
      : super(repaint: pulse);

  /// Положение надписи по вертикали в координатах `Alignment`: под кругом,
  /// на средней линии.
  static const captionY = 0.38;

  static const _centreY = 0.41;
  static const _circleRadius = 0.29;
  static const _boxWidth = 0.45;
  static const _boxDepth = 0.073;
  static const _lineWidth = 1.5;
  static const _ballRadius = 7.0;

  /// Во сколько раз расходится кольцо пульса к концу цикла.
  static const _pulseSpread = 3.4;

  final Animation<double> pulse;
  final Color ball;

  @override
  void paint(Canvas canvas, Size size) {
    final line = Paint()
      ..color = AppColors.pitchLine
      ..style = PaintingStyle.stroke
      ..strokeWidth = _lineWidth;
    final centre = Offset(size.width / 2, size.height * _centreY);
    final boxLeft = size.width * (1 - _boxWidth) / 2;
    final boxRight = size.width - boxLeft;
    final boxDepth = size.height * _boxDepth;

    canvas
      ..drawLine(
        Offset(centre.dx, 0),
        Offset(centre.dx, size.height),
        line,
      )
      ..drawCircle(centre, size.width * _circleRadius, line)
      ..drawPath(
        Path()
          ..moveTo(boxLeft, 0)
          ..lineTo(boxLeft, boxDepth)
          ..lineTo(boxRight, boxDepth)
          ..lineTo(boxRight, 0)
          ..moveTo(boxLeft, size.height)
          ..lineTo(boxLeft, size.height - boxDepth)
          ..lineTo(boxRight, size.height - boxDepth)
          ..lineTo(boxRight, size.height),
        line,
      );

    final t = pulse.value;
    if (t > 0) {
      canvas.drawCircle(
        centre,
        _ballRadius * (1 + (_pulseSpread - 1) * t),
        Paint()..color = ball.withValues(alpha: 0.7 * (1 - t)),
      );
    }
    canvas.drawCircle(centre, _ballRadius, Paint()..color = ball);
  }

  @override
  bool shouldRepaint(_CentreMarkings oldDelegate) => oldDelegate.ball != ball;
}
