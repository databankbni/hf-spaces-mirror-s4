import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:cached_network_image/cached_network_image.dart';
import '../../../theme/app_theme.dart';
import '../../../models/user_model.dart';
import '../../../widgets/user_level_badge.dart';

/// ARS-style profile header with animated rainbow avatar ring.
///
/// Features:
/// - Avatar with continuously rotating rainbow gradient border
/// - Bold display name with Nepal flag color accent
/// - Verified badge with glow
/// - Glassmorphism bio card
class ProfileHeaderWidget extends StatefulWidget {
  final UserModel? user;
  final Map<String, dynamic>? mockProfile;

  const ProfileHeaderWidget({super.key, this.user, this.mockProfile});

  @override
  State<ProfileHeaderWidget> createState() => _ProfileHeaderWidgetState();
}

class _ProfileHeaderWidgetState extends State<ProfileHeaderWidget>
    with SingleTickerProviderStateMixin {
  late AnimationController _ringAnimController;

  @override
  void initState() {
    super.initState();
    _ringAnimController = AnimationController(
      vsync: this,
      duration: const Duration(seconds: 4),
    )..repeat();
  }

  @override
  void dispose() {
    _ringAnimController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final avatarUrl =
        widget.user?.avatarUrl ?? widget.mockProfile?['avatarUrl'] as String?;
    final displayName = widget.user?.displayName ??
        widget.mockProfile?['displayName'] as String? ??
        'User';
    final username = widget.user?.username ??
        widget.mockProfile?['username'] as String? ??
        'username';
    final bio = widget.user?.bio ?? widget.mockProfile?['bio'] as String?;
    final isVerified = widget.user?.isVerified ?? false;

    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16),
      child: Column(
        children: [
          const SizedBox(height: 8),
          // ── Animated Avatar Ring ────────────────────────────────────────
          AnimatedBuilder(
            animation: _ringAnimController,
            builder: (context, child) {
              return Container(
                width: 100,
                height: 100,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  gradient: SweepGradient(
                    colors: const [
                      AppTheme.primary,
                      AppTheme.blueAccent,
                      AppTheme.gold,
                      AppTheme.primaryLight,
                      AppTheme.primary,
                    ],
                    stops: const [0.0, 0.25, 0.5, 0.75, 1.0],
                    transform: GradientRotation(
                      _ringAnimController.value * 2 * math.pi,
                    ),
                  ),
                  boxShadow: [
                    BoxShadow(
                      color: AppTheme.primary.withAlpha(70),
                      blurRadius: 20,
                      spreadRadius: 0,
                    ),
                    BoxShadow(
                      color: AppTheme.blueAccent.withAlpha(40),
                      blurRadius: 12,
                      spreadRadius: -4,
                    ),
                  ],
                ),
                child: Padding(
                  padding: const EdgeInsets.all(3.5),
                  child: ClipOval(
                    child: avatarUrl != null
                        ? CachedNetworkImage(
                            imageUrl: avatarUrl,
                            fit: BoxFit.cover,
                            placeholder: (_, __) => _buildAvatarPlaceholder(),
                            errorWidget: (_, __, ___) =>
                                _buildAvatarPlaceholder(),
                          )
                        : _buildAvatarPlaceholder(),
                  ),
                ),
              );
            },
          ),
          const SizedBox(height: 16),
          // ── Display Name + Verified ─────────────────────────────────────
          Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Flexible(
                child: ShaderMask(
                  shaderCallback: (bounds) => const LinearGradient(
                    colors: [Colors.white, Color(0xFFE0E0FF)],
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                  ).createShader(bounds),
                  child: Text(
                    displayName,
                    style: GoogleFonts.manrope(
                      fontSize: 22,
                      fontWeight: FontWeight.w800,
                      color: Colors.white,
                      letterSpacing: -0.3,
                    ),
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
              ),
              if (isVerified) ...[
                const SizedBox(width: 6),
                Container(
                  width: 22,
                  height: 22,
                  decoration: BoxDecoration(
                    gradient: AppTheme.nepalNavGradient,
                    shape: BoxShape.circle,
                    boxShadow: [
                      BoxShadow(
                        color: AppTheme.primaryLight.withAlpha(100),
                        blurRadius: 8,
                      ),
                    ],
                  ),
                  child: const Icon(
                    Icons.verified_rounded,
                    color: Colors.white,
                    size: 14,
                  ),
                ),
              ],
            ],
          ),
          const SizedBox(height: 4),
          // ── @Username ───────────────────────────────────────────────────
          Text('id: ${widget.user?.shortNumericId ?? ''}',
              style: TextStyle(
                fontFamily: 'Manrope',
                fontSize: 11,
                color: Colors.white.withValues(alpha: 0.45),
                fontWeight: FontWeight.w700,
                letterSpacing: 1.2,
                fontFeatures: const [FontFeature.tabularFigures()],
              )),
          const SizedBox(height: 10),
          // ── Level Badge ────────────────────
          if (widget.user != null) ...[
            LevelBadge(level: widget.user!.level, hero: true),
            const SizedBox(height: 12),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 32),
              child: LevelProgressBar(level: widget.user!.level),
            ),
          ],
          const SizedBox(height: 14),
          Text(
            '@$username',
            style: GoogleFonts.manrope(
              fontSize: 14,
              color: AppTheme.textSecondary,
              fontWeight: FontWeight.w500,
            ),
          ),
          // ── Bio Card ────────────────────────────────────────────────────
          if (bio != null && bio.isNotEmpty) ...[
            const SizedBox(height: 12),
            Container(
              width: double.infinity,
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
              decoration: BoxDecoration(
                color: AppTheme.surfaceVariant.withAlpha(180),
                borderRadius: BorderRadius.circular(12),
                border: Border.all(
                  color: AppTheme.primary.withAlpha(15),
                  width: 0.5,
                ),
              ),
              child: Text(
                bio,
                style: GoogleFonts.manrope(
                  fontSize: 13,
                  color: AppTheme.textSecondary,
                  height: 1.4,
                ),
                textAlign: TextAlign.center,
                maxLines: 3,
                overflow: TextOverflow.ellipsis,
              ),
            ),
          ],
        ],
      ),
    );
  }

  Widget _buildAvatarPlaceholder() {
    return Container(
      color: AppTheme.surfaceVariant,
      child: const Icon(
        Icons.person_rounded,
        color: Colors.white38,
        size: 44,
      ),
    );
  }
}
