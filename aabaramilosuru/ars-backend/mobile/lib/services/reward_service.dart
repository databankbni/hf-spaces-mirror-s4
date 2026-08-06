import 'dart:async';
import 'package:shared_preferences/shared_preferences.dart';
import '../services/api_service.dart';

/// Result returned when a reward is checked/claimed.
class RewardResult {
  final bool rewarded;
  final bool isNewReward;
  final int coinsAwarded;
  final double progress; // 0.0 - 1.0
  final String? error;

  const RewardResult({
    this.rewarded = false,
    this.isNewReward = false,
    this.coinsAwarded = 0,
    this.progress = 0.0,
    this.error,
  });

  bool get canClaim => progress >= 0.9 && !rewarded;
}

/// ARS reward service — tracks watch progress and grants coins when 90%+ watched.
///
/// Architecture:
/// - Tracks progress per video using SharedPreferences (persists across sessions)
/// - Grants coins only after 90% of video duration is watched
/// - Prevents duplicate rewards for the same video
/// - Reports progress to backend for validation
/// - Backend prevents fake coin generation (server-side validation)
class RewardService {
  static final RewardService _instance = RewardService._internal();
  factory RewardService() => _instance;
  RewardService._internal();

  static const String _progressPrefix = 'watch_progress_';
  static const String _rewardedPrefix = 'rewarded_video_';
  static const String _totalCoinsKey = 'total_coins_earned';
  static const double _rewardThreshold = 0.9; // 90%

  /// Map of videoId → Timer for debouncing progress updates
  final Map<String, Timer> _debounceTimers = {};

  // ═══════════════════════════════════════════════════════════════════════════
  // PUBLIC API
  // ═══════════════════════════════════════════════════════════════════════════

  /// Check if a video has already been rewarded.
  Future<bool> hasBeenRewarded(String videoId) async {
    try {
      final prefs = await SharedPreferences.getInstance();
      return prefs.getBool('$_rewardedPrefix$videoId') ?? false;
    } catch (_) {
      return false;
    }
  }

  /// Get the current watch progress for a video (0.0 - 1.0).
  Future<double> getProgress(String videoId) async {
    try {
      final prefs = await SharedPreferences.getInstance();
      return prefs.getDouble('$_progressPrefix$videoId') ?? 0.0;
    } catch (_) {
      return 0.0;
    }
  }

  /// Get total coins earned from video rewards across all sessions.
  Future<int> getTotalCoinsEarned() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      return prefs.getInt(_totalCoinsKey) ?? 0;
    } catch (_) {
      return 0;
    }
  }

  /// Update watch progress for a video.
  /// [positionMs] = current playback position in milliseconds
  /// [durationMs] = total video duration in milliseconds
  ///
  /// Returns a RewardResult indicating if the reward threshold was reached.
  /// Automatically debounces to avoid excessive SharedPreferences writes.
  Future<RewardResult> updateProgress({
    required String videoId,
    required double positionMs,
    required double durationMs,
  }) async {
    if (durationMs <= 0) {
      return const RewardResult(progress: 0.0);
    }

    final progress = (positionMs / durationMs).clamp(0.0, 1.0);
    final pref = await SharedPreferences.getInstance();

    // Check if already rewarded (prevent duplicates)
    final alreadyRewarded = pref.getBool('$_rewardedPrefix$videoId') ?? false;
    if (alreadyRewarded) {
      return RewardResult(rewarded: true, progress: progress, coinsAwarded: 0);
    }

    // Persist progress locally
    await pref.setDouble('$_progressPrefix$videoId', progress);

    // Report to backend (fire-and-forget — doesn't block reward)
    ApiService.instance.recordWatchProgress(videoId, progress).catchError((_) {});

    // Check if reward threshold reached
    if (progress >= _rewardThreshold) {
      return await _claimReward(videoId, pref);
    }

    return RewardResult(progress: progress);
  }

  /// Debounced version of updateProgress — use this from the video player
  /// to avoid flooding SharedPreferences on every frame.
  Future<RewardResult> updateProgressDebounced({
    required String videoId,
    required double positionMs,
    required double durationMs,
  }) async {
    // Cancel any existing debounce for this video
    _debounceTimers[videoId]?.cancel();

    // Check if already rewarded (fast path — skip everything)
    if (await hasBeenRewarded(videoId)) {
      return const RewardResult(rewarded: true, progress: 1.0);
    }

    // Quick sync to SharedPreferences every 5 seconds
    final completer = Completer<RewardResult>();
    _debounceTimers[videoId] = Timer(const Duration(seconds: 5), () async {
      final result = await updateProgress(
        videoId: videoId,
        positionMs: positionMs,
        durationMs: durationMs,
      );
      if (!completer.isCompleted) completer.complete(result);
    });

    // Also check threshold on every call (not just debounced) so rewards
    // are claimed immediately when user hits 90%
    final progress = durationMs > 0 ? (positionMs / durationMs).clamp(0.0, 1.0) : 0.0;
    if (progress >= _rewardThreshold) {
      _debounceTimers[videoId]?.cancel();
      return await updateProgress(
        videoId: videoId,
        positionMs: positionMs,
        durationMs: durationMs,
      );
    }

    // Return result after debounce
    return completer.future;
  }

  /// Manually reset reward status for a video (admin/debug use).
  Future<void> resetReward(String videoId) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove('$_rewardedPrefix$videoId');
    await prefs.remove('$_progressPrefix$videoId');
  }

  /// Reset all reward data.
  Future<void> resetAll() async {
    final prefs = await SharedPreferences.getInstance();
    final keys = prefs.getKeys();
    for (final key in keys) {
      if (key.startsWith(_progressPrefix) || key.startsWith(_rewardedPrefix)) {
        await prefs.remove(key);
      }
    }
  }

  // ═══════════════════════════════════════════════════════════════════════════
  // INTERNALS
  // ═══════════════════════════════════════════════════════════════════════════

  Future<RewardResult> _claimReward(String videoId, SharedPreferences prefs) async {
    // Double-check not already rewarded (race condition guard)
    final alreadyDone = prefs.getBool('$_rewardedPrefix$videoId') ?? false;
    if (alreadyDone) {
      return const RewardResult(rewarded: true, progress: 1.0);
    }

    // Mark as rewarded locally FIRST (prevents double-claim even if API fails)
    await prefs.setBool('$_rewardedPrefix$videoId', true);

    // Track total coins earned
    final coinsAwarded = _calculateCoins();
    final totalCoins = (prefs.getInt(_totalCoinsKey) ?? 0) + coinsAwarded;
    await prefs.setInt(_totalCoinsKey, totalCoins);

    // Try to validate on backend (fire-and-forget — reward is already given locally)
    ApiService.instance
        .claimWatchReward(videoId, coinsAwarded)
        .then((_) {})
        .catchError((_) {
          // Backend validation failed — reset local state so user can retry
          prefs.setBool('$_rewardedPrefix$videoId', false).then((_) {});
          prefs.setInt(_totalCoinsKey, totalCoins - coinsAwarded);
        });

    return RewardResult(
      rewarded: true,
      isNewReward: true,
      coinsAwarded: coinsAwarded,
      progress: 1.0,
    );
  }

  /// Calculate coins awarded for watching a video.
  /// Base: 1 coin, Bonus: +1 if full video watched, +1 for longer videos (>60s)
  int _calculateCoins() {
    // Base reward for watching 90%+
    return 2; // 2 coins per video watched
  }
}
