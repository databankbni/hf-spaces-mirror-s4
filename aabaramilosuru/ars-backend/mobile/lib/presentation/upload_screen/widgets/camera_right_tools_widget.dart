import 'dart:ui';

import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

import '../../../theme/app_theme.dart';
import '../models/camera_enums.dart';

// ─── Camera Right Side Tools Widget ─────────────────────────────────────────

class CameraRightToolsWidget extends StatelessWidget {
  final bool isRecording;
  final bool isSwitchingCamera;
  final CameraFlashMode flashMode;
  final int timerSeconds;
  final VoidCallback onCycleFlash;
  final VoidCallback onToggleTimerPicker;
  final VoidCallback onFlipCamera;
  final VoidCallback onSpeedTap;
  final VoidCallback onFiltersTap;
  final VoidCallback onBeautifyTap;

  const CameraRightToolsWidget({
    super.key,
    required this.isRecording,
    required this.isSwitchingCamera,
    required this.flashMode,
    required this.timerSeconds,
    required this.onCycleFlash,
    required this.onToggleTimerPicker,
    required this.onFlipCamera,
    required this.onSpeedTap,
    required this.onFiltersTap,
    required this.onBeautifyTap,
  });

  IconData get _flashIcon {
    switch (flashMode) {
      case CameraFlashMode.off:
        return Icons.flash_off_rounded;
      case CameraFlashMode.on:
        return Icons.flash_on_rounded;
      case CameraFlashMode.auto:
        return Icons.flash_auto_rounded;
    }
  }

  @override
  Widget build(BuildContext context) {
    return Positioned(
      right: 12,
      top: 0,
      bottom: 0,
      child: SafeArea(
        child: AnimatedOpacity(
          opacity: isRecording ? 0.3 : 1.0,
          duration: const Duration(milliseconds: 200),
          child: IgnorePointer(
            ignoring: isRecording,
            child: SingleChildScrollView(
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  const SizedBox(height: 80),
                  _buildToolItem(
                    icon: Icons.flip_camera_ios_rounded,
                    label: 'Flip',
                    onTap: isSwitchingCamera ? null : onFlipCamera,
                    gradientColors: const [Color(0xFF7B68EE), Color(0xFF00C8FF)],
                  ),
                  const SizedBox(height: 16),
                  _buildToolItem(
                    icon: Icons.speed_rounded,
                    label: 'Speed',
                    onTap: onSpeedTap,
                    gradientColors: const [Color(0xFFFF6B35), Color(0xFFFFD700)],
                  ),
                  const SizedBox(height: 16),
                  _buildToolItem(
                    icon: Icons.auto_awesome_rounded,
                    label: 'Filters',
                    onTap: onFiltersTap,
                    gradientColors: const [AppTheme.primaryLight, Color(0xFFE040FB)],
                  ),
                  const SizedBox(height: 16),
                  _buildToolItem(
                    icon: Icons.face_retouching_natural_rounded,
                    label: 'Beautify',
                    onTap: onBeautifyTap,
                    gradientColors: const [AppTheme.pinkAccent, AppTheme.primaryLight],
                  ),
                  const SizedBox(height: 16),
                  _buildToolItem(
                    icon: Icons.timer_outlined,
                    label: timerSeconds > 0 ? '${timerSeconds}s' : 'Timer',
                    onTap: onToggleTimerPicker,
                    gradientColors: const [Color(0xFF00C853), Color(0xFF00E5FF)],
                  ),
                  const SizedBox(height: 16),
                  _buildToolItem(
                    icon: _flashIcon,
                    label: 'Flash',
                    onTap: onCycleFlash,
                    gradientColors: const [Color(0xFFFFD700), Color(0xFFFF6B35)],
                  ),
                  const SizedBox(height: 40),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildToolItem({
    required IconData icon,
    required String label,
    VoidCallback? onTap,
    required List<Color> gradientColors,
  }) {
    return GestureDetector(
      onTap: onTap,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          // Frosted glass pill background
          ClipRRect(
            borderRadius: BorderRadius.circular(20),
            child: BackdropFilter(
              filter: ImageFilter.blur(sigmaX: 12, sigmaY: 12),
              child: Container(
                width: 48,
                height: 48,
                decoration: BoxDecoration(
                  color: Colors.white.withAlpha(25),
                  borderRadius: BorderRadius.circular(20),
                  border: Border.all(
                    color: Colors.white.withAlpha(20),
                    width: 0.5,
                  ),
                ),
                child: ShaderMask(
                  shaderCallback: (bounds) => LinearGradient(
                    colors: gradientColors,
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                  ).createShader(bounds),
                  child: Icon(
                    icon,
                    color: Colors.white,
                    size: 22,
                  ),
                ),
              ),
            ),
          ),
          const SizedBox(height: 4),
          Text(
            label,
            style: GoogleFonts.inter(
              fontSize: 10,
              fontWeight: FontWeight.w600,
              color: Colors.white,
              shadows: [
                Shadow(
                  color: Colors.black.withAlpha(120),
                  blurRadius: 4,
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
