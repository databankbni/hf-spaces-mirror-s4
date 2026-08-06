
import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

import '../../../theme/app_theme.dart';
import '../../../widgets/custom_image_widget.dart';

class DiscoverTrendingGridWidget extends StatefulWidget {
  final List<Map<String, dynamic>> videos;
  final bool isTablet;
  final String Function(int) formatCount;

  const DiscoverTrendingGridWidget({
    super.key,
    required this.videos,
    this.isTablet = false,
    required this.formatCount,
  });

  @override
  State<DiscoverTrendingGridWidget> createState() =>
      _DiscoverTrendingGridWidgetState();
}

class _DiscoverTrendingGridWidgetState
    extends State<DiscoverTrendingGridWidget>
    with SingleTickerProviderStateMixin {
  late AnimationController _staggerController;
  final List<Animation<double>> _itemAnimations = [];

  @override
  void initState() {
    super.initState();
    _staggerController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 600),
    );
    _buildStaggerAnimations();
    _staggerController.forward();
  }

  void _buildStaggerAnimations() {
    _itemAnimations.clear();
    final count = widget.videos.length;
    for (int i = 0; i < count; i++) {
      final start = (i * 0.12).clamp(0.0, 0.7);
      final end = (start + 0.4).clamp(0.0, 1.0);
      _itemAnimations.add(
        Tween<double>(begin: 0.0, end: 1.0).animate(
          CurvedAnimation(
            parent: _staggerController,
            curve: Interval(start, end, curve: Curves.easeOutCubic),
          ),
        ),
      );
    }
  }

  @override
  void didUpdateWidget(DiscoverTrendingGridWidget oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.videos.length != widget.videos.length) {
      _buildStaggerAnimations();
      _staggerController.forward(from: 0);
    }
  }

  @override
  void dispose() {
    _staggerController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (widget.videos.isEmpty) {
      return Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(
              Icons.video_library_outlined,
              size: 56,
              color: AppTheme.muted,
            ),
            const SizedBox(height: 12),
            Text(
              'No trending videos',
              style: GoogleFonts.manrope(
                fontSize: 14,
                color: AppTheme.textMuted,
              ),
            ),
            const SizedBox(height: 6),
            Text(
              'Check back soon for viral content',
              style: GoogleFonts.manrope(
                fontSize: 12,
                color: AppTheme.muted,
              ),
            ),
          ],
        ),
      );
    }

    final crossAxisCount = widget.isTablet ? 3 : 2;

    return GridView.builder(
      padding: const EdgeInsets.fromLTRB(16, 0, 16, 100),
      physics: const BouncingScrollPhysics(),
      gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
        crossAxisCount: crossAxisCount,
        crossAxisSpacing: 10,
        mainAxisSpacing: 10,
        childAspectRatio: 0.65,
      ),
      itemCount: widget.videos.length,
      itemBuilder: (context, index) {
        final anim = index < _itemAnimations.length
            ? _itemAnimations[index]
            : const AlwaysStoppedAnimation(1.0);
        return AnimatedBuilder(
          animation: anim,
          builder: (context, child) {
            return Opacity(
              opacity: anim.value,
              child: Transform.translate(
                offset: Offset(0, 20 * (1 - anim.value)),
                child: child,
              ),
            );
          },
          child: _TrendingVideoCard(
            video: widget.videos[index],
            formatCount: widget.formatCount,
          ),
        );
      },
    );
  }
}

class _TrendingVideoCard extends StatelessWidget {
  final Map<String, dynamic> video;
  final String Function(int) formatCount;

  const _TrendingVideoCard({
    required this.video,
    required this.formatCount,
  });

  @override
  Widget build(BuildContext context) {
    return ClipRRect(
      borderRadius: BorderRadius.circular(14),
      child: Stack(
        fit: StackFit.expand,
        children: [
          // Thumbnail
          Container(
            color: AppTheme.surfaceVariant,
            child: CustomImageWidget(
              imageUrl: video['thumbnailUrl'] as String,
              fit: BoxFit.cover,
              semanticLabel: video['semanticLabel'] as String? ?? '',
            ),
          ),
          // Gradient overlay
          Positioned.fill(
            child: DecoratedBox(
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  colors: [
                    Colors.transparent,
                    Colors.black.withAlpha(200),
                  ],
                  begin: const Alignment(0.0, -0.3),
                  end: Alignment.bottomCenter,
                ),
              ),
            ),
          ),
          // Bottom info
          Positioned(
            bottom: 10,
            left: 10,
            right: 10,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  video['username'] as String,
                  style: GoogleFonts.manrope(
                    fontSize: 12,
                    fontWeight: FontWeight.w700,
                    color: Colors.white,
                  ),
                  overflow: TextOverflow.ellipsis,
                ),
                const SizedBox(height: 4),
                Row(
                  children: [
                    Icon(
                      Icons.play_arrow_rounded,
                      size: 14,
                      color: AppTheme.gold,
                    ),
                    const SizedBox(width: 3),
                    Text(
                      formatCount((video['views'] as num).toInt()),
                      style: GoogleFonts.manrope(
                        fontSize: 11,
                        fontWeight: FontWeight.w600,
                        color: AppTheme.gold,
                        fontFeatures: const [FontFeature.tabularFigures()],
                      ),
                    ),
                    const Spacer(),
                    if (video['likes'] != null) ...[
                      Icon(
                        Icons.favorite_rounded,
                        size: 12,
                        color: AppTheme.primaryLight,
                      ),
                      const SizedBox(width: 3),
                      Text(
                        formatCount((video['likes'] as num).toInt()),
                        style: GoogleFonts.manrope(
                          fontSize: 11,
                          color: Colors.white70,
                          fontFeatures: const [FontFeature.tabularFigures()],
                        ),
                      ),
                    ],
                  ],
                ),
              ],
            ),
          ),
          // Play hint badge
          Positioned(
            top: 10,
            right: 10,
            child: Container(
              padding: const EdgeInsets.all(6),
              decoration: BoxDecoration(
                color: Colors.black.withAlpha(100),
                borderRadius: BorderRadius.circular(8),
              ),
              child: ShaderMask(
                shaderCallback: (bounds) => const LinearGradient(
                  colors: [AppTheme.primaryLight, AppTheme.blueAccentLight],
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                ).createShader(bounds),
                child: const Icon(
                  Icons.play_arrow_rounded,
                  color: Colors.white,
                  size: 16,
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
