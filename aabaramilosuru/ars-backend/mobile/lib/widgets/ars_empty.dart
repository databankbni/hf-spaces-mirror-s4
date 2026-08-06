import 'package:flutter/material.dart';
import '../theme/app_theme.dart';
import '../theme/design_tokens.dart';

/// ARS Nepal empty state with emoji icon, title, description, and optional action.
class ArsEmpty extends StatelessWidget {
  final String emoji;
  final String title;
  final String description;
  final String? actionLabel;
  final VoidCallback? onAction;
  final double? height;

  const ArsEmpty({
    super.key,
    required this.emoji,
    required this.title,
    required this.description,
    this.actionLabel,
    this.onAction,
    this.height,
  });

  /// No videos yet
  factory ArsEmpty.noVideos({VoidCallback? onUpload}) => ArsEmpty(
        emoji: '📹',
        title: 'No videos yet',
        description: 'Be the first to post a video and share your story!',
        actionLabel: onUpload != null ? 'Upload a Video' : null,
        onAction: onUpload,
      );

  /// No notifications
  factory ArsEmpty.noNotifications() => const ArsEmpty(
        emoji: '🔔',
        title: 'No notifications yet',
        description: 'Your notifications will appear here when someone interacts with your content.',
      );

  /// No followers
  factory ArsEmpty.noFollowers() => const ArsEmpty(
        emoji: '👥',
        title: 'No followers yet',
        description: 'Share your profile to gain followers and grow your community.',
      );

  /// No following
  factory ArsEmpty.noFollowing() => const ArsEmpty(
        emoji: '🔍',
        title: 'Not following anyone',
        description: 'Discover creators you love and follow them to see their content.',
      );

  /// No search results
  factory ArsEmpty.searchResults(String query) => ArsEmpty(
        emoji: '🔍',
        title: 'No results found',
        description: 'We couldn\'t find anything for "$query". Try a different search term.',
      );

  /// No saved videos
  factory ArsEmpty.noSaved() => const ArsEmpty(
        emoji: '💾',
        title: 'No saved videos',
        description: 'Save videos you love by tapping the bookmark icon.',
      );

  /// No liked videos
  factory ArsEmpty.noLiked() => const ArsEmpty(
        emoji: '❤️',
        title: 'No liked videos',
        description: 'Like videos you enjoy by double-tapping or tapping the heart icon.',
      );

  /// No comments
  factory ArsEmpty.noComments() => const ArsEmpty(
        emoji: '💬',
        title: 'No comments yet',
        description: 'Be the first to share your thoughts on this video.',
      );

  /// No coin transactions
  factory ArsEmpty.noTransactions() => const ArsEmpty(
        emoji: '💰',
        title: 'No transactions yet',
        description: 'Your coin transaction history will appear here.',
      );

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: height,
      child: Center(
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 40),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              // Emoji
              Text(
                emoji,
                style: const TextStyle(fontSize: 56),
              ),
              const SizedBox(height: 16),
              // Title
              Text(
                title,
                textAlign: TextAlign.center,
                style: const TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.w700,
                  color: AppTheme.textPrimary,
                ),
              ),
              const SizedBox(height: 8),
              // Description
              Text(
                description,
                textAlign: TextAlign.center,
                style: TextStyle(
                  fontSize: 14,
                  color: AppTheme.textMuted.withValues(alpha: 0.8),
                  height: 1.4,
                ),
              ),
              // Action button
              if (actionLabel != null && onAction != null) ...[
                const SizedBox(height: 24),
                SizedBox(
                  height: 44,
                  child: ElevatedButton(
                    onPressed: onAction,
                    style: ElevatedButton.styleFrom(
                      backgroundColor: AppTheme.primary,
                      foregroundColor: Colors.white,
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(DesignTokens.radiusLg),
                      ),
                      elevation: 0,
                      padding: const EdgeInsets.symmetric(horizontal: 28),
                    ),
                    child: Text(
                      actionLabel!,
                      style: const TextStyle(
                        fontWeight: FontWeight.w700,
                        fontSize: 15,
                      ),
                    ),
                  ),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}
