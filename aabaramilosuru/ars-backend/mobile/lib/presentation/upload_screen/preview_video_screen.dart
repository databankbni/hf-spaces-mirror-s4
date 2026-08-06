import 'dart:io' if (dart.library.io) 'dart:io';
import 'dart:math' as math;
import 'dart:ui' as ui;

import 'package:camera/camera.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:video_player/video_player.dart';

import '../../theme/app_theme.dart';
import '../../services/wake_lock_service.dart';
import '../../services/ars_video_cache_service.dart';
import '../../services/draft_service.dart';
import '../../services/upload_progress_service.dart';
import '../video_editor/video_editor_screen.dart';
import 'sound_picker_screen.dart';

// ─── Preview Video Screen ─────────────────────────────────────────────────────

class PreviewVideoScreen extends StatefulWidget {
  final XFile videoFile;
  final bool? forceIsVideo;
  final double mediaAspectRatio;
  final int mediaWidth;
  final int mediaHeight;
  final bool isFrontCamera;

  const PreviewVideoScreen({
    super.key,
    required this.videoFile,
    this.forceIsVideo,
    this.mediaAspectRatio = 0.0,
    this.mediaWidth = 0,
    this.mediaHeight = 0,
    this.isFrontCamera = false,
  });

  @override
  State<PreviewVideoScreen> createState() => _PreviewVideoScreenState();
}

class _PreviewVideoScreenState extends State<PreviewVideoScreen>
    with TickerProviderStateMixin {
  VideoPlayerController? _videoController;
  bool _isVideoInitialized = false;

  bool _isVideo = false;
  bool _isPlaying = false;
  Uint8List? _imageBytes;
  bool _isLoadingImage = false;
  Map<String, dynamic>? _editResult;

  double _resolvedAspectRatio = 0.0;

  /// The sound selected from the SoundPickerScreen (map with id, title, etc.)
  Map<String, dynamic>? _selectedSound;

  /// Animation for the music wave in the "Add sound" pill
  late AnimationController _waveController;
  late Animation<double> _waveAnim;

  /// Animation for the Next button 3D press effect
  late AnimationController _nextPressController;
  late Animation<double> _nextPressAnim;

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
    _nextPressController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 150),
    );
    _nextPressAnim = Tween<double>(begin: 0.0, end: 1.0).animate(
      CurvedAnimation(parent: _nextPressController, curve: Curves.easeInOut),
    );

    _resolvedAspectRatio = widget.mediaAspectRatio;
    _initMedia();
    WakeLockService.enable();
  }

  void _initMedia() {
    if (widget.forceIsVideo != null) {
      _isVideo = widget.forceIsVideo!;
    } else {
      final mimeType = widget.videoFile.mimeType?.toLowerCase() ?? '';
      if (mimeType.startsWith('video/')) {
        _isVideo = true;
      } else if (mimeType.startsWith('image/')) {
        _isVideo = false;
      } else {
        final path = widget.videoFile.path.toLowerCase();
        _isVideo =
            path.endsWith('.mp4') ||
            path.endsWith('.mov') ||
            path.endsWith('.avi') ||
            path.endsWith('.mkv') ||
            path.endsWith('.webm') ||
            path.endsWith('.m4v') ||
            path.contains('video');
      }
    }

    if (_isVideo) {
      _initVideo();
    } else {
      _loadImageBytes();
    }
  }

  Future<void> _loadImageBytes() async {
    if (mounted) setState(() => _isLoadingImage = true);
    try {
      final bytes = await widget.videoFile.readAsBytes();
      if (mounted) {
        if (_resolvedAspectRatio <= 0 && bytes.isNotEmpty) {
          _resolvedAspectRatio = await _detectImageAspectRatio(bytes);
        }
        setState(() {
          _imageBytes = bytes;
          _isLoadingImage = false;
        });
      }
    } catch (e) {
      if (mounted) setState(() => _isLoadingImage = false);
    }
  }

  Future<double> _detectImageAspectRatio(Uint8List bytes) async {
    try {
      final codec = await ui.instantiateImageCodec(bytes);
      final frame = await codec.getNextFrame();
      final img = frame.image;
      final ratio = img.width / img.height;
      img.dispose();
      return ratio > 0 ? ratio : 1.0;
    } catch (_) {
      return 1.0;
    }
  }

  Future<void> _initVideo() async {
    try {
      _videoController = await ARSVideoCacheService.createController(
        widget.videoFile.path,
        isNetwork: kIsWeb,
        looping: true,
      );
      if (_resolvedAspectRatio <= 0) {
        final size = _videoController!.value.size;
        if (size.width > 0 && size.height > 0) {
          _resolvedAspectRatio = size.width / size.height;
        }
      }
      await _videoController!.play();
      if (mounted) {
        setState(() {
          _isVideoInitialized = true;
          _isPlaying = true;
        });
      }
    } catch (e) {
      if (mounted) setState(() => _isVideoInitialized = false);
    }
  }

  void _togglePlayPause() {
    if (_videoController == null) return;
    if (_isPlaying) {
      _videoController!.pause();
      WakeLockService.disable();
    } else {
      _videoController!.play();
      WakeLockService.enable();
    }
    setState(() => _isPlaying = !_isPlaying);
  }

  @override
  void dispose() {
    _videoController?.dispose();
    _waveController.dispose();
    _nextPressController.dispose();
    WakeLockService.disable();
    super.dispose();
  }

  Widget _buildMediaBackground() {
    if (_isVideo) {
      if (_isVideoInitialized && _videoController != null) {
        final videoSize = _videoController!.value.size;

        // Build the video player. For front camera, flip horizontally
        // so the user sees themselves as a mirror (same as camera preview).
        Widget videoWidget = SizedBox(
          width: videoSize.width,
          height: videoSize.height,
          child: VideoPlayer(_videoController!),
        );

        if (widget.isFrontCamera) {
          videoWidget = Transform(
            alignment: Alignment.center,
            transform: Matrix4.identity()..scaleByDouble(-1.0, 1.0, 1.0, 1.0),
            child: videoWidget,
          );
        }

        return GestureDetector(
          onTap: _togglePlayPause,
          child: Container(
            color: Colors.black,
            child: FittedBox(
              fit: BoxFit.contain,
              child: videoWidget,
            ),
          ),
        );
      }
      return const Center(
        child: CircularProgressIndicator(color: AppTheme.primary),
      );
    } else {
      if (_isLoadingImage) {
        return const Center(
          child: CircularProgressIndicator(color: AppTheme.primary),
        );
      }
      if (_imageBytes != null) {
        return LayoutBuilder(
          builder: (context, constraints) {
            final screenW = constraints.maxWidth;
            final screenH = constraints.maxHeight;
            if (_resolvedAspectRatio > 0) {
              final screenAspect = screenW / screenH;
              double w, h;
              if (_resolvedAspectRatio <= screenAspect) {
                w = screenW;
                h = w / _resolvedAspectRatio;
              } else {
                h = screenH;
                w = h * _resolvedAspectRatio;
              }
              return Container(
                color: Colors.black,
                child: Center(
                  child: SizedBox(
                    width: w,
                    height: h,
                    child: InteractiveViewer(
                      minScale: 1.0,
                      maxScale: 4.0,
                      child: Image.memory(
                        _imageBytes!,
                        fit: BoxFit.cover,
                        gaplessPlayback: true,
                        errorBuilder: (context, error, stackTrace) =>
                            Container(
                          color: Colors.black,
                          child: const Center(
                            child: Icon(
                              Icons.broken_image_rounded,
                              color: Colors.white54,
                              size: 64,
                            ),
                          ),
                        ),
                      ),
                    ),
                  ),
                ),
              );
            }
            return Container(
              color: Colors.black,
              child: InteractiveViewer(
                minScale: 1.0,
                maxScale: 4.0,
                child: Image.memory(
                  _imageBytes!,
                  width: screenW,
                  height: screenH,
                  fit: BoxFit.contain,
                  gaplessPlayback: true,
                  errorBuilder: (context, error, stackTrace) => Container(
                    color: Colors.black,
                    child: const Center(
                      child: Icon(
                        Icons.broken_image_rounded,
                        color: Colors.white54,
                        size: 64,
                      ),
                    ),
                  ),
                ),
              ),
            );
          },
        );
      }
      if (!kIsWeb) {
        return LayoutBuilder(
          builder: (context, constraints) {
            return Container(
              color: Colors.black,
              child: InteractiveViewer(
                minScale: 1.0,
                maxScale: 4.0,
                child: Image.file(
                  File(widget.videoFile.path),
                  width: constraints.maxWidth,
                  height: constraints.maxHeight,
                  fit: BoxFit.contain,
                  gaplessPlayback: true,
                  errorBuilder: (context, error, stackTrace) =>
                      Container(color: Colors.black),
                ),
              ),
            );
          },
        );
      }
      return Container(
        color: Colors.black,
        child: const Center(
          child: Icon(
            Icons.broken_image_rounded,
            color: Colors.white54,
            size: 64,
          ),
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFF000000),
      body: Stack(
        fit: StackFit.expand,
        children: [
          // ── Full-screen media layer ──────────────────────────────────
          Positioned.fill(child: _buildMediaBackground()),

          // ── Play/pause overlay for video ─────────────────────────────
          if (_isVideo && _isVideoInitialized)
            Positioned.fill(
              child: GestureDetector(
                onTap: _togglePlayPause,
                behavior: HitTestBehavior.translucent,
                child: AnimatedOpacity(
                  opacity: _isPlaying ? 0.0 : 1.0,
                  duration: const Duration(milliseconds: 300),
                  child: Center(
                    child: Container(
                      width: 64,
                      height: 64,
                      decoration: BoxDecoration(
                        color: Colors.black.withAlpha(120),
                        shape: BoxShape.circle,
                      ),
                      child: const Icon(
                        Icons.play_arrow_rounded,
                        color: Colors.white,
                        size: 40,
                      ),
                    ),
                  ),
                ),
              ),
            ),

          // ── Top bar overlay — glassmorphism Add Sound ────────────────
          Positioned(
            top: 0,
            left: 0,
            right: 0,
            child: SafeArea(
              bottom: false,
              child: Padding(
                padding: const EdgeInsets.symmetric(
                  horizontal: 16,
                  vertical: 10,
                ),
                child: Row(
                  children: [
                    GestureDetector(
                      onTap: () => Navigator.of(context).pop(),
                      child: Container(
                        width: 36,
                        height: 36,
                        decoration: BoxDecoration(
                          color: Colors.black.withAlpha(120),
                          shape: BoxShape.circle,
                        ),
                        child: const Icon(
                          Icons.arrow_back_rounded,
                          color: Colors.white,
                          size: 22,
                        ),
                      ),
                    ),
                    const SizedBox(width: 16),
                    // "Add sound" pill — glassmorphism with music wave
                    Expanded(
                      child: Center(
                        child: GestureDetector(
                          onTap: () async {
                            final sound = await SoundPickerScreen.show(context);
                            if (sound != null && mounted) {
                              setState(() => _selectedSound = sound);
                            }
                          },
                          child: Container(
                            height: 36,
                            padding: const EdgeInsets.symmetric(horizontal: 16),
                            decoration: BoxDecoration(
                              color: Colors.black.withAlpha(160),
                              borderRadius: BorderRadius.circular(20),
                              border: Border.all(
                                color: Colors.white.withAlpha(30),
                                width: 0.5,
                              ),
                            ),
                            child: Row(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                Icon(
                                  Icons.music_note_rounded,
                                  color: AppTheme.primaryLight,
                                  size: 16,
                                ),
                                const SizedBox(width: 8),
                                Flexible(
                                  child: Text(
                                    _selectedSound != null
                                        ? (_selectedSound!['title'] as String? ?? 'Sound')
                                        : 'Add sound',
                                    style: GoogleFonts.inter(
                                      fontSize: 13,
                                      fontWeight: FontWeight.w600,
                                      color: Colors.white,
                                    ),
                                    maxLines: 1,
                                    overflow: TextOverflow.ellipsis,
                                  ),
                                ),
                                const SizedBox(width: 8),
                                // Animated music wave
                                AnimatedBuilder(
                                  animation: _waveAnim,
                                  builder: (context, _) {
                                    return SizedBox(
                                      width: 20,
                                      height: 12,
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
                        ),
                      ),
                    ),
                    const SizedBox(width: 36),
                  ],
                ),
              ),
            ),
          ),

          // ── Right side tools column — frosted glass with gradient borders ──
          Positioned(
            right: 12,
            top: 0,
            bottom: 0,
            child: SafeArea(
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  _buildEditTool(
                    icon: Icons.content_cut_rounded,
                    label: 'Edit',
                    onTap: () async {
                      if (!_isVideo) return;
                      // Navigate to video editor
                      final result = await Navigator.of(context).push(
                        MaterialPageRoute(
                          builder: (_) => VideoEditorScreen(
                            videoPath: widget.videoFile.path,
                            isFrontCamera: widget.isFrontCamera,
                          ),
                        ),
                      );
                      // If editing was done, result contains trim/speed/text data
                      if (result != null && mounted) {
                        // Store edit result for publish screen
                        _editResult = result as Map<String, dynamic>?;
                      }
                    },
                    gradientColors: const [Color(0xFF00E5FF), Color(0xFF7C4DFF)],
                  ),
                  const SizedBox(height: 16),
                  _buildEditTool(
                    icon: Icons.emoji_emotions_outlined,
                    label: 'Stickers',
                    onTap: () {},
                    gradientColors: const [Color(0xFFFFD700), Color(0xFFFF6B35)],
                  ),
                  const SizedBox(height: 16),
                  _buildEditTool(
                    icon: Icons.auto_awesome_rounded,
                    label: 'Effects',
                    onTap: () {},
                    gradientColors: const [AppTheme.primary, AppTheme.pinkAccent],
                  ),
                  const SizedBox(height: 16),
                  _buildEditTool(
                    icon: Icons.palette_outlined,
                    label: 'Filters',
                    onTap: () {},
                    gradientColors: const [Color(0xFF00C853), Color(0xFF00E5FF)],
                  ),
                  const SizedBox(height: 16),
                  _buildEditTool(
                    icon: Icons.mic_none_rounded,
                    label: 'Voice',
                    onTap: () {},
                    gradientColors: const [Color(0xFF7B68EE), Color(0xFF00C8FF)],
                  ),
                  const SizedBox(height: 16),
                  _buildEditTool(
                    icon: Icons.keyboard_arrow_down_rounded,
                    label: 'More',
                    onTap: () {},
                    gradientColors: const [AppTheme.inactive, AppTheme.textSecondary],
                  ),
                ],
              ),
            ),
          ),

          // ── Bottom overlay: Your Story + Next ───────────────────────
          Positioned(
            bottom: 0,
            left: 0,
            right: 0,
            child: SafeArea(
              top: false,
              child: Padding(
                padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
                child: Row(
                  children: [
                    // Your Story button — outlined glassmorphism
                    Expanded(
                      child: GestureDetector(
                        onTap: () => Navigator.of(context).pop(),
                        child: Container(
                          height: 50,
                          decoration: BoxDecoration(
                            color: Colors.white.withAlpha(15),
                            borderRadius: BorderRadius.circular(25),
                            border: Border.all(
                              color: Colors.white.withAlpha(60),
                              width: 1,
                            ),
                          ),
                          child: Center(
                            child: Text(
                              'Your Story',
                              style: GoogleFonts.inter(
                                fontSize: 15,
                                fontWeight: FontWeight.w700,
                                color: Colors.white,
                              ),
                            ),
                          ),
                        ),
                      ),
                    ),
                    const SizedBox(width: 12),
                    // Next button — bold gradient with 3D press + forward arrow
                    Expanded(
                      child: GestureDetector(
                        onTapDown: (_) => _nextPressController.forward(),
                        onTapUp: (_) {
                          _nextPressController.reverse();
                          Navigator.of(context).push(
                            MaterialPageRoute(
                              builder: (_) => ARSPublishScreen(
                                mediaFile: widget.videoFile,
                                isVideo: _isVideo,
                                thumbnailBytes: !_isVideo ? _imageBytes : null,
                                isFrontCamera: widget.isFrontCamera,
                                selectedSound: _selectedSound,
                                editResult: _editResult,
                              ),
                            ),
                          );
                        },
                        onTapCancel: () => _nextPressController.reverse(),
                        child: AnimatedBuilder(
                          animation: _nextPressAnim,
                          builder: (context, _) {
                            final scale = 1.0 - _nextPressAnim.value * 0.04;
                            return Transform.scale(
                              scale: scale,
                              child: Container(
                                height: 50,
                                decoration: BoxDecoration(
                                  gradient: const LinearGradient(
                                    colors: [
                                      AppTheme.primary,
                                      AppTheme.primaryLight,
                                    ],
                                    begin: Alignment.centerLeft,
                                    end: Alignment.centerRight,
                                  ),
                                  borderRadius: BorderRadius.circular(25),
                                  boxShadow: [
                                    BoxShadow(
                                      color: AppTheme.primary.withAlpha(120),
                                      blurRadius: 16,
                                      offset: const Offset(0, 4),
                                    ),
                                    BoxShadow(
                                      color: AppTheme.primaryLight.withAlpha(60),
                                      blurRadius: 8,
                                      offset: const Offset(0, 2),
                                    ),
                                  ],
                                ),
                                child: Row(
                                  mainAxisAlignment: MainAxisAlignment.center,
                                  children: [
                                    Text(
                                      'Next',
                                      style: GoogleFonts.inter(
                                        fontSize: 16,
                                        fontWeight: FontWeight.w700,
                                        color: Colors.white,
                                      ),
                                    ),
                                    const SizedBox(width: 6),
                                    const Icon(
                                      Icons.arrow_forward_rounded,
                                      color: Colors.white,
                                      size: 18,
                                    ),
                                  ],
                                ),
                              ),
                            );
                          },
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildEditTool({
    required IconData icon,
    required String label,
    required VoidCallback onTap,
    required List<Color> gradientColors,
  }) {
    return GestureDetector(
      onTap: onTap,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          // Frosted glass pill with gradient border
          Container(
            width: 50,
            height: 50,
            decoration: BoxDecoration(
              color: Colors.black.withAlpha(140),
              borderRadius: BorderRadius.circular(18),
              border: Border.all(
                color: Colors.white.withAlpha(25),
                width: 0.5,
              ),
              boxShadow: [
                BoxShadow(
                  color: gradientColors.first.withAlpha(30),
                  blurRadius: 10,
                  spreadRadius: -2,
                ),
              ],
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
          const SizedBox(height: 4),
          Text(
            label,
            style: GoogleFonts.inter(
              fontSize: 10,
              fontWeight: FontWeight.w600,
              color: Colors.white,
              shadows: [
                Shadow(
                  color: Colors.black.withAlpha(100),
                  blurRadius: 3,
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}


// ─── Music Wave Painter ───────────────────────────────────────────────────────

class _MusicWavePainter extends CustomPainter {
  final double progress;
  final Color color;

  _MusicWavePainter({required this.progress, required this.color});

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = color
      ..style = PaintingStyle.fill;

    const barCount = 4;
    final barWidth = size.width / (barCount * 2);
    final totalBarsWidth = barWidth * barCount;

    for (int i = 0; i < barCount; i++) {
      final phase = (progress + i * 0.25) % 1.0;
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


// ─── ARS Publish Screen ───────────────────────────────────────────────────────

class ARSPublishScreen extends StatefulWidget {
  final XFile mediaFile;
  final bool isVideo;
  final Uint8List? thumbnailBytes;
  final bool isFrontCamera;
  final Map<String, dynamic>? selectedSound;
  final Map<String, dynamic>? editResult;

  const ARSPublishScreen({
    super.key,
    required this.mediaFile,
    required this.isVideo,
    this.thumbnailBytes,
    this.isFrontCamera = false,
    this.selectedSound,
    this.editResult,
  });

  @override
  State<ARSPublishScreen> createState() => _ARSPublishScreenState();
}

class _ARSPublishScreenState extends State<ARSPublishScreen>
    with SingleTickerProviderStateMixin {
  final TextEditingController _descController = TextEditingController();
  Uint8List? _previewBytes;
  bool _isLoadingPreview = false;
  bool _isPosting = false;

  late AnimationController _postPressController;
  late Animation<double> _postPressAnim;

  int _charCount = 0;
  static const int _maxChars = 220;

  @override
  void initState() {
    super.initState();
    _postPressController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 150),
    );
    _postPressAnim = Tween<double>(begin: 0.0, end: 1.0).animate(
      CurvedAnimation(parent: _postPressController, curve: Curves.easeInOut),
    );

    if (widget.thumbnailBytes != null) {
      _previewBytes = widget.thumbnailBytes;
    } else if (!widget.isVideo) {
      _loadImagePreview();
    }
    _descController.addListener(() {
      setState(() => _charCount = _descController.text.length);
    });
  }

  Future<void> _loadImagePreview() async {
    setState(() => _isLoadingPreview = true);
    try {
      final bytes = await widget.mediaFile.readAsBytes();
      if (mounted) setState(() => _previewBytes = bytes);
    } catch (_) {}
    if (mounted) setState(() => _isLoadingPreview = false);
  }

  Future<void> _handlePost() async {
    if (_isPosting) return;

    if (UploadProgressService.instance.isActive) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Upload in progress')),
        );
      }
      return;
    }

    setState(() => _isPosting = true);

    final filePath = widget.mediaFile.path;
    final isVideo = widget.isVideo;
    final description = _descController.text.trim().isNotEmpty
        ? _descController.text.trim()
        : 'ARS Nepal post';
    final thumbnailBytes = !isVideo ? _previewBytes : null;
    final soundId = widget.selectedSound?['id']?.toString();

    Navigator.of(context).pop(); // pop publish
    Navigator.of(context).pop(); // pop preview
    Navigator.of(context).pop(); // pop upload

    UploadProgressService.instance.startUpload(
      filePath: filePath,
      isVideo: isVideo,
      description: description,
      thumbnailBytes: thumbnailBytes,
      soundId: soundId,
      isFrontCamera: widget.isFrontCamera,
    );
  }

  Future<void> _handleSaveAsDraft() async {
    final draft = DraftModel(
      id: DateTime.now().millisecondsSinceEpoch.toString(),
      description: _descController.text.trim(),
      filePath: widget.mediaFile.path,
      isVideo: widget.isVideo,
      savedAt: DateTime.now(),
    );
    await DraftService.saveDraft(draft);

    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Saved as draft')),
      );
      Navigator.of(context).pop(); // pop publish
      Navigator.of(context).pop(); // pop preview
      Navigator.of(context).pop(); // pop upload
    }
  }

  @override
  void dispose() {
    _descController.dispose();
    _postPressController.dispose();
    super.dispose();
  }

  Widget _buildPreviewThumbnail() {
    final hasThumbnail = _previewBytes != null;
    return GestureDetector(
      onTap: () => Navigator.of(context).pop(),
      child: Container(
        width: 80,
        height: 130,
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(12),
          color: const Color(0xFF1A1A1A),
          border: Border.all(
            color: AppTheme.primary.withAlpha(40),
            width: 1.5,
          ),
          boxShadow: [
            BoxShadow(
              color: AppTheme.primary.withAlpha(20),
              blurRadius: 8,
              spreadRadius: 0,
            ),
          ],
        ),
        child: ClipRRect(
          borderRadius: BorderRadius.circular(10.5),
          child: hasThumbnail
              ? (widget.isFrontCamera
                  ? Transform(
                      alignment: Alignment.center,
                      transform: Matrix4.identity()..scaleByDouble(-1.0, 1.0, 1.0, 1.0),
                      child: Image.memory(
                        _previewBytes!,
                        fit: BoxFit.cover,
                        gaplessPlayback: true,
                      ),
                    )
                  : Image.memory(
                      _previewBytes!,
                      fit: BoxFit.cover,
                      gaplessPlayback: true,
                    ))
              : _isLoadingPreview
                  ? const Center(
                      child: CircularProgressIndicator(
                        color: AppTheme.primary,
                        strokeWidth: 2,
                      ),
                    )
                  : Container(
                      color: const Color(0xFF2A2A2A),
                      child: const Icon(
                        Icons.image_rounded,
                        color: Colors.grey,
                        size: 40,
                      ),
                    ),
        ),
      ),
    );
  }

  Widget _buildOptionRow({
    required IconData icon,
    required String label,
    required Color iconColor,
    VoidCallback? onTap,
    Widget? trailing,
  }) {
    return GestureDetector(
      onTap: onTap ?? () {},
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
        decoration: BoxDecoration(
          border: Border(
            bottom: BorderSide(
              color: Colors.white.withAlpha(10),
              width: 0.5,
            ),
          ),
        ),
        child: Row(
          children: [
            // Colored icon dot
            Container(
              width: 32,
              height: 32,
              decoration: BoxDecoration(
                color: iconColor.withAlpha(25),
                borderRadius: BorderRadius.circular(10),
              ),
              child: Icon(icon, size: 18, color: iconColor),
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Text(
                label,
                style: GoogleFonts.inter(
                  fontSize: 15,
                  fontWeight: FontWeight.w500,
                  color: Colors.white,
                ),
              ),
            ),
            trailing ??
                Icon(
                  Icons.chevron_right_rounded,
                  color: Colors.white.withAlpha(60),
                  size: 22,
                ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: const Color(0xFF000000),
      body: Column(
        children: [
          // ── Top bar ───────────────────────────────────────────────
          SafeArea(
            bottom: false,
            child: Container(
              height: 52,
              padding: const EdgeInsets.symmetric(horizontal: 16),
              child: Row(
                children: [
                  GestureDetector(
                    onTap: () => Navigator.of(context).pop(),
                    child: Container(
                      width: 36,
                      height: 36,
                      decoration: BoxDecoration(
                        color: Colors.white.withAlpha(15),
                        shape: BoxShape.circle,
                      ),
                      child: const Icon(
                        Icons.arrow_back_rounded,
                        color: Colors.white,
                        size: 20,
                      ),
                    ),
                  ),
                  const Expanded(
                    child: Center(
                      child: Text(
                        'Post',
                        style: TextStyle(
                          fontSize: 17,
                          fontWeight: FontWeight.w700,
                          color: Colors.white,
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(width: 36),
                ],
              ),
            ),
          ),

          // ── Scrollable content ────────────────────────────────────
          Expanded(
            child: SingleChildScrollView(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  // Description + Thumbnail row
                  Padding(
                    padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Expanded(
                          child: TextField(
                            controller: _descController,
                            maxLines: 7,
                            minLines: 5,
                            decoration: InputDecoration(
                              hintText: 'Tell your story...',
                              hintStyle: GoogleFonts.inter(
                                fontSize: 16,
                                color: Colors.white38,
                                height: 1.4,
                              ),
                              border: InputBorder.none,
                              contentPadding: EdgeInsets.zero,
                            ),
                            style: GoogleFonts.inter(
                              fontSize: 16,
                              color: Colors.white,
                              height: 1.4,
                            ),
                          ),
                        ),
                        const SizedBox(width: 12),
                        Column(
                          children: [
                            _buildPreviewThumbnail(),
                            const SizedBox(height: 6),
                            // Character counter
                            Text(
                              '$_charCount/$_maxChars',
                              style: GoogleFonts.inter(
                                fontSize: 11,
                                fontWeight: FontWeight.w500,
                                color: _charCount > _maxChars
                                    ? AppTheme.error
                                    : Colors.white38,
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),

                  // Hashtag chips with gradient + add button
                  Padding(
                    padding: const EdgeInsets.fromLTRB(16, 16, 16, 0),
                    child: Wrap(
                      spacing: 8,
                      runSpacing: 8,
                      children: [
                        _buildHashtagChip('#fyp', const Color(0xFFDC143C)),
                        _buildHashtagChip('#viral', const Color(0xFFFF6B35)),
                        _buildHashtagChip('#arsnepal', const Color(0xFF7B68EE)),
                        _buildHashtagChip('#foryou', const Color(0xFF00C8FF)),
                        _buildHashtagChip('#trending', const Color(0xFFFFD700)),
                        // Add hashtag button
                        Container(
                          padding: const EdgeInsets.all(6),
                          decoration: BoxDecoration(
                            color: Colors.white.withAlpha(15),
                            borderRadius: BorderRadius.circular(16),
                            border: Border.all(
                              color: Colors.white.withAlpha(20),
                              width: 1,
                            ),
                          ),
                          child: const Icon(
                            Icons.add_rounded,
                            color: Colors.white54,
                            size: 18,
                          ),
                        ),
                      ],
                    ),
                  ),

                  const SizedBox(height: 16),
                  Divider(height: 1, color: Colors.white.withAlpha(10)),

                  // Selected sound
                  if (widget.selectedSound != null)
                    _buildOptionRow(
                      icon: Icons.music_note_rounded,
                      label: widget.selectedSound!['title'] as String? ?? 'Sound',
                      iconColor: AppTheme.primaryLight,
                      trailing: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Text(
                            '${widget.selectedSound!['used_count'] ?? widget.selectedSound!['usedCount'] ?? 0} uses',
                            style: GoogleFonts.inter(
                              fontSize: 14,
                              color: Colors.white54,
                            ),
                          ),
                          const SizedBox(width: 4),
                          Icon(
                            Icons.check_circle_rounded,
                            color: AppTheme.primaryLight,
                            size: 18,
                          ),
                        ],
                      ),
                    ),

                  // Config rows with colorful icon dots
                  _buildOptionRow(
                    icon: Icons.person_add_outlined,
                    label: 'Tag people',
                    iconColor: const Color(0xFF00E5FF),
                  ),
                  _buildOptionRow(
                    icon: Icons.location_on_outlined,
                    label: 'Add location',
                    iconColor: const Color(0xFFFF6B35),
                  ),
                  _buildOptionRow(
                    icon: Icons.lock_outline_rounded,
                    label: 'Who can view this video',
                    iconColor: const Color(0xFFE040FB),
                    trailing: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(
                          'Everyone',
                          style: GoogleFonts.inter(
                            fontSize: 14,
                            color: Colors.white54,
                          ),
                        ),
                        const SizedBox(width: 4),
                        Icon(
                          Icons.chevron_right_rounded,
                          color: Colors.white.withAlpha(60),
                          size: 22,
                        ),
                      ],
                    ),
                  ),
                  _buildToggleRow(
                    icon: Icons.comment_outlined,
                    label: 'Allow comments',
                    iconColor: const Color(0xFF00C853),
                    value: true,
                    onChanged: (_) {},
                  ),
                  _buildToggleRow(
                    icon: Icons.people_outline_rounded,
                    label: 'Allow duets',
                    iconColor: const Color(0xFFFFD700),
                    value: true,
                    onChanged: (_) {},
                  ),

                  const SizedBox(height: 80),
                ],
              ),
            ),
          ),

          // ── Bottom: Draft + Post buttons ────────────────────────
          SafeArea(
            top: false,
            child: Padding(
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 16),
              child: Column(
                children: [
                  // Progress indicator
                  if (_isPosting)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 12),
                      child: LinearProgressIndicator(
                        backgroundColor: Colors.white.withAlpha(15),
                        valueColor: const AlwaysStoppedAnimation<Color>(
                          AppTheme.primaryLight,
                        ),
                        minHeight: 3,
                        borderRadius: BorderRadius.circular(2),
                      ),
                    ),
                  Row(
                    children: [
                      // Draft button — dotted border outlined
                      Expanded(
                        child: GestureDetector(
                          onTap: _handleSaveAsDraft,
                          child: Container(
                            height: 50,
                            decoration: BoxDecoration(
                              borderRadius: BorderRadius.circular(25),
                              border: Border.all(
                                color: Colors.white38,
                                width: 1.5,
                              ),
                            ),
                            child: Center(
                              child: Row(
                                mainAxisAlignment: MainAxisAlignment.center,
                                children: [
                                  Icon(
                                    Icons.edit_note_rounded,
                                    color: Colors.white.withAlpha(180),
                                    size: 18,
                                  ),
                                  const SizedBox(width: 6),
                                  Text(
                                    'Draft',
                                    style: GoogleFonts.inter(
                                      fontSize: 16,
                                      fontWeight: FontWeight.w700,
                                      color: Colors.white,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ),
                        ),
                      ),
                      const SizedBox(width: 12),
                      // Post button — bold red-to-pink gradient with upload icon
                      Expanded(
                        child: GestureDetector(
                          onTap: _isPosting ? null : _handlePost,
                          onTapDown: _isPosting
                              ? null
                              : (_) => _postPressController.forward(),
                          onTapUp: _isPosting
                              ? null
                              : (_) => _postPressController.reverse(),
                          onTapCancel: () => _postPressController.reverse(),
                          child: AnimatedBuilder(
                            animation: _postPressAnim,
                            builder: (context, _) {
                              final scale = 1.0 - _postPressAnim.value * 0.04;
                              return Transform.scale(
                                scale: scale,
                                child: Container(
                                  height: 50,
                                  decoration: BoxDecoration(
                                    gradient: _isPosting
                                        ? null
                                        : const LinearGradient(
                                            colors: [
                                              AppTheme.primary,
                                              AppTheme.primaryLight,
                                            ],
                                            begin: Alignment.centerLeft,
                                            end: Alignment.centerRight,
                                          ),
                                    color: _isPosting
                                        ? Colors.white.withAlpha(25)
                                        : null,
                                    borderRadius: BorderRadius.circular(25),
                                    boxShadow: _isPosting
                                        ? null
                                        : [
                                            BoxShadow(
                                              color: AppTheme.primary
                                                  .withAlpha(120),
                                              blurRadius: 16,
                                              offset: const Offset(0, 4),
                                            ),
                                          ],
                                  ),
                                  child: Center(
                                    child: _isPosting
                                        ? const SizedBox(
                                            width: 22,
                                            height: 22,
                                            child:
                                                CircularProgressIndicator(
                                              color: Colors.white,
                                              strokeWidth: 2.5,
                                            ),
                                          )
                                        : Row(
                                            mainAxisAlignment:
                                                MainAxisAlignment.center,
                                            children: [
                                              const Icon(
                                                Icons.cloud_upload_rounded,
                                                color: Colors.white,
                                                size: 20,
                                              ),
                                              const SizedBox(width: 6),
                                              Text(
                                                'Post',
                                                style: GoogleFonts.inter(
                                                  fontSize: 16,
                                                  fontWeight: FontWeight.w700,
                                                  color: Colors.white,
                                                ),
                                              ),
                                            ],
                                          ),
                                  ),
                                ),
                              );
                            },
                          ),
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildHashtagChip(String tag, Color accentColor) {
    return GestureDetector(
      onTap: () {
        final current = _descController.text;
        _descController.text = '$current $tag';
        _descController.selection = TextSelection.fromPosition(
          TextPosition(offset: _descController.text.length),
        );
      },
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
        decoration: BoxDecoration(
          gradient: LinearGradient(
            colors: [
              accentColor.withAlpha(40),
              accentColor.withAlpha(15),
            ],
            begin: Alignment.centerLeft,
            end: Alignment.centerRight,
          ),
          borderRadius: BorderRadius.circular(16),
          border: Border.all(
            color: accentColor.withAlpha(60),
            width: 1,
          ),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              Icons.tag_rounded,
              size: 12,
              color: accentColor,
            ),
            const SizedBox(width: 3),
            Text(
              tag,
              style: GoogleFonts.inter(
                fontSize: 13,
                fontWeight: FontWeight.w600,
                color: accentColor,
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildToggleRow({
    required IconData icon,
    required String label,
    required Color iconColor,
    required bool value,
    required ValueChanged<bool> onChanged,
  }) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
      decoration: BoxDecoration(
        border: Border(
          bottom: BorderSide(
            color: Colors.white.withAlpha(10),
            width: 0.5,
          ),
        ),
      ),
      child: Row(
        children: [
          Container(
            width: 32,
            height: 32,
            decoration: BoxDecoration(
              color: iconColor.withAlpha(25),
              borderRadius: BorderRadius.circular(10),
            ),
            child: Icon(icon, size: 18, color: iconColor),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Text(
              label,
              style: GoogleFonts.inter(
                fontSize: 15,
                fontWeight: FontWeight.w500,
                color: Colors.white,
              ),
            ),
          ),
          Switch(
            value: value,
            onChanged: onChanged,
            activeTrackColor: AppTheme.primaryLight,
            inactiveThumbColor: Colors.grey,
            inactiveTrackColor: Colors.grey.shade800,
          ),
        ],
      ),
    );
  }
}
