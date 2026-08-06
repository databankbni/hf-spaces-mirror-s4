import 'dart:convert';
import 'package:shared_preferences/shared_preferences.dart';
import '../models/user_model.dart';
import '../models/video_model.dart';

/// Caches user profile and their videos locally for instant profile loading
class ProfileCacheService {
  static final ProfileCacheService _instance = ProfileCacheService._internal();
  factory ProfileCacheService() => _instance;
  ProfileCacheService._internal();

  static const String _profileKey = 'cached_own_profile';
  static const String _videosKey = 'cached_own_videos';

  SharedPreferences? _prefs;

  Future<void> init() async {
    _prefs ??= await SharedPreferences.getInstance();
  }

  Future<SharedPreferences> _getPrefs() async {
    _prefs ??= await SharedPreferences.getInstance();
    return _prefs!;
  }

  /// Save user profile
  Future<void> saveProfile(Map<String, dynamic> profileJson) async {
    final prefs = await _getPrefs();
    await prefs.setString(_profileKey, jsonEncode(profileJson));
  }

  /// Load cached profile
  UserModel? loadCachedProfile() {
    if (_prefs == null) return null;
    final raw = _prefs!.getString(_profileKey);
    if (raw == null) return null;
    try {
      return UserModel.fromJson(jsonDecode(raw) as Map<String, dynamic>);
    } catch (_) {
      return null;
    }
  }

  /// Save user's own videos
  Future<void> saveVideos(List<Map<String, dynamic>> videosJson) async {
    final prefs = await _getPrefs();
    await prefs.setString(_videosKey, jsonEncode(videosJson));
  }

  /// Load cached videos
  List<VideoModel> loadCachedVideos() {
    if (_prefs == null) return [];
    final raw = _prefs!.getString(_videosKey);
    if (raw == null) return [];
    try {
      final list = jsonDecode(raw) as List<dynamic>;
      return list
          .map((e) => VideoModel.fromJson(e as Map<String, dynamic>))
          .toList();
    } catch (_) {
      return [];
    }
  }

  /// Clear all cached profile data
  Future<void> clearCache() async {
    final prefs = await _getPrefs();
    await prefs.remove(_profileKey);
    await prefs.remove(_videosKey);
  }
}
