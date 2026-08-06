import 'package:flutter/material.dart';
import '../theme/app_theme.dart';
import '../theme/design_tokens.dart';

/// Nepal-branded loading shimmer skeleton.
class ArsShimmer extends StatefulWidget {
  final double width;
  final double height;
  final double borderRadius;

  const ArsShimmer({
    super.key,
    this.width = double.infinity,
    required this.height,
    this.borderRadius = DesignTokens.radiusMd,
  });

  @override
  State<ArsShimmer> createState() => _ArsShimmerState();
}

class _ArsShimmerState extends State<ArsShimmer> with SingleTickerProviderStateMixin {
  late AnimationController _controller;

  @override
  void initState() {
    super.initState();
    _controller = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1500),
    )..repeat();
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _controller,
      builder: (context, _) {
        return Container(
          width: widget.width,
          height: widget.height,
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(widget.borderRadius),
            gradient: LinearGradient(
              colors: [
                AppTheme.surfaceVariant,
                AppTheme.surfaceElevated,
                AppTheme.surfaceVariant,
              ],
              stops: const [0.0, 0.5, 1.0],
              begin: Alignment(-1.0 + _controller.value * 2, 0),
              end: Alignment(1.0 - _controller.value * 2, 0),
            ),
          ),
        );
      },
    );
  }
}

/// Nepal-themed branded loading screen with spinning icon.
class ArsBrandedLoading extends StatelessWidget {
  final String? message;

  const ArsBrandedLoading({super.key, this.message});

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          // Spinning Nepal-themed icon
          SizedBox(
            width: 48,
            height: 48,
            child: CircularProgressIndicator(
              strokeWidth: 3,
              valueColor: AlwaysStoppedAnimation<Color>(
                AppTheme.primary.withValues(alpha: 0.8),
              ),
            ),
          ),
          const SizedBox(height: 20),
          if (message != null)
            Text(
              message!,
              style: TextStyle(
                fontSize: 14,
                color: AppTheme.textMuted.withValues(alpha: 0.8),
                letterSpacing: 0.3,
              ),
            ),
        ],
      ),
    );
  }
}

/// Feed skeleton: 3-4 placeholder video cards.
class ArsFeedSkeleton extends StatelessWidget {
  const ArsFeedSkeleton({super.key});

  @override
  Widget build(BuildContext context) {
    return PageView.builder(
      scrollDirection: Axis.vertical,
      itemCount: 4,
      itemBuilder: (_, __) => Container(
        color: AppTheme.background,
        child: Stack(
          children: [
            // Video area skeleton
            Positioned.fill(
              child: ArsShimmer(height: double.infinity),
            ),
            // Bottom overlay skeleton
            Positioned(
              left: 0,
              right: 80,
              bottom: 40,
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const ArsShimmer(height: 14, width: 200),
                    const SizedBox(height: 8),
                    const ArsShimmer(height: 12, width: 150),
                    const SizedBox(height: 8),
                    const ArsShimmer(height: 12, width: 120),
                  ],
                ),
              ),
            ),
            // Right side action buttons skeleton
            Positioned(
              right: 12,
              bottom: 60,
              child: Column(
                children: List.generate(
                  4,
                  (_) => Padding(
                    padding: const EdgeInsets.only(bottom: 20),
                    child: ArsShimmer(width: 28, height: 28, borderRadius: 14),
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Profile skeleton: header + stats + grid of video placeholders.
class ArsProfileSkeleton extends StatelessWidget {
  const ArsProfileSkeleton({super.key});

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      padding: EdgeInsets.only(top: 24),
      child: Column(
        children: [
          // Avatar + name
          const ArsShimmer(width: 80, height: 80, borderRadius: 40),
          const SizedBox(height: 16),
          const ArsShimmer(width: 160, height: 18),
          const SizedBox(height: 6),
          const ArsShimmer(width: 100, height: 14),
          const SizedBox(height: 24),
          // Stats row
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceEvenly,
            children: List.generate(
              3,
              (_) => const Column(
                children: [
                  ArsShimmer(width: 40, height: 20),
                  SizedBox(height: 4),
                  ArsShimmer(width: 60, height: 12),
                ],
              ),
            ),
          ),
          const SizedBox(height: 24),
          // Video grid
          GridView.builder(
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
              crossAxisCount: 3,
              crossAxisSpacing: 2,
              mainAxisSpacing: 2,
            ),
            itemCount: 6,
            itemBuilder: (_, __) => const ArsShimmer(height: 180),
          ),
        ],
      ),
    );
  }
}

/// Grid skeleton for discover / search.
class ArsGridSkeleton extends StatelessWidget {
  final int count;

  const ArsGridSkeleton({super.key, this.count = 6});

  @override
  Widget build(BuildContext context) {
    return GridView.builder(
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
        crossAxisCount: 2,
        crossAxisSpacing: 8,
        mainAxisSpacing: 8,
      ),
      itemCount: count,
      itemBuilder: (_, __) => ArsShimmer(
        height: 200,
        borderRadius: DesignTokens.radiusLg,
      ),
    );
  }
}
