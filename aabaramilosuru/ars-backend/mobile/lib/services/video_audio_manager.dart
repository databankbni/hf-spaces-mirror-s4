import 'package:flutter/widgets.dart';
import 'package:video_player/video_player.dart';

/// Centralized video audio manager — ensures only ONE video plays audio
/// at any time across the entire app. Prevents overlapping audio.
///
/// Usage:
/// - Call `VideoAudioManager.instance.claim(controller)` when a video should play
/// - Call `VideoAudioManager.instance.release(controller)` when done
/// - Call `VideoAudioManager.instance.pauseAll()` on tab switch / navigation
class VideoAudioManager with WidgetsBindingObserver {
  static final VideoAudioManager _instance = VideoAudioManager._internal();
  static VideoAudioManager get instance => _instance;
  VideoAudioManager._internal() {
    WidgetsBinding.instance.addObserver(this);
  }

  /// Call this to release resources and stop observing app lifecycle.
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
  }

  VideoPlayerController? _activeController;
  bool _isMuted = false;

  /// The currently playing controller (if any)
  VideoPlayerController? get activeController => _activeController;
  bool get isMuted => _isMuted;

  /// Claim audio for this controller — pauses any previously playing controller
  void claim(VideoPlayerController controller) {
    if (_activeController == controller) return;

    // Pause the old controller immediately
    if (_activeController != null && _activeController != controller) {
      try {
        _activeController!.pause();
      } catch (_) {}
    }

    _activeController = controller;
    controller.setVolume(_isMuted ? 0.0 : 1.0);
  }

  /// Release this controller from being the active one
  void release(VideoPlayerController controller) {
    if (_activeController == controller) {
      try {
        controller.pause();
      } catch (_) {}
      _activeController = null;
    }
  }

  /// Pause ALL video audio immediately (tab switch, navigation, background)
  void pauseAll() {
    if (_activeController != null) {
      try {
        _activeController!.pause();
      } catch (_) {}
    }
  }

  /// Resume the active controller (when returning to feed)
  void resume() {
    if (_activeController != null) {
      try {
        _activeController!.play();
        _activeController!.setVolume(_isMuted ? 0.0 : 1.0);
      } catch (_) {}
    }
  }

  /// Toggle mute globally
  void toggleMute() {
    _isMuted = !_isMuted;
    if (_activeController != null) {
      try {
        _activeController!.setVolume(_isMuted ? 0.0 : 1.0);
      } catch (_) {}
    }
  }

  /// Set mute state
  void setMuted(bool muted) {
    _isMuted = muted;
    if (_activeController != null) {
      try {
        _activeController!.setVolume(_isMuted ? 0.0 : 1.0);
      } catch (_) {}
    }
  }

  /// App lifecycle — pause when app goes to background
  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.paused ||
        state == AppLifecycleState.inactive) {
      pauseAll();
    }
    // Don't auto-resume on app resume — let the active screen decide
  }
}
