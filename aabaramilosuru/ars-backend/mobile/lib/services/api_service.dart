import 'package:dio/dio.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../config/app_config.dart';
import '../models/comment_model.dart';
import '../models/notification_model.dart';
import '../models/user_model.dart';
import '../models/video_model.dart';
import './api/auth_api.dart';
import './api/coins_api.dart';
import './api/content_api.dart';
import './api/user_api.dart';
import './api/video_api.dart';
import './api/reward_api.dart';

/// Callback type for forced logout when session expires.
/// AuthService sets this to handle navigation to login screen.
typedef SessionExpiredCallback = void Function(String message);

class ApiService {
  static ApiService? _instance;
  static ApiService get instance => _instance ??= ApiService._();
  ApiService._();

  /// Set by AuthService.init() so the interceptor can trigger logout.
  /// AuthService assigns this during initialization to redirect to login.
  static SessionExpiredCallback? onSessionExpired;

  /// Allows the AppShell/main.dart to register a handler that navigates
  /// the user to the login screen when both tokens expire.
  static void setSessionExpiredHandler(SessionExpiredCallback handler) {
    onSessionExpired = handler;
  }

  // Load from env.json via AppConfig
  static String get _baseUrl => AppConfig.instance.apiBaseUrl;

  static const String _tokenKey = 'auth_token';
  static const String _refreshTokenKey = 'refresh_token';

  late final Dio _dio = Dio(
    BaseOptions(
      baseUrl: _baseUrl,
      connectTimeout: const Duration(seconds: 4),
      receiveTimeout: const Duration(seconds: 8),
      sendTimeout: const Duration(seconds: 8),
      headers: {'Content-Type': 'application/json'},
    ),
  )..interceptors.add(_AuthInterceptor(this));

  String? _token;
  String? _refreshToken;

  String? get token => _token;
  bool get isAuthenticated => _token != null && _token!.isNotEmpty;

  /// Expose Dio instance for direct API calls (e.g., OTP endpoints)
  Dio get dio => _dio;

  // ─── Feed prefetch ───────────────────────────────────────────────────────
  /// Cached feed data from prefetchFeed() — used by FeedScreen to show
  /// videos instantly without waiting for a network call.
  /// Cleared after the FeedScreen consumes it so subsequent visits use fresh data.
  List<Map<String, dynamic>>? cachedFeedData;

  /// Prefetch the first page of the For You feed during app startup.
  /// Called in parallel with AuthService.initialize() and AppConfig.load().
  /// Uses aggressive timeout (2s connect, 4s receive) so it fails fast
  /// and never blocks the feed from showing branded loading state.
  /// Silently fails if the network isn't available — feed screen handles that.
  Future<void> prefetchFeed() async {
    try {
      final response = await _dio.get(
        '/feed/for-you',
        queryParameters: {'limit': 5, 'page': 1},
        options: Options(
          connectTimeout: const Duration(seconds: 2),
          receiveTimeout: const Duration(seconds: 4),
        ),
      );
      final body = response.data as Map<String, dynamic>;
      final rawData = body['data'];
      List<dynamic> list;
      if (rawData is List) {
        list = rawData;
      } else if (rawData is Map<String, dynamic>) {
        list = (rawData['videos'] as List<dynamic>?) ?? [];
      } else {
        list = (body['videos'] as List<dynamic>?) ?? [];
      }
      if (list.isNotEmpty) {
        cachedFeedData = list.cast<Map<String, dynamic>>();
      }
    } catch (_) {
      // Silently fail — feed screen will fetch normally
    }
  }

  // ─── Sub-API accessors ────────────────────────────────────────────────────
  late final AuthApi _auth = AuthApi(_dio);
  late final UserApi _user = UserApi(_dio);
  late final VideoApi _video = VideoApi(_dio);
  late final ContentApi _content = ContentApi(_dio);
  late final CoinsApi _coins = CoinsApi(_dio);
  late final RewardApi _reward = RewardApi(_dio);

  // ─── Token Management ──────────────────────────────────────────────────────

  Future<void> loadTokens() async {
    final prefs = await SharedPreferences.getInstance();
    _token = prefs.getString(_tokenKey);
    _refreshToken = prefs.getString(_refreshTokenKey);
  }

  Future<void> saveTokens(String token, String? refreshToken) async {
    _token = token;
    _refreshToken = refreshToken;
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_tokenKey, token);
    if (refreshToken != null) {
      await prefs.setString(_refreshTokenKey, refreshToken);
    }
  }

  Future<void> clearTokens() async {
    _token = null;
    _refreshToken = null;
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_tokenKey);
    await prefs.remove(_refreshTokenKey);
  }

  // ─── Auth ──────────────────────────────────────────────────────────────────
  Future<Map<String, dynamic>> register({
    required String email,
    required String password,
    required String username,
    String? displayName,
  }) => _auth.register(
    email: email,
    password: password,
    username: username,
    displayName: displayName,
  );

  Future<Map<String, dynamic>> login({
    required String email,
    required String password,
  }) => _auth.login(email: email, password: password);

  Future<void> refreshToken() async {
    final refresh = _refreshToken;
    if (refresh == null || refresh.isEmpty) {
      throw Exception('No refresh token available');
    }

    final data = await _auth.refreshToken(refreshToken: refresh);
    final token = data['token'] as String? ?? data['access_token'] as String?;
    final newRefreshToken =
        data['refreshToken'] as String? ?? data['refresh_token'] as String?;

    if (token == null || token.isEmpty) {
      throw Exception('No token in refresh response');
    }

    await saveTokens(token, newRefreshToken ?? refresh);
  }

  Future<void> logout() async {
    await _auth.logout();
    await clearTokens();
  }

  Future<UserModel> getMe() => _auth.getMe();
  Future<void> forgotPassword(String email) => _auth.forgotPassword(email);
  Future<void> resetPassword({
    required String token,
    required String newPassword,
  }) => _auth.resetPassword(token: token, newPassword: newPassword);
  Future<bool> checkUsername(String username) => _auth.checkUsername(username);
  Future<Map<String, dynamic>> setupUsername(String username) =>
      _auth.setupUsername(username);
  Future<Map<String, dynamic>> googleAuth(String idToken) =>
      _auth.googleAuth(idToken);

  // ─── OTP ────────────────────────────────────────────────────────────────
  Future<Map<String, dynamic>> sendOtp({
    required String email,
    String? displayName,
  }) => _auth.sendOtp(email: email, displayName: displayName);

  Future<Map<String, dynamic>> verifyOtp({
    required String email,
    required String otp,
  }) => _auth.verifyOtp(email: email, otp: otp);

  // ─── Users ─────────────────────────────────────────────────────────────────
  Future<Map<String, dynamic>> getUsers({
    int page = 1,
    int limit = 20,
    String? search,
  }) => _user.getUsers(page: page, limit: limit, search: search);
  Future<UserModel> getUserById(String userId) => _user.getUserById(userId);
  Future<UserModel> updateProfile(Map<String, dynamic> data) =>
      _user.updateProfile(data);
  Future<UserModel> updateProfileWithImage({
    required Map<String, dynamic> fields,
    String? imagePath,
  }) => _user.updateProfileWithImage(fields: fields, imagePath: imagePath);
  Future<Map<String, dynamic>> updateAvatar(String avatarUrl) =>
      _user.updateAvatar(avatarUrl);
  Future<Map<String, dynamic>> updateCover(String coverUrl) =>
      _user.updateCover(coverUrl);
  Future<List<VideoModel>> getUserVideosById(
    String userId, {
    int page = 1,
    int limit = 20,
  }) => _user.getUserVideosById(userId, page: page, limit: limit);
  Future<List<VideoModel>> getUserLikedVideos(
    String userId, {
    int page = 1,
    int limit = 20,
  }) => _user.getUserLikedVideos(userId, page: page, limit: limit);
  Future<List<VideoModel>> getUserSavedVideos(
    String userId, {
    int page = 1,
    int limit = 20,
  }) => _user.getUserSavedVideos(userId, page: page, limit: limit);
  Future<List<UserModel>> getFollowers(String userId, {int page = 1}) =>
      _user.getFollowers(userId, page: page);
  Future<List<UserModel>> getFollowing(String userId, {int page = 1}) =>
      _user.getFollowing(userId, page: page);
  Future<List<UserModel>> searchUsers(String query, {int page = 1}) =>
      _user.searchUsers(query, page: page);
  Future<List<UserModel>> getSuggestedUsers() => _user.getSuggestedUsers();
  Future<Map<String, dynamic>> blockUser(String userId) =>
      _user.blockUser(userId);
  Future<Map<String, dynamic>> unblockUser(String userId) =>
      _user.unblockUser(userId);
  Future<List<UserModel>> getBlockedUsers() => _user.getBlockedUsers();
  Future<void> reportUser(
    String userId, {
    required String reason,
    String? description,
  }) => _user.reportUser(userId, reason: reason, description: description);
  Future<Map<String, dynamic>> followUser(String userId) =>
      _user.followUser(userId);
  Future<Map<String, dynamic>> unfollowUser(String userId) =>
      _user.unfollowUser(userId);
  Future<Map<String, dynamic>> getFollowingStatus(String userId) =>
      _user.getFollowingStatus(userId);
  Future<List<VideoModel>> getUserVideos(String username, {int page = 1}) =>
      _user.getUserVideos(username, page: page);

  // ─── Videos ────────────────────────────────────────────────────────────────
  Future<List<VideoModel>> getVideos({
    int page = 1,
    int limit = 10,
    String? type,
  }) => _video.getVideos(page: page, limit: limit, type: type);
  Future<Map<String, dynamic>> uploadVideo({
    required String filePath,
    required String description,
    String? soundId,
    String? thumbnailPath,
    String privacy = 'public',
    bool allowComments = true,
    void Function(int, int)? onProgress,
  }) => _video.uploadVideo(
    filePath: filePath,
    description: description,
    soundId: soundId,
    thumbnailPath: thumbnailPath,
    privacy: privacy,
    allowComments: allowComments,
    onProgress: onProgress,
  );
  Future<VideoModel> getVideo(String id) => _video.getVideo(id);
  Future<Map<String, dynamic>> updateVideo(
    String videoId, {
    String? title,
    String? description,
    bool? allowComments,
    bool? allowDuet,
  }) => _video.updateVideo(
    videoId,
    title: title,
    description: description,
    allowComments: allowComments,
    allowDuet: allowDuet,
  );
  Future<void> deleteVideo(String id) => _video.deleteVideo(id);
  Future<List<VideoModel>> getTrendingVideos() => _video.getTrendingVideos();
  Future<List<VideoModel>> getVideosByHashtag(String tag, {int page = 1}) =>
      _video.getVideosByHashtag(tag, page: page);
  Future<List<VideoModel>> getVideosBySound(String soundId, {int page = 1}) =>
      _video.getVideosBySound(soundId, page: page);
  Future<List<VideoModel>> getNearbyVideos({
    required double lat,
    required double lng,
    double radius = 10,
  }) => _video.getNearbyVideos(lat: lat, lng: lng, radius: radius);
  Future<void> reportVideo(
    String videoId, {
    required String reason,
    String? description,
  }) => _video.reportVideo(videoId, reason: reason, description: description);
  Future<Map<String, dynamic>> getUploadUrl({
    required String fileName,
    required String fileType,
    required String folder,
  }) => _video.getUploadUrl(
    fileName: fileName,
    fileType: fileType,
    folder: folder,
  );
  Future<Map<String, dynamic>> likeVideo(String id) => _video.likeVideo(id);
  Future<Map<String, dynamic>> unlikeVideo(String id) => _video.unlikeVideo(id);
  Future<bool> getVideoLikeStatus(String id) => _video.getVideoLikeStatus(id);
  Future<Map<String, dynamic>> saveVideo(String id) => _video.saveVideo(id);
  Future<Map<String, dynamic>> unsaveVideo(String id) => _video.unsaveVideo(id);
  Future<bool> getVideoSaveStatus(String id) => _video.getVideoSaveStatus(id);
  Future<Map<String, dynamic>> shareVideo(String id) => _video.shareVideo(id);
  Future<void> recordVideoView(String id) => _video.recordVideoView(id);
  Future<List<VideoModel>> getWatchHistory({int page = 1}) =>
      _video.getWatchHistory(page: page);
  Future<List<CommentModel>> getComments(String videoId, {int page = 1}) =>
      _video.getComments(videoId, page: page);
  Future<CommentModel> postComment(
    String videoId,
    String text, {
    String? parentId,
  }) => _video.postComment(videoId, text, parentId: parentId);
  Future<void> deleteComment(String commentId) =>
      _video.deleteComment(commentId);
  Future<Map<String, dynamic>> likeComment(String commentId) =>
      _video.likeComment(commentId);
  Future<Map<String, dynamic>> unlikeComment(String commentId) =>
      _video.unlikeComment(commentId);
  Future<CommentModel> replyToComment(String commentId, String text) =>
      _video.replyToComment(commentId, text);
  Future<List<CommentModel>> getCommentReplies(
    String commentId, {
    int page = 1,
  }) => _video.getCommentReplies(commentId, page: page);
  Future<Map<String, dynamic>> pinComment(String commentId) =>
      _video.pinComment(commentId);
  Future<Map<String, dynamic>> unpinComment(String commentId) =>
      _video.unpinComment(commentId);
  Future<List<VideoModel>> getForYouFeed({int page = 1, int limit = 10}) =>
      _video.getForYouFeed(page: page, limit: limit);
  Future<List<VideoModel>> getFollowingFeed({int page = 1}) =>
      _video.getFollowingFeed(page: page);
  Future<List<VideoModel>> getTrendingFeed({int page = 1}) =>
      _video.getTrendingFeed(page: page);

  // ─── Content ───────────────────────────────────────────────────────────────
  Future<List<Map<String, dynamic>>> getTrendingHashtags() =>
      _content.getTrendingHashtags();
  Future<Map<String, dynamic>> getHashtagDetails(String tag) =>
      _content.getHashtagDetails(tag);
  Future<List<VideoModel>> getHashtagVideos(String tag, {int page = 1}) =>
      _content.getHashtagVideos(tag, page: page);
  Future<List<Map<String, dynamic>>> searchHashtags(String query) =>
      _content.searchHashtags(query);
  Future<List<Map<String, dynamic>>> getTrendingSounds() =>
      _content.getTrendingSounds();
  Future<Map<String, dynamic>> getSoundDetails(String soundId) =>
      _content.getSoundDetails(soundId);
  Future<List<VideoModel>> getSoundVideos(String soundId, {int page = 1}) =>
      _content.getSoundVideos(soundId, page: page);
  Future<List<Map<String, dynamic>>> searchSounds(String query) =>
      _content.searchSounds(query);
  Future<List<Map<String, dynamic>>> getSounds({
    String? search,
    String? category,
  }) => _content.getSounds(search: search, category: category);
  Future<Map<String, dynamic>> searchAll(String query) =>
      _content.searchAll(query);
  Future<List<VideoModel>> searchVideos(String query, {int page = 1}) =>
      _content.searchVideos(query, page: page);
  Future<Map<String, dynamic>> search(
    String query, {
    String type = 'all',
    int page = 1,
  }) => _content.search(query, type: type, page: page);
  Future<List<NotificationModel>> getNotifications({int page = 1}) =>
      _content.getNotifications(page: page);
  Future<void> markNotificationRead(String id) =>
      _content.markNotificationRead(id);
  Future<void> markAllNotificationsRead() =>
      _content.markAllNotificationsRead();
  Future<int> getUnreadNotificationCount() =>
      _content.getUnreadNotificationCount();
  Future<Map<String, dynamic>> getDiscover() => _content.getDiscover();
  Future<Map<String, dynamic>> getVideoAnalytics() =>
      _content.getVideoAnalytics();
  Future<Map<String, dynamic>> getProfileAnalytics() =>
      _content.getProfileAnalytics();
  Future<Map<String, dynamic>> getCreatorAnalytics({String period = '7d'}) =>
      _content.getCreatorAnalytics(period: period);
  Future<Map<String, dynamic>> getSettings() => _content.getSettings();
  Future<Map<String, dynamic>> updatePrivacySettings({
    required bool isPrivate,
  }) => _content.updatePrivacySettings(isPrivate: isPrivate);
  Future<void> reportContent({
    required String type,
    required String targetId,
    required String reason,
    String? description,
  }) => _content.reportContent(
    type: type,
    targetId: targetId,
    reason: reason,
    description: description,
  );

  // ─── Conversations ────────────────────────────────────────────────────────
  /// GET /api/conversations
  /// Stub — returns empty list since messaging isn't implemented server-side yet
  Future<Map<String, dynamic>> getConversations() async {
    return {'conversations': <Map<String, dynamic>>[]};
  }

  // ─── Coins ─────────────────────────────────────────────────────────────────
  Future<List<Map<String, dynamic>>> getCoinPackages() =>
      _coins.getCoinPackages();
  Future<List<Map<String, dynamic>>> getCoinTransactions() =>
      _coins.getCoinTransactions();
  Future<Map<String, dynamic>> purchaseCoins(String packageId) =>
      _coins.purchaseCoins(packageId);
  Future<Map<String, dynamic>> giftCoins({
    required String receiverId,
    required String giftId,
    String? videoId,
  }) => _coins.giftCoins(
    receiverId: receiverId,
    giftId: giftId,
    videoId: videoId,
  );  Future<List<Map<String, dynamic>>> getGifts() =>
      _coins.getGifts();

  // ─── Rewards ────────────────────────────────────────────────────────────────
  Future<void> recordWatchProgress(String videoId, double progress) =>
      _reward.recordWatchProgress(videoId, progress);
  Future<Map<String, dynamic>> claimWatchReward(String videoId, int coins) =>
      _reward.claimWatchReward(videoId, coins);
  Future<bool> getRewardStatus(String videoId) =>
      _reward.getRewardStatus(videoId);
  Future<int> getRewardCoinsBalance() =>
      _reward.getRewardCoinsBalance();
}

// ─── Auth Interceptor ──────────────────────────────────────────────────────────

class _AuthInterceptor extends Interceptor {
  final ApiService _apiService;
  _AuthInterceptor(this._apiService);

  @override
  void onRequest(RequestOptions options, RequestInterceptorHandler handler) {
    if (_apiService._token != null &&
        !(options.path.endsWith('/auth/refresh') ||
            options.path.contains('/auth/refresh'))) {
      options.headers['Authorization'] = 'Bearer ${_apiService._token}';
    }
    handler.next(options);
  }

  @override
  void onError(DioException err, ErrorInterceptorHandler handler) async {
    final statusCode = err.response?.statusCode;
    final isRefreshCall =
        err.requestOptions.path.endsWith('/auth/refresh') ||
        err.requestOptions.path.contains('/auth/refresh');

    // Only try token refresh on 401 auth errors
    if (!isRefreshCall &&
        statusCode == 401 &&
        _apiService._refreshToken != null) {
      try {
        await _apiService.refreshToken();
        // Retry with new token
        final opts = err.requestOptions;
        opts.headers['Authorization'] = 'Bearer ${_apiService._token}';
        final res = await _apiService._dio.fetch(opts);
        handler.resolve(res);
        return;
      } catch (refreshErr) {
        // Refresh failed:
        // - If 401 response from refresh -> both tokens expired -> force logout
        // - If network error (no internet) -> stay silent, let UI handle gracefully
        final refreshResponse = refreshErr is DioException
            ? refreshErr.response?.statusCode
            : null;
        if (refreshResponse == 401 || statusCode == 401) {
          // Both tokens are dead — logout and redirect to login
          await _apiService.clearTokens();
          if (ApiService.onSessionExpired != null) {
            ApiService.onSessionExpired!(
              'Session expired. Please log in again.',
            );
          }
        }
        // For network errors (SocketException, timeout), don't logout
      }
    }

    // Pass error through for non-auth errors
    handler.next(err);
  }
}
