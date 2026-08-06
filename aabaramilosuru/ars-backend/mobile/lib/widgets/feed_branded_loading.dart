import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../theme/app_theme.dart';

/// Branded loading splash shown by the home feed while feed data is
/// being fetched.
///
/// Why this exists separately from a plain spinner:
///   • The feed usually first shows a cached frame and then silently
///     refreshes from the network. Without a branded loading state the
///     user sees raw system chrome for hundreds of milliseconds.
///   • We want a single, consistent visual that NEVER collapses to a
///     pure black background — this is the visual that protects the
///     home feed from "black home feed" reports.
class FeedBrandedLoading extends StatelessWidget {
  final String? headline;
  final String? subline;

  const FeedBrandedLoading({
    super.key,
    this.headline,
    this.subline,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      // Gradient background — guaranteed not pure black even before
      // child layout completes. This is the critical "never black"
      // guarantee.
      decoration: BoxDecoration(
        gradient: LinearGradient(
          colors: [
            const Color(0xFF0F0F12),
            AppTheme.primary.withValues(alpha: 0.10),
            const Color(0xFF0A0A0E),
          ],
          stops: const [0.0, 0.55, 1.0],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
      ),
      child: SafeArea(
        bottom: false,
        child: Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const _PulsingLogo(),
              const SizedBox(height: 28),
              Text(
                headline ?? 'Loading your feed',
                textAlign: TextAlign.center,
                style: GoogleFonts.manrope(
                  fontSize: 17,
                  fontWeight: FontWeight.w700,
                  color: Colors.white.withValues(alpha: 0.92),
                ),
              ),
              const SizedBox(height: 8),
              Text(
                subline ?? 'Getting the best videos for you',
                textAlign: TextAlign.center,
                style: GoogleFonts.manrope(
                  fontSize: 13,
                  color: Colors.white.withValues(alpha: 0.45),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Small, branded logo that pulses gently while the feed loads.
class _PulsingLogo extends StatefulWidget {
  const _PulsingLogo();

  @override
  State<_PulsingLogo> createState() => _PulsingLogoState();
}

class _PulsingLogoState extends State<_PulsingLogo>
    with SingleTickerProviderStateMixin {
  late final AnimationController _controller;
  late final Animation<double> _pulse;

  @override
  void initState() {
    super.initState();
    _controller = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1500),
    )..repeat(reverse: true);
    _pulse = Tween<double>(begin: 0.55, end: 1.0).animate(
      CurvedAnimation(parent: _controller, curve: Curves.easeInOutSine),
    );
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _pulse,
      builder: (context, _) {
        return Container(
          width: 96,
          height: 96,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            gradient: AppTheme.avatarRingGradient,
            boxShadow: [
              BoxShadow(
                color: AppTheme.primary.withValues(alpha: 0.45 * _pulse.value),
                blurRadius: 28 * _pulse.value,
                spreadRadius: 2,
              ),
            ],
          ),
          child: Center(
            child: Container(
              width: 80,
              height: 80,
              decoration: const BoxDecoration(
                shape: BoxShape.circle,
                color: Color(0xFF0A0A0E),
              ),
              child: Icon(
                Icons.play_arrow_rounded,
                color: Colors.white.withValues(alpha: 0.92),
                size: 40,
              ),
            ),
          ),
        );
      },
    );
  }
}
