class CommentModel {
  final String id;
  final String videoId;
  final String userId;
  final String username;
  final String displayName;
  final String? avatarUrl;
  final String text;
  final int likesCount;
  final bool isLiked;
  final int repliesCount;
  final List<CommentModel> replies;
  final DateTime? createdAt;
  final bool isPinned;
  final bool isQuestion;
  final int answerCount;
  final bool isAnswered;

  const CommentModel({
    required this.id,
    required this.videoId,
    required this.userId,
    required this.username,
    required this.displayName,
    this.avatarUrl,
    required this.text,
    this.likesCount = 0,
    this.isLiked = false,
    this.repliesCount = 0,
    this.replies = const [],
    this.createdAt,
    this.isPinned = false,
    this.isQuestion = false,
    this.answerCount = 0,
    this.isAnswered = false,
  });

  factory CommentModel.fromJson(Map<String, dynamic> json) {
    final user = json['user'] as Map<String, dynamic>? ?? {};
    return CommentModel(
      id: json['id']?.toString() ?? '',
      videoId:
          json['videoId']?.toString() ?? json['video_id']?.toString() ?? '',
      userId:
          json['userId']?.toString() ??
          json['user_id']?.toString() ??
          user['id']?.toString() ??
          '',
      username:
          json['username']?.toString() ?? user['username']?.toString() ?? '',
      displayName:
          json['displayName']?.toString() ??
          user['displayName']?.toString() ??
          '',
      avatarUrl: json['avatarUrl']?.toString() ?? user['avatarUrl']?.toString(),
      text: json['text']?.toString() ?? json['content']?.toString() ?? '',
      likesCount:
          (json['likesCount'] as int?) ?? (json['likes_count'] as int?) ?? 0,
      isLiked: json['isLiked'] as bool? ?? false,
      repliesCount:
          (json['repliesCount'] as int?) ??
          (json['replies_count'] as int?) ??
          0,
      replies:
          (json['replies'] as List<dynamic>?)
              ?.map((r) => CommentModel.fromJson(r as Map<String, dynamic>))
              .toList() ??
          [],
      createdAt: json['createdAt'] != null
          ? DateTime.tryParse(json['createdAt'].toString())
          : null,
      isPinned: json['isPinned'] as bool? ?? json['is_pinned'] as bool? ?? false,
      isQuestion:
          json['isQuestion'] as bool? ?? json['is_question'] as bool? ?? false,
      answerCount:
          (json['answerCount'] as int?) ?? (json['answer_count'] as int?) ?? 0,
      isAnswered:
          json['isAnswered'] as bool? ?? json['is_answered'] as bool? ?? false,
    );
  }

  CommentModel copyWith({
    bool? isLiked,
    int? likesCount,
    bool? isPinned,
    bool? isQuestion,
    int? answerCount,
    bool? isAnswered,
  }) {
    return CommentModel(
      id: id,
      videoId: videoId,
      userId: userId,
      username: username,
      displayName: displayName,
      avatarUrl: avatarUrl,
      text: text,
      likesCount: likesCount ?? this.likesCount,
      isLiked: isLiked ?? this.isLiked,
      repliesCount: repliesCount,
      replies: replies,
      createdAt: createdAt,
      isPinned: isPinned ?? this.isPinned,
      isQuestion: isQuestion ?? this.isQuestion,
      answerCount: answerCount ?? this.answerCount,
      isAnswered: isAnswered ?? this.isAnswered,
    );
  }
}
