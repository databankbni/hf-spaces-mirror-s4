class SoundModel {
  final String id;
  final String title;
  final String audioUrl;
  final double duration;
  final String creatorId;
  final int usedCount;
  final bool isTrending;
  final String? category;

  const SoundModel({
    required this.id,
    required this.title,
    required this.audioUrl,
    this.duration = 0,
    required this.creatorId,
    this.usedCount = 0,
    this.isTrending = false,
    this.category,
  });

  factory SoundModel.fromJson(Map<String, dynamic> json) {
    return SoundModel(
      id: json['id']?.toString() ?? '',
      title: json['title']?.toString() ?? '',
      audioUrl:
          json['audioUrl']?.toString() ??
          json['audio_url']?.toString() ??
          '',
      duration:
          (json['duration'] as num?)?.toDouble() ?? 0,
      creatorId:
          json['creatorId']?.toString() ??
          json['creator_id']?.toString() ??
          '',
      usedCount:
          (json['usedCount'] as int?) ??
          (json['used_count'] as int?) ??
          0,
      isTrending:
          json['isTrending'] as bool? ??
          json['is_trending'] as bool? ??
          false,
      category: json['category']?.toString(),
    );
  }

  Map<String, dynamic> toJson() => {
    'id': id,
    'title': title,
    'audioUrl': audioUrl,
    'duration': duration,
    'creatorId': creatorId,
    'usedCount': usedCount,
    'isTrending': isTrending,
    'category': category,
  };

  SoundModel copyWith({
    String? id,
    String? title,
    String? audioUrl,
    double? duration,
    String? creatorId,
    int? usedCount,
    bool? isTrending,
    String? category,
  }) {
    return SoundModel(
      id: id ?? this.id,
      title: title ?? this.title,
      audioUrl: audioUrl ?? this.audioUrl,
      duration: duration ?? this.duration,
      creatorId: creatorId ?? this.creatorId,
      usedCount: usedCount ?? this.usedCount,
      isTrending: isTrending ?? this.isTrending,
      category: category ?? this.category,
    );
  }
}
