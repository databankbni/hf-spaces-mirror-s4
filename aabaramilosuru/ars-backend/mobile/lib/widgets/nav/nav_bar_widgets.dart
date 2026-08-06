import 'dart:ui';

import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

import '../../theme/app_theme.dart';

/// ARS-style bottom navigation bar with Nepal cultural theme.
///
/// Features:
/// - Glassmorphism dark background with subtle border glow
/// - Active tab has animated glowing underline + gradient icon
/// - Upload button has a continuous pulse animation
/// - Nepal flag pink-to-purple gradient accents
/// - Larger, bolder labels for active tabs
/// - Spring-animated active indicator with icon rotation
class PersistentNavBar extends StatefulWidget {
  final int currentIndex;
  final Function(int) onTap;

  const PersistentNavBar({
    super.key,
    required this.currentIndex,
    required this.onTap,
  });

  @override
  State<PersistentNavBar> createState() => _PersistentNavBarState();
}

class _PersistentNavBarState extends State<PersistentNavBar>
    with TickerProviderStateMixin {
  late AnimationController _pulseController;
  late Animation<double> _pulseAnimation;

  @override
  void initState() {
    super.initState();
    _pulseController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1800),
    )..repeat(reverse: true);
    _pulseAnimation = Tween<double>(begin: 0.96, end: 1.08).animate(
      CurvedAnimation(parent: _pulseController, curve: Curves.easeInOutSine),
    );
  }

  @override
  void dispose() {
    _pulseController.dispose();
    super.dispose();
  }

  void _handleTap(int index) {
    // Re-tap on the same tab can be wired to scroll-to-top later.
    widget.onTap(index);
  }

  @override
  Widget build(BuildContext context) {
    return SafeArea(
      top: false,
      child: Container(
        margin: const EdgeInsets.fromLTRB(12, 0, 12, 8),
        child: ClipRRect(
          borderRadius: BorderRadius.circular(36),
          child: BackdropFilter(
            filter: ImageFilter.blur(sigmaX: 24, sigmaY: 24),
            child: Container(
              height: 74,
              decoration: BoxDecoration(
                color: const Color(0xFF0D0D0D).withAlpha(230),
                borderRadius: BorderRadius.circular(36),
                border: Border.all(
                  color: AppTheme.primary.withAlpha(25),
                  width: 1,
                ),
                boxShadow: [
                  BoxShadow(
                    color: AppTheme.primary.withAlpha(20),
                    blurRadius: 20,
                    spreadRadius: -4,
                  ),
                ],
              ),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.spaceAround,
                children: [
                  NavBarItem(
                    icon: Icons.home_rounded,
                    activeIcon: Icons.home_rounded,
                    label: 'HOME',
                    isActive: widget.currentIndex == 0,
                    onTap: () => _handleTap(0),
                  ),
                  NavBarItem(
                    icon: Icons.explore_rounded,
                    activeIcon: Icons.explore_rounded,
                    label: 'DISCOVER',
                    isActive: widget.currentIndex == 1,
                    onTap: () => _handleTap(1),
                  ),
                  _NavBarUploadButton(
                    pulseAnimation: _pulseAnimation,
                    onTap: () => _handleTap(2),
                  ),
                  NavBarItem(
                    icon: Icons.mail_outline_rounded,
                    activeIcon: Icons.mail_rounded,
                    label: 'INBOX',
                    isActive: widget.currentIndex == 3,
                    onTap: () => _handleTap(3),
                    showBadge: true,
                  ),
                  NavBarItem(
                    icon: Icons.person_outline_rounded,
                    activeIcon: Icons.person_rounded,
                    label: 'PROFILE',
                    isActive: widget.currentIndex == 4,
                    onTap: () => _handleTap(4),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class NavBarItem extends StatefulWidget {
  final IconData icon;
  final IconData activeIcon;
  final String label;
  final bool isActive;
  final VoidCallback onTap;
  final bool showBadge;

  const NavBarItem({
    super.key,
    required this.icon,
    required this.activeIcon,
    required this.label,
    required this.isActive,
    required this.onTap,
    this.showBadge = false,
  });

  @override
  State<NavBarItem> createState() => _NavBarItemState();
}

class _NavBarItemState extends State<NavBarItem>
    with TickerProviderStateMixin {
  late AnimationController _animController;
  late Animation<double> _scaleAnim;
  late Animation<double> _rotationAnim;
  late Animation<double> _glowAnim;

  @override
  void initState() {
    super.initState();
    _animController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 400),
    );
    _scaleAnim = Tween<double>(begin: 1.0, end: 0.85).animate(
      CurvedAnimation(parent: _animController, curve: Curves.easeInOutBack),
    );
    _rotationAnim = Tween<double>(begin: 0.0, end: 1.0).animate(
      CurvedAnimation(parent: _animController, curve: Curves.easeOutBack),
    );
    _glowAnim = Tween<double>(begin: 0.0, end: 1.0).animate(
      CurvedAnimation(parent: _animController, curve: Curves.easeOutCubic),
    );
  }

  @override
  void didUpdateWidget(NavBarItem oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.isActive && !oldWidget.isActive) {
      _animController.forward(from: 0);
    } else if (!widget.isActive && oldWidget.isActive) {
      _animController.reverse();
    }
  }

  @override
  void dispose() {
    _animController.dispose();
    super.dispose();
  }

  void _onTapDown(TapDownDetails details) {
    if (!widget.isActive) {
      _animController.forward();
    }
  }

  void _onTapUp(TapUpDetails details) {
    if (!widget.isActive) {
      Future.delayed(const Duration(milliseconds: 150), () {
        if (mounted) _animController.reverse();
      });
    }
    widget.onTap();
  }

  void _onTapCancel() {
    _animController.reverse();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _animController,
      builder: (context, _) {
        final scale = widget.isActive ? 1.0 : (1.0 - (1.0 - _scaleAnim.value) * 0.5);
        final rotationRad = _rotationAnim.value * 0.2; // ~11 degrees max
        final glowOpacity = _glowAnim.value;

        return Transform.scale(
          scale: scale,
          child: Transform.rotate(
            angle: rotationRad,
            child: GestureDetector(
              onTapDown: _onTapDown,
              onTapUp: _onTapUp,
              onTapCancel: _onTapCancel,
              behavior: HitTestBehavior.opaque,
              child: AnimatedContainer(
                duration: const Duration(milliseconds: 300),
                curve: Curves.easeOutCubic,
                width: 60,
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    // Icon with glow + animated underline
                    SizedBox(
                      height: 28,
                      child: Stack(
                        clipBehavior: Clip.none,
                        alignment: Alignment.center,
                        children: [
                          // Glow behind active icon
                          if (widget.isActive)
                            Positioned(
                              child: Container(
                                width: 36,
                                height: 36,
                                decoration: BoxDecoration(
                                  shape: BoxShape.circle,
                                  boxShadow: [
                                    BoxShadow(
                                      color: AppTheme.primary.withAlpha(50),
                                      blurRadius: 12,
                                      spreadRadius: 2,
                                    ),
                                    BoxShadow(
                                      color: AppTheme.blueAccent.withAlpha(30),
                                      blurRadius: 8,
                                      spreadRadius: -2,
                                    ),
                                  ],
                                ),
                              ),
                            ),
                          // Icon with gradient
                          ShaderMask(
                            shaderCallback: (bounds) {
                              if (widget.isActive) {
                                return const LinearGradient(
                                  colors: [AppTheme.primaryLight, AppTheme.blueAccentLight],
                                  begin: Alignment.topLeft,
                                  end: Alignment.bottomRight,
                                ).createShader(bounds);
                              }
                              return const LinearGradient(
                                colors: [Color(0xFF666666), Color(0xFF666666)],
                              ).createShader(bounds);
                            },
                            child: AnimatedContainer(
                              duration: const Duration(milliseconds: 200),
                              child: Icon(
                                widget.isActive ? widget.activeIcon : widget.icon,
                                size: widget.isActive ? 24 : 22,
                                color: Colors.white,
                              ),
                            ),
                          ),
                          // Glow pulse when tapped
                          if (glowOpacity > 0 && !widget.isActive)
                            Positioned(
                              child: Container(
                                width: 36 + glowOpacity * 8,
                                height: 36 + glowOpacity * 8,
                                decoration: BoxDecoration(
                                  shape: BoxShape.circle,
                                  color: AppTheme.primary.withAlpha((20 * glowOpacity).round()),
                                ),
                              ),
                            ),
                          // Badge dot for inbox
                          if (widget.showBadge && widget.isActive)
                            Positioned(
                              top: -1,
                              right: -3,
                              child: Container(
                                width: 7,
                                height: 7,
                                decoration: const BoxDecoration(
                                  color: AppTheme.primaryLight,
                                  shape: BoxShape.circle,
                                ),
                              ),
                            ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 5),
                    // Label with animated weight + gradient on active
                    ShaderMask(
                      shaderCallback: (bounds) {
                        if (widget.isActive) {
                          return const LinearGradient(
                            colors: [AppTheme.primaryLight, AppTheme.blueAccentLight],
                            begin: Alignment.centerLeft,
                            end: Alignment.centerRight,
                          ).createShader(bounds);
                        }
                        return const LinearGradient(
                          colors: [AppTheme.inactive, AppTheme.inactive],
                        ).createShader(bounds);
                      },
                      child: AnimatedDefaultTextStyle(
                        duration: const Duration(milliseconds: 250),
                        style: GoogleFonts.manrope(
                          fontSize: widget.isActive ? 10 : 9,
                          fontWeight: widget.isActive ? FontWeight.w800 : FontWeight.w500,
                          color: Colors.white,
                          letterSpacing: 0.5,
                        ),
                        child: Text(widget.label),
                      ),
                    ),
                    const SizedBox(height: 3),
                    // Glowing underline indicator with spring animation
                    AnimatedContainer(
                      duration: const Duration(milliseconds: 300),
                      curve: Curves.easeOutCubic,
                      height: 2.5,
                      width: widget.isActive ? 28 : 0,
                      decoration: BoxDecoration(
                        gradient: const LinearGradient(
                          colors: [AppTheme.primaryLight, AppTheme.blueAccentLight],
                          begin: Alignment.centerLeft,
                          end: Alignment.centerRight,
                        ),
                        borderRadius: BorderRadius.circular(4),
                        boxShadow: widget.isActive
                            ? [
                                BoxShadow(
                                  color: AppTheme.primaryLight.withAlpha(120),
                                  blurRadius: 6,
                                  spreadRadius: 1,
                                ),
                                BoxShadow(
                                  color: AppTheme.blueAccentLight.withAlpha(80),
                                  blurRadius: 4,
                                  spreadRadius: -1,
                                ),
                              ]
                            : null,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        );
      },
    );
  }
}

/// Upload (+) button with subtle pulse animation.
/// Features a bold gradient circle with glow and scale pulse.
class _NavBarUploadButton extends AnimatedWidget {
  final VoidCallback onTap;
  final Animation<double> pulseAnimation;

  const _NavBarUploadButton({
    required this.onTap,
    required this.pulseAnimation,
  }) : super(listenable: pulseAnimation);

  @override
  Widget build(BuildContext context) {
    final scale = pulseAnimation.value;
    return GestureDetector(
      onTap: onTap,
      child: Transform.scale(
        scale: scale,
        child: Container(
          width: 56,
          height: 56,
          decoration: BoxDecoration(
            gradient: AppTheme.nepalNavGradient,
            shape: BoxShape.circle,
            boxShadow: [
              BoxShadow(
                color: AppTheme.primaryLight.withAlpha(120),
                blurRadius: 16,
                spreadRadius: 0,
              ),
              BoxShadow(
                color: AppTheme.blueAccent.withAlpha(60),
                blurRadius: 8,
                spreadRadius: -4,
              ),
            ],
          ),
          child: Stack(
            alignment: Alignment.center,
            children: [
              // Inner glow ring
              Container(
                width: 44,
                height: 44,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  border: Border.all(
                    color: Colors.white.withAlpha(40),
                    width: 1.5,
                  ),
                ),
              ),
              // Plus icon with subtle rotation pulse
              ShaderMask(
                shaderCallback: (bounds) => const LinearGradient(
                  colors: [Colors.white, Color(0xFFE0E0FF)],
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                ).createShader(bounds),
                child: Transform.rotate(
                  angle: (scale - 1.0) * 0.5, // subtle rotation on pulse
                  child: const Icon(
                    Icons.add_rounded,
                    color: Colors.white,
                    size: 30,
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
