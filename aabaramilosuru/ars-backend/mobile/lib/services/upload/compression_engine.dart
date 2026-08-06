import 'dart:io';
import 'package:video_compress/video_compress.dart';
import 'network_monitor.dart';

enum TargetResolution { p480, p540, p720 }

class CompressionResult {
  final File file;
  final int originalSize;
  final int compressedSize;
  final TargetResolution targetResolution;

  CompressionResult({
    required this.file,
    required this.originalSize,
    required this.compressedSize,
    required this.targetResolution,
  });

  bool get wasCompressed => compressedSize < originalSize;
}

class CompressionEngine {
  static final CompressionEngine _instance = CompressionEngine._();
  factory CompressionEngine() => _instance;
  CompressionEngine._();

  TargetResolution _lockedResolution = TargetResolution.p720;
  bool _isLocked = false;
  bool _isCompressing = false;

  bool get isCompressing => _isCompressing;
  bool get isResolutionLocked => _isLocked;
  TargetResolution get lockedResolution => _lockedResolution;

  TargetResolution selectQuality(NetworkType networkType, Duration duration) {
    if (_isLocked) return _lockedResolution;

    TargetResolution resolution;
    if (networkType == NetworkType.wifi) {
      resolution = duration.inSeconds <= 60
          ? TargetResolution.p720
          : TargetResolution.p540;
    } else {
      resolution = TargetResolution.p480;
    }

    _lockedResolution = resolution;
    _isLocked = true;
    return resolution;
  }

  VideoQuality _toVideoQuality(TargetResolution res) {
    switch (res) {
      case TargetResolution.p720:
        return VideoQuality.Res1280x720Quality;
      case TargetResolution.p540:
        return VideoQuality.MediumQuality;
      case TargetResolution.p480:
        return VideoQuality.LowQuality;
    }
  }

  int _targetWidth(TargetResolution res) {
    switch (res) {
      case TargetResolution.p720:
        return 1280;
      case TargetResolution.p540:
        return 960;
      case TargetResolution.p480:
        return 854;
    }
  }

  Future<CompressionResult> compress(
    File sourceFile, {
    int? sourceWidth,
    int? sourceHeight,
  }) async {
    _isCompressing = true;

    try {
      final originalSize = await sourceFile.length();

      final targetRes = _lockedResolution;
      final targetWidth = _targetWidth(targetRes);

      if (sourceWidth != null && sourceWidth <= targetWidth) {
        final normalizedResult = await VideoCompress.compressVideo(
          sourceFile.path,
          quality: VideoQuality.MediumQuality,
          includeAudio: true,
          deleteOrigin: false,
        );

        final output = normalizedResult?.file ?? sourceFile;
        final outputSize = await output.length();

        _isCompressing = false;
        return CompressionResult(
          file: outputSize < originalSize ? output : sourceFile,
          originalSize: originalSize,
          compressedSize: outputSize < originalSize ? outputSize : originalSize,
          targetResolution: targetRes,
        );
      }

      final result = await VideoCompress.compressVideo(
        sourceFile.path,
        quality: _toVideoQuality(targetRes),
        includeAudio: true,
        deleteOrigin: false,
      );

      final output = result?.file ?? sourceFile;
      final outputSize = await output.length();

      _isCompressing = false;
      return CompressionResult(
        file: outputSize < originalSize ? output : sourceFile,
        originalSize: originalSize,
        compressedSize: outputSize < originalSize ? outputSize : originalSize,
        targetResolution: targetRes,
      );
    } catch (e) {
      _isCompressing = false;
      final size = await sourceFile.length();
      return CompressionResult(
        file: sourceFile,
        originalSize: size,
        compressedSize: size,
        targetResolution: _lockedResolution,
      );
    }
  }

  void reset() {
    _isLocked = false;
    _isCompressing = false;
  }
}
