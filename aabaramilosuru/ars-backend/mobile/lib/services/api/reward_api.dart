import 'package:dio/dio.dart';

/// API service for the reward system.
/// Validates watch progress and coin rewards on the backend
/// to prevent fake coin generation (security requirement).
class RewardApi {
  final Dio dio;
  RewardApi(this.dio);

  /// POST /rewards/watch — report watch progress to backend
  /// This is used for analytics and fraud detection, not for granting rewards.
  Future<void> recordWatchProgress(String videoId, double progress) async {
    try {
      await dio.post('/rewards/watch', data: {
        'video_id': videoId,
        'progress': progress,
      });
    } catch (_) {
      // Silent fail — progress tracking is non-critical
    }
  }

  /// POST /rewards/claim — claim a watch reward for a video
  /// Backend validates:
  /// - Video exists
  /// - User hasn't already claimed reward for this video
  /// - Sufficient watch time (90%)
  /// Returns the amount of coins awarded.
  Future<Map<String, dynamic>> claimWatchReward(
    String videoId,
    int coinsAwarded,
  ) async {
    final res = await dio.post('/rewards/claim', data: {
      'video_id': videoId,
      'coins': coinsAwarded,
    });
    return res.data as Map<String, dynamic>;
  }

  /// GET /rewards/status/`<videoId>` — check if a video has been rewarded
  Future<bool> getRewardStatus(String videoId) async {
    try {
      final res = await dio.get('/rewards/status/$videoId');
      final body = res.data as Map<String, dynamic>;
      final data = body['data'] as Map<String, dynamic>? ?? body;
      return data['rewarded'] as bool? ?? false;
    } catch (_) {
      return false;
    }
  }

  /// GET /rewards/coins/balance — get total coins earned from watch rewards
  Future<int> getRewardCoinsBalance() async {
    try {
      final res = await dio.get('/rewards/coins/balance');
      final body = res.data as Map<String, dynamic>;
      final data = body['data'] as Map<String, dynamic>? ?? body;
      return (data['coins'] as int?) ?? 0;
    } catch (_) {
      return 0;
    }
  }
}
