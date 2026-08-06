import 'package:dio/dio.dart';
import '../../models/video_model.dart';
import '../../models/comment_model.dart';

class VideoApi {
  final Dio dio;
  VideoApi(this.dio);

  /// GET /api/videos?page=&limit=&type=
  Future<List<VideoModel>> getVideos({
    int page = 1,
    int limit = 10,
    String? type,
  }) async {
    final res = await dio.get(
      '/videos',
      queryParameters: {
        'page': page,
        'limit': limit,
        if (type != null) 'type': type,
      },
    );
    final body = res.data as Map<String, dynamic>;
    final list =
        (body['data'] as List<dynamic>?) ??
        (body['videos'] as List<dynamic>?) ??
        [];
    return list
        .map((v) => VideoModel.fromJson(v as Map<String, dynamic>))
        .toList();
  }

  /// POST /api/videos
  Future<Map<String, dynamic>> uploadVideo({
    required String filePath,
    required String description,
    String? soundId,
    String? thumbnailPath,
    String privacy = 'public',
    bool allowComments = true,
    void Function(int, int)? onProgress,
  }) async {
    final formData = FormData.fromMap({
      'video': await MultipartFile.fromFile(filePath),
      'description': description,
      if (soundId != null) 'sound_id': soundId,
      if (thumbnailPath != null) 'thumbnail': await MultipartFile.fromFile(thumbnailPath),
      'privacy': privacy,
      'allow_comments': allowComments.toString(),
    });
    final res = await dio.post(
      '/upload/video',
      data: formData,
      onSendProgress: onProgress,
    );
    return res.data as Map<String, dynamic>;
  }

  /// GET /api/videos/`<video_id>`
  Future<VideoModel> getVideo(String id) async {
    final res = await dio.get('/videos/$id');
    final body = res.data as Map<String, dynamic>;
    return VideoModel.fromJson(body['data'] as Map<String, dynamic>? ?? body);
  }

  /// PUT /api/videos/`<video_id>`
  Future<Map<String, dynamic>> updateVideo(
    String videoId, {
    String? title,
    String? description,
    bool? allowComments,
    bool? allowDuet,
  }) async {
    final res = await dio.put(
      '/videos/$videoId',
      data: {
        if (title != null) 'title': title,
        if (description != null) 'description': description,
        if (allowComments != null) 'allow_comments': allowComments,
        if (allowDuet != null) 'allow_duet': allowDuet,
      },
    );
    return res.data as Map<String, dynamic>;
  }

  /// DELETE /api/videos/`<video_id>`
  Future<void> deleteVideo(String id) async {
    await dio.delete('/videos/$id');
  }

  /// GET /api/videos/trending
  Future<List<VideoModel>> getTrendingVideos() async {
    final res = await dio.get('/videos/trending');
    final body = res.data as Map<String, dynamic>;
    final list =
        (body['data'] as List<dynamic>?) ??
        (body['videos'] as List<dynamic>?) ??
        [];
    return list
        .map((v) => VideoModel.fromJson(v as Map<String, dynamic>))
        .toList();
  }

  /// GET /api/videos/hashtag/`<tag>`
  Future<List<VideoModel>> getVideosByHashtag(
    String tag, {
    int page = 1,
  }) async {
    final res = await dio.get(
      '/videos/hashtag/$tag',
      queryParameters: {'page': page},
    );
    final body = res.data as Map<String, dynamic>;
    final list =
        (body['data'] as List<dynamic>?) ??
        (body['videos'] as List<dynamic>?) ??
        [];
    return list
        .map((v) => VideoModel.fromJson(v as Map<String, dynamic>))
        .toList();
  }

  /// GET /api/videos/sound/`<sound_id>`
  Future<List<VideoModel>> getVideosBySound(
    String soundId, {
    int page = 1,
  }) async {
    final res = await dio.get(
      '/videos/sound/$soundId',
      queryParameters: {'page': page},
    );
    final body = res.data as Map<String, dynamic>;
    final list =
        (body['data'] as List<dynamic>?) ??
        (body['videos'] as List<dynamic>?) ??
        [];
    return list
        .map((v) => VideoModel.fromJson(v as Map<String, dynamic>))
        .toList();
  }

  /// GET /api/videos/nearby
  Future<List<VideoModel>> getNearbyVideos({
    required double lat,
    required double lng,
    double radius = 10,
  }) async {
    final res = await dio.get(
      '/videos/nearby',
      queryParameters: {'lat': lat, 'lng': lng, 'radius': radius},
    );
    final body = res.data as Map<String, dynamic>;
    final list =
        (body['data'] as List<dynamic>?) ??
        (body['videos'] as List<dynamic>?) ??
        [];
    return list
        .map((v) => VideoModel.fromJson(v as Map<String, dynamic>))
        .toList();
  }

  /// POST /api/videos/`<video_id>`/report
  Future<void> reportVideo(
    String videoId, {
    required String reason,
    String? description,
  }) async {
    await dio.post(
      '/videos/$videoId/report',
      data: {
        'reason': reason,
        if (description != null) 'description': description,
      },
    );
  }

  /// POST /api/videos/upload-url
  Future<Map<String, dynamic>> getUploadUrl({
    required String fileName,
    required String fileType,
    required String folder,
  }) async {
    final res = await dio.post(
      '/videos/upload-url',
      data: {'file_name': fileName, 'file_type': fileType, 'folder': folder},
    );
    return res.data as Map<String, dynamic>;
  }

  // ─── Video Interactions ───────────────────────────────────────────────────

  Future<Map<String, dynamic>> likeVideo(String id) async {
    final res = await dio.post('/videos/$id/like');
    return res.data as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> unlikeVideo(String id) async {
    final res = await dio.delete('/videos/$id/like');
    return res.data as Map<String, dynamic>;
  }

  Future<bool> getVideoLikeStatus(String id) async {
    final res = await dio.get('/videos/$id/like/status');
    final body = res.data as Map<String, dynamic>;
    return (body['data'] as Map<String, dynamic>?)?['liked'] as bool? ??
        false;
  }

  Future<Map<String, dynamic>> saveVideo(String id) async {
    final res = await dio.post('/videos/$id/save');
    return res.data as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> unsaveVideo(String id) async {
    final res = await dio.delete('/videos/$id/save');
    return res.data as Map<String, dynamic>;
  }

  Future<bool> getVideoSaveStatus(String id) async {
    try {
      final res = await dio.get('/videos/$id/save/status');
      final body = res.data as Map<String, dynamic>;
      return (body['data'] as Map<String, dynamic>?)?['saved'] as bool? ??
          false;
    } catch (_) {
      return false;
    }
  }

  Future<Map<String, dynamic>> shareVideo(String id) async {
    final res = await dio.post('/videos/$id/share');
    return res.data as Map<String, dynamic>;
  }

  Future<void> recordVideoView(String id) async {
    try {
      await dio.post('/videos/$id/view');
    } catch (_) {}
  }

  Future<List<VideoModel>> getWatchHistory({int page = 1}) async {
    final res = await dio.get('/history', queryParameters: {'page': page});
    final body = res.data as Map<String, dynamic>;
    final list =
        (body['data'] as List<dynamic>?) ??
        (body['videos'] as List<dynamic>?) ??
        [];
    return list
        .map((v) => VideoModel.fromJson(v as Map<String, dynamic>))
        .toList();
  }

  // ─── Comments ─────────────────────────────────────────────────────────────

  Future<List<CommentModel>> getComments(String videoId, {int page = 1}) async {
    final res = await dio.get(
      '/comments/$videoId',
      queryParameters: {'page': page},
    );
    final body = res.data as Map<String, dynamic>;
    final data = body['data'];
    List<dynamic> list;
    if (data is List) {
      list = data;
    } else if (data is Map<String, dynamic>) {
      list = (data['comments'] as List<dynamic>?) ?? [];
    } else {
      list = (body['comments'] as List<dynamic>?) ?? [];
    }
    return list
        .map((c) => CommentModel.fromJson(c as Map<String, dynamic>))
        .toList();
  }

  Future<CommentModel> postComment(
    String videoId,
    String text, {
    String? parentId,
  }) async {
    final res = await dio.post(
      '/comments/$videoId',
      data: {'text': text, if (parentId != null) 'parent_id': parentId},
    );
    final body = res.data as Map<String, dynamic>;
    final data = body['data'];
    if (data is Map<String, dynamic>) {
      return CommentModel.fromJson(data);
    }
    // Fallback: construct a minimal CommentModel from available fields
    return CommentModel.fromJson(body);
  }

  Future<void> deleteComment(String commentId) async {
    await dio.delete('/comments/$commentId');
  }

  Future<Map<String, dynamic>> likeComment(String commentId) async {
    final res = await dio.post('/comments/$commentId/like');
    return res.data as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> unlikeComment(String commentId) async {
    final res = await dio.post('/comments/$commentId/unlike');
    return res.data as Map<String, dynamic>;
  }

  Future<CommentModel> replyToComment(String commentId, String text) async {
    final res = await dio.post(
      '/comments/$commentId/reply',
      data: {'text': text},
    );
    final body = res.data as Map<String, dynamic>;
    return CommentModel.fromJson(body['data'] as Map<String, dynamic>? ?? body);
  }

  Future<List<CommentModel>> getCommentReplies(
    String commentId, {
    int page = 1,
  }) async {
    final res = await dio.get(
      '/comments/$commentId/replies',
      queryParameters: {'page': page},
    );
    final body = res.data as Map<String, dynamic>;
    final list =
        (body['data'] as List<dynamic>?) ??
        (body['replies'] as List<dynamic>?) ??
        [];
    return list
        .map((c) => CommentModel.fromJson(c as Map<String, dynamic>))
        .toList();
  }

  /// POST /api/comments/`<comment_id>`/pin
  Future<Map<String, dynamic>> pinComment(String commentId) async {
    final res = await dio.post('/comments/$commentId/pin');
    return res.data as Map<String, dynamic>;
  }

  /// DELETE /api/comments/`<comment_id>`/pin
  Future<Map<String, dynamic>> unpinComment(String commentId) async {
    final res = await dio.delete('/comments/$commentId/pin');
    return res.data as Map<String, dynamic>;
  }

  // ─── Feed ─────────────────────────────────────────────────────────────────

  Future<List<VideoModel>> getForYouFeed({int page = 1, int limit = 10}) async {
    final res = await dio.get(
      '/feed/for-you',
      queryParameters: {'page': page, 'limit': limit},
    );
    final body = res.data as Map<String, dynamic>;
    // API returns {data: {videos: [...]}} or {data: [...]} or {videos: [...]}
    final data = body['data'];
    List<dynamic> list;
    if (data is List) {
      list = data;
    } else if (data is Map<String, dynamic>) {
      list = (data['videos'] as List<dynamic>?) ?? [];
    } else {
      list = (body['videos'] as List<dynamic>?) ?? [];
    }
    return list
        .map((v) => VideoModel.fromJson(v as Map<String, dynamic>))
        .toList();
  }

  Future<List<VideoModel>> getFollowingFeed({int page = 1}) async {
    final res = await dio.get(
      '/feed/following',
      queryParameters: {'page': page},
    );
    final body = res.data as Map<String, dynamic>;
    final data = body['data'];
    List<dynamic> list;
    if (data is List) {
      list = data;
    } else if (data is Map<String, dynamic>) {
      list = (data['videos'] as List<dynamic>?) ?? [];
    } else {
      list = (body['videos'] as List<dynamic>?) ?? [];
    }
    return list
        .map((v) => VideoModel.fromJson(v as Map<String, dynamic>))
        .toList();
  }

  Future<List<VideoModel>> getTrendingFeed({int page = 1}) async {
    final res = await dio.get(
      '/feed/trending',
      queryParameters: {'page': page},
    );
    final body = res.data as Map<String, dynamic>;
    final data = body['data'];
    List<dynamic> list;
    if (data is List) {
      list = data;
    } else if (data is Map<String, dynamic>) {
      list = (data['videos'] as List<dynamic>?) ?? [];
    } else {
      list = (body['videos'] as List<dynamic>?) ?? [];
    }
    return list
        .map((v) => VideoModel.fromJson(v as Map<String, dynamic>))
        .toList();
  }
}
