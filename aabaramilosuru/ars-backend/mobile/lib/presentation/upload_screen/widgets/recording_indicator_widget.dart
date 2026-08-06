import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

import '../../../theme/app_theme.dart';
import '../models/ars_constants.dart';

// ─── Recording Indicator Widget ─────────────────────────────────────────────
// Minimal time label positioned top-center. Recording state is now
// communicated via the top progress bar and capture button animation.

class RecordingIndicatorWidget extends StatelessWidget {
  final String recordingTimeDisplay;

  const RecordingIndicatorWidget({
    super.key,
    required this.recordingTimeDisplay,
  });

  @override
  Widget build(BuildContext context) {
    return Positioned(
      top: 0,
      left: 0,
      right: 0,
      child: SafeArea(
        child: Padding(
          padding: const EdgeInsets.only(top: 12),
          child: Center(
            child: Text(
              recordingTimeDisplay,
              style: GoogleFonts.inter(
                fontSize: 12,
                fontWeight: FontWeight.w600,
                color: ArsColors.white,
              ),
            ),
          ),
        ),
      ),
    );
  }
}

// ─── Countdown Overlay Widget ─────────────────────────────────────────────────

class CountdownOverlayWidget extends StatelessWidget {
  final int countdownValue;
  final Animation<double> countdownAnim;
  final VoidCallback onCancel;

  const CountdownOverlayWidget({
    super.key,
    required this.countdownValue,
    required this.countdownAnim,
    required this.onCancel,
  });

  @override
  Widget build(BuildContext context) {
    return Positioned.fill(
      child: GestureDetector(
        onTap: onCancel,
        child: Container(
          color: Colors.black.withAlpha(80),
          child: Center(
            child: AnimatedBuilder(
              animation: countdownAnim,
              builder: (context, child) {
                final scale = 1.0 + (0.3 * (1.0 - countdownAnim.value));
                final opacity = countdownAnim.value < 0.1
                    ? countdownAnim.value * 10
                    : 1.0;
                return Transform.scale(
                  scale: scale,
                  child: Opacity(
                    opacity: opacity.clamp(0.0, 1.0),
                    child: child,
                  ),
                );
              },
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  ShaderMask(
                    shaderCallback: (b) =>
                        AppTheme.primaryGradient.createShader(b),
                    child: Text(
                      '$countdownValue',
                      style: GoogleFonts.inter(
                        fontSize: 120,
                        fontWeight: FontWeight.w900,
                        color: Colors.white,
                      ),
                    ),
                  ),
                  Text(
                    'Tap to cancel',
                    style: GoogleFonts.inter(
                      fontSize: 14,
                      color: Colors.white70,
                    ),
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

// ─── Timer Picker Overlay Widget ──────────────────────────────────────────────

class TimerPickerOverlayWidget extends StatelessWidget {
  final int timerSeconds;
  final ValueChanged<int> onSelectTimer;
  final VoidCallback onDismiss;

  const TimerPickerOverlayWidget({
    super.key,
    required this.timerSeconds,
    required this.onSelectTimer,
    required this.onDismiss,
  });

  @override
  Widget build(BuildContext context) {
    return Positioned.fill(
      child: GestureDetector(
        onTap: onDismiss,
        child: Container(
          color: Colors.black.withAlpha(120),
          child: Center(
            child: Container(
              margin: const EdgeInsets.symmetric(horizontal: 48),
              padding: const EdgeInsets.symmetric(vertical: 20, horizontal: 24),
              decoration: BoxDecoration(
                color: Colors.black.withAlpha(220),
                borderRadius: BorderRadius.circular(20),
                border: Border.all(color: Colors.white24, width: 1),
              ),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    'Timer',
                    style: GoogleFonts.inter(
                      fontSize: 16,
                      fontWeight: FontWeight.w700,
                      color: ArsColors.white,
                    ),
                  ),
                  const SizedBox(height: 16),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceEvenly,
                    children: [
                      _TimerOption(
                        label: 'Off',
                        selected: timerSeconds == 0,
                        onTap: () => onSelectTimer(0),
                      ),
                      _TimerOption(
                        label: '3s',
                        selected: timerSeconds == 3,
                        onTap: () => onSelectTimer(3),
                      ),
                      _TimerOption(
                        label: '6s',
                        selected: timerSeconds == 6,
                        onTap: () => onSelectTimer(6),
                      ),
                      _TimerOption(
                        label: '10s',
                        selected: timerSeconds == 10,
                        onTap: () => onSelectTimer(10),
                      ),
                    ],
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

// ─── Timer Option ─────────────────────────────────────────────────────────────

class _TimerOption extends StatelessWidget {
  final String label;
  final bool selected;
  final VoidCallback onTap;

  const _TimerOption({
    required this.label,
    required this.selected,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 200),
        width: 56,
        height: 56,
        decoration: BoxDecoration(
          shape: BoxShape.circle,
          color: selected ? ArsColors.primary : Colors.white12,
          border: Border.all(
            color: selected ? ArsColors.primary : Colors.white30,
            width: 2,
          ),
        ),
        child: Center(
          child: Text(
            label,
            style: GoogleFonts.inter(
              fontSize: 13,
              fontWeight: FontWeight.w700,
              color: ArsColors.white,
            ),
          ),
        ),
      ),
    );
  }
}
