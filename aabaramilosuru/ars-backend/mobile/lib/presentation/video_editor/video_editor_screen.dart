import 'dart:io';
import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:video_player/video_player.dart';
import '../../theme/app_theme.dart';

class VideoEditorScreen extends StatefulWidget {
  final String videoPath;
  final bool isFrontCamera;

  const VideoEditorScreen({
    super.key,
    required this.videoPath,
    this.isFrontCamera = false,
  });

  @override
  State<VideoEditorScreen> createState() => _VideoEditorScreenState();
}

class _VideoEditorScreenState extends State<VideoEditorScreen>
    with TickerProviderStateMixin {
  VideoPlayerController? _controller;
  bool _isInitialized = false;
  final double _trimStart = 0.0;
  final double _trimEnd = 1.0;
  double _playbackSpeed = 1.0;
  String? _textOverlay;
  late AnimationController _trimAnimController;
  late Animation<double> _trimAnim;

  @override
  void initState() {
    super.initState();
    _trimAnimController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 300),
    );
    _trimAnim = CurvedAnimation(
      parent: _trimAnimController,
      curve: Curves.easeOutCubic,
    );
    _initVideo();
  }

  Future<void> _initVideo() async {
    try {
      _controller = VideoPlayerController.file(File(widget.videoPath));
      await _controller!.initialize();
      _controller!.setLooping(true);
      if (mounted) {
        setState(() => _isInitialized = true);
        _trimAnimController.forward();
      }
    } catch (_) {
      if (mounted) setState(() => _isInitialized = false);
    }
  }

  void _setSpeed(double speed) {
    setState(() => _playbackSpeed = speed);
    _controller?.setPlaybackSpeed(speed);
  }

  void _applyAndReturn() {
    Navigator.of(context).pop({
      'trimStart': _trimStart,
      'trimEnd': _trimEnd,
      'speed': _playbackSpeed,
      'text': _textOverlay,
    });
  }

  Widget _buildSpeedButton(double speed) {
    final isActive = _playbackSpeed == speed;
    return GestureDetector(
      onTap: () => _setSpeed(speed),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
        decoration: BoxDecoration(
          gradient: isActive ? AppTheme.primaryGradient : null,
          color: isActive ? null : Colors.white.withAlpha(15),
          borderRadius: BorderRadius.circular(12),
        ),
        child: Text(
          '${speed}x',
          style: GoogleFonts.manrope(
            fontSize: 13,
            fontWeight: FontWeight.w600,
            color: isActive ? Colors.white : Colors.white54,
          ),
        ),
      ),
    );
  }

  @override
  void dispose() {
    _controller?.dispose();
    _trimAnimController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final speeds = [0.5, 0.75, 1.0, 1.25, 1.5, 2.0];
    final speedButtons = speeds.map((s) => _buildSpeedButton(s)).toList();

    return Scaffold(
      backgroundColor: Colors.black,
      appBar: AppBar(
        backgroundColor: Colors.transparent,
        elevation: 0,
        leading: IconButton(
          icon: const Icon(Icons.close_rounded, color: Colors.white, size: 22),
          onPressed: () => Navigator.pop(context),
        ),
        title: Text(
          'Edit Video',
          style: GoogleFonts.manrope(
            fontWeight: FontWeight.w700,
            color: Colors.white,
          ),
        ),
        actions: [
          GestureDetector(
            onTap: _applyAndReturn,
            child: Container(
              margin: const EdgeInsets.only(right: 12),
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
              decoration: BoxDecoration(
                gradient: AppTheme.primaryGradient,
                borderRadius: BorderRadius.circular(20),
              ),
              child: Text(
                'Apply',
                style: GoogleFonts.manrope(
                  fontSize: 14,
                  fontWeight: FontWeight.w700,
                  color: Colors.white,
                ),
              ),
            ),
          ),
        ],
      ),
      body: Column(
        children: [
          // Video preview
          Expanded(
            child: _isInitialized && _controller != null
                ? Container(
                    color: Colors.black,
                    child: FittedBox(
                      fit: BoxFit.contain,
                      child: SizedBox(
                        width: _controller!.value.size.width,
                        height: _controller!.value.size.height,
                        child: Transform(
                          alignment: Alignment.center,
                          transform: widget.isFrontCamera
                              ? (Matrix4.identity()..scaleByDouble(-1.0, 1.0, 1.0, 1.0))
                              : Matrix4.identity(),
                          child: VideoPlayer(_controller!),
                        ),
                      ),
                    ),
                  )
                : const Center(
                    child: CircularProgressIndicator(color: AppTheme.primary),
                  ),
          ),
          // Controls
          AnimatedBuilder(
            animation: _trimAnim,
            builder: (context, child) {
              return Opacity(
                opacity: _trimAnim.value,
                child: Container(
                  padding: const EdgeInsets.fromLTRB(16, 16, 16, 32),
                  decoration: const BoxDecoration(
                    color: Color(0xFF161616),
                    borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
                  ),
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Row(
                        mainAxisAlignment: MainAxisAlignment.spaceAround,
                        children: speedButtons,
                      ),
                    ],
                  ),
                ),
              );
            },
          ),
        ],
      ),
    );
  }
}
