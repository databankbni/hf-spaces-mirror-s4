// ─── Camera Enums ─────────────────────────────────────────────────────────────

enum BottomTab { camera, templates }

/// Top mode selector: Photo, 15s video, 60s video, 3m video
enum TopMode { photo, s15, s60, s180 }

enum CameraFlashMode { off, on, auto }

// ─── TopMode Extensions ───────────────────────────────────────────────────────

extension TopModeExt on TopMode {
  String get label {
    switch (this) {
      case TopMode.photo:
        return 'Photo';
      case TopMode.s15:
        return '15s';
      case TopMode.s60:
        return '60s';
      case TopMode.s180:
        return '3m';
    }
  }

  bool get isVideo => this != TopMode.photo;

  int get maxSeconds {
    switch (this) {
      case TopMode.photo:
        return 0;
      case TopMode.s15:
        return 15;
      case TopMode.s60:
        return 60;
      case TopMode.s180:
        return 180;
    }
  }
}
