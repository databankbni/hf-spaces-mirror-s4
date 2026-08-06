import 'dart:io';
import 'dart:typed_data';
import 'package:video_compress/video_compress.dart';

class ThumbnailResult {
  final Uint8List? data;
  final String? filePath;
  final String? error;

  ThumbnailResult({this.data, this.filePath, this.error});

  bool get isSuccess => data != null || filePath != null;
}

class ThumbnailCompressor {
  static final ThumbnailCompressor _instance = ThumbnailCompressor._();
  factory ThumbnailCompressor() => _instance;
  ThumbnailCompressor._();

  static const int maxThumbnailBytes = 200 * 1024;
  static const int minWidth = 360;
  static const int minHeight = 640;

  Future<ThumbnailResult> generateThumbnail(String videoPath) async {
    try {
      final info = await VideoCompress.getMediaInfo(videoPath);
      final durationMs = info.duration ?? 0;

      final positionMs = durationMs >= 1500 ? 1500 : 500;

      final thumbnail = await VideoCompress.getFileThumbnail(
        videoPath,
        quality: 85,
        position: positionMs,
      );

      return compressThumbnail(thumbnail);
    } catch (e) {
      return ThumbnailResult(error: 'Thumbnail generation failed: $e');
    }
  }

  Future<ThumbnailResult> compressThumbnail(File thumbnail) async {
    try {
      Uint8List bytes = await thumbnail.readAsBytes();

      if (bytes.length <= maxThumbnailBytes) {
        return ThumbnailResult(data: bytes, filePath: thumbnail.path);
      }

      int quality = 80;
      int retries = 0;

      while (bytes.length > maxThumbnailBytes && retries < 5 && quality >= 20) {
      final compressed = await VideoCompress.getFileThumbnail(
        thumbnail.path,
        quality: quality,
        position: 0,
      );
      bytes = await compressed.readAsBytes();
        quality -= 15;
        retries++;
      }

      final tempDir = Directory.systemTemp;
      final outputPath =
          '${tempDir.path}/thumb_${DateTime.now().millisecondsSinceEpoch}.jpg';
      final outputFile = File(outputPath);
      await outputFile.writeAsBytes(bytes);

      return ThumbnailResult(data: bytes, filePath: outputFile.path);
    } catch (e) {
      return ThumbnailResult(
        filePath: thumbnail.path,
        error: 'Compression warning: $e',
      );
    }
  }
}
