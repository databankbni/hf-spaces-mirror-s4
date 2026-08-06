import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

import '../../../theme/app_theme.dart';

// ─── Camera Top Bar Widget ────────────────────────────────────────────────────

class CameraTopBarWidget extends StatefulWidget {
  final bool isRecording;
  final double recordingProgress;
  final VoidCallback onClose;
  final VoidCallback? onAddSound;

  const CameraTopBarWidget({
    super.key,
    required this.isRecording,
    this.recordingProgress = 0.0,
    required this.onClose,
    this.onAddSound,
  });

  @override
  State<CameraTopBarWidget> createState() => _CameraTopBarWidgetState();
}

class _CameraTopBarWidgetState extends State<CameraTopBarWidget>
    with SingleTickerProviderStateMixin {
  late AnimationController _waveController;
  late Animation<double> _waveAnim;

  @override
  void initState() {
    super.initState();
    _waveController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1200),
    )..repeat();
    _waveAnim = Tween<double>(begin: 0.0, end: 1.0).animate(
      CurvedAnimation(parent: _waveController, curve: Curves.easeInOutSine),
    );
  }

  @override
  void dispose() {
    _waveController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Positioned(
      top: 0,
      left: 0,
      right: 0,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          // ── Full-width progress bar at very top ──────────────────────
          _buildProgressBar(context),

          // ── Controls (hidden during recording) ──────────────────────
          if (!widget.isRecording)
            SafeArea(
              bottom: false,
              child: Padding(
                padding: const EdgeInsets.symmetric(
                  horizontal: 16,
                  vertical: 12,
                ),
                child: Row(
                  children: [
                    // Close (X) icon
                    GestureDetector(
                      onTap: widget.onClose,
                      child: Container(
                        width: 36,
                        height: 36,
                        decoration: BoxDecoration(
                          color: Colors.black.withAlpha(120),
                          shape: BoxShape.circle,
                        ),
                        child: const Icon(
                          Icons.close,
                          color: Colors.white,
                          size: 22,
                        ),
                      ),
                    ),
                    const Spacer(),
                    // Centered "Add sound" pill — glassmorphism with music wave
                    _buildAddSoundPill(),
                    const Spacer(),
                    // Invisible spacer to balance close icon
                    const SizedBox(width: 36),
                  ],
                ),
              ),
            ),
        ],
      ),
    );
  }

  Widget _buildProgressBar(BuildContext context) {
    if (!widget.isRecording) return const SizedBox.shrink();

    final screenWidth = MediaQuery.of(context).size.width;
    return Container(
      width: screenWidth,
      height: 3,
      color: Colors.transparent,
      alignment: Alignment.centerLeft,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 50),
        width: screenWidth * widget.recordingProgress.clamp(0.0, 1.0),
        height: 3,
        decoration: BoxDecoration(
          gradient: const LinearGradient(
            colors: [AppTheme.primary, AppTheme.primaryLight],
          ),
          boxShadow: [
            BoxShadow(
              color: AppTheme.primary.withAlpha(120),
              blurRadius: 6,
              spreadRadius: 0,
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildAddSoundPill() {
    return GestureDetector(
      onTap: widget.onAddSound ?? () {},
      child: Container(
        height: 36,
        padding: const EdgeInsets.symmetric(horizontal: 16),
        decoration: BoxDecoration(
          color: Colors.black.withAlpha(160),
          borderRadius: BorderRadius.circular(20),
          border: Border.all(
            color: Colors.white.withAlpha(30),
            width: 1,
          ),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            // Music note icon
            const Icon(
              Icons.music_note_rounded,
              color: AppTheme.primaryLight,
              size: 16,
            ),
            const SizedBox(width: 8),
            Text(
              'Add sound',
              style: GoogleFonts.inter(
                fontSize: 13,
                fontWeight: FontWeight.w600,
                color: Colors.white,
              ),
            ),
            const SizedBox(width: 10),
            // Animated music wave bars
            AnimatedBuilder(
              animation: _waveAnim,
              builder: (context, _) {
                return SizedBox(
                  width: 22,
                  height: 14,
                  child: CustomPaint(
                    painter: _MusicWavePainter(
                      progress: _waveAnim.value,
                      color: AppTheme.primaryLight,
                    ),
                  ),
                );
              },
            ),
          ],
        ),
      ),
    );
  }
}

/// Paints animated music wave bars that bounce up and down.
class _MusicWavePainter extends CustomPainter {
  final double progress;
  final Color color;

  _MusicWavePainter({required this.progress, required this.color});

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = color
      ..style = PaintingStyle.fill
      ..strokeCap = StrokeCap.round;

    const barCount = 4;
    final barWidth = size.width / (barCount * 2);
    final totalBarsWidth = barWidth * barCount;

    for (int i = 0; i < barCount; i++) {
      final phase = (progress + i * 0.25) % 1.0;
      // Sine wave for smooth bounce
      final heightRatio = 0.3 + 0.7 * math.sin(phase * math.pi);
      final barHeight = size.height * heightRatio;
      final x = (size.width - totalBarsWidth) / 2 + i * barWidth * 2;

      final rrect = RRect.fromRectAndRadius(
        Rect.fromLTWH(x, size.height - barHeight, barWidth, barHeight),
        const Radius.circular(2),
      );
      canvas.drawRRect(rrect, paint);
    }
  }

  @override
  bool shouldRepaint(_MusicWavePainter oldDelegate) =>
      oldDelegate.progress != progress;
}
