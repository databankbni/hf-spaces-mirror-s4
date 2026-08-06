import 'package:flutter/material.dart';
import '../models/user_level.dart';

/// Premium gradient level badge.
///
/// Two visual modes:
/// - [LevelBadge.compact] (default) — small pill for use over video
///   thumbnails or in lists. ~26 px tall, contrast guaranteed.
/// - [LevelBadge.hero] — larger card with a glowing ring used on
///   account/profile screens.
class LevelBadge extends StatelessWidget {
  /// The user level information computed via [UserLevel.calculate].
  final UserLevel level;

  /// When true, renders the larger card-style badge instead of the
  /// compact pill.
  final bool hero;

  /// Optional override text shown after "Lv.N". Defaults to tier title.
  final String? tierLabelOverride;

  /// Optional compact width — if provided, the pill caps at this width.
  final double? maxWidth;

  const LevelBadge({
    super.key,
    required this.level,
    this.hero = false,
    this.tierLabelOverride,
    this.maxWidth,
  });

  @override
  Widget build(BuildContext context) {
    if (hero) return _buildHero();
    return _buildCompact();
  }

  Widget _buildCompact() {
    final colors = level.tier.colors;
    final label =
        tierLabelOverride ?? 'Lv.${level.levelNumber}';
    final pill = Container(
      height: 26,
      constraints: BoxConstraints(maxWidth: maxWidth ?? double.infinity),
      padding: const EdgeInsets.symmetric(horizontal: 9),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(13),
        gradient: LinearGradient(
          colors: colors,
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
        boxShadow: [
          BoxShadow(
            color: colors.last.withValues(alpha: 0.45),
            blurRadius: 6,
            offset: const Offset(0, 2),
          ),
        ],
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(level.tier.icon, color: Colors.white, size: 13),
          const SizedBox(width: 4),
          Text(
            label,
            style: const TextStyle(
              color: Colors.white,
              fontSize: 11,
              fontWeight: FontWeight.w800,
              letterSpacing: 0.4,
              height: 1.0,
              shadows: [
                Shadow(
                  color: Color(0x66000000),
                  blurRadius: 2,
                  offset: Offset(0, 1),
                ),
              ],
            ),
          ),
        ],
      ),
    );

    return pill;
  }

  Widget _buildHero() {
    final colors = level.tier.colors;
    return Container(
      constraints: BoxConstraints(maxWidth: maxWidth ?? double.infinity),
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(20),
        gradient: LinearGradient(
          colors: colors,
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
        boxShadow: [
          BoxShadow(
            color: colors.last.withValues(alpha: 0.55),
            blurRadius: 18,
            spreadRadius: 1,
            offset: const Offset(0, 6),
          ),
        ],
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: 30,
            height: 30,
            alignment: Alignment.center,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: Colors.white.withValues(alpha: 0.25),
              border: Border.all(
                color: Colors.white.withValues(alpha: 0.5),
                width: 1.5,
              ),
            ),
            child: Icon(level.tier.icon, color: Colors.white, size: 18),
          ),
          const SizedBox(width: 10),
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                'Level ${level.levelNumber}',
                style: const TextStyle(
                  color: Colors.white,
                  fontSize: 13,
                  fontWeight: FontWeight.w800,
                  letterSpacing: 0.4,
                  height: 1.1,
                ),
              ),
              Text(
                level.tier.title.toUpperCase(),
                style: TextStyle(
                  color: Colors.white.withValues(alpha: 0.92),
                  fontSize: 10,
                  fontWeight: FontWeight.w700,
                  letterSpacing: 1.2,
                  height: 1.1,
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

/// Horizontal progress bar that fills toward the next tier.
/// Used inside the account / profile screens to communicate
/// "you are 37% toward Gold".
class LevelProgressBar extends StatelessWidget {
  final UserLevel level;
  final double height;
  const LevelProgressBar({
    super.key,
    required this.level,
    this.height = 8,
  });

  @override
  Widget build(BuildContext context) {
    final colors = level.tier.colors;
    final next = level.nextTier;
    final progress = level.progressToNextLevel.clamp(0.0, 1.0);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        ClipRRect(
          borderRadius: BorderRadius.circular(height),
          child: Stack(
            children: [
              Container(
                height: height,
                width: double.infinity,
                color: Colors.white.withValues(alpha: 0.10),
              ),
              LayoutBuilder(
                builder: (context, constraints) {
                  return TweenAnimationBuilder<double>(
                    tween: Tween<double>(begin: 0.0, end: progress),
                    duration: const Duration(milliseconds: 800),
                    curve: Curves.easeOutCubic,
                    builder: (context, value, _) {
                      return Container(
                        height: height,
                        width: constraints.maxWidth * value,
                        decoration: BoxDecoration(
                          gradient: LinearGradient(
                            colors: colors,
                            begin: Alignment.centerLeft,
                            end: Alignment.centerRight,
                          ),
                          boxShadow: [
                            BoxShadow(
                              color: colors.last.withValues(alpha: 0.5),
                              blurRadius: 8,
                              offset: const Offset(0, 2),
                            ),
                          ],
                        ),
                      );
                    },
                  );
                },
              ),
            ],
          ),
        ),
        const SizedBox(height: 6),
        if (next != null)
          Text(
            '${(progress * 100).toStringAsFixed(0)}% → ${next.title}',
            style: const TextStyle(
              color: Color(0xFFB8B8B8),
              fontSize: 11,
              fontWeight: FontWeight.w700,
              letterSpacing: 0.4,
            ),
          )
        else
          const Text(
            'Max tier reached 🎉',
            style: TextStyle(
              color: Color(0xFFB8B8B8),
              fontSize: 11,
              fontWeight: FontWeight.w700,
              letterSpacing: 0.4,
            ),
          ),
      ],
    );
  }
}
