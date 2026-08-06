import 'dart:io';
import 'dart:async';
import 'package:dio/dio.dart';
import 'package:path_provider/path_provider.dart';

/// ARS-style video download service.
/// Downloads videos TO THE DEVICE so they play instantly offline.
///
/// Architecture:
/// - Videos are downloaded to [getApplicationDocumentsDirectory]/videos/
/// - First visit: streams from network, downloads in background
/// - Return visit: plays from device storage instantly (even without internet)
///
/// Limits:
/// - Max 50 video files on disk
/// - Max 200MB of video storage
class VideoDownloadService {
  static final VideoDownloadService _instance = VideoDownloadService._internal();
  factory VideoDownloadService() => _instance;
  VideoDownloadService._internal();

  final Dio _dio = Dio();
  final Map<String, String> _cachedPaths = {}; // url → local file path
  final Set<String> _downloading = {};
  Timer? _cleanupDebounce;

  static const int _maxFiles = 50;
  static const int _maxStorageBytes = 200 * 1024 * 1024; // 200 MB

  String _dirPath = '';

  /// Initialize the download directory.
  Future<void> init() async {
    final dir = await getApplicationDocumentsDirectory();
    _dirPath = '${dir.path}/videos';
    final videoDir = Directory(_dirPath);
    if (!await videoDir.exists()) {
      await videoDir.create(recursive: true);
    }
  }

  /// Get local file path if already downloaded, null otherwise.
  /// Returns null if init() hasn't completed yet (safe — caller falls back to network).
  String? getCachedPath(String url) {
    if (_dirPath.isEmpty) return null;
    return _cachedPaths[url];
  }

  bool isDownloaded(String url) => _cachedPaths.containsKey(url);

  /// Preload up to [count] videos to device storage in background.
  /// Skips already-downloaded, in-flight, or HLS URLs.
  void preloadVideos(List<String> urls, {int count = 20}) {
    final toDownload = urls
        .where((url) => !_isHls(url) && !_cachedPaths.containsKey(url) && !_downloading.contains(url))
        .take(count)
        .toList();

    for (final url in toDownload) {
      _downloadVideo(url); // fire and forget
    }
  }

  /// Download a single video. Returns the local file path on success, null on failure.
  /// Returns null immediately for HLS URLs (m3u8 playlists can't be saved as mp4).
  Future<String?> downloadVideo(String url) async {
    if (_isHls(url)) return null;
    if (_cachedPaths.containsKey(url)) return _cachedPaths[url];
    return _downloadVideo(url);
  }

  /// Returns true if the URL is an HLS manifest (cannot be downloaded as a flat file).
  bool _isHls(String url) {
    final lower = url.toLowerCase();
    return lower.contains('.m3u8') ||
        lower.contains('/hls/') ||
        lower.contains('/playlist') ||
        lower.endsWith('/playlist');
  }

  Future<String?> _downloadVideo(String url) async {
    if (_downloading.contains(url)) return null;
    _downloading.add(url);

    try {
      final fileName = _fileNameFromUrl(url);
      final filePath = '$_dirPath/$fileName';
      final file = File(filePath);

      // Check if already on disk (e.g. from a previous session)
      if (await file.exists()) {
        _cachedPaths[url] = filePath;
        return filePath;
      }

      await _dio.download(url, filePath);
      _cachedPaths[url] = filePath;
      _scheduleCleanup();
      return filePath;
    } catch (_) {
      // Silent fail — will stream from network instead
      return null;
    } finally {
      _downloading.remove(url);
    }
  }

  /// Delete all cached video files.
  Future<void> clearAll() async {
    final dir = Directory(_dirPath);
    if (await dir.exists()) {
      await dir.delete(recursive: true);
      await dir.create(recursive: true);
    }
    _cachedPaths.clear();
  }

  // ── Storage Limits ─────────────────────────────────────────────────────────

  void _scheduleCleanup() {
    _cleanupDebounce?.cancel();
    _cleanupDebounce = Timer(const Duration(seconds: 5), _runCleanup);
  }

  Future<void> _runCleanup() async {
    try {
      final dir = Directory(_dirPath);
      if (!await dir.exists()) return;

      final files = <FileSystemEntity>[];
      await for (final entry in dir.list()) {
        if (entry is File && entry.path.endsWith('.mp4')) {
          files.add(entry);
        }
      }

      // Sort by last modified (oldest first)
      files.sort((a, b) {
        final aStat = a.statSync();
        final bStat = b.statSync();
        return aStat.modified.compareTo(bStat.modified);
      });

      bool needsCleanup = false;

      // Check file count limit
      if (files.length > _maxFiles) {
        needsCleanup = true;
      }

      // Check storage size limit
      if (!needsCleanup) {
        int totalSize = 0;
        for (final file in files) {
          totalSize += file.statSync().size;
        }
        if (totalSize > _maxStorageBytes) {
          needsCleanup = true;
        }
      }

      if (!needsCleanup) return;

      // Delete oldest files until under limits
      int count = files.length;
      for (final entry in files) {
        if (count <= _maxFiles) {
          // Check size again
          int totalSize = 0;
          for (final f in await dir.list().toList()) {
            if (f is File && f.path.endsWith('.mp4')) {
              totalSize += f.statSync().size;
            }
          }
          if (totalSize <= _maxStorageBytes) break;
        }

        final file = File(entry.path);
        await file.delete();
        count--;

        // Remove from cache map if present
        _cachedPaths.removeWhere((_, path) => path == entry.path);
      }
    } catch (_) {}
  }

  // ── Helpers ────────────────────────────────────────────────────────────────

  /// Generate a deterministic filename from a URL using its path segments
  /// and a hex hash prefix to avoid collisions between different URLs.
  String _fileNameFromUrl(String url) {
    try {
      final uri = Uri.parse(url);
      final segments = uri.pathSegments;
      final lastSegment = segments.isNotEmpty ? segments.last : 'video';
      // Strip any existing extension
      final name = lastSegment.contains('.')
          ? lastSegment.split('.').first
          : lastSegment;
      final hash = url.hashCode.toRadixString(16).padLeft(8, '0');
      return '${hash}_${name.isNotEmpty ? name : 'video'}.mp4';
    } catch (_) {
      // Fallback: use full hash for malformed URLs
      return '${url.hashCode.toRadixString(16)}.mp4';
    }
  }
}
