import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:cached_network_image/cached_network_image.dart';
import '../../../theme/app_theme.dart';
import '../../../models/comment_model.dart';

class VideoCommentTile extends StatelessWidget {
  final CommentModel comment;
  final VoidCallback onLike;
  final VoidCallback onReply;
  final String timeAgo;
  final VoidCallback? onPin;
  final bool isOwner;

  const VideoCommentTile({
    super.key,
    required this.comment,
    required this.onLike,
    required this.onReply,
    required this.timeAgo,
    this.onPin,
    this.isOwner = false,
  });

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          CircleAvatar(
            radius: 16,
            backgroundColor: AppTheme.muted,
            backgroundImage: comment.avatarUrl != null
                ? CachedNetworkImageProvider(comment.avatarUrl!)
                : null,
            child: comment.avatarUrl == null
                ? Text(
                    comment.username.isNotEmpty
                        ? comment.username[0].toUpperCase()
                        : '?',
                    style: GoogleFonts.manrope(
                      color: Colors.white,
                      fontSize: 12,
                      fontWeight: FontWeight.w700,
                    ),
                  )
                : null,
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Text(
                      '@${comment.username}',
                      style: GoogleFonts.manrope(
                        fontSize: 13,
                        fontWeight: FontWeight.w700,
                        color: Colors.white,
                      ),
                    ),
                    const SizedBox(width: 6),
                    if (comment.isPinned)
                      const Icon(Icons.push_pin_rounded,
                          color: AppTheme.gold, size: 12),
                    if (comment.isPinned) const SizedBox(width: 4),
                    if (comment.isQuestion)
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 1),
                        decoration: BoxDecoration(
                          color: AppTheme.blueAccent.withAlpha(30),
                          borderRadius: BorderRadius.circular(4),
                        ),
                        child: Text('Q',
                            style: GoogleFonts.manrope(
                                fontSize: 10,
                                fontWeight: FontWeight.w800,
                                color: AppTheme.blueAccent)),
                      ),
                    if (comment.isQuestion) const SizedBox(width: 4),
                    Text(
                      timeAgo,
                      style: GoogleFonts.manrope(
                        fontSize: 11,
                        color: AppTheme.textMuted,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 4),
                Text(
                  comment.text,
                  style: GoogleFonts.manrope(
                    fontSize: 13,
                    color: AppTheme.textSecondary,
                  ),
                ),
                const SizedBox(height: 6),
                Row(
                  children: [
                    if (isOwner && onPin != null)
                      GestureDetector(
                        onTap: onPin,
                        child: Text(
                          comment.isPinned ? 'Unpin' : 'Pin',
                          style: GoogleFonts.manrope(
                            fontSize: 12,
                            color: comment.isPinned ? AppTheme.gold : AppTheme.textMuted,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      ),
                    if (isOwner && onPin != null) const SizedBox(width: 10),
                    GestureDetector(
                      onTap: onReply,
                      child: Text(
                        'Reply',
                        style: GoogleFonts.manrope(
                          fontSize: 12,
                          color: AppTheme.textMuted,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ),
                    if (comment.repliesCount > 0) ...[
                      const SizedBox(width: 12),
                      Text(
                        '${comment.repliesCount} replies',
                        style: GoogleFonts.manrope(
                          fontSize: 12,
                          color: AppTheme.blueAccent,
                        ),
                      ),
                    ],
                  ],
                ),
              ],
            ),
          ),
          GestureDetector(
            onTap: onLike,
            child: Column(
              children: [
                Icon(
                  comment.isLiked
                      ? Icons.favorite_rounded
                      : Icons.favorite_border_rounded,
                  color: comment.isLiked
                      ? AppTheme.primary
                      : AppTheme.textMuted,
                  size: 18,
                ),
                if (comment.likesCount > 0)
                  Text(
                    comment.likesCount.toString(),
                    style: GoogleFonts.manrope(
                      fontSize: 10,
                      color: AppTheme.textMuted,
                    ),
                  ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
