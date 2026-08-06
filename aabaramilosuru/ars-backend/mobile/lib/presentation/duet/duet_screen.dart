import 'package:camera/camera.dart';
import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:video_player/video_player.dart';

import '../../models/video_model.dart';
import '../../theme/app_theme.dart';
import '../../services/wake_lock_service.dart';

class DuetScreen extends StatefulWidget {
  final VideoModel originalVideo;
  final bool isStitch;

  const DuetScreen({
    super.key,
    required this.originalVideo,
    this.isStitch = false,
  });

  @override
  State<DuetScreen> createState() => _DuetScreenState();
}

class _DuetScreenState extends State<DuetScreen>
    with TickerProviderStateMixin {
  VideoPlayerController? _originalController;
  CameraController? _cameraController;
  bool _isOriginalReady = false;
  bool _isCameraReady = false;
  bool _isRecording = false;
  late AnimationController _recordAnimController;

  @override
  void initState() {
    super.initState();
    _recordAnimController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1000),
    );
    _initOriginalVideo();
    _initCamera();
  }

  Future<void> _initOriginalVideo() async {
    final url = widget.originalVideo.playbackUrl;
    if (url.isEmpty) return;
    try {
      _originalController = VideoPlayerController.networkUrl(Uri.parse(url));
      await _originalController!.initialize();
      _originalController!.setLooping(true);
      _originalController!.play();
      if (mounted) setState(() => _isOriginalReady = true);
    } catch (_) {}
  }

  Future<void> _initCamera() async {
    try {
      final cameras = await availableCameras();
      if (cameras.isEmpty) return;
      final frontIdx = cameras.indexWhere(
        (c) => c.lensDirection == CameraLensDirection.front,
      );
      final idx = frontIdx >= 0 ? frontIdx : 0;
      final controller = CameraController(
        cameras[idx],
        ResolutionPreset.medium,
      );
      await controller.initialize();
      if (mounted) {
        setState(() {
          _cameraController = controller;
          _isCameraReady = true;
        });
      }
    } catch (_) {}
  }

  @override
  void dispose() {
    _originalController?.dispose();
    _cameraController?.dispose();
    _recordAnimController.dispose();
    WakeLockService.disable();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.black,
      appBar: AppBar(
        backgroundColor: Colors.transparent,
        elevation: 0,
        leading: IconButton(
          icon: const Icon(Icons.close_rounded, color: Colors.white),
          onPressed: () => Navigator.pop(context),
        ),
        title: Text(
          widget.isStitch ? 'Stitch' : 'Duet',
          style: GoogleFonts.manrope(
            fontWeight: FontWeight.w700,
            color: Colors.white,
          ),
        ),
      ),
      body: Stack(
        children: [
          // Split view: original on top, camera on bottom
          Column(
            children: [
              Expanded(
                child: _isOriginalReady && _originalController != null
                    ? Container(
                        color: Colors.black,
                        child: FittedBox(
                          fit: BoxFit.contain,
                          child: SizedBox(
                            width: _originalController!.value.size.width,
                            height: _originalController!.value.size.height,
                            child: VideoPlayer(_originalController!),
                          ),
                        ),
                      )
                    : const Center(
                        child: CircularProgressIndicator(color: AppTheme.primary),
                      ),
              ),
              Container(
                height: 2,
                color: AppTheme.primary,
              ),
              Expanded(
                child: _isCameraReady && _cameraController != null
                    ? CameraPreview(_cameraController!)
                    : const Center(
                        child: CircularProgressIndicator(color: AppTheme.primary),
                      ),
              ),
            ],
          ),
          // Record button
          Positioned(
            bottom: 40,
            left: 0,
            right: 0,
            child: Center(
              child: GestureDetector(
                onTap: () {
                  // Toggle record state
                  setState(() => _isRecording = !_isRecording);
                  if (_isRecording) {
                    _recordAnimController.repeat(reverse: true);
                  } else {
                    _recordAnimController.stop();
                  }
                },
                child: Container(
                  width: 64,
                  height: 64,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    color: _isRecording ? AppTheme.primary : Colors.white,
                    border: Border.all(color: Colors.white, width: 4),
                  ),
                  child: Center(
                    child: _isRecording
                        ? Container(
                            width: 24,
                            height: 24,
                            decoration: BoxDecoration(
                              shape: BoxShape.circle,
                              color: Colors.white,
                            ),
                          )
                        : null,
                  ),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
