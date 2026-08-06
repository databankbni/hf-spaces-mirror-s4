import 'dart:async';
import 'dart:io';
import 'dart:ui' as ui;

import 'package:camera/camera.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:permission_handler/permission_handler.dart';

import '../../services/wake_lock_service.dart';
import './models/camera_enums.dart';
import './models/camera_filter.dart';
import './models/camera_effect.dart';
import './widgets/camera_background_widget.dart';
import './widgets/camera_top_bar_widget.dart';
import './widgets/camera_right_tools_widget.dart';
import './widgets/camera_bottom_area_widget.dart';
import './widgets/effects_panel_widget.dart';
import './widgets/beauty_panel_widget.dart';
import './widgets/recording_indicator_widget.dart';
import './widgets/media_picker_screen.dart';
import './preview_video_screen.dart';

// Re-export models and screens so existing imports still work
export './models/camera_enums.dart';
export './models/camera_filter.dart';
export './models/camera_effect.dart';
export './preview_video_screen.dart';

// ─── Main Upload Screen ───────────────────────────────────────────────────────

class UploadScreen extends StatefulWidget {
  const UploadScreen({super.key});

  @override
  State<UploadScreen> createState() => _UploadScreenState();
}

class _UploadScreenState extends State<UploadScreen>
    with TickerProviderStateMixin {
  // ── Camera state ──────────────────────────────────────────────────────────
  CameraController? _cameraController;
  List<CameraDescription> _cameras = [];
  bool _cameraInitialized = false;
  bool _isSwitchingCamera = false;
  int _currentCameraIndex = 0;
  bool _isLoadingCamera = true;
  bool _permissionDenied = false;

  // ── Flash state ───────────────────────────────────────────────────────────
  CameraFlashMode _flashMode = CameraFlashMode.off;

  // ── Timer state ───────────────────────────────────────────────────────────
  int _timerSeconds = 0;
  bool _isCountingDown = false;
  int _countdownValue = 0;
  Timer? _countdownTimer;

  // ── Recording state ───────────────────────────────────────────────────────
  bool _isRecording = false;
  Timer? _recordingTimer;
  int _recordingElapsedMs = 0;
  static const int _recordingTickMs = 50;

  // ── Bottom tab (Camera / Templates) ────────────────────────────────────────
  BottomTab _activeTab = BottomTab.camera;

  // ── Top mode selector (60s / 15s / PHOTO) ────────────────────────────────
  TopMode _topMode = TopMode.photo;

  // ── Filter state ──────────────────────────────────────────────────────────
  final int _selectedFilterIndex = 0;

  // ── Effects state ─────────────────────────────────────────────────────────
  int _selectedEffectIndex = 0;
  bool _showEffectsPanel = false;

  // ── Beauty panel state ────────────────────────────────────────────────────
  bool _showBeautyPanel = false;

  // ── Timer picker overlay ──────────────────────────────────────────────────
  bool _showTimerPicker = false;

  // ── Animation controllers ─────────────────────────────────────────────────
  late AnimationController _countdownAnim;
  late AnimationController _captureButtonAnim;
  late AnimationController _effectsPanelAnim;
  late AnimationController _modeTransitionAnim;
  late AnimationController _recordGlowAnim;
  late Animation<double> _recordGlowAnimation;

  @override
  void initState() {
    super.initState();
    _countdownAnim = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 900),
    );
    _captureButtonAnim = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 300),
    );
    _effectsPanelAnim = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 320),
    );
    _modeTransitionAnim = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 200),
    );
    _recordGlowAnim = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1600),
    );
    _recordGlowAnimation = Tween<double>(begin: 0.0, end: 1.0).animate(
      CurvedAnimation(
        parent: _recordGlowAnim,
        curve: Curves.easeInOutSine,
      ),
    );
    // Start glow immediately
    _recordGlowAnim.repeat(reverse: true);
    _requestPermissionAndInit();
  }

  // ── Permission & Camera Init ──────────────────────────────────────────────

  Future<void> _requestPermissionAndInit() async {
    if (kIsWeb) {
      await _initCamera();
      return;
    }
    
    // Request all permissions at once: camera, microphone, and media/storage
    List<Permission> permissions = [
      Permission.camera,
      Permission.microphone,
      Permission.photos,
      Permission.videos,
    ];
    
    final statuses = await permissions.request();
    
    final cameraStatus = statuses[Permission.camera]!;
    final micStatus = statuses[Permission.microphone]!;
    
    if (cameraStatus.isGranted) {
      await _initCamera(enableAudio: micStatus.isGranted);
    } else if (cameraStatus.isPermanentlyDenied) {
      if (mounted) {
        setState(() {
          _permissionDenied = true;
          _isLoadingCamera = false;
        });
      }
    } else {
      if (mounted) {
        setState(() {
          _permissionDenied = true;
          _isLoadingCamera = false;
        });
      }
    }
  }

  Future<void> _initCamera({bool enableAudio = true}) async {
    if (kIsWeb) {
      if (mounted) setState(() => _isLoadingCamera = false);
      return;
    }
    try {
      _cameras = await availableCameras();
      if (_cameras.isEmpty) {
        if (mounted) setState(() => _isLoadingCamera = false);
        return;
      }
      final frontIdx = _cameras.indexWhere(
        (c) => c.lensDirection == CameraLensDirection.front,
      );
      _currentCameraIndex = frontIdx >= 0 ? frontIdx : 0;
      await _startCameraController(_cameras[_currentCameraIndex], enableAudio: enableAudio);
      WakeLockService.enable();
    } catch (e) {
      if (mounted) setState(() => _isLoadingCamera = false);
    }
  }

  Future<void> _startCameraController(CameraDescription camera, {bool enableAudio = true}) async {
    // Use high resolution for better quality
    final controller = CameraController(
      camera,
      ResolutionPreset.high,
      enableAudio: enableAudio,
    );
    try {
      await controller.initialize();
      
      // Set optimal camera settings
      try { await controller.setFocusMode(FocusMode.auto); } catch (_) {}
      try { await controller.setExposureMode(ExposureMode.auto); } catch (_) {}
      
      await _applyFlashToController(controller);
      if (mounted) {
        setState(() {
          _cameraController = controller;
          _cameraInitialized = true;
          _isLoadingCamera = false;
          _isSwitchingCamera = false;
        });
      } else {
        await controller.dispose();
      }
    } catch (e) {
      await controller.dispose();
      if (mounted) {
        setState(() {
          _isLoadingCamera = false;
          _isSwitchingCamera = false;
        });
      }
    }
  }

  Future<void> _applyFlashToController(CameraController controller) async {
    if (kIsWeb) return;
    try {
      switch (_flashMode) {
        case CameraFlashMode.off:
          await controller.setFlashMode(FlashMode.off);
          break;
        case CameraFlashMode.on:
          await controller.setFlashMode(FlashMode.always);
          break;
        case CameraFlashMode.auto:
          await controller.setFlashMode(FlashMode.auto);
          break;
      }
    } catch (_) {}
  }

  // ── Camera flip ───────────────────────────────────────────────────────────

  Future<void> _flipCamera() async {
    if (_cameras.length < 2 || _isSwitchingCamera || _isRecording) return;
    HapticFeedback.lightImpact();
    setState(() => _isSwitchingCamera = true);
    
    _currentCameraIndex = (_currentCameraIndex + 1) % _cameras.length;
    
    // Keep old controller visible (frozen frame) while new one initializes
    final oldController = _cameraController;
    
    // Small delay to let hardware release
    await Future.delayed(const Duration(milliseconds: 100));
    
    // Dispose old controller
    try {
      await oldController?.dispose();
    } catch (_) {}
    
    // Small delay to let hardware release
    await Future.delayed(const Duration(milliseconds: 150));
    
    // Initialize new camera
    await _startCameraController(_cameras[_currentCameraIndex]);
  }

  // ── Flash ─────────────────────────────────────────────────────────────────

  void _cycleFlash() {
    if (_isRecording) return;
    setState(() {
      switch (_flashMode) {
        case CameraFlashMode.off:
          _flashMode = CameraFlashMode.on;
          break;
        case CameraFlashMode.on:
          _flashMode = CameraFlashMode.auto;
          break;
        case CameraFlashMode.auto:
          _flashMode = CameraFlashMode.off;
          break;
      }
    });
    if (_cameraController != null && _cameraInitialized) {
      _applyFlashToController(_cameraController!);
    }
  }

  // ── Timer ─────────────────────────────────────────────────────────────────

  void _toggleTimerPicker() {
    if (_isRecording) return;
    setState(() => _showTimerPicker = !_showTimerPicker);
  }

  void _selectTimer(int seconds) {
    setState(() {
      _timerSeconds = seconds;
      _showTimerPicker = false;
    });
  }

  Future<void> _startCountdownThenCapture(VoidCallback captureAction) async {
    if (_isCountingDown) return;
    if (_timerSeconds == 0) {
      captureAction();
      return;
    }
    setState(() {
      _isCountingDown = true;
      _countdownValue = _timerSeconds;
    });
    for (int i = _timerSeconds; i > 0; i--) {
      if (!mounted || !_isCountingDown) break;
      setState(() => _countdownValue = i);
      _countdownAnim.forward(from: 0);
      await Future.delayed(const Duration(seconds: 1));
    }
    if (mounted && _isCountingDown) {
      setState(() => _isCountingDown = false);
      captureAction();
    }
  }

  void _cancelCountdown() {
    _countdownTimer?.cancel();
    setState(() {
      _isCountingDown = false;
      _countdownValue = 0;
    });
  }

  // ── Recording ─────────────────────────────────────────────────────────────

  Future<void> _startRecording() async {
    if (_cameraController == null || !_cameraInitialized) return;
    try {
      await _cameraController!.startVideoRecording();
      setState(() {
        _isRecording = true;
        _recordingElapsedMs = 0;
      });
      _captureButtonAnim.forward();
      _recordGlowAnim.stop();
      HapticFeedback.mediumImpact();

      _recordingTimer = Timer.periodic(
        Duration(milliseconds: _recordingTickMs),
        (timer) {
          if (!mounted) {
            timer.cancel();
            return;
          }
          setState(() => _recordingElapsedMs += _recordingTickMs);
          final maxMs = _topMode.maxSeconds * 1000;
          if (_recordingElapsedMs >= maxMs) {
            timer.cancel();
            _stopRecording();
          }
        },
      );
    } catch (e) {
      // ignore
    }
  }

  Future<void> _stopRecording() async {
    if (_cameraController == null || !_isRecording) return;
    _recordingTimer?.cancel();
    _recordingTimer = null;
    try {
      final file = await _cameraController!.stopVideoRecording();
      _captureButtonAnim.reverse();
      _recordGlowAnim.repeat(reverse: true);
      setState(() {
        _isRecording = false;
        _recordingElapsedMs = 0;
      });
      HapticFeedback.mediumImpact();
      if (mounted) {
        final isFront = _cameras[_currentCameraIndex].lensDirection == CameraLensDirection.front;
        Navigator.of(context).push(
          MaterialPageRoute(
            builder: (_) => PreviewVideoScreen(
              videoFile: XFile(file.path),
              forceIsVideo: true,
              isFrontCamera: isFront,
            ),
          ),
        );
      }
    } catch (e) {
      _captureButtonAnim.reverse();
      setState(() {
        _isRecording = false;
        _recordingElapsedMs = 0;
      });
    }
  }

  // ── Photo capture ─────────────────────────────────────────────────────────

  Future<void> _capturePhoto() async {
    if (_cameraController == null || !_cameraInitialized) return;
    try {
      if (_flashMode == CameraFlashMode.on) {
        try {
          await _cameraController!.setFlashMode(FlashMode.torch);
          await Future.delayed(const Duration(milliseconds: 100));
        } catch (_) {}
      }
      HapticFeedback.mediumImpact();
      final XFile photo = await _cameraController!.takePicture();
      await _applyFlashToController(_cameraController!);
      if (mounted) {
        final isFront = _cameras[_currentCameraIndex].lensDirection == CameraLensDirection.front;
        
        XFile finalPhoto = photo;
        // Flip image data for front camera so it matches the mirror preview
        if (isFront && !kIsWeb) {
          final flipped = await _flipImageHorizontally(photo.path);
          if (flipped != null) {
            finalPhoto = XFile(flipped);
          }
        }

        if (!mounted) return; // guard after the async gap above
        Navigator.of(context).push(
          MaterialPageRoute(
            builder: (_) => PreviewVideoScreen(
              videoFile: finalPhoto,
              forceIsVideo: false,
              isFrontCamera: false, // already flipped in data, no need to flip in UI
            ),
          ),
        );
      }
    } catch (e) {
      // ignore
    }
  }

  /// Flip image horizontally and save to same path
  Future<String?> _flipImageHorizontally(String path) async {
    try {
      final file = File(path);
      final bytes = await file.readAsBytes();
      
      // Decode image
      final codec = await ui.instantiateImageCodec(bytes);
      final frame = await codec.getNextFrame();
      final image = frame.image;
      
      // Create a picture recorder and canvas to draw flipped image
      final recorder = ui.PictureRecorder();
      final canvas = Canvas(recorder);
      
      // Flip horizontally: scale -1 on X axis
      canvas.translate(image.width.toDouble(), 0);
      canvas.scale(-1, 1);
      canvas.drawImage(image, Offset.zero, Paint());
      
      final picture = recorder.endRecording();
      final flippedImage = await picture.toImage(image.width, image.height);
      
      // Encode to PNG bytes
      final byteData = await flippedImage.toByteData(format: ui.ImageByteFormat.png);
      if (byteData == null) return null;
      
      // Write back to file
      final flippedBytes = byteData.buffer.asUint8List();
      await file.writeAsBytes(flippedBytes);
      
      image.dispose();
      flippedImage.dispose();
      
      return path;
    } catch (e) {
      return null;
    }
  }

  // ── Gallery picker ────────────────────────────────────────────────────────

  Future<void> _pickFromGallery() async {
    if (_isRecording) return;
    try {
      final MediaPickerResult? result = await MediaPickerScreen.show(context);
      if (result != null && mounted) {
        Navigator.of(context).push(
          MaterialPageRoute(
            builder: (_) => PreviewVideoScreen(
              videoFile: result.file,
              forceIsVideo: result.isVideo,
              mediaAspectRatio: result.aspectRatio,
              mediaWidth: result.width,
              mediaHeight: result.height,
            ),
          ),
        );
      }
    } catch (e) {
      // ignore
    }
  }

  // ── Effects panel ─────────────────────────────────────────────────────────

  void _toggleEffectsPanel() {
    if (_isRecording) return;
    setState(() => _showEffectsPanel = !_showEffectsPanel);
    if (_showEffectsPanel) {
      _effectsPanelAnim.forward();
    } else {
      _effectsPanelAnim.reverse();
    }
  }

  void _toggleBeautyPanel() {
    if (_isRecording) return;
    setState(() => _showBeautyPanel = !_showBeautyPanel);
  }

  void _selectEffect(int index) {
    setState(() => _selectedEffectIndex = index);
    HapticFeedback.selectionClick();
  }

  // ── Active color filter (effect overrides filter) ─────────────────────────

  ColorFilter? get _activeColorFilter {
    final effect = kEffects[_selectedEffectIndex];
    if (effect.colorFilter != null) return effect.colorFilter;
    final filter = kFilters[_selectedFilterIndex];
    return filter.colorFilter;
  }

  // ── Recording progress ────────────────────────────────────────────────────

  double get _recordingProgress {
    if (!_isRecording || _topMode.maxSeconds == 0) return 0.0;
    return (_recordingElapsedMs / (_topMode.maxSeconds * 1000)).clamp(0.0, 1.0);
  }

  String get _recordingTimeDisplay {
    final elapsed = _recordingElapsedMs ~/ 1000;
    final max = _topMode.maxSeconds;
    final remaining = max - elapsed;
    if (remaining <= 0) return '0s';
    if (remaining >= 60) {
      final m = remaining ~/ 60;
      final s = remaining % 60;
      return s > 0 ? '${m}m${s}s' : '${m}m';
    }
    return '${remaining}s';
  }

  // ── Dispose ───────────────────────────────────────────────────────────────

  @override
  void dispose() {
    _countdownAnim.dispose();
    _captureButtonAnim.dispose();
    _effectsPanelAnim.dispose();
    _modeTransitionAnim.dispose();
    _recordGlowAnim.dispose();
    _countdownTimer?.cancel();
    _recordingTimer?.cancel();
    _cameraController?.dispose();
    WakeLockService.disable();
    super.dispose();
  }

  // ── Build ─────────────────────────────────────────────────────────────────

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.black,
      body: Stack(
        fit: StackFit.expand,
        children: [
          // ── Camera background ──────────────────────────────────────────
          CameraBackgroundWidget(
            isLoadingCamera: _isLoadingCamera,
            permissionDenied: _permissionDenied,
            cameraInitialized: _cameraInitialized,
            cameraController: _cameraController,
            isSwitchingCamera: _isSwitchingCamera,
            activeColorFilter: _activeColorFilter,
          ),

          // ── Top bar ────────────────────────────────────────────────────
          CameraTopBarWidget(
            isRecording: _isRecording,
            recordingProgress: _recordingProgress,
            onClose: () => Navigator.of(context).pop(),
          ),

          // ── Right side tools ───────────────────────────────────────────
          CameraRightToolsWidget(
            isRecording: _isRecording,
            isSwitchingCamera: _isSwitchingCamera,
            flashMode: _flashMode,
            timerSeconds: _timerSeconds,
            onCycleFlash: _cycleFlash,
            onToggleTimerPicker: _toggleTimerPicker,
            onFlipCamera: _flipCamera,
            onSpeedTap: () {},
            onFiltersTap: () {},
            onBeautifyTap: _toggleBeautyPanel,
          ),

          // ── Bottom area ────────────────────────────────────────────────
          CameraBottomAreaWidget(
            activeTab: _activeTab,
            topMode: _topMode,
            isRecording: _isRecording,
            isCountingDown: _isCountingDown,
            showEffectsPanel: _showEffectsPanel,
            selectedEffectIndex: _selectedEffectIndex,
            recordingProgress: _recordingProgress,
            captureButtonAnim: _captureButtonAnim,
            recordGlowAnim: _recordGlowAnimation,
            onToggleEffectsPanel: _toggleEffectsPanel,
            onPickFromGallery: _pickFromGallery,
            onCaptureOrRecord: _isCountingDown
                ? _cancelCountdown
                : (_topMode == TopMode.photo
                      ? () => _startCountdownThenCapture(_capturePhoto)
                      : (_isRecording
                            ? _stopRecording
                            : () =>
                                _startCountdownThenCapture(_startRecording))),
            onSetTabTemplates: () {
              if (_isRecording) return;
              setState(() => _activeTab = BottomTab.templates);
            },
            onSetTabCamera: () {
              if (_isRecording) return;
              setState(() => _activeTab = BottomTab.camera);
            },
            onSetTopMode: (mode) {
              setState(() => _topMode = mode);
              _modeTransitionAnim.forward(from: 0);
            },
          ),

          // ── Effects panel (slide-up modal) ─────────────────────────────
          if (_showEffectsPanel)
            EffectsPanelWidget(
              selectedEffectIndex: _selectedEffectIndex,
              panelAnimation: _effectsPanelAnim,
              onTogglePanel: _toggleEffectsPanel,
              onSelectEffect: _selectEffect,
              onClearEffect: () {
                setState(() => _selectedEffectIndex = 0);
                HapticFeedback.selectionClick();
              },
            ),

          // ── Beauty panel (slide-up) ─────────────────────────────────
          if (_showBeautyPanel)
            Positioned(
              bottom: 0,
              left: 0,
              right: 0,
              child: BeautyPanelWidget(
                onClose: () => setState(() => _showBeautyPanel = false),
                onChanged: (effect, value) {
                  // Apply beauty effect in real-time
                },
              ),
            ),

          // ── Timer picker overlay ───────────────────────────────────────
          if (_showTimerPicker)
            TimerPickerOverlayWidget(
              timerSeconds: _timerSeconds,
              onSelectTimer: _selectTimer,
              onDismiss: () => setState(() => _showTimerPicker = false),
            ),

          // ── Countdown overlay ──────────────────────────────────────────
          if (_isCountingDown)
            CountdownOverlayWidget(
              countdownValue: _countdownValue,
              countdownAnim: _countdownAnim,
              onCancel: _cancelCountdown,
            ),

          // ── Recording indicator ────────────────────────────────────────
          if (_isRecording)
            RecordingIndicatorWidget(
              recordingTimeDisplay: _recordingTimeDisplay,
            ),
        ],
      ),
    );
  }
}
