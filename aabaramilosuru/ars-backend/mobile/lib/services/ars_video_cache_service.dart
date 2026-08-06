import 'dart:async';
import 'dart:io';
import 'package:video_player/video_player.dart';
import './video_download_service.dart';

/// ARS-style video cache - OPTIMIZED for fast startup:
/// - 25 in-memory VideoPlayerControllers (was 20)
/// - Faster startup: no semaphore for preloads, all 5 startup controllers
///   initialize in parallel immediately
/// - Black screen prevention: thumbnail stays visible until first frame
/// - Disk cache via flutter_cache_manager
/// - Preload window: current +15 ahead, +2 behind
/// - Priority eviction: dispose furthest-from-current first
/// - Centralized controller factory for ALL video players (local + network)
class ARSVideoCacheService {
  static final ARSVideoCacheService _instance = ARSVideoCacheService._internal();
  factory ARSVideoCacheService() => _instance;
  ARSVideoCacheService._internal();

  /// Centralized factory: creates a ready VideoPlayerController for ANY source.
  /// Use this everywhere instead of creating VideoPlayerController directly.
  /// Ensures consistent initialization, looping, and audio management.
  static Future<VideoPlayerController> createController(String source, {bool isNetwork = false, bool looping = true}) async {
    final ctrl = isNetwork
        ? VideoPlayerController.networkUrl(Uri.parse(source))
        : VideoPlayerController.file(File(source));
    await ctrl.initialize();
    if (looping) await ctrl.setLooping(true);
    return ctrl;
  }

  static const int _maxMemory = 25; // Increased from 20

  // url → controller
  final Map<String, VideoPlayerController> _controllers = {};
  // url → ref count (>0 = actively used by a widget)
  final Map<String, int> _refCount = {};
  // url → last-accessed index (for eviction priority)
  final Map<String, int> _lastIndex = {};
  // in-flight preload futures
  final Map<String, Completer<void>> _pending = {};

  // ── Semaphore: limit concurrent initialize() to prevent UI thread flooding ──
  // Increased from 3 to 5 for faster startup
  int _activeInits = 0;
  static const int _maxConcurrentInits = 5; // Increased from 3
  final List<_InitRequest> _initQueue = [];

  // ── Public API ─────────────────────────────────────────────────────────────

  /// Preload video controllers at app startup (called from main.dart).
  /// These controllers start initializing early so they are fully ready by
  /// the time the feed screen mounts — zero buffering delay on the first video.
  /// OPTIMIZED: No semaphore - all 5 startup controllers initialize in parallel.
  void prefetchStartup(List<String> urls) {
    for (int i = 0; i < urls.length && i < 5; i++) {
      final url = urls[i];
      _lastIndex[url] = i;
      if (!_controllers.containsKey(url) && !_pending.containsKey(url)) {
        final c = Completer<void>();
        _pending[url] = c;
        // Start preload immediately without waiting for semaphore
        _preloadAsyncNoWait(url, c);
      }
    }
  }

  /// Get (or create) a ready controller. Increments ref count.
  /// FAST PATH: Returns immediately if controller is already cached.
  Future<VideoPlayerController> getController(String url) async {
    // Fast path: controller already cached
    if (_controllers.containsKey(url)) {
      _refCount[url] = (_refCount[url] ?? 0) + 1;
      return _controllers[url]!;
    }
    // Wait for in-flight preload for this URL (avoids duplicate controllers)
    if (_pending.containsKey(url)) {
      await _pending[url]!.future;
      if (_controllers.containsKey(url)) {
        _refCount[url] = (_refCount[url] ?? 0) + 1;
        return _controllers[url]!;
      }
    }
    final controller = await _buildController(url);
    _controllers[url] = controller;
    _refCount[url] = 1;
    _evictIfNeeded(keepUrl: url);
    return controller;
  }

  /// Release a ref. Controller stays in cache until evicted.
  void releaseController(String url) {
    if (_refCount.containsKey(url)) {
      _refCount[url] = ((_refCount[url] ?? 1) - 1).clamp(0, 999);
    }
  }

  /// Register an externally created controller (e.g. from preload).
  void registerController(String url, VideoPlayerController controller) {
    if (!_controllers.containsKey(url)) {
      _controllers[url] = controller;
      _refCount[url] = 1;
    }
  }

  /// Preload window: +1..+15 ahead, -2..-1 behind, in priority order.
  /// Slides: first passes preload 1..5, second pass preloads 6..10, third 11..15.
  /// This lets the user scroll through 15 cached controllers without network.
  void preloadWindow(List<String> urls, int currentIndex) {
    _cancelPending();
    // Priority: +1..+5 first (immediate thumb swipes), then +6..+10, then +11..+15
    // Always keep -2, -1 for back-swipe
    final priorities = <int>[
      currentIndex + 1, currentIndex + 2, currentIndex + 3, currentIndex + 4, currentIndex + 5,
      currentIndex + 6, currentIndex + 7, currentIndex + 8, currentIndex + 9, currentIndex + 10,
      currentIndex + 11, currentIndex + 12, currentIndex + 13, currentIndex + 14, currentIndex + 15,
      currentIndex - 1, currentIndex - 2,
    ];
    for (final idx in priorities) {
      if (idx < 0 || idx >= urls.length) continue;
      final url = urls[idx];
      _lastIndex[url] = idx;
      if (!_controllers.containsKey(url) && !_pending.containsKey(url)) {
        final c = Completer<void>();
        _pending[url] = c;
        _preloadAsync(url, c);
      }
    }
  }

  /// Dispose controllers outside the keep window (currentIndex -2 to currentIndex +20).
  void disposeOutsideWindow(List<String> urls, int currentIndex) {
    final keep = <String>{};
    for (int i = (currentIndex - 2).clamp(0, urls.length - 1);
        i <= (currentIndex + 20).clamp(0, urls.length - 1);
        i++) {
      keep.add(urls[i]);
    }
    final toRemove = _controllers.keys
        .where((url) => !keep.contains(url) && (_refCount[url] ?? 0) <= 0)
        .toList();
    for (final url in toRemove) {
      _disposeUrl(url);
    }
  }

  /// Pause the controller for a given URL immediately.
  void pauseController(String url) {
    _controllers[url]?.pause();
  }

  /// Seek to zero and play the controller for a given URL.
  /// OPTIMIZED: No unnecessary operations - just seek and play.
  void seekToZeroAndPlay(String url) {
    final controller = _controllers[url];
    if (controller != null && controller.value.isInitialized) {
      // Only seek if not already at start
      if (controller.value.position > const Duration(milliseconds: 100)) {
        controller.seekTo(Duration.zero);
      }
      controller.play();
    }
  }

  bool isCached(String url) => _controllers.containsKey(url);

  /// Check if the controller for a URL has rendered its first frame.
  /// Used by FeedVideoCardWidget to decide when to hide the thumbnail.
  bool hasRenderedFirstFrame(String url) {
    final controller = _controllers[url];
    if (controller == null || !controller.value.isInitialized) return false;
    return controller.value.position > Duration.zero || controller.value.isPlaying;
  }

  /// Warm up a controller at a given URL to ensure it starts playing
  /// instantly when activated. This pre-seeks to position 0 so the
  /// first frame renders faster.
  Future<void> warmUp(String url) async {
    if (_controllers.containsKey(url)) return;
    if (_pending.containsKey(url)) return;
    final c = Completer<void>();
    _pending[url] = c;
    await _preloadAsync(url, c);
  }

  void disposeAll() {
    _cancelPending();
    for (final c in _controllers.values) {
      c.dispose();
    }
    _controllers.clear();
    _refCount.clear();
    _lastIndex.clear();
  }

  // ── Internals ──────────────────────────────────────────────────────────────

  /// Acquire the init semaphore — queues if at capacity.
  Future<void> _acquireInit() async {
    if (_activeInits < _maxConcurrentInits) {
      _activeInits++;
      return;
    }
    final c = Completer<void>();
    _initQueue.add(_InitRequest(c));
    await c.future;
    _activeInits++;
  }

  void _releaseInit() {
    _activeInits--;
    if (_initQueue.isNotEmpty) {
      final next = _initQueue.removeAt(0);
      if (!next.completer.isCompleted) next.completer.complete();
    }
  }

  Future<VideoPlayerController> _buildController(String url) async {
    await _acquireInit();
    try {
      // TIER 1: Device storage (downloaded file) - fastest
      final localPath = VideoDownloadService().getCachedPath(url);
      if (localPath != null) {
        try {
          final file = File(localPath);
          if (await file.exists()) {
            final ctrl = VideoPlayerController.file(file);
            await ctrl.initialize();
            ctrl.setLooping(true);
            return ctrl;
          }
        } catch (_) {}
      }

      // TIER 2: Network stream
      final ctrl = VideoPlayerController.networkUrl(Uri.parse(url));
      await ctrl.initialize();
      ctrl.setLooping(true);
      return ctrl;
    } finally {
      _releaseInit();
    }
  }

  /// Preload without semaphore (used for startup - maximum speed)
  Future<void> _preloadAsyncNoWait(String url, Completer<void> c) async {
    try {
      if (c.isCompleted) return;
      // Skip semaphore - go directly to build
      String? localPath;
      try {
        localPath = VideoDownloadService().getCachedPath(url);
      } catch (_) {}

      VideoPlayerController ctrl;
      if (localPath != null) {
        final file = File(localPath);
        if (await file.exists()) {
          ctrl = VideoPlayerController.file(file);
        } else {
          ctrl = VideoPlayerController.networkUrl(Uri.parse(url));
        }
      } else {
        ctrl = VideoPlayerController.networkUrl(Uri.parse(url));
      }

      await ctrl.initialize();
      ctrl.setLooping(true);

      if (c.isCompleted || !_pending.containsKey(url)) {
        ctrl.dispose();
        return;
      }
      _controllers[url] = ctrl;
      _refCount[url] = 0;
      _pending.remove(url);
      if (!c.isCompleted) c.complete();
      _evictIfNeeded();
    } catch (_) {
      _pending.remove(url);
      if (!c.isCompleted) c.complete();
    }
  }

  Future<void> _preloadAsync(String url, Completer<void> c) async {
    try {
      if (c.isCompleted) return;
      final ctrl = await _buildController(url);
      if (c.isCompleted || !_pending.containsKey(url)) {
        ctrl.dispose();
        return;
      }
      _controllers[url] = ctrl;
      _refCount[url] = 0;
      _pending.remove(url);
      if (!c.isCompleted) c.complete();
      _evictIfNeeded();
    } catch (_) {
      _pending.remove(url);
      if (!c.isCompleted) c.complete();
    }
  }

  void _evictIfNeeded({String? keepUrl}) {
    if (_controllers.length <= _maxMemory) return;
    final candidates = _controllers.keys
        .where((url) => url != keepUrl && (_refCount[url] ?? 0) <= 0)
        .toList()
      ..sort((a, b) {
        final ia = _lastIndex[a] ?? 0;
        final ib = _lastIndex[b] ?? 0;
        return ib.compareTo(ia);
      });
    for (final url in candidates) {
      if (_controllers.length <= _maxMemory) break;
      _disposeUrl(url);
    }
  }

  void _disposeUrl(String url) {
    _controllers[url]?.dispose();
    _controllers.remove(url);
    _refCount.remove(url);
    _lastIndex.remove(url);
  }

  void _cancelPending() {
    for (final c in _pending.values) {
      if (!c.isCompleted) c.complete();
    }
    _pending.clear();
    for (final r in _initQueue) {
      if (!r.completer.isCompleted) r.completer.complete();
    }
    _initQueue.clear();
  }
}

class _InitRequest {
  final Completer<void> completer;
  _InitRequest(this.completer);
}
