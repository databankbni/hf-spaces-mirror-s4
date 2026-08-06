import 'dart:math' as math;

import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:photo_manager/photo_manager.dart';

import '../../../theme/app_theme.dart';
import '../models/camera_enums.dart';

// ─── Camera Bottom Area Widget ──────────────────────────────────────────────

class CameraBottomAreaWidget extends StatelessWidget {
  final BottomTab activeTab;
  final TopMode topMode;
  final bool isRecording;
  final bool isCountingDown;
  final bool showEffectsPanel;
  final int selectedEffectIndex;
  final double recordingProgress;
  final Animation<double> captureButtonAnim;
  final Animation<double>? recordGlowAnim;
  final VoidCallback onToggleEffectsPanel;
  final VoidCallback onPickFromGallery;
  final VoidCallback onCaptureOrRecord;
  final VoidCallback onSetTabCamera;
  final VoidCallback onSetTabTemplates;
  final ValueChanged<TopMode> onSetTopMode;

  VoidCallback get onSetTabPost => onSetTabCamera;
  VoidCallback get onSetTabLive => onSetTabTemplates;

  const CameraBottomAreaWidget({
    super.key,
    required this.activeTab,
    required this.topMode,
    required this.isRecording,
    required this.isCountingDown,
    required this.showEffectsPanel,
    required this.selectedEffectIndex,
    required this.recordingProgress,
    required this.captureButtonAnim,
    this.recordGlowAnim,
    required this.onToggleEffectsPanel,
    required this.onPickFromGallery,
    required this.onCaptureOrRecord,
    required this.onSetTabCamera,
    required this.onSetTabTemplates,
    required this.onSetTopMode,
  });

  @override
  Widget build(BuildContext context) {
    return Positioned(
      bottom: 0,
      left: 0,
      right: 0,
      child: SafeArea(
        top: false,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (activeTab == BottomTab.templates)
              _buildTemplatesPlaceholder(context)
            else
              _buildCameraControls(context),
            const SizedBox(height: 16),
            _buildBottomTabs(),
            const SizedBox(height: 20),
          ],
        ),
      ),
    );
  }

  Widget _buildTemplatesPlaceholder(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          // Template preview cards
          SizedBox(
            height: 100,
            child: ListView(
              scrollDirection: Axis.horizontal,
              padding: const EdgeInsets.symmetric(horizontal: 16),
              children: [
                _templateCard('🎵', 'Music Video', const Color(0xFFE040FB), context),
                _templateCard('🔥', 'Trending', const Color(0xFFFF6B35), context),
                _templateCard('💃', 'Dance', const Color(0xFF00E5FF), context),
                _templateCard('😄', 'Comedy', const Color(0xFFFFD700), context),
                _templateCard('📖', 'Story', const Color(0xFF00C853), context),
                _templateCard('🎮', 'Gaming', const Color(0xFF7B68EE), context),
              ],
            ),
          ),
          const SizedBox(height: 12),
          Text(
            'Choose a template to get started',
            style: GoogleFonts.inter(
              fontSize: 14,
              fontWeight: FontWeight.w600,
              color: Colors.white70,
            ),
          ),
          const SizedBox(height: 6),
          Text(
            'More templates coming soon',
            style: GoogleFonts.inter(
              fontSize: 11,
              color: AppTheme.textMuted,
            ),
          ),
        ],
      ),
    );
  }

  Widget _templateCard(String emoji, String label, Color color, BuildContext context) {
    return GestureDetector(
      onTap: () {
        HapticFeedback.lightImpact();
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('$label template selected', style: GoogleFonts.manrope(color: Colors.white)),
            backgroundColor: AppTheme.surface,
            behavior: SnackBarBehavior.floating,
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
          ),
        );
      },
      child: Container(
        width: 80,
        margin: const EdgeInsets.only(right: 12),
        decoration: BoxDecoration(
          gradient: LinearGradient(
            colors: [color.withAlpha(60), color.withAlpha(20)],
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
          ),
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: color.withAlpha(50), width: 1),
        ),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Text(emoji, style: const TextStyle(fontSize: 28)),
            const SizedBox(height: 6),
            Text(
              label,
              style: GoogleFonts.inter(
                fontSize: 11,
                fontWeight: FontWeight.w600,
                color: Colors.white70,
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildCameraControls(BuildContext context) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        // Mode selector
        _buildModeSelector(),
        const SizedBox(height: 24),
        // Capture row: Effects | Capture | Gallery
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 32),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            crossAxisAlignment: CrossAxisAlignment.center,
            children: [
              _buildEffectsButton(),
              _buildCaptureButton(),
              _buildGalleryThumbnail(),
            ],
          ),
        ),
      ],
    );
  }

  // ── Mode Selector ─────────────────────────────────────────────────────────

  Widget _buildModeSelector() {
    final modes = [TopMode.s15, TopMode.s60, TopMode.s180, TopMode.photo];
    return AnimatedOpacity(
      opacity: isRecording ? 0.4 : 1.0,
      duration: const Duration(milliseconds: 200),
      child: IgnorePointer(
        ignoring: isRecording,
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: modes.map((mode) {
            final isActive = topMode == mode;
            return GestureDetector(
              onTap: () {
                if (topMode != mode) {
                  onSetTopMode(mode);
                  HapticFeedback.selectionClick();
                }
              },
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 14),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    AnimatedDefaultTextStyle(
                      duration: const Duration(milliseconds: 200),
                      style: GoogleFonts.inter(
                        fontSize: isActive ? 14 : 12,
                        fontWeight:
                            isActive ? FontWeight.w700 : FontWeight.w500,
                        color: isActive
                            ? Colors.white
                            : AppTheme.inactive,
                      ),
                      child: Text(mode.label),
                    ),
                    const SizedBox(height: 5),
                    // Gradient underline for active mode
                    AnimatedContainer(
                      duration: const Duration(milliseconds: 250),
                      curve: Curves.easeOutCubic,
                      width: isActive ? 24 : 0,
                      height: 2.5,
                      decoration: BoxDecoration(
                        gradient: const LinearGradient(
                          colors: [AppTheme.primary, AppTheme.primaryLight],
                          begin: Alignment.centerLeft,
                          end: Alignment.centerRight,
                        ),
                        borderRadius: BorderRadius.circular(3),
                        boxShadow: isActive
                            ? [
                                BoxShadow(
                                  color: AppTheme.primary.withAlpha(120),
                                  blurRadius: 6,
                                  spreadRadius: 1,
                                ),
                              ]
                            : null,
                      ),
                    ),
                  ],
                ),
              ),
            );
          }).toList(),
        ),
      ),
    );
  }

  // ── Capture Button ────────────────────────────────────────────────────────

  Widget _buildCaptureButton() {
    final isPhoto = topMode == TopMode.photo;
    const outer = 88.0;
    const inner = 68.0;
    const squareSize = 40.0;
    const squareRadius = 8.0;

    return GestureDetector(
      onTap: onCaptureOrRecord,
      child: SizedBox(
        width: outer,
        height: outer,
        child: Stack(
          alignment: Alignment.center,
          children: [
            // Glow ring (crimson pulse when recording, subtle when not)
            if (recordGlowAnim != null)
              AnimatedBuilder(
                animation: recordGlowAnim!,
                builder: (context, _) {
                  final glowSize = 8 + recordGlowAnim!.value * 12;
                  return Container(
                    width: outer + glowSize,
                    height: outer + glowSize,
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      boxShadow: [
                        BoxShadow(
                          color: (!isPhoto && isRecording)
                              ? AppTheme.primary.withAlpha(80)
                              : AppTheme.primary.withAlpha(30),
                          blurRadius: 20 + recordGlowAnim!.value * 20,
                          spreadRadius: 2 + recordGlowAnim!.value * 6,
                        ),
                      ],
                    ),
                  );
                },
              ),

            // Progress ring (video recording)
            if (!isPhoto && isRecording)
              CustomPaint(
                size: const Size(outer, outer),
                painter: _ProgressRingPainter(
                  progress: recordingProgress,
                  color: AppTheme.primary,
                  trackColor: const Color(0xFF333333),
                  strokeWidth: 3,
                ),
              ),

            // Outer white ring (hidden during recording — shows glow instead)
            if (!isRecording)
              Container(
                width: outer,
                height: outer,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  border: Border.all(
                    color: Colors.white,
                    width: 3,
                  ),
                ),
              ),

            // Inner fill (animated circle ↔ rounded square)
            AnimatedContainer(
              duration: const Duration(milliseconds: 250),
              curve: Curves.easeInOut,
              width: isRecording ? squareSize : inner,
              height: isRecording ? squareSize : inner,
              decoration: BoxDecoration(
                gradient: isPhoto
                    ? const LinearGradient(
                        colors: [Colors.white, Color(0xFFE0E0E0)],
                      )
                    : LinearGradient(
                        colors: [AppTheme.primary, AppTheme.primaryLight],
                        begin: Alignment.topLeft,
                        end: Alignment.bottomRight,
                      ),
                borderRadius: BorderRadius.circular(
                  isRecording ? squareRadius : inner / 2,
                ),
                boxShadow: [
                  BoxShadow(
                    color: isPhoto
                        ? Colors.white.withAlpha(60)
                        : AppTheme.primary.withAlpha(100),
                    blurRadius: 10,
                    spreadRadius: 2,
                  ),
                ],
              ),
              child: isCountingDown
                  ? const Icon(Icons.close, color: Colors.white, size: 18)
                  : null,
            ),
          ],
        ),
      ),
    );
  }

  // ── Effects Button ────────────────────────────────────────────────────────

  Widget _buildEffectsButton() {
    return GestureDetector(
      onTap: isRecording ? null : onToggleEffectsPanel,
      child: AnimatedOpacity(
        opacity: isRecording ? 0.3 : 1.0,
        duration: const Duration(milliseconds: 200),
        child: SizedBox(
          width: 60,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              ShaderMask(
                shaderCallback: (bounds) => const LinearGradient(
                  colors: [AppTheme.primary, AppTheme.primaryLight],
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                ).createShader(bounds),
                child: const Icon(
                  Icons.auto_fix_high_rounded,
                  color: Colors.white,
                  size: 24,
                ),
              ),
              const SizedBox(height: 4),
              Text(
                'Effects',
                style: GoogleFonts.inter(
                  fontSize: 10,
                  fontWeight: FontWeight.w600,
                  color: Colors.white,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  // ── Gallery Thumbnail ─────────────────────────────────────────────────────

  Widget _buildGalleryThumbnail() {
    return GestureDetector(
      onTap: (isCountingDown || isRecording) ? null : onPickFromGallery,
      child: AnimatedOpacity(
        opacity: (isCountingDown || isRecording) ? 0.3 : 1.0,
        duration: const Duration(milliseconds: 200),
        child: const SizedBox(
          width: 60,
          child: Center(child: _LatestGalleryThumbnail()),
        ),
      ),
    );
  }

  // ── Bottom Tab Bar ────────────────────────────────────────────────────────

  Widget _buildBottomTabs() {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 4),
      decoration: BoxDecoration(
        color: Colors.black.withAlpha(120),
        borderRadius: BorderRadius.circular(24),
        border: Border.all(
          color: Colors.white.withAlpha(15),
          width: 0.5,
        ),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          _CameraBottomTab(
            label: 'Camera',
            icon: Icons.camera_alt_rounded,
            isActive: activeTab == BottomTab.camera,
            onTap: onSetTabCamera,
          ),
          const SizedBox(width: 4),
          _CameraBottomTab(
            label: 'Templates',
            icon: Icons.video_library_rounded,
            isActive: activeTab == BottomTab.templates,
            onTap: onSetTabTemplates,
          ),
        ],
      ),
    );
  }
}

// ─── Camera Bottom Tab ────────────────────────────────────────────────────────

class _CameraBottomTab extends StatelessWidget {
  final String label;
  final IconData icon;
  final bool isActive;
  final VoidCallback onTap;

  const _CameraBottomTab({
    required this.label,
    required this.icon,
    required this.isActive,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 250),
        curve: Curves.easeOutCubic,
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
        decoration: BoxDecoration(
          gradient: isActive
              ? const LinearGradient(
                  colors: [AppTheme.primary, AppTheme.primaryLight],
                  begin: Alignment.centerLeft,
                  end: Alignment.centerRight,
                )
              : null,
          color: isActive ? null : Colors.transparent,
          borderRadius: BorderRadius.circular(20),
          boxShadow: isActive
              ? [
                  BoxShadow(
                    color: AppTheme.primary.withAlpha(80),
                    blurRadius: 8,
                    spreadRadius: 0,
                  ),
                ]
              : null,
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              icon,
              size: 16,
              color: isActive ? Colors.white : AppTheme.inactive,
            ),
            const SizedBox(width: 6),
            Text(
              label,
              style: GoogleFonts.inter(
                fontSize: 13,
                fontWeight: isActive ? FontWeight.w700 : FontWeight.w500,
                color: isActive ? Colors.white : AppTheme.inactive,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

// ─── Progress Ring Painter ────────────────────────────────────────────────────

class _ProgressRingPainter extends CustomPainter {
  final double progress;
  final Color color;
  final Color trackColor;
  final double strokeWidth;

  const _ProgressRingPainter({
    required this.progress,
    required this.color,
    required this.trackColor,
    required this.strokeWidth,
  });

  @override
  void paint(Canvas canvas, Size size) {
    final center = Offset(size.width / 2, size.height / 2);
    final radius = (size.width - strokeWidth) / 2;

    // Track
    final trackPaint = Paint()
      ..color = trackColor
      ..style = PaintingStyle.stroke
      ..strokeWidth = strokeWidth
      ..strokeCap = StrokeCap.round;
    canvas.drawCircle(center, radius, trackPaint);

    // Progress arc
    if (progress > 0) {
      final progressPaint = Paint()
        ..shader = const LinearGradient(
          colors: [AppTheme.primary, AppTheme.primaryLight],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ).createShader(Rect.fromCircle(center: center, radius: radius))
        ..style = PaintingStyle.stroke
        ..strokeWidth = strokeWidth
        ..strokeCap = StrokeCap.round;

      canvas.drawArc(
        Rect.fromCircle(center: center, radius: radius),
        -math.pi / 2,
        2 * math.pi * progress.clamp(0.0, 1.0),
        false,
        progressPaint,
      );
    }
  }

  @override
  bool shouldRepaint(_ProgressRingPainter oldDelegate) =>
      oldDelegate.progress != progress || oldDelegate.color != color;
}

// ─── Latest Gallery Thumbnail Widget ─────────────────────────────────────────

class _LatestGalleryThumbnail extends StatefulWidget {
  const _LatestGalleryThumbnail();

  @override
  State<_LatestGalleryThumbnail> createState() =>
      _LatestGalleryThumbnailState();
}

class _LatestGalleryThumbnailState extends State<_LatestGalleryThumbnail> {
  Uint8List? _thumbnail;
  bool _loaded = false;

  @override
  void initState() {
    super.initState();
    _loadLatestThumbnail();
  }

  Future<void> _loadLatestThumbnail() async {
    if (kIsWeb) {
      if (mounted) setState(() => _loaded = true);
      return;
    }
    try {
      final ps = await PhotoManager.requestPermissionExtend();
      if (ps != PermissionState.authorized && ps != PermissionState.limited) {
        if (mounted) setState(() => _loaded = true);
        return;
      }
      final paths = await PhotoManager.getAssetPathList(
        type: RequestType.common,
        filterOption: PMFilter.defaultValue(),
      );
      if (paths.isEmpty) {
        if (mounted) setState(() => _loaded = true);
        return;
      }
      final assets = await paths.first.getAssetListPaged(page: 0, size: 1);
      if (assets.isEmpty) {
        if (mounted) setState(() => _loaded = true);
        return;
      }
      final thumb = await assets.first.thumbnailDataWithSize(
        const ThumbnailSize(200, 200),
        quality: 80,
      );
      if (mounted) {
        setState(() {
          _thumbnail = thumb;
          _loaded = true;
        });
      }
    } catch (_) {
      if (mounted) setState(() => _loaded = true);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 52,
      height: 52,
      decoration: BoxDecoration(
        color: Colors.grey.shade800,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(
          color: Colors.white,
          width: 1.5,
        ),
      ),
      child: ClipRRect(
        borderRadius: BorderRadius.circular(12.5),
        child: _thumbnail != null
            ? Image.memory(
                _thumbnail!,
                fit: BoxFit.cover,
                gaplessPlayback: true,
              )
            : !_loaded
                ? const Center(
                    child: SizedBox(
                      width: 16,
                      height: 16,
                      child: CircularProgressIndicator(
                        color: Colors.white,
                        strokeWidth: 2,
                      ),
                    ),
                  )
                : const Icon(
                    Icons.photo_library_rounded,
                    color: AppTheme.inactive,
                    size: 22,
                  ),
      ),
    );
  }
}
