import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../../theme/app_theme.dart';
import '../../../models/user_model.dart';

/// Bold ARS-style profile stats with Nepal flag accent colors.
///
/// Features:
/// - Large bold numbers with gradient glow
/// - Nepal flag colored labels (crimson red, deep blue, gold)
/// - Animated stat containers with subtle hover/glow
/// - Vertical glassmorphism dividers
class ProfileStatsWidget extends StatelessWidget {
  final UserModel? user;
  final Map<String, dynamic>? mockProfile;

  const ProfileStatsWidget({super.key, this.user, this.mockProfile});

  String _formatCount(int count) {
    if (count >= 1000000) return '${(count / 1000000).toStringAsFixed(1)}M';
    if (count >= 1000) return '${(count / 1000).toStringAsFixed(1)}K';
    return count.toString();
  }

  @override
  Widget build(BuildContext context) {
    final following =
        user?.followingCount ?? (mockProfile?['followingCount'] as int?) ?? 0;
    final followers =
        user?.followersCount ?? (mockProfile?['followersCount'] as int?) ?? 0;
    final likes = user?.likesCount ?? (mockProfile?['likesCount'] as int?) ?? 0;

    return Container(
      margin: const EdgeInsets.symmetric(horizontal: 16),
      padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 8),
      decoration: BoxDecoration(
        color: AppTheme.surfaceVariant.withAlpha(120),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(
          color: AppTheme.primary.withAlpha(12),
          width: 0.5,
        ),
      ),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          _StatItem(
            value: _formatCount(following),
            label: 'Following',
            accentColor: AppTheme.primaryLight,
          ),
          _StatDivider(),
          _StatItem(
            value: _formatCount(followers),
            label: 'Followers',
            accentColor: AppTheme.gold,
          ),
          _StatDivider(),
          _StatItem(
            value: _formatCount(likes),
            label: 'Likes',
            accentColor: AppTheme.blueAccentLight,
          ),
        ],
      ),
    );
  }
}

class _StatItem extends StatelessWidget {
  final String value;
  final String label;
  final Color accentColor;

  const _StatItem({
    required this.value,
    required this.label,
    required this.accentColor,
  });

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 20),
      child: Column(
        children: [
          ShaderMask(
            shaderCallback: (bounds) => LinearGradient(
              colors: [Colors.white, accentColor],
              begin: Alignment.topCenter,
              end: Alignment.bottomCenter,
            ).createShader(bounds),
            child: Text(
              value,
              style: GoogleFonts.manrope(
                fontSize: 22,
                fontWeight: FontWeight.w900,
                color: Colors.white,
                letterSpacing: -0.5,
              ),
            ),
          ),
          const SizedBox(height: 2),
          Text(
            label,
            style: GoogleFonts.manrope(
              fontSize: 12,
              fontWeight: FontWeight.w600,
              color: accentColor.withAlpha(200),
              letterSpacing: 0.3,
            ),
          ),
        ],
      ),
    );
  }
}

class _StatDivider extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    return Container(
      width: 1.5,
      height: 36,
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [
            AppTheme.primary.withAlpha(30),
            AppTheme.primary.withAlpha(80),
            AppTheme.primary.withAlpha(30),
          ],
        ),
      ),
    );
  }
}
