import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../../theme/app_theme.dart';
import '../../../models/user_model.dart';

/// ARS-style profile action buttons with Nepal cultural theme.
///
/// Features:
/// - Own profile: Gradient "Edit profile" button with Nepal flag colors
/// - Other profile: Gradient "Follow" button with animated state
/// - Secondary icon buttons with glassmorphism style
/// - Subtle hover/glow effects
class ProfileActionButtonsWidget extends StatelessWidget {
  final UserModel? user;
  final bool isOwnProfile;
  final VoidCallback? onFollow;
  final VoidCallback? onEditProfile;

  const ProfileActionButtonsWidget({
    super.key,
    this.user,
    required this.isOwnProfile,
    this.onFollow,
    this.onEditProfile,
  });

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16),
      child: Row(
        children: [
          if (isOwnProfile) ...[
            // ── Edit Profile Button (Nepal flag gradient) ─────────────
            Expanded(
              child: GestureDetector(
                onTap: onEditProfile,
                child: Container(
                  height: 42,
                  decoration: BoxDecoration(
                    gradient: AppTheme.nepalFlagGradient,
                    borderRadius: BorderRadius.circular(12),
                    boxShadow: [
                      BoxShadow(
                        color: AppTheme.primary.withAlpha(100),
                        blurRadius: 12,
                        spreadRadius: -2,
                        offset: const Offset(0, 4),
                      ),
                    ],
                  ),
                  child: Center(
                    child: Text(
                      'Edit profile',
                      style: GoogleFonts.manrope(
                        fontSize: 14,
                        fontWeight: FontWeight.w700,
                        color: Colors.white,
                        letterSpacing: 0.3,
                      ),
                    ),
                  ),
                ),
              ),
            ),
            const SizedBox(width: 10),
            // ── QR Code Button ───────────────────────────────────────────
            _SecondaryIconButton(
              icon: Icons.qr_code_scanner_rounded,
              onTap: () {},
            ),
            const SizedBox(width: 10),
            // ── Share Profile Button ──────────────────────────────────────
            _SecondaryIconButton(
              icon: Icons.share_rounded,
              onTap: () {},
            ),
          ] else ...[
            // ── Follow / Following Button ────────────────────────────────
            Expanded(
              child: GestureDetector(
                onTap: onFollow,
                child: Container(
                  height: 42,
                  decoration: BoxDecoration(
                    gradient: user?.isFollowing == true
                        ? null
                        : AppTheme.nepalFlagGradient,
                    color: user?.isFollowing == true
                        ? AppTheme.surfaceVariant
                        : null,
                    borderRadius: BorderRadius.circular(12),
                    border: user?.isFollowing == true
                        ? Border.all(
                            color: AppTheme.primary.withAlpha(60),
                            width: 1.5,
                          )
                        : null,
                    boxShadow: user?.isFollowing != true
                        ? [
                            BoxShadow(
                              color: AppTheme.primary.withAlpha(100),
                              blurRadius: 12,
                              spreadRadius: -2,
                              offset: const Offset(0, 4),
                            ),
                          ]
                        : null,
                  ),
                  child: Center(
                    child: Text(
                      user?.isFollowing == true ? 'Following' : 'Follow',
                      style: GoogleFonts.manrope(
                        fontSize: 14,
                        fontWeight: FontWeight.w700,
                        color: Colors.white,
                        letterSpacing: 0.3,
                      ),
                    ),
                  ),
                ),
              ),
            ),
            const SizedBox(width: 10),
            // ── Message Button ────────────────────────────────────────────
            _SecondaryIconButton(
              icon: Icons.mail_outline_rounded,
              onTap: () {},
            ),
          ],
        ],
      ),
    );
  }
}

/// Small circular icon button with glassmorphism style.
class _SecondaryIconButton extends StatelessWidget {
  final IconData icon;
  final VoidCallback onTap;

  const _SecondaryIconButton({
    required this.icon,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        width: 42,
        height: 42,
        decoration: BoxDecoration(
          color: AppTheme.surfaceVariant.withAlpha(180),
          borderRadius: BorderRadius.circular(12),
          border: Border.all(
            color: AppTheme.primary.withAlpha(20),
            width: 0.5,
          ),
          boxShadow: [
            BoxShadow(
              color: AppTheme.primary.withAlpha(15),
              blurRadius: 8,
              spreadRadius: -2,
            ),
          ],
        ),
        child: Icon(
          icon,
          color: AppTheme.textSecondary,
          size: 20,
        ),
      ),
    );
  }
}
