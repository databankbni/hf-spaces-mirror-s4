import 'dart:async';

import 'package:flutter/foundation.dart';

import './draft_service.dart';
import './upload/upload_service.dart';

enum UploadState { idle, compressing, uploading, done, failed }

class UploadProgressService extends ChangeNotifier {
  // Singleton
  static final UploadProgressService _instance = UploadProgressService._();
  static UploadProgressService get instance => _instance;
  UploadProgressService._();

  UploadState _state = UploadState.idle;
  double _progress = 0.0;
  String _statusText = '';
  String? _videoFilePath;
  String? _errorMessage;

  // Reference to the chunked upload service
  final UploadService _uploadService = UploadService();
  UploadTask? _currentTask;

  /// Notifier that increments on every completed upload.
  /// Widgets can listen to this to know when to refresh data.
  final ValueNotifier<int> uploadCompletedCount = ValueNotifier<int>(0);

  UploadState get state => _state;
  double get progress => _progress;
  String get statusText => _statusText;
  String? get videoFilePath => _videoFilePath;
  String? get errorMessage => _errorMessage;

  /// Speed and ETA from the upload service's progress tracker
  String get speedDisplay => _uploadService.progressTracker.speedDisplay;
  String get etaDisplay => _uploadService.progressTracker.etaDisplay;
  String get bytesDisplay => _uploadService.progressTracker.bytesDisplay;

  bool get isActive =>
      _state == UploadState.compressing || _state == UploadState.uploading;

  /// Returns false if an upload is already in progress (blocked).
  Future<bool> startUpload({
    required String filePath,
    required bool isVideo,
    required String description,
    Uint8List? thumbnailBytes,
    String? soundId,
    bool isFrontCamera = false,
  }) async {
    if (isActive) return false;

    _videoFilePath = filePath;
    _errorMessage = null;
    _setState(UploadState.compressing, 0.0, 'Compressing video...');

    try {
      // Create an UploadTask for the chunked pipeline
      final localId = DateTime.now().millisecondsSinceEpoch.toString();
      final task = UploadTask(
        localId: localId,
        filePath: filePath,
        description: description,
        soundId: soundId,
        privacy: 'public',
        allowComments: true,
        isFrontCamera: isFrontCamera,
        clientThumbnail: thumbnailBytes,
        phase: UploadPhase.idle,
      );

      _currentTask = task;

      // Wire up callbacks for state tracking
      _uploadService.onCompleted = (completedTask) {
        _setState(UploadState.done, 1.0, 'Upload complete!');
        _scheduleReset();
        _currentTask = null;
        // Notify listeners that a new upload completed (profile refresh, etc.)
        uploadCompletedCount.value += 1;
      };

      _uploadService.onFailed = (failedTask, error) {
        _errorMessage = error;
        _setState(UploadState.failed, _progress, 'Upload failed');
        _autoSaveDraft(filePath, isVideo, description);
        _currentTask = null;
      };

      // Listen to phase stream for progress
      _uploadService.phaseStream.listen((phase) {
        if (!isActive) return;
        switch (phase) {
          case UploadPhase.compressing:
            _setState(UploadState.compressing, 0.0, 'Compressing video...');
            break;
          case UploadPhase.uploading:
            _setState(UploadState.uploading, _progress, 'Uploading...');
            // Start polling progress from the tracker
            _pollProgress();
            break;
          case UploadPhase.completing:
            _setState(UploadState.uploading, 0.95, 'Finalizing...');
            break;
          default:
            break;
        }
      });

      // Start the chunked upload pipeline
      await _uploadService.startUpload(task);

      return true;
    } catch (e) {
      _errorMessage = e.toString();
      _setState(UploadState.failed, _progress, 'Upload failed');
      await _autoSaveDraft(filePath, isVideo, description);
      _currentTask = null;
      return true;
    }
  }

  Timer? _progressPollTimer;

  void _pollProgress() {
    _progressPollTimer?.cancel();
    _progressPollTimer = Timer.periodic(const Duration(milliseconds: 200), (_) {
      if (_state != UploadState.uploading) {
        _progressPollTimer?.cancel();
        return;
      }
      final trackerProgress = _uploadService.progressTracker.overallProgress;
      final speed = _uploadService.progressTracker.speedDisplay;
      final eta = _uploadService.progressTracker.etaDisplay;

      if (trackerProgress > 0) {
        _progress = trackerProgress.clamp(0.0, 1.0);
      }

      final pct = (_progress * 100).toInt();
      if (eta != '---') {
        _statusText = 'Uploading $pct% • $speed • ETA $eta';
      } else {
        _statusText = 'Uploading $pct% • $speed';
      }
      notifyListeners();
    });
  }

  void _setState(UploadState newState, double progress, String text) {
    _state = newState;
    _progress = progress.clamp(0.0, 1.0);
    _statusText = text;
    notifyListeners();
  }

  void _scheduleReset() {
    Future.delayed(const Duration(seconds: 3), () {
      if (_state == UploadState.done) {
        _setState(UploadState.idle, 0.0, '');
        _videoFilePath = null;
        _errorMessage = null;
      }
    });
  }

  Future<void> _autoSaveDraft(
      String filePath, bool isVideo, String description) async {
    try {
      final draft = DraftModel(
        id: DateTime.now().millisecondsSinceEpoch.toString(),
        description: description,
        filePath: filePath,
        isVideo: isVideo,
        savedAt: DateTime.now(),
      );
      await DraftService.saveDraft(draft);
      _statusText = 'Upload failed — saved as draft';
      notifyListeners();
    } catch (_) {
      _statusText = 'Upload failed — could not save draft';
      notifyListeners();
    }
  }

  /// Retry a failed upload
  Future<bool> retry() async {
    if (_currentTask != null && _state == UploadState.failed) {
      _errorMessage = null;
      _setState(UploadState.idle, 0.0, 'Retrying...');
      return _uploadService.retryUpload(_currentTask!);
    }
    return false;
  }

  /// Reset to idle (e.g., user dismisses error)
  void reset() {
    _progressPollTimer?.cancel();
    _setState(UploadState.idle, 0.0, '');
    _videoFilePath = null;
    _errorMessage = null;
    _currentTask = null;
  }

  @override
  void dispose() {
    _progressPollTimer?.cancel();
    super.dispose();
  }
}
