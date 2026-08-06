import 'package:flutter/material.dart';
import '../theme/app_theme.dart';
import '../theme/design_tokens.dart';

/// ARS Nepal error state widget with retry and offline detection.
class ArsError extends StatelessWidget {
  final String? title;
  final String message;
  final VoidCallback? onRetry;
  final bool isOffline;
  final IconData? icon;
  final double? height;

  const ArsError({
    super.key,
    this.title,
    required this.message,
    this.onRetry,
    this.isOffline = false,
    this.icon,
    this.height,
  });

  factory ArsError.offline({VoidCallback? onRetry}) => ArsError(
        title: 'No Connection',
        message: 'Please check your internet connection and try again.',
        isOffline: true,
        icon: Icons.wifi_off_rounded,
        onRetry: onRetry,
      );

  factory ArsError.generic({VoidCallback? onRetry, String? message}) => ArsError(
        title: 'Something went wrong',
        message: message ?? 'An unexpected error occurred. Please try again.',
        icon: Icons.error_outline_rounded,
        onRetry: onRetry,
      );

  factory ArsError.server({VoidCallback? onRetry}) => ArsError(
        title: 'Server Error',
        message: 'Our servers are having trouble. Please try again later.',
        icon: Icons.cloud_off_rounded,
        onRetry: onRetry,
      );

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: height,
      child: Center(
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 32),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              // Icon with animated glow
              Container(
                width: 80,
                height: 80,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: isOffline
                      ? AppTheme.warning.withValues(alpha: 0.1)
                      : AppTheme.error.withValues(alpha: 0.1),
                ),
                child: Icon(
                  icon ?? (isOffline ? Icons.wifi_off_rounded : Icons.error_outline_rounded),
                  size: 36,
                  color: isOffline ? AppTheme.warning : AppTheme.error,
                ),
              ),
              const SizedBox(height: 20),
              // Title
              if (title != null)
                Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: Text(
                    title!,
                    style: const TextStyle(
                      fontSize: 18,
                      fontWeight: FontWeight.w700,
                      color: AppTheme.textPrimary,
                    ),
                  ),
                ),
              // Message
              Text(
                message,
                textAlign: TextAlign.center,
                style: TextStyle(
                  fontSize: 14,
                  color: AppTheme.textMuted.withValues(alpha: 0.8),
                  height: 1.4,
                ),
              ),
              // Retry button
              if (onRetry != null) ...[
                const SizedBox(height: 24),
                SizedBox(
                  height: 44,
                  child: ElevatedButton.icon(
                    onPressed: onRetry,
                    icon: const Icon(Icons.refresh_rounded, size: 18),
                    label: const Text('Try Again'),
                    style: ElevatedButton.styleFrom(
                      backgroundColor: AppTheme.primary,
                      foregroundColor: Colors.white,
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(DesignTokens.radiusLg),
                      ),
                      elevation: 0,
                      padding: const EdgeInsets.symmetric(horizontal: 24),
                    ),
                  ),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

/// ARS Nepal error snackbar.
class ArsErrorSnackbar {
  static void show(BuildContext context, String message) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Row(
          children: [
            const Icon(Icons.error_outline_rounded, color: Colors.white, size: 20),
            const SizedBox(width: 12),
            Expanded(child: Text(message, style: const TextStyle(fontSize: 14))),
          ],
        ),
        backgroundColor: AppTheme.error,
        behavior: SnackBarBehavior.floating,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
        margin: const EdgeInsets.fromLTRB(16, 0, 16, 20),
        duration: const Duration(seconds: 3),
      ),
    );
  }

  static void success(BuildContext context, String message) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Row(
          children: [
            const Icon(Icons.check_circle_outline, color: Colors.white, size: 20),
            const SizedBox(width: 12),
            Expanded(child: Text(message, style: const TextStyle(fontSize: 14))),
          ],
        ),
        backgroundColor: AppTheme.success,
        behavior: SnackBarBehavior.floating,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
        margin: const EdgeInsets.fromLTRB(16, 0, 16, 20),
        duration: const Duration(seconds: 2),
      ),
    );
  }
}

/// Offline banner widget for top of feed.
class ArsOfflineBanner extends StatelessWidget {
  const ArsOfflineBanner({super.key});

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(vertical: 8, horizontal: 16),
      color: AppTheme.warning.withValues(alpha: 0.15),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Icon(Icons.wifi_off_rounded, size: 14, color: AppTheme.warning),
          const SizedBox(width: 8),
          Text(
            'You are offline. Showing cached content.',
            style: TextStyle(
              fontSize: 12,
              color: AppTheme.warning,
              fontWeight: FontWeight.w500,
            ),
          ),
        ],
      ),
    );
  }
}
