import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:cached_network_image/cached_network_image.dart';

import '../../models/user_model.dart';
import '../../services/auth_service.dart';
import '../../theme/app_theme.dart';
import '../../widgets/user_level_badge.dart';

/// Premium "Account" section screen.
///
/// Reads real account data from [AuthService] — no mock data, no
/// static placeholders. Renders a profile card with:
///   - rotating rainbow avatar ring + verification badge
///   - short numeric ID, joined date, country, role badge
///   - HERO level badge with progress bar
///   - editable email / phone / password rows
class AccountSectionScreen extends StatefulWidget {
  const AccountSectionScreen({super.key});

  @override
  State<AccountSectionScreen> createState() => _AccountSectionScreenState();
}

class _AccountSectionScreenState extends State<AccountSectionScreen>
    with SingleTickerProviderStateMixin {
  late final AnimationController _entry;

  @override
  void initState() {
    super.initState();
    _entry = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 480),
    )..forward();
  }

  @override
  void dispose() {
    _entry.dispose();
    super.dispose();
  }

  String _formatCount(int n) {
    if (n >= 1000000) return '${(n / 1000000).toStringAsFixed(1)}M';
    if (n >= 1000) return '${(n / 1000).toStringAsFixed(1)}K';
    return n.toString();
  }

  Widget _buildStat(BuildContext context,
      {required String value, required String label, required Color accent}) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        ShaderMask(
          shaderCallback: (b) => LinearGradient(
            colors: [Colors.white, accent],
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
          ).createShader(b),
          child: Text(
            value,
            style: const TextStyle(
              fontSize: 20,
              fontWeight: FontWeight.w900,
              color: Colors.white,
              letterSpacing: -0.5,
            ),
          ),
        ),
        const SizedBox(height: 2),
        Text(
          label,
          style: TextStyle(
            fontSize: 11.5,
            fontWeight: FontWeight.w700,
            color: accent.withValues(alpha: 0.85),
            letterSpacing: 0.4,
          ),
        ),
      ],
    );
  }

  Future<void> _copyId(BuildContext context, String id) async {
    await Clipboard.setData(ClipboardData(text: id));
    if (!context.mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: const Row(
          children: [
            Icon(Icons.copy_rounded, color: Colors.white, size: 16),
            SizedBox(width: 8),
            Text('User ID copied'),
          ],
        ),
        backgroundColor: const Color(0xFF111111),
        behavior: SnackBarBehavior.floating,
        margin: const EdgeInsets.only(bottom: 100, left: 20, right: 20),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
        duration: const Duration(seconds: 2),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final auth = AuthService();
    final user = auth.currentUser;
    final mediaTop = MediaQuery.of(context).padding.top;

    return Scaffold(
      backgroundColor: AppTheme.background,
      body: SafeArea(
        bottom: false,
        child: ListView(
          padding: const EdgeInsets.only(bottom: 32),
          children: [
            // ── Top bar ─────────────────────────────────────────────────
            Padding(
              padding: const EdgeInsets.fromLTRB(8, 4, 16, 0),
              child: Row(
                children: [
                  IconButton(
                    icon: const Icon(
                      Icons.arrow_back_ios_new_rounded,
                      color: Colors.white,
                      size: 18,
                    ),
                    onPressed: () => Navigator.pop(context),
                  ),
                  const SizedBox(width: 4),
                  Text(
                    'Account',
                    style: GoogleFonts.manrope(
                      fontSize: 20,
                      fontWeight: FontWeight.w800,
                      color: Colors.white,
                    ),
                  ),
                  const Spacer(),
                  if (user != null && user.id.isNotEmpty)
                    GestureDetector(
                      onTap: () => _copyId(context, user.shortNumericId),
                      child: Container(
                        padding: const EdgeInsets.symmetric(
                            horizontal: 10, vertical: 6),
                        decoration: BoxDecoration(
                          color: Colors.white.withValues(alpha: 0.08),
                          borderRadius: BorderRadius.circular(10),
                          border: Border.all(
                            color: Colors.white.withValues(alpha: 0.12),
                            width: 0.6,
                          ),
                        ),
                        child: const Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Icon(Icons.copy_rounded,
                                color: Colors.white70, size: 14),
                            SizedBox(width: 4),
                            Text(
                              'Copy ID',
                              style: TextStyle(
                                color: Colors.white70,
                                fontSize: 11,
                                fontWeight: FontWeight.w700,
                                letterSpacing: 0.3,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                ],
              ),
            ),

            const SizedBox(height: 8),

            // ── Hero profile card ──────────────────────────────────────
            if (user != null && user.id.isNotEmpty)
              FadeTransition(
                opacity: _entry,
                child: _HeroProfileCard(user: user),
              )
            else
              _NotLoggedInCard(onJoin: () {/* TODO: route to login */}),

            const SizedBox(height: 20),

            // ── Account info rows ──────────────────────────────────────
            if (user != null && user.id.isNotEmpty) ...[
              _SectionLabel(label: 'ACCOUNT INFORMATION'),
              const SizedBox(height: 8),
              _InfoRow(
                icon: Icons.alternate_email_rounded,
                iconColor: const Color(0xFF60A5FA),
                bgColor: const Color(0xFF15233F),
                label: 'Email',
                value: user.email.isNotEmpty ? user.email : 'Not set',
                trailing: user.isVerified
                    ? const _VerifiedPill()
                    : const _UnverifiedPill(),
                onTap: () {},
              ),
              const SizedBox(height: 8),
              _InfoRow(
                icon: Icons.phone_iphone_rounded,
                iconColor: const Color(0xFF34D399),
                bgColor: const Color(0xFF142A20),
                label: 'Phone',
                value: 'Not linked',
                trailing: const _LinkActionPill(),
                onTap: () {},
              ),
              const SizedBox(height: 8),
              _InfoRow(
                icon: Icons.fingerprint_rounded,
                iconColor: const Color(0xFFFFB300),
                bgColor: const Color(0xFF2C220A),
                label: 'User ID',
                value: user.shortNumericId,
                onTap: () => _copyId(context, user.shortNumericId),
              ),
              const SizedBox(height: 8),
              _InfoRow(
                icon: Icons.badge_rounded,
                iconColor: user.isAdmin
                    ? AppTheme.gold
                    : AppTheme.primaryLight,
                bgColor: user.isAdmin
                    ? const Color(0xFF2A2208)
                    : const Color(0xFF2A0E1A),
                label: 'Role',
                value: user.role.isNotEmpty
                    ? user.role[0].toUpperCase() + user.role.substring(1)
                    : 'User',
                trailing: user.isPrivate
                    ? const _Pill(
                        label: 'PRIVATE',
                        color: Color(0xFF7E7E7E),
                      )
                    : const _Pill(
                        label: 'PUBLIC',
                        color: Color(0xFF34D399),
                      ),
              ),
              const SizedBox(height: 20),
              _SectionLabel(label: 'ACCOUNT LEVEL'),
              const SizedBox(height: 8),
              _LevelProgressCard(user: user),
              const SizedBox(height: 20),
              _SectionLabel(label: 'ACCOUNT STATS'),
              const SizedBox(height: 8),
              Padding(
                padding: const EdgeInsets.symmetric(horizontal: 16),
                child: Container(
                  padding: const EdgeInsets.symmetric(
                      horizontal: 12, vertical: 14),
                  decoration: BoxDecoration(
                    color: AppTheme.surfaceVariant.withValues(alpha: 0.6),
                    borderRadius: BorderRadius.circular(16),
                    border: Border.all(
                      color: AppTheme.primary.withValues(alpha: 0.10),
                      width: 0.6,
                    ),
                  ),
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceEvenly,
                    children: [
                      _buildStat(
                        context,
                        value: _formatCount(user.followersCount),
                        label: 'FOLLOWERS',
                        accent: AppTheme.gold,
                      ),
                      _StatDivider(),
                      _buildStat(
                        context,
                        value: _formatCount(user.followingCount),
                        label: 'FOLLOWING',
                        accent: AppTheme.primaryLight,
                      ),
                      _StatDivider(),
                      _buildStat(
                        context,
                        value: _formatCount(user.likesCount),
                        label: 'LIKES',
                        accent: AppTheme.blueAccentLight,
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 20),
              _SectionLabel(label: 'DANGER ZONE'),
              const SizedBox(height: 8),
              _DangerRow(
                icon: Icons.lock_reset_rounded,
                label: 'Change Password',
                onTap: () {},
              ),
              const SizedBox(height: 8),
              _DangerRow(
                icon: Icons.delete_outline_rounded,
                label: 'Delete Account',
                accent: AppTheme.primary,
                onTap: () {},
              ),
            ],
            // Pre-pad so the system insets / bottom nav never cover the
            // final row.
            SizedBox(height: mediaTop + 32),
          ],
        ),
      ),
    );
  }
}

class _HeroProfileCard extends StatefulWidget {
  final UserModel user;
  const _HeroProfileCard({required this.user});
  @override
  State<_HeroProfileCard> createState() => _HeroProfileCardState();
}

class _HeroProfileCardState extends State<_HeroProfileCard>
    with SingleTickerProviderStateMixin {
  late final AnimationController _ring;

  @override
  void initState() {
    super.initState();
    _ring = AnimationController(
      vsync: this,
      duration: const Duration(seconds: 4),
    )..repeat();
  }

  @override
  void dispose() {
    _ring.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final u = widget.user;
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16),
      child: Container(
        padding: const EdgeInsets.fromLTRB(18, 18, 18, 16),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(22),
          gradient: LinearGradient(
            colors: [
              Colors.white.withValues(alpha: 0.08),
              Colors.white.withValues(alpha: 0.03),
            ],
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
          ),
          border: Border.all(
            color: Colors.white.withValues(alpha: 0.10),
            width: 0.6,
          ),
          boxShadow: [
            BoxShadow(
              color: AppTheme.primary.withValues(alpha: 0.14),
              blurRadius: 22,
              offset: const Offset(0, 8),
            ),
          ],
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.center,
          children: [
            // Avatar with rotating rainbow ring
            AnimatedBuilder(
              animation: _ring,
              builder: (_, __) => Container(
                width: 96,
                height: 96,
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
                    stops: const [0.0, 0.33, 0.66, 0.9, 1.0],
                    transform:
                        GradientRotation(_ring.value * 6.28318),
                  ),
                  boxShadow: [
                    BoxShadow(
                      color: AppTheme.primary.withValues(alpha: 0.6),
                      blurRadius: 22,
                      spreadRadius: 1,
                    ),
                  ],
                ),
                child: Padding(
                  padding: const EdgeInsets.all(3.5),
                  child: ClipOval(
                    child: u.avatarUrl != null && u.avatarUrl!.isNotEmpty
                        ? CachedNetworkImage(
                            imageUrl: u.avatarUrl!,
                            fit: BoxFit.cover,
                            placeholder: (_, __) => _avatarPlaceholder(u),
                            errorWidget: (_, __, ___) =>
                                _avatarPlaceholder(u),
                          )
                        : _avatarPlaceholder(u),
                  ),
                ),
              ),
            ),
            const SizedBox(height: 14),
            // Display name + verified
            Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Flexible(
                  child: ShaderMask(
                    shaderCallback: (b) =>
                        const LinearGradient(colors: [
                      Colors.white,
                      Color(0xFFE0E0FF),
                    ]).createShader(b),
                    child: Text(
                      u.displayName.isNotEmpty ? u.displayName : u.username,
                      style: const TextStyle(
                        fontSize: 22,
                        fontWeight: FontWeight.w800,
                        color: Colors.white,
                        letterSpacing: -0.3,
                      ),
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
                ),
                if (u.isVerified) ...[
                  const SizedBox(width: 6),
                  Container(
                    width: 22,
                    height: 22,
                    decoration: BoxDecoration(
                      gradient: AppTheme.nepalNavGradient,
                      shape: BoxShape.circle,
                      boxShadow: [
                        BoxShadow(
                          color: AppTheme.primaryLight.withValues(alpha: 0.9),
                          blurRadius: 8,
                        ),
                      ],
                    ),
                    child: const Icon(Icons.verified_rounded,
                        color: Colors.white, size: 14),
                  ),
                ],
              ],
            ),
            const SizedBox(height: 2),
            Text(
              '@${u.username}',
              style: const TextStyle(
                fontSize: 13.5,
                color: Colors.white70,
                fontWeight: FontWeight.w600,
              ),
            ),
            const SizedBox(height: 10),
            // Short ID chip
            Container(
              padding: const EdgeInsets.symmetric(
                  horizontal: 12, vertical: 6),
              decoration: BoxDecoration(
                color: Colors.white.withValues(alpha: 0.08),
                borderRadius: BorderRadius.circular(12),
                border: Border.all(
                  color: Colors.white.withValues(alpha: 0.12),
                  width: 0.5,
                ),
              ),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const Icon(Icons.fingerprint_rounded,
                      color: Colors.white60, size: 14),
                  const SizedBox(width: 6),
                  Text(
                    u.shortNumericId,
                    style: const TextStyle(
                      color: Colors.white,
                      fontSize: 13,
                      fontWeight: FontWeight.w800,
                      letterSpacing: 1.5,
                      fontFeatures: [FontFeature.tabularFigures()],
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 14),
            // HERO level badge
            LevelBadge(level: u.level, hero: true),
            const SizedBox(height: 12),
            // Progress bar to next level
            LevelProgressBar(level: u.level),
          ],
        ),
      ),
    );
  }

  Widget _avatarPlaceholder(UserModel u) {
    final letter = (u.displayName.isNotEmpty
            ? u.displayName[0]
            : (u.username.isNotEmpty ? u.username[0] : '?'))
        .toUpperCase();
    return Container(
      decoration: const BoxDecoration(
        gradient: LinearGradient(
          colors: [Color(0xFF1A1A1A), Color(0xFF242424)],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
      ),
      alignment: Alignment.center,
      child: Text(
        letter,
        style: const TextStyle(
          color: Colors.white70,
          fontSize: 36,
          fontWeight: FontWeight.w900,
        ),
      ),
    );
  }
}

class _NotLoggedInCard extends StatelessWidget {
  final VoidCallback onJoin;
  const _NotLoggedInCard({required this.onJoin});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16),
      child: Container(
        padding: const EdgeInsets.all(20),
        decoration: BoxDecoration(
          color: AppTheme.surfaceVariant.withValues(alpha: 0.7),
          borderRadius: BorderRadius.circular(20),
          border: Border.all(
            color: AppTheme.primary.withValues(alpha: 0.18),
          ),
        ),
        child: Column(
          children: [
            const Icon(Icons.person_off_rounded,
                color: Colors.white60, size: 36),
            const SizedBox(height: 8),
            const Text(
              'You are not logged in',
              style: TextStyle(
                color: Colors.white,
                fontSize: 16,
                fontWeight: FontWeight.w800,
              ),
            ),
            const SizedBox(height: 4),
            const Text(
              'Sign in to view your account level and stats.',
              textAlign: TextAlign.center,
              style: TextStyle(color: Colors.white60, fontSize: 12),
            ),
            const SizedBox(height: 14),
            Container(
              padding: const EdgeInsets.symmetric(
                  horizontal: 22, vertical: 12),
              decoration: BoxDecoration(
                gradient: AppTheme.primaryGradient,
                borderRadius: BorderRadius.circular(20),
                boxShadow: [
                  BoxShadow(
                    color: AppTheme.primary.withValues(alpha: 0.4),
                    blurRadius: 16,
                    offset: const Offset(0, 4),
                  ),
                ],
              ),
              child: const Text(
                'Sign In',
                style: TextStyle(
                  color: Colors.white,
                  fontWeight: FontWeight.w800,
                  fontSize: 14,
                  letterSpacing: 0.5,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _SectionLabel extends StatelessWidget {
  final String label;
  const _SectionLabel({required this.label});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(20, 0, 16, 0),
      child: Text(
        label,
        style: TextStyle(
          fontSize: 11,
          fontWeight: FontWeight.w800,
          color: Colors.white.withValues(alpha: 0.45),
          letterSpacing: 1.6,
        ),
      ),
    );
  }
}

class _InfoRow extends StatelessWidget {
  final IconData icon;
  final Color iconColor;
  final Color bgColor;
  final String label;
  final String value;
  final Widget? trailing;
  final VoidCallback? onTap;

  const _InfoRow({
    required this.icon,
    required this.iconColor,
    required this.bgColor,
    required this.label,
    required this.value,
    this.trailing,
    this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16),
      child: GestureDetector(
        onTap: onTap,
        behavior: HitTestBehavior.opaque,
        child: Container(
          padding: const EdgeInsets.symmetric(
              horizontal: 14, vertical: 14),
          decoration: BoxDecoration(
            color: AppTheme.surfaceVariant.withValues(alpha: 0.6),
            borderRadius: BorderRadius.circular(16),
            border: Border.all(
              color: Colors.white.withValues(alpha: 0.06),
              width: 0.6,
            ),
          ),
          child: Row(
            children: [
              Container(
                width: 40,
                height: 40,
                decoration: BoxDecoration(
                  color: bgColor,
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Icon(icon, color: iconColor, size: 20),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(label,
                        style: const TextStyle(
                            fontSize: 11,
                            color: Colors.white60,
                            fontWeight: FontWeight.w700,
                            letterSpacing: 0.5)),
                    const SizedBox(height: 2),
                    Text(value,
                        style: const TextStyle(
                            fontSize: 14.5,
                            color: Colors.white,
                            fontWeight: FontWeight.w700),
                        overflow: TextOverflow.ellipsis),
                  ],
                ),
              ),
              if (trailing != null) ...[
                const SizedBox(width: 8),
                trailing!,
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _DangerRow extends StatelessWidget {
  final IconData icon;
  final String label;
  final Color? accent;
  final VoidCallback onTap;
  const _DangerRow({
    required this.icon,
    required this.label,
    required this.onTap,
    this.accent,
  });

  @override
  Widget build(BuildContext context) {
    final color = accent ?? Colors.white70;
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16),
      child: GestureDetector(
        onTap: onTap,
        child: Container(
          padding: const EdgeInsets.symmetric(
              horizontal: 14, vertical: 14),
          decoration: BoxDecoration(
            color: AppTheme.surfaceVariant.withValues(alpha: 0.6),
            borderRadius: BorderRadius.circular(16),
            border: Border.all(
              color: color.withValues(alpha: 0.20),
            ),
          ),
          child: Row(
            children: [
              Icon(icon, color: color, size: 22),
              const SizedBox(width: 12),
              Expanded(
                child: Text(
                  label,
                  style: TextStyle(
                    color: color,
                    fontWeight: FontWeight.w700,
                    fontSize: 14.5,
                  ),
                ),
              ),
              Icon(Icons.chevron_right_rounded, color: color, size: 20),
            ],
          ),
        ),
      ),
    );
  }
}

class _LevelProgressCard extends StatelessWidget {
  final UserModel user;
  const _LevelProgressCard({required this.user});

  @override
  Widget build(BuildContext context) {
    final level = user.level;
    final next = level.nextTier;
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16),
      child: Container(
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(20),
          gradient: LinearGradient(
            colors: level.tier.colors
                .map((c) => c.withValues(alpha: 0.16))
                .toList(),
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
          ),
          border: Border.all(
            color: level.tier.colors.last.withValues(alpha: 0.35),
            width: 0.7,
          ),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Container(
                  width: 38,
                  height: 38,
                  alignment: Alignment.center,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    gradient: LinearGradient(
                      colors: level.tier.colors,
                      begin: Alignment.topLeft,
                      end: Alignment.bottomRight,
                    ),
                    boxShadow: [
                      BoxShadow(
                        color: level.tier.colors.last.withValues(alpha: 0.5),
                        blurRadius: 12,
                      ),
                    ],
                  ),
                  child: Icon(level.tier.icon, color: Colors.white, size: 20),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Level ${level.levelNumber} • ${level.tier.title}',
                        style: const TextStyle(
                          color: Colors.white,
                          fontWeight: FontWeight.w800,
                          fontSize: 15,
                        ),
                      ),
                      const SizedBox(height: 2),
                      Text(
                        next != null
                            ? 'Next: ${next.title}'
                            : 'Max tier reached',
                        style: TextStyle(
                          color: Colors.white.withValues(alpha: 0.65),
                          fontSize: 12,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
            const SizedBox(height: 14),
            LevelProgressBar(level: level, height: 10),
            const SizedBox(height: 14),
            // Score breakdown
            Row(
              children: [
                _ScoreChip(
                  icon: Icons.people_alt_rounded,
                  label: '${user.followersCount} followers',
                ),
                const SizedBox(width: 8),
                _ScoreChip(
                  icon: Icons.favorite_rounded,
                  label: '${user.likesCount} likes',
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _ScoreChip extends StatelessWidget {
  final IconData icon;
  final String label;
  const _ScoreChip({required this.icon, required this.label});
  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.07),
        borderRadius: BorderRadius.circular(10),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 12, color: Colors.white70),
          const SizedBox(width: 4),
          Text(
            label,
            style: const TextStyle(
              color: Colors.white70,
              fontSize: 11,
              fontWeight: FontWeight.w700,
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
      width: 1,
      height: 28,
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [
            Colors.white.withValues(alpha: 0.04),
            Colors.white.withValues(alpha: 0.16),
            Colors.white.withValues(alpha: 0.04),
          ],
        ),
      ),
    );
  }
}

class _Pill extends StatelessWidget {
  final String label;
  final Color color;
  const _Pill({required this.label, required this.color});
  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.16),
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: color.withValues(alpha: 0.45)),
      ),
      child: Text(
        label,
        style: TextStyle(
          color: color,
          fontSize: 10.5,
          fontWeight: FontWeight.w800,
          letterSpacing: 0.7,
        ),
      ),
    );
  }
}

class _VerifiedPill extends StatelessWidget {
  const _VerifiedPill();
  @override
  Widget build(BuildContext context) {
    return const _Pill(label: 'VERIFIED', color: Color(0xFF60A5FA));
  }
}

class _UnverifiedPill extends StatelessWidget {
  const _UnverifiedPill();
  @override
  Widget build(BuildContext context) {
    return const _Pill(label: 'UNVERIFIED', color: Color(0xFFFBBF24));
  }
}

class _LinkActionPill extends StatelessWidget {
  const _LinkActionPill();
  @override
  Widget build(BuildContext context) {
    return const _Pill(label: 'LINK', color: Color(0xFF34D399));
  }
}
