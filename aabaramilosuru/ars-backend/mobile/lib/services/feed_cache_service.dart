import 'dart:convert';
import 'package:shared_preferences/shared_preferences.dart';
import '../models/video_model.dart';

/// Persists for-you feed metadata to SharedPreferences.
/// Enables instant offline feed display on app restart.
class FeedCacheService {
  static final FeedCacheService _instance = FeedCacheService._internal();
  factory FeedCacheService() => _instance;
  FeedCacheService._internal();

  static const _key = 'cached_for_you_feed';
  static const _maxVideos = 20;

  /// Cached future so the first call starts loading and all subsequent
  /// calls (e.g. from _bootFeed) return the already-in-flight future.
  Future<List<VideoModel>>? _lazyLoadFuture;

  /// Save up to 20 videos to disk.
  Future<void> saveFeed(List<VideoModel> videos) async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final list = videos.take(_maxVideos).map((v) => v.toJson()).toList();
      await prefs.setString(_key, jsonEncode(list));
      // Invalidate cached future so next loadFeed() reads fresh data
      _lazyLoadFuture = null;
    } catch (_) {}
  }

  /// Load cached feed. Returns empty list if nothing cached.
  /// First call starts loading; subsequent calls return the same future.
  Future<List<VideoModel>> loadFeed() {
    _lazyLoadFuture ??= _loadFeedInternal();
    return _lazyLoadFuture!;
  }

  Future<List<VideoModel>> _loadFeedInternal() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final raw = prefs.getString(_key);
      if (raw == null) return [];
      final list = jsonDecode(raw) as List<dynamic>;
      return list
          .map((e) => VideoModel.fromJson(e as Map<String, dynamic>))
          .toList();
    } catch (_) {
      return [];
    }
  }

  Future<void> clear() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_key);
    _lazyLoadFuture = null;
  }
}
