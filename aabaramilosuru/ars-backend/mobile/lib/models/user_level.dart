import 'package:flutter/material.dart';

/// Tier system for user accounts.
///
/// Tiers are computed from a single engagement score derived from
/// followers + likes + views. Tier names follow a familiar
/// creator-program convention (Newbie → Rising → Star → Bronze → … → Legend).
enum UserLevelTier {
  newbie,
  rising,
  star,
  bronze,
  silver,
  gold,
  platinum,
  diamond,
  legend;

  String get title {
    switch (this) {
      case UserLevelTier.newbie:
        return 'Newbie';
      case UserLevelTier.rising:
        return 'Rising';
      case UserLevelTier.star:
        return 'Star';
      case UserLevelTier.bronze:
        return 'Bronze';
      case UserLevelTier.silver:
        return 'Silver';
      case UserLevelTier.gold:
        return 'Gold';
      case UserLevelTier.platinum:
        return 'Platinum';
      case UserLevelTier.diamond:
        return 'Diamond';
      case UserLevelTier.legend:
        return 'Legend';
    }
  }

  IconData get icon {
    switch (this) {
      case UserLevelTier.newbie:
        return Icons.bolt_rounded;
      case UserLevelTier.rising:
        return Icons.trending_up_rounded;
      case UserLevelTier.star:
        return Icons.star_rounded;
      case UserLevelTier.bronze:
        return Icons.workspace_premium_rounded;
      case UserLevelTier.silver:
        return Icons.military_tech_rounded;
      case UserLevelTier.gold:
        return Icons.emoji_events_rounded;
      case UserLevelTier.platinum:
        return Icons.diamond_outlined;
      case UserLevelTier.diamond:
        return Icons.diamond_rounded;
      case UserLevelTier.legend:
        return Icons.local_fire_department_rounded;
    }
  }

  /// Two- or three-stop gradient for the badge. Provided as a list
  /// so callers can build their own LinearGradient (the badge widget
  /// adds the begin/end alignment).
  List<Color> get colors {
    switch (this) {
      case UserLevelTier.newbie:
        return const [Color(0xFF8E8E93), Color(0xFF48484A)];
      case UserLevelTier.rising:
        return const [Color(0xFF66BB6A), Color(0xFF1B5E20)];
      case UserLevelTier.star:
        return const [Color(0xFFFFA726), Color(0xFFE65100)];
      case UserLevelTier.bronze:
        return const [Color(0xFFCD7F32), Color(0xFF8B4513)];
      case UserLevelTier.silver:
        return const [Color(0xFFE0E0E0), Color(0xFF9E9E9E)];
      case UserLevelTier.gold:
        return const [Color(0xFFFFD700), Color(0xFFDAA520)];
      case UserLevelTier.platinum:
        return const [Color(0xFFB8DCEB), Color(0xFF7B9EBD)];
      case UserLevelTier.diamond:
        return const [Color(0xFF00BFFF), Color(0xFF8A2BE2)];
      case UserLevelTier.legend:
        return const [
          Color(0xFFFF0066),
          Color(0xFFDC143C),
          Color(0xFF7B68EE),
        ];
    }
  }
}

/// Computed level information for a user. Immutable.
class UserLevel {
  final int levelNumber; // 1..9
  final UserLevelTier tier;
  final double progressToNextLevel; // 0.0 to 1.0
  final int currentScore;
  final int scoreForNextLevel;
  final UserLevelTier? nextTier;

  const UserLevel({
    required this.levelNumber,
    required this.tier,
    required this.progressToNextLevel,
    required this.currentScore,
    required this.scoreForNextLevel,
    this.nextTier,
  });

  /// Engagement-weighted formula:
  ///   score = followers * 10 + likes * 2 + views
  /// Each metric is weighted by how strong it is as a creator signal:
  /// followers are hardest to earn, views the easiest.
  static UserLevel calculate({
    required int followers,
    required int likes,
    required int views,
  }) {
    final int score = (followers * 10) + (likes * 2) + views;

    // Cumulative thresholds.
    const thresholds = <int>[
      0,        // 1. Newbie
      1000,     // 2. Rising
      10000,    // 3. Star
      50000,    // 4. Bronze
      250000,   // 5. Silver
      1000000,  // 6. Gold
      5000000,  // 7. Platinum
      25000000, // 8. Diamond
      100000000,// 9. Legend
    ];

    int currentTierIndex = 0;
    for (int i = 0; i < thresholds.length; i++) {
      if (score >= thresholds[i]) {
        currentTierIndex = i;
      } else {
        break;
      }
    }

    final isMax = currentTierIndex == thresholds.length - 1;
    final currentThreshold = thresholds[currentTierIndex];
    final nextThreshold =
        isMax ? currentThreshold : thresholds[currentTierIndex + 1];

    final double progress = isMax
        ? 1.0
        : ((score - currentThreshold) / (nextThreshold - currentThreshold))
            .clamp(0.0, 1.0)
            .toDouble();

    return UserLevel(
      levelNumber: currentTierIndex + 1,
      tier: UserLevelTier.values[currentTierIndex],
      progressToNextLevel: progress,
      currentScore: score,
      scoreForNextLevel: nextThreshold,
      nextTier: isMax ? null : UserLevelTier.values[currentTierIndex + 1],
    );
  }

  /// Build a stable 9-digit ID from a UUID / opaque id.
  /// Uses a deterministic 32-bit hash so the same `id` always yields
  /// the same short ID across the session — important for support /
  /// lookup features.
  static String generateShortId(String uuid) {
    if (uuid.isEmpty) return '000000000';
    int hash = 0;
    for (int i = 0; i < uuid.length; i++) {
      hash = 31 * hash + uuid.codeUnitAt(i);
    }
    return (hash.abs() % 1000000000).toString().padLeft(9, '0');
  }
}
