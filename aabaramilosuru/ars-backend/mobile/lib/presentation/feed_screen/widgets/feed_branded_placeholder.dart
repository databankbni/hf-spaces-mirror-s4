import 'package:flutter/material.dart';
import '../../../theme/app_theme.dart';

/// Premium loading placeholder shown while a video thumbnail is loading
/// or unavailable.
///
/// Behavior:
///   • shows a soft gradient backdrop (matches the app theme)
///   • centered, gently-animated play-circle with a glow ring
///   • shows a subtle spinner while [isBuffering] is true
///   • falls back to a "tap to retry" hint if [error] is true
///
/// All parameters are optional. The legacy [isBuffering] / [isActive]
/// parameters are forwarded from the original widget for backward
/// compatibility with existing call sites in the feed.
class BrandedPlaceholder extends StatelessWidget {
  final bool isBuffering;
  final bool isActive;
  final bool error;

  const BrandedPlaceholder({
    super.key,
    this.isBuffering = false,
    this.isActive = false,
    this.error = false,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: BoxDecoration(
        gradient: LinearGradient(
          colors: [
            const Color(0xFF1A1A1A),
            AppTheme.primary.withValues(alpha: 0.10),
            const Color(0xFF111111),
          ],
          stops: const [0.0, 0.5, 1.0],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
      ),
      child: Stack(
        alignment: Alignment.center,
        children: [
          // Decorative soft glow
          Positioned.fill(
            child: IgnorePointer(
              child: Center(
                child: Container(
                  width: 140,
                  height: 140,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    gradient: RadialGradient(
                      colors: [
                        AppTheme.primary.withValues(alpha: 0.35),
                        AppTheme.primary.withValues(alpha: 0.0),
                      ],
                    ),
                  ),
                ),
              ),
            ),
          ),
          Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Container(
                width: 72,
                height: 72,
                alignment: Alignment.center,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: Colors.white.withValues(
                      alpha: isActive ? 0.14 : 0.10),
                  border: Border.all(
                    color: Colors.white.withValues(
                        alpha: isActive ? 0.40 : 0.28),
                    width: 2,
                  ),
                  boxShadow: [
                    BoxShadow(
                      color: AppTheme.primary.withValues(alpha: 0.40),
                      blurRadius: 24,
                      spreadRadius: 1,
                    ),
                  ],
                ),
                child: Icon(
                  error
                      ? Icons.refresh_rounded
                      : Icons.play_arrow_rounded,
                  color: Colors.white,
                  size: 38,
                ),
              ),
              const SizedBox(height: 14),
              if (isBuffering && !error)
                SizedBox(
                  width: 28,
                  height: 28,
                  child: CircularProgressIndicator(
                    strokeWidth: 2.5,
                    color: Colors.white.withValues(alpha: 0.55),
                  ),
                ),
              if (error) ...[
                const SizedBox(height: 8),
                Text(
                  'Tap to retry',
                  style: TextStyle(
                    color: Colors.white.withValues(alpha: 0.7),
                    fontSize: 11,
                    fontWeight: FontWeight.w700,
                    letterSpacing: 0.5,
                  ),
                ),
              ],
            ],
          ),
        ],
      ),
    );
  }
}
