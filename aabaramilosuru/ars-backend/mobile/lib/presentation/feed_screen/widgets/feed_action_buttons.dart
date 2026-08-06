import 'package:flutter/material.dart';
import 'package:cached_network_image/cached_network_image.dart';
import '../../../theme/app_theme.dart';
import '../../../widgets/user_level_badge.dart';

/// Animated avatar + follow button used in the right-side actions column
/// of [FeedVideoCardWidget].
///
/// Displays the creator's avatar inside a *continuously rotating*
/// gradient ring (Nepal-flag palette), with a follow-button overlaid
/// in the bottom-right corner.
///
/// Below the avatar (only when [showLevel] is true), a compact
/// [LevelBadge] is rendered next to the avatar chip in the action stack.
class AnimatedAvatarWithFollow extends StatefulWidget {
  final String? avatarUrl;
  final bool isFollowing;

  /// Drives the rotation animation of the avatar's ring. Provided by
  /// the parent so the same controller can be reused across multiple
  /// cards in the page to avoid per-card AnimationController overhead.
  final AnimationController ringController;

  /// Compact [UserLevel] for the badge overlay. Pass `null` to hide it.
  final dynamic level; // UserLevel — kept dynamic to avoid extra import noise

  final VoidCallback onFollow;
  final VoidCallback? onTap;

  /// Whether to render a level badge below the avatar. Default `false`
  /// because we don't yet have a real `creator.followersCount` on the
  /// video API — passing video likes into the level formula would
  /// produce visibly wrong tiers. Profile/account screens render the
  /// badge with real [UserModel] data instead.
  final bool showLevel;

  const AnimatedAvatarWithFollow({
    super.key,
    required this.avatarUrl,
    required this.isFollowing,
    required this.ringController,
    required this.onFollow,
    this.onTap,
    this.level,
    this.showLevel = false,
  });

  @override
  State<AnimatedAvatarWithFollow> createState() =>
      _AnimatedAvatarWithFollowState();
}

class _AnimatedAvatarWithFollowState extends State<AnimatedAvatarWithFollow> {
  @override
  Widget build(BuildContext context) {
    final letter = (widget.avatarUrl == null || widget.avatarUrl!.isEmpty)
        ? '?'
        : null;

    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        GestureDetector(
          onTap: widget.onTap,
          child: SizedBox(
            width: 52,
            height: 52,
            child: Stack(
              clipBehavior: Clip.none,
              children: [
                // Outer rotating ring
                AnimatedBuilder(
                  animation: widget.ringController,
                  builder: (context, _) {
                    return Container(
                      width: 52,
                      height: 52,
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        gradient: SweepGradient(
                          colors: const [
                            AppTheme.primary,
                            AppTheme.gold,
                            AppTheme.blueAccent,
                            AppTheme.primaryLight,
                            AppTheme.primary,
                          ],
                          stops: const [0.0, 0.30, 0.55, 0.85, 1.0],
                          transform: GradientRotation(
                            widget.ringController.value * 6.28318,
                          ),
                        ),
                        boxShadow: [
                          BoxShadow(
                            color:
                                AppTheme.primary.withValues(alpha: 0.45),
                            blurRadius: 10,
                            spreadRadius: 1,
                          ),
                        ],
                      ),
                      child: Padding(
                        padding: const EdgeInsets.all(2.5),
                        child: ClipOval(
                          child: widget.avatarUrl != null &&
                                  widget.avatarUrl!.isNotEmpty
                              ? CachedNetworkImage(
                                  imageUrl: widget.avatarUrl!,
                                  fit: BoxFit.cover,
                                  placeholder: (_, __) => _placeholder(),
                                  errorWidget: (_, __, ___) =>
                                      _placeholder(),
                                )
                              : _placeholder(letter: letter),
                        ),
                      ),
                    );
                  },
                ),
                // Follow button
                Positioned(
                  bottom: -6,
                  right: -6,
                  child: GestureDetector(
                    onTap: widget.onFollow,
                    behavior: HitTestBehavior.opaque,
                    child: AnimatedContainer(
                      duration: const Duration(milliseconds: 220),
                      curve: Curves.easeOutCubic,
                      width: 26,
                      height: 26,
                      alignment: Alignment.center,
                      decoration: BoxDecoration(
                        gradient: widget.isFollowing
                            ? null
                            : AppTheme.primaryGradient,
                        color: widget.isFollowing
                            ? Colors.white.withValues(alpha: 0.10)
                            : null,
                        shape: BoxShape.circle,
                        border: Border.all(
                          color: widget.isFollowing
                              ? Colors.white.withValues(alpha: 0.4)
                              : Colors.transparent,
                          width: 1.4,
                        ),
                        boxShadow: widget.isFollowing
                            ? null
                            : [
                                BoxShadow(
                                  color:
                                      AppTheme.primary.withValues(alpha: 0.6),
                                  blurRadius: 10,
                                ),
                              ],
                      ),
                      child: Icon(
                        widget.isFollowing
                            ? Icons.check_rounded
                            : Icons.add_rounded,
                        color: Colors.white,
                        size: 16,
                      ),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
        // Optional compact level badge
        if (widget.showLevel && widget.level != null) ...[
          const SizedBox(height: 8),
          LevelBadge(level: widget.level),
        ],
      ],
    );
  }

  Widget _placeholder({String? letter}) {
    return Container(
      color: AppTheme.surfaceVariant,
      alignment: Alignment.center,
      child: Text(
        letter ?? '?',
        style: const TextStyle(
          color: Colors.white,
          fontSize: 22,
          fontWeight: FontWeight.w900,
        ),
      ),
    );
  }
}

class AnimatedActionButton extends StatelessWidget {
  final IconData icon;
  final IconData? activeIcon;
  final bool isActive;
  final Color activeColor;
  final String label;
  final VoidCallback onTap;
  final bool flipHorizontal;

  const AnimatedActionButton({
    super.key,
    required this.icon,
    this.activeIcon,
    this.isActive = false,
    this.activeColor = Colors.white,
    required this.label,
    required this.onTap,
    this.flipHorizontal = false,
  });

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      behavior: HitTestBehavior.opaque,
      onTap: onTap,
      child: AnimatedScale(
        duration: const Duration(milliseconds: 140),
        scale: isActive ? 1.08 : 1.0,
        curve: Curves.easeOutBack,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              (isActive && activeIcon != null) ? activeIcon : icon,
              color: isActive ? activeColor : Colors.white,
              size: 22,
              shadows: const [
                Shadow(color: Colors.black54, blurRadius: 4, offset: Offset(0, 1)),
              ],
            ),
            const SizedBox(height: 4),
            Text(
              label,
              style: TextStyle(
                color: isActive
                    ? activeColor
                    : Colors.white.withValues(alpha: 0.92),
                fontSize: 11,
                fontWeight: FontWeight.w700,
                shadows: const [
                  Shadow(color: Colors.black54, blurRadius: 3),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
