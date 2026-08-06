import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

import '../../../models/user_model.dart';
import '../../../services/auth_service.dart';
import '../../../theme/app_theme.dart';
import '../../../widgets/ars_image.dart';
import '../../../widgets/user_level_badge.dart';

// ════════════════════════════════════════════════════════════════
//  Premium profile header — used at the top of the Settings screen.
//  Shows real account data from AuthService + level badge.
// ════════════════════════════════════════════════════════════════

class SettingsProfileHeader extends StatefulWidget {
  const SettingsProfileHeader({super.key});

  @override
  State<SettingsProfileHeader> createState() => _SettingsProfileHeaderState();
}

class _SettingsProfileHeaderState extends State<SettingsProfileHeader>
    with SingleTickerProviderStateMixin {
  late final AnimationController _ring;
  late final AnimationController _entry;

  @override
  void initState() {
    super.initState();
    _ring = AnimationController(
      vsync: this,
      duration: const Duration(seconds: 5),
    )..repeat();
    _entry = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 500),
    )..forward();
  }

  @override
  void dispose() {
    _ring.dispose();
    _entry.dispose();
    super.dispose();
  }

  String _formatCount(int n) {
    if (n >= 1000000) return '${(n / 1000000).toStringAsFixed(1)}M';
    if (n >= 1000) return '${(n / 1000).toStringAsFixed(1)}K';
    return n.toString();
  }

  @override
  Widget build(BuildContext context) {
    final user = AuthService().currentUser;
    if (user == null || user.id.isEmpty) {
      return _GuestHeader();
    }
    return _LoadedHeader(
      user: user,
      ring: _ring,
      entry: _entry,
      formatCount: _formatCount,
    );
  }
}

class _LoadedHeader extends StatelessWidget {
  final UserModel user;
  final AnimationController ring;
  final AnimationController entry;
  final String Function(int) formatCount;
  const _LoadedHeader({
    required this.user,
    required this.ring,
    required this.entry,
    required this.formatCount,
  });

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
      child: Container(
        padding: const EdgeInsets.fromLTRB(18, 16, 18, 14),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(22),
          gradient: LinearGradient(
            colors: [
              Colors.white.withValues(alpha: 0.07),
              Colors.white.withValues(alpha: 0.025),
            ],
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
          ),
          border: Border.all(
            color: Colors.white.withValues(alpha: 0.08),
          ),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withValues(alpha: 0.5),
              blurRadius: 24,
              offset: const Offset(0, 12),
            ),
          ],
        ),
        child: Row(
          children: [
            // Avatar with rotating ring
            AnimatedBuilder(
              animation: ring,
              builder: (_, __) => Container(
                width: 72,
                height: 72,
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
                        GradientRotation(ring.value * 6.28318),
                  ),
                  boxShadow: [
                    BoxShadow(
                      color:
                          AppTheme.primary.withValues(alpha: 0.55),
                      blurRadius: 18,
                      spreadRadius: 1,
                    ),
                  ],
                ),
                child: Padding(
                  padding: const EdgeInsets.all(2.5),
                  child: ClipOval(
                    child: ArsImage(
                      imageUrl: user.avatarUrl,
                      width: 72,
                      height: 72,
                      fit: BoxFit.cover,
                      placeholderText: user.displayName.isNotEmpty
                          ? user.displayName[0].toUpperCase()
                          : null,
                    ),
                  ),
                ),
              ),
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  Row(
                    children: [
                      Flexible(
                        child: Text(
                          user.displayName.isNotEmpty
                              ? user.displayName
                              : user.username,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: GoogleFonts.manrope(
                            color: Colors.white,
                            fontWeight: FontWeight.w800,
                            fontSize: 17,
                            letterSpacing: -0.2,
                          ),
                        ),
                      ),
                      if (user.isVerified) ...[
                        const SizedBox(width: 5),
                        Container(
                          width: 18,
                          height: 18,
                          alignment: Alignment.center,
                          decoration: BoxDecoration(
                            shape: BoxShape.circle,
                            gradient: AppTheme.nepalNavGradient,
                          ),
                          child: const Icon(Icons.verified_rounded,
                              color: Colors.white, size: 12),
                        ),
                      ],
                    ],
                  ),
                  const SizedBox(height: 2),
                  Text(
                    '@${user.username}',
                    style: GoogleFonts.manrope(
                      color: Colors.white60,
                      fontSize: 12.5,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                  const SizedBox(height: 8),
                  // Level badge + ID chip row
                  Row(
                    children: [
                      LevelBadge(level: user.level),
                      const SizedBox(width: 6),
                      Container(
                        padding: const EdgeInsets.symmetric(
                            horizontal: 7, vertical: 3),
                        decoration: BoxDecoration(
                          color: Colors.white.withValues(alpha: 0.08),
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: Text(
                          'ID ${user.shortNumericId}',
                          style: const TextStyle(
                            color: Colors.white70,
                            fontSize: 10,
                            fontWeight: FontWeight.w700,
                            letterSpacing: 0.4,
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),
                  // Mini stats row
                  Row(
                    children: [
                      _miniStat(formatCount(user.followingCount),
                          'Following', AppTheme.primaryLight),
                      _dotSep(),
                      _miniStat(formatCount(user.followersCount),
                          'Followers', AppTheme.gold),
                      _dotSep(),
                      _miniStat(formatCount(user.likesCount), 'Likes',
                          AppTheme.blueAccentLight),
                    ],
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _miniStat(String v, String label, Color c) => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            v,
            style: TextStyle(
              color: Colors.white,
              fontSize: 13.5,
              fontWeight: FontWeight.w900,
              shadows: [
                Shadow(color: c.withValues(alpha: 0.6), blurRadius: 6),
              ],
            ),
          ),
          Text(
            label.toUpperCase(),
            style: TextStyle(
              fontSize: 9,
              color: c,
              fontWeight: FontWeight.w800,
              letterSpacing: 0.7,
            ),
          ),
        ],
      );

  Widget _dotSep() => Padding(
        padding: const EdgeInsets.symmetric(horizontal: 8),
        child: Container(
          width: 3,
          height: 3,
          decoration: const BoxDecoration(
            color: Color(0xFF555555),
            shape: BoxShape.circle,
          ),
        ),
      );
}

class _GuestHeader extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
      child: Container(
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          color: AppTheme.surfaceVariant.withValues(alpha: 0.6),
          borderRadius: BorderRadius.circular(20),
          border: Border.all(
            color: AppTheme.primary.withValues(alpha: 0.18),
          ),
        ),
        child: Row(
          children: [
            Container(
              width: 64,
              height: 64,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: AppTheme.primary.withValues(alpha: 0.16),
                border: Border.all(
                  color: AppTheme.primary.withValues(alpha: 0.5),
                ),
              ),
              child: const Icon(Icons.person_outline,
                  color: Colors.white, size: 30),
            ),
            const SizedBox(width: 14),
            const Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text('Guest user',
                      style: TextStyle(
                          color: Colors.white,
                          fontWeight: FontWeight.w800,
                          fontSize: 16)),
                  SizedBox(height: 2),
                  Text(
                    'Sign in to unlock levels & ID',
                    style: TextStyle(
                        color: Colors.white60, fontSize: 12),
                  ),
                ],
              ),
            ),
            Container(
              padding: const EdgeInsets.symmetric(
                  horizontal: 14, vertical: 8),
              decoration: BoxDecoration(
                gradient: AppTheme.primaryGradient,
                borderRadius: BorderRadius.circular(14),
              ),
              child: const Text(
                'Sign In',
                style: TextStyle(
                  color: Colors.white,
                  fontWeight: FontWeight.w800,
                  fontSize: 12,
                  letterSpacing: 0.4,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

// ════════════════════════════════════════════════════════════════
//  Settings list section + item widgets (the existing UI, now
//  polished).
// ════════════════════════════════════════════════════════════════

class SettingsSection extends StatelessWidget {
  final String title;
  final List<SettingsItemData> items;
  const SettingsSection(
      {super.key, required this.title, required this.items});

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(20, 22, 4, 8),
          child: Text(
            title.toUpperCase(),
            style: TextStyle(
              fontSize: 11,
              color: Colors.white.withValues(alpha: 0.40),
              fontWeight: FontWeight.w800,
              letterSpacing: 1.6,
            ),
          ),
        ),
        Container(
          margin: const EdgeInsets.symmetric(horizontal: 14),
          decoration: BoxDecoration(
            color: AppTheme.surfaceVariant.withValues(alpha: 0.55),
            borderRadius: BorderRadius.circular(20),
            border: Border.all(
              color: Colors.white.withValues(alpha: 0.06),
            ),
          ),
          child: Column(
            children: List.generate(items.length, (i) {
              final it = items[i];
              final last = i == items.length - 1;
              return _SettingsTile(
                item: it,
                showDivider: !last,
              );
            }),
          ),
        ),
      ],
    );
  }
}

class SettingsItemData {
  final String label;
  final String iconKey;
  final String? subtitle;
  final Color? iconColor;
  final VoidCallback onTap;
  const SettingsItemData({
    required this.label,
    required this.iconKey,
    this.subtitle,
    this.iconColor,
    required this.onTap,
  });
}

class _SettingsTile extends StatelessWidget {
  final SettingsItemData item;
  final bool showDivider;
  const _SettingsTile({required this.item, required this.showDivider});

  static const Map<String, IconData> _iconMap = {
    'account': Icons.person_rounded,
    'lock': Icons.lock_outline_rounded,
    'shield': Icons.shield_rounded,
    'coin': Icons.monetization_on_outlined,
    'bell': Icons.notifications_outlined,
    'settings2': Icons.tune_rounded,
    'help': Icons.help_outline_rounded,
    'info': Icons.info_outline_rounded,
    'palette': Icons.palette_outlined,
    'language': Icons.language_rounded,
    'data': Icons.data_saver_off_outlined,
    'shield_lock': Icons.privacy_tip_outlined,
  };

  static const Map<String, Color> _defaultColors = {
    'account': Color(0xFFFF6B9D),
    'lock': Color(0xFFA78BFA),
    'shield': Color(0xFF34D399),
    'coin': Color(0xFFFBBF24),
    'bell': Color(0xFF60A5FA),
    'settings2': Color(0xFFF87171),
    'help': Color(0xFF6EE7B7),
    'info': Color(0xFF93C5FD),
    'palette': Color(0xFFFF6B9D),
    'language': Color(0xFF60A5FA),
    'data': Color(0xFF34D399),
    'shield_lock': Color(0xFFA78BFA),
  };

  @override
  Widget build(BuildContext context) {
    final color = item.iconColor ?? _defaultColors[item.iconKey] ?? Colors.white60;
    final icon = _iconMap[item.iconKey] ?? Icons.circle_outlined;

    return Column(
      children: [
        Material(
          color: Colors.transparent,
          child: InkWell(
            onTap: item.onTap,
            borderRadius: BorderRadius.circular(20),
            child: Padding(
              padding:
                  const EdgeInsets.symmetric(horizontal: 14, vertical: 13),
              child: Row(
                children: [
                  Container(
                    width: 38,
                    height: 38,
                    decoration: BoxDecoration(
                      color: color.withValues(alpha: 0.16),
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(
                        color: color.withValues(alpha: 0.32),
                      ),
                    ),
                    child: Icon(icon, color: color, size: 19),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(
                          item.label,
                          style: GoogleFonts.manrope(
                            color: Colors.white,
                            fontWeight: FontWeight.w700,
                            fontSize: 14.5,
                          ),
                        ),
                        if (item.subtitle != null) ...[
                          const SizedBox(height: 2),
                          Text(
                            item.subtitle!,
                            style: GoogleFonts.manrope(
                              color: Colors.white60,
                              fontSize: 11.5,
                              fontWeight: FontWeight.w500,
                            ),
                          ),
                        ],
                      ],
                    ),
                  ),
                  Icon(
                    Icons.chevron_right_rounded,
                    color: Colors.white.withValues(alpha: 0.22),
                    size: 20,
                  ),
                ],
              ),
            ),
          ),
        ),
        if (showDivider)
          Padding(
            padding: const EdgeInsets.only(left: 64),
            child: Container(
              height: 0.5,
              color: Colors.white.withValues(alpha: 0.06),
            ),
          ),
      ],
    );
  }
}

// ════════════════════════════════════════════════════════════════
//  Custom Toggle Switch — kept for sub-screens
// ════════════════════════════════════════════════════════════════

class AppToggle extends StatefulWidget {
  final bool value;
  final ValueChanged<bool> onChanged;
  final Color? activeColor;
  const AppToggle(
      {super.key,
      required this.value,
      required this.onChanged,
      this.activeColor});

  @override
  State<AppToggle> createState() => _AppToggleState();
}

class _AppToggleState extends State<AppToggle>
    with SingleTickerProviderStateMixin {
  late AnimationController _controller;

  @override
  void initState() {
    super.initState();
    _controller = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 280),
    );
    if (widget.value) _controller.value = 1;
  }

  @override
  void didUpdateWidget(AppToggle old) {
    super.didUpdateWidget(old);
    if (widget.value != old.value) {
      if (widget.value) {
        _controller.forward();
      } else {
        _controller.reverse();
      }
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: () => widget.onChanged(!widget.value),
      child: AnimatedBuilder(
        animation: _controller,
        builder: (_, __) {
          final v = _controller.value;
          final accent = widget.activeColor ?? AppTheme.primary;
          return Container(
            width: 50,
            height: 28,
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(14),
              gradient: v > 0.5
                  ? LinearGradient(
                      colors: [accent, accent.withValues(alpha: 0.7)],
                      begin: Alignment.centerLeft,
                      end: Alignment.centerRight,
                    )
                  : null,
              color: v <= 0.5
                  ? Colors.white.withValues(alpha: 0.10)
                  : null,
              border: Border.all(
                color: v > 0.5
                    ? Colors.transparent
                    : Colors.white.withValues(alpha: 0.15),
              ),
              boxShadow: v > 0.5
                  ? [
                      BoxShadow(
                        color: accent.withValues(alpha: 0.4),
                        blurRadius: 10,
                        spreadRadius: 0,
                      ),
                    ]
                  : null,
            ),
            child: Stack(
              children: [
                AnimatedPositioned(
                  duration: const Duration(milliseconds: 260),
                  curve: Curves.easeOutCubic,
                  top: 3,
                  left: 3 + (44 * v),
                  child: Container(
                    width: 22,
                    height: 22,
                    decoration: BoxDecoration(
                      color: Colors.white,
                      shape: BoxShape.circle,
                      boxShadow: [
                        BoxShadow(
                          color: Colors.black.withValues(alpha: 0.25),
                          blurRadius: 4,
                        ),
                      ],
                    ),
                  ),
                ),
              ],
            ),
          );
        },
      ),
    );
  }
}

// ════════════════════════════════════════════════════════════════
//  Sub-screen header
// ════════════════════════════════════════════════════════════════

Widget subScreenHeader(BuildContext context, String title,
    {List<Widget> actions = const []}) {
  return Container(
    padding: const EdgeInsets.fromLTRB(8, 8, 12, 12),
    decoration: const BoxDecoration(
      border: Border(bottom: BorderSide(color: Color(0xFF1A1A1A))),
    ),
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
          title,
          style: GoogleFonts.manrope(
            fontSize: 18,
            fontWeight: FontWeight.w800,
            color: Colors.white,
          ),
        ),
        const Spacer(),
        ...actions,
      ],
    ),
  );
}
