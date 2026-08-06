import 'dart:math';

enum TrackerPhase { compressing, uploading, processing }

class _ProgressEntry {
  final double progress;
  final int bytesTransferred;
  final DateTime timestamp;

  _ProgressEntry({
    required this.progress,
    required this.bytesTransferred,
    required this.timestamp,
  });
}

class ProgressTracker {
  final List<_ProgressEntry> _entries = [];
  static const int _maxEntries = 50;
  static const int _speedWindow = 5;

  int totalBytes = 0;
  int bytesTransferred = 0;
  TrackerPhase phase = TrackerPhase.compressing;

  void recordProgress(double progress, {int? bytes}) {
    _entries.add(
      _ProgressEntry(
        progress: progress,
        bytesTransferred: bytes ?? (progress * totalBytes).toInt(),
        timestamp: DateTime.now(),
      ),
    );

    if (_entries.length > _maxEntries) {
      _entries.removeAt(0);
    }

    if (bytes != null) {
      bytesTransferred = bytes;
    }
  }

  double get currentSpeed {
    if (_entries.length < 2) return 0;

    final window = _entries.length > _speedWindow
        ? _entries.sublist(_entries.length - _speedWindow)
        : _entries;

    final first = window.first;
    final last = window.last;
    final elapsed = last.timestamp.difference(first.timestamp).inSeconds;

    if (elapsed <= 0) return 0;

    final transferred = last.bytesTransferred - first.bytesTransferred;
    return transferred / elapsed;
  }

  String get speedDisplay {
    final speed = currentSpeed;
    if (speed <= 0) return '---';

    if (speed >= 1024 * 1024) {
      return '${(speed / (1024 * 1024)).toStringAsFixed(1)} MB/s';
    } else if (speed >= 1024) {
      return '${(speed / 1024).toStringAsFixed(1)} KB/s';
    }
    return '${speed.toStringAsFixed(0)} B/s';
  }

  int get etaSeconds {
    final speed = currentSpeed;
    if (speed <= 0) return 0;

    final remaining = max(0, totalBytes - bytesTransferred);
    return (remaining / speed).ceil();
  }

  String get etaDisplay {
    final secs = etaSeconds;
    if (secs <= 0) return '---';

    final minutes = secs ~/ 60;
    final seconds = secs % 60;
    return '${minutes}m ${seconds}s';
  }

  String get bytesDisplay {
    if (totalBytes <= 0) return '---';

    String formatBytes(int bytes) {
      if (bytes >= 1024 * 1024 * 1024) {
        return '${(bytes / (1024 * 1024 * 1024)).toStringAsFixed(1)} GB';
      } else if (bytes >= 1024 * 1024) {
        return '${(bytes / (1024 * 1024)).toStringAsFixed(1)} MB';
      } else if (bytes >= 1024) {
        return '${(bytes / 1024).toStringAsFixed(1)} KB';
      }
      return '$bytes B';
    }

    return '${formatBytes(bytesTransferred)} / ${formatBytes(totalBytes)}';
  }

  String get phaseDisplay {
    switch (phase) {
      case TrackerPhase.compressing:
        return 'Compressing...';
      case TrackerPhase.uploading:
        return 'Uploading...';
      case TrackerPhase.processing:
        return 'Processing...';
    }
  }

  double get overallProgress {
    if (totalBytes <= 0) return 0.0;
    return (bytesTransferred / totalBytes).clamp(0.0, 1.0);
  }

  void reset() {
    _entries.clear();
    totalBytes = 0;
    bytesTransferred = 0;
    phase = TrackerPhase.compressing;
  }
}
