import 'dart:io';

class VideoValidationResult {
  final bool isValid;
  final String? errorMessage;
  final String? failedCriterion;
  final dynamic actualValue;

  VideoValidationResult({
    required this.isValid,
    this.errorMessage,
    this.failedCriterion,
    this.actualValue,
  });
}

class Validator {
  static const List<String> allowedFormats = [
    'mp4',
    'mov',
    'avi',
    'mkv',
    'webm',
    'm4v',
  ];

  static const int minDurationSeconds = 1;
  static const int maxDurationSeconds = 600;
  static const int minResolution = 360;
  static const int maxFileSizeBytes = 500 * 1024 * 1024;

  VideoValidationResult validateFile(
    String filePath, {
    double? durationSeconds,
    int? width,
    int? height,
  }) {
    final file = File(filePath);

    final formatResult = _validateFormat(filePath);
    if (!formatResult.isValid) return formatResult;

    if (!file.existsSync()) {
      return VideoValidationResult(
        isValid: false,
        errorMessage: 'File does not exist',
        failedCriterion: 'file_exists',
        actualValue: filePath,
      );
    }

    final sizeResult = _validateFileSize(file);
    if (!sizeResult.isValid) return sizeResult;

    if (durationSeconds != null) {
      final durationResult = _validateDuration(durationSeconds);
      if (!durationResult.isValid) return durationResult;
    }

    if (width != null && height != null) {
      final resolutionResult = _validateResolution(width, height);
      if (!resolutionResult.isValid) return resolutionResult;
    }

    return VideoValidationResult(isValid: true);
  }

  VideoValidationResult _validateFormat(String filePath) {
    final ext = filePath.split('.').last.toLowerCase();
    if (!allowedFormats.contains(ext)) {
      return VideoValidationResult(
        isValid: false,
        errorMessage:
            'Invalid format: $ext. Allowed: ${allowedFormats.join(", ")}',
        failedCriterion: 'format',
        actualValue: ext,
      );
    }
    return VideoValidationResult(isValid: true);
  }

  VideoValidationResult _validateFileSize(File file) {
    final size = file.lengthSync();
    if (size > maxFileSizeBytes) {
      return VideoValidationResult(
        isValid: false,
        errorMessage:
            'File too large: ${(size / (1024 * 1024)).toStringAsFixed(1)}MB (max: 500MB)',
        failedCriterion: 'file_size',
        actualValue: size,
      );
    }
    return VideoValidationResult(isValid: true);
  }

  VideoValidationResult _validateDuration(double seconds) {
    if (seconds < minDurationSeconds || seconds > maxDurationSeconds) {
      return VideoValidationResult(
        isValid: false,
        errorMessage:
            'Duration must be between ${minDurationSeconds}s and ${maxDurationSeconds}s (got ${seconds.toStringAsFixed(1)}s)',
        failedCriterion: 'duration',
        actualValue: seconds,
      );
    }
    return VideoValidationResult(isValid: true);
  }

  VideoValidationResult _validateResolution(int width, int height) {
    final minDim = width < height ? width : height;
    if (minDim < minResolution) {
      return VideoValidationResult(
        isValid: false,
        errorMessage:
            'Minimum resolution is ${minResolution}p (got ${width}x$height)',
        failedCriterion: 'resolution',
        actualValue: {'width': width, 'height': height},
      );
    }
    return VideoValidationResult(isValid: true);
  }
}
