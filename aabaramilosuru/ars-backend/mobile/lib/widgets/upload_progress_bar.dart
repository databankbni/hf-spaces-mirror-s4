import 'package:flutter/material.dart';

import '../services/upload_progress_service.dart';
import '../theme/app_theme.dart';

class UploadProgressBar extends StatelessWidget {
  const UploadProgressBar({super.key});

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: UploadProgressService.instance,
      builder: (context, _) {
        final service = UploadProgressService.instance;
        final state = service.state;

        if (state == UploadState.idle) return const SizedBox.shrink();

        return _ProgressBarContent(
          state: state,
          progress: service.progress,
          statusText: service.statusText,
        );
      },
    );
  }
}

class _ProgressBarContent extends StatelessWidget {
  final UploadState state;
  final double progress;
  final String statusText;

  const _ProgressBarContent({
    required this.state,
    required this.progress,
    required this.statusText,
  });

  @override
  Widget build(BuildContext context) {
    final isError = state == UploadState.failed;
    final isDone = state == UploadState.done;
    final Color color;
    if (isError) {
      color = Colors.red;
    } else if (isDone) {
      color = Colors.green;
    } else {
      color = AppTheme.primary;
    }
    final percentage = (progress * 100).toInt();

    return Container(
      width: double.infinity,
      padding: EdgeInsets.only(
        top: MediaQuery.of(context).padding.top + 4,
        left: 16,
        right: 16,
        bottom: 4,
      ),
      color: Colors.black.withValues(alpha: 0.85),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  statusText,
                  style: const TextStyle(
                    color: Colors.white,
                    fontSize: 12,
                    fontWeight: FontWeight.w500,
                  ),
                  overflow: TextOverflow.ellipsis,
                ),
              ),
              if (!isError && !isDone)
                Text(
                  '$percentage%',
                  style: TextStyle(
                    color: color,
                    fontSize: 12,
                    fontWeight: FontWeight.w700,
                  ),
                ),
            ],
          ),
          const SizedBox(height: 4),
          ClipRRect(
            borderRadius: BorderRadius.circular(2),
            child: TweenAnimationBuilder<double>(
              tween: Tween(begin: 0, end: progress),
              duration: const Duration(milliseconds: 300),
              curve: Curves.easeOut,
              builder: (context, value, _) {
                return LinearProgressIndicator(
                  value: value,
                  minHeight: 3,
                  backgroundColor: Colors.white.withValues(alpha: 0.15),
                  valueColor: AlwaysStoppedAnimation<Color>(color),
                );
              },
            ),
          ),
        ],
      ),
    );
  }
}
