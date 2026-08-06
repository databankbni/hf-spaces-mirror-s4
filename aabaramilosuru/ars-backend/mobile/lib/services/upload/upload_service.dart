import 'dart:async';
import 'dart:io';
import 'dart:typed_data';

import 'package:dio/dio.dart';

import 'package:video_compress/video_compress.dart';

import '../../config/app_config.dart';
import '../api_service.dart';
import 'chunk_manager.dart';
import 'compression_engine.dart';
import 'network_monitor.dart';
import 'progress_tracker.dart';
import 'thumbnail_compressor.dart';
import 'validator.dart';

enum UploadPhase {
  idle,
  ready,
  validating,
  compressing,
  uploading,
  completing,
  done,
  failed,
}

class UploadTask {
  final String localId;
  final String filePath;
  final String description;
  final String? soundId;
  final String privacy;
  final bool allowComments;
  final bool isFrontCamera;
  final Uint8List? clientThumbnail;
  UploadPhase phase;
  String? uploadId;
  String? videoId;
  String? errorMessage;

  UploadTask({
    required this.localId,
    required this.filePath,
    required this.description,
    this.soundId,
    this.privacy = 'public',
    this.allowComments = true,
    this.isFrontCamera = false,
    this.clientThumbnail,
    this.phase = UploadPhase.idle,
    this.uploadId,
    this.videoId,
    this.errorMessage,
  });

  Map<String, dynamic> toJson() => {
    'localId': localId,
    'filePath': filePath,
    'description': description,
    'soundId': soundId,
    'privacy': privacy,
    'allowComments': allowComments,
    'isFrontCamera': isFrontCamera,
    'phase': phase.index,
    'uploadId': uploadId,
    'videoId': videoId,
    'errorMessage': errorMessage,
  };

  factory UploadTask.fromJson(Map<String, dynamic> json) => UploadTask(
    localId: json['localId'] as String,
    filePath: json['filePath'] as String,
    description: json['description'] as String? ?? '',
    soundId: json['soundId'] as String?,
    privacy: json['privacy'] as String? ?? 'public',
    allowComments: json['allowComments'] as bool? ?? true,
    isFrontCamera: json['isFrontCamera'] as bool? ?? false,
    phase: UploadPhase.values[json['phase'] as int? ?? 0],
    uploadId: json['uploadId'] as String?,
    videoId: json['videoId'] as String?,
    errorMessage: json['errorMessage'] as String?,
  );
}

class UploadService {
  static final UploadService _instance = UploadService._();
  factory UploadService() => _instance;
  UploadService._();

  final Validator _validator = Validator();
  final CompressionEngine _compression = CompressionEngine();
  final ThumbnailCompressor _thumbnailCompressor = ThumbnailCompressor();
  final NetworkMonitor _networkMonitor = NetworkMonitor();
  final ProgressTracker progressTracker = ProgressTracker();

  static const int _maxRetries = 5;
  static const int _baseDelayMs = 1000;
  static const int _maxDelayMs = 30000;
  static const int _maxConcurrentChunks = 3;

  UploadPhase _phase = UploadPhase.idle;
  UploadPhase get phase => _phase;

  bool get isActive =>
      _phase == UploadPhase.uploading || _phase == UploadPhase.compressing;

  final StreamController<UploadPhase> _phaseController =
      StreamController<UploadPhase>.broadcast();
  Stream<UploadPhase> get phaseStream => _phaseController.stream;

  void Function(UploadTask task)? onCompleted;
  void Function(UploadTask task, String error)? onFailed;
  void Function(UploadTask task)? onPaused;

  UploadTask? _currentTask;
  ChunkManager? _chunkManager;
  CancelToken? _cancelToken;
  bool _paused = false;

  Future<void> startUpload(UploadTask task) async {
    if (isActive) return;

    _currentTask = task;
    _paused = false;
    _cancelToken = CancelToken();

    try {
      await _runPipeline(task);
    } catch (e) {
      _setPhase(UploadPhase.failed);
      task.phase = UploadPhase.failed;
      task.errorMessage = e.toString();
      onFailed?.call(task, e.toString());
    }
  }

  Future<void> _runPipeline(UploadTask task) async {
    _setPhase(UploadPhase.validating);
    task.phase = UploadPhase.validating;

    final validation = _validator.validateFile(task.filePath);
    if (!validation.isValid) {
      throw Exception(validation.errorMessage ?? 'Validation failed');
    }

    _setPhase(UploadPhase.compressing);
    task.phase = UploadPhase.compressing;
    progressTracker.phase = TrackerPhase.compressing;

    final sourceFile = File(task.filePath);
    final networkType = _networkMonitor.currentType;

    final info = await VideoCompress.getMediaInfo(task.filePath);
    final durationMs = (info.duration ?? 0).toInt();
    final duration = Duration(milliseconds: durationMs);
    final sourceWidth = info.width?.toInt();
    final sourceHeight = info.height?.toInt();

    _compression.selectQuality(networkType, duration);
    final compressionResult = await _compression.compress(
      sourceFile,
      sourceWidth: sourceWidth,
      sourceHeight: sourceHeight,
    );

    final compressedFile = compressionResult.file;
    final fileSize = await compressedFile.length();
    progressTracker.totalBytes = fileSize;

    String? thumbnailPath;
    final thumbnailResult = await _thumbnailCompressor.generateThumbnail(
      compressionResult.file.path,
    );
    if (thumbnailResult.isSuccess) {
      thumbnailPath = thumbnailResult.filePath;
    }

    _setPhase(UploadPhase.uploading);
    task.phase = UploadPhase.uploading;
    progressTracker.phase = TrackerPhase.uploading;

    await _uploadChunks(task, compressedFile, thumbnailPath);

    _setPhase(UploadPhase.completing);
    task.phase = UploadPhase.completing;
    progressTracker.phase = TrackerPhase.processing;

    await _completeUpload(task, thumbnailPath);

    _setPhase(UploadPhase.done);
    task.phase = UploadPhase.done;
    _compression.reset();
    onCompleted?.call(task);
  }

  Future<void> _uploadChunks(
    UploadTask task,
    File file,
    String? thumbnailPath,
  ) async {
    final dio = Dio(
      BaseOptions(
        baseUrl: AppConfig.instance.apiBaseUrl,
        connectTimeout: const Duration(seconds: 10),
        receiveTimeout: const Duration(seconds: 30),
      ),
    );

    final token = ApiService.instance.token;
    if (token != null) {
      dio.options.headers['Authorization'] = 'Bearer $token';
    }

    final fileSize = await file.length();
    final totalChunks = (fileSize / ChunkManager.defaultChunkSize).ceil();

    final initResponse = await dio.post(
      '/upload/init',
      data: {
        'filename': task.filePath.split('/').last,
        'file_size': fileSize,
        'total_chunks': totalChunks,
        'checksum': 'pending',
        'description': task.description,
        'sound_id': task.soundId,
        'privacy': task.privacy,
        'allow_comments': task.allowComments,
        'is_front_camera': task.isFrontCamera,
      },
      cancelToken: _cancelToken,
    );

    final initData = initResponse.data['data'];
    task.uploadId = initData['upload_id'] as String;

    final uploadId = task.uploadId!;
    _chunkManager = ChunkManager(uploadId: uploadId, filePath: file.path);

    await _chunkManager!.splitFile();

    final chunks = _chunkManager!.chunks;
    int uploadedBytes = 0;

    for (int i = 0; i < chunks.length; i += _maxConcurrentChunks) {
      if (_paused || _cancelToken!.isCancelled) break;

      final batch = chunks.sublist(
        i,
        (i + _maxConcurrentChunks).clamp(0, chunks.length),
      );
      final futures = batch.map(
        (chunk) =>
            _uploadSingleChunk(dio, uploadId, chunk, _cancelToken!),
      );

      await Future.wait(futures);
      uploadedBytes += batch.fold(0, (sum, c) => sum + c.size);
      progressTracker.recordProgress(
        uploadedBytes / fileSize,
        bytes: uploadedBytes,
      );
    }
  }

  Future<void> _uploadSingleChunk(
    Dio dio,
    String uploadId,
    ChunkInfo chunk,
    CancelToken cancelToken,
  ) async {
    int attempt = 0;

    while (attempt <= _maxRetries) {
      try {
        final chunkData = await _chunkManager!.readChunk(chunk.index);
        final formData = FormData.fromMap({
          'chunk': MultipartFile.fromBytes(
            chunkData,
            filename: 'chunk_${chunk.index}',
          ),
        });

        await dio.post(
          '/upload/$uploadId/chunk/${chunk.index}',
          data: formData,
          options: Options(
            headers: {'X-Chunk-Checksum': chunk.checksum},
            sendTimeout: const Duration(seconds: 120),
          ),
          cancelToken: cancelToken,
        );

        chunk.state = ChunkState.completed;
        await _chunkManager!.persistState();
        return;
      } catch (e) {
        attempt++;
        chunk.retryCount = attempt;

        if (attempt > _maxRetries || _cancelToken!.isCancelled) {
          chunk.state = ChunkState.failed;
          throw Exception(
            'Chunk ${chunk.index} failed after $_maxRetries attempts',
          );
        }

        final delay = (_baseDelayMs * (1 << (attempt - 1))).clamp(
          0,
          _maxDelayMs,
        );
        await Future.delayed(Duration(milliseconds: delay));
      }
    }
  }

  Future<void> _completeUpload(UploadTask task, String? thumbnailPath) async {
    final dio = Dio(
      BaseOptions(
        baseUrl: AppConfig.instance.apiBaseUrl,
        connectTimeout: const Duration(seconds: 10),
        receiveTimeout: const Duration(seconds: 60),
      ),
    );

    final token = ApiService.instance.token;
    if (token != null) {
      dio.options.headers['Authorization'] = 'Bearer $token';
    }

    final formData = FormData.fromMap({
      if (thumbnailPath != null)
        'thumbnail': await MultipartFile.fromFile(
          thumbnailPath,
          filename: 'thumbnail.jpg',
        ),
      'description': task.description,
      if (task.soundId != null) 'sound_id': task.soundId,
    });

    final response = await dio.post(
      '/upload/${task.uploadId}/complete',
      data: formData,
      cancelToken: _cancelToken,
    );

    final data = response.data['data'];
    task.videoId = data['video_id'] as String;

    if (_chunkManager != null) {
      await _chunkManager!.clearState();
    }
  }

  Future<void> resumeUpload(UploadTask task) async {
    final dio = Dio(
      BaseOptions(
        baseUrl: AppConfig.instance.apiBaseUrl,
        connectTimeout: const Duration(seconds: 10),
        receiveTimeout: const Duration(seconds: 30),
      ),
    );

    final token = ApiService.instance.token;
    if (token != null) {
      dio.options.headers['Authorization'] = 'Bearer $token';
    }

    try {
      final statusResponse = await dio.get(
        '/upload/${task.uploadId}/status',
      );
      final serverData = statusResponse.data['data'];
      final serverChunks = List<int>.from(serverData['received_chunks'] ?? []);

      final resumeUploadId = task.uploadId!;
      _chunkManager = ChunkManager(
        uploadId: resumeUploadId,
        filePath: task.filePath,
      );

      await _chunkManager!.splitFile();

      for (final chunk in _chunkManager!.chunks) {
        if (serverChunks.contains(chunk.index)) {
          chunk.state = ChunkState.completed;
        }
      }

      task.phase = UploadPhase.uploading;
      _paused = false;
      _cancelToken = CancelToken();

      final file = File(task.filePath);
      final fileSize = await file.length();
      progressTracker.totalBytes = fileSize;

      final missing = _chunkManager!.getIncompleteChunks();
      int uploadedBytes = (serverChunks.length) * ChunkManager.defaultChunkSize;
      if (uploadedBytes > fileSize) uploadedBytes = fileSize;

      for (int i = 0; i < missing.length; i += _maxConcurrentChunks) {
        if (_paused || _cancelToken!.isCancelled) break;

        final batch = missing.sublist(
          i,
          (i + _maxConcurrentChunks).clamp(0, missing.length),
        );
        final futures = batch.map(
          (chunk) =>
              _uploadSingleChunk(dio, resumeUploadId, chunk, _cancelToken!),
        );

        await Future.wait(futures);
        uploadedBytes += batch.fold(0, (sum, c) => sum + c.size);
        progressTracker.recordProgress(
          uploadedBytes / fileSize,
          bytes: uploadedBytes,
        );
      }

      if (!_paused) {
        await _completeUpload(task, null);
        _setPhase(UploadPhase.done);
        task.phase = UploadPhase.done;
        onCompleted?.call(task);
      }
    } catch (e) {
      task.phase = UploadPhase.failed;
      task.errorMessage = e.toString();
      onFailed?.call(task, e.toString());
    }
  }

  void pauseUpload() {
    _paused = true;
    _cancelToken?.cancel();
    _setPhase(UploadPhase.idle);
    _currentTask?.phase = UploadPhase.idle;
    onPaused?.call(_currentTask!);
  }

  void cancelUpload() {
    _paused = true;
    _cancelToken?.cancel();
    _phase = UploadPhase.idle;
    _currentTask = null;
    progressTracker.reset();
    _compression.reset();
    _setPhase(UploadPhase.idle);
  }

  Future<bool> retryUpload(UploadTask task) async {
    task.errorMessage = null;
    task.phase = UploadPhase.idle;

    try {
      if (task.uploadId != null) {
        await resumeUpload(task);
      } else {
        await startUpload(task);
      }
      return true;
    } catch (e) {
      task.phase = UploadPhase.failed;
      task.errorMessage = e.toString();
      return false;
    }
  }

  void _setPhase(UploadPhase newPhase) {
    _phase = newPhase;
    _phaseController.add(newPhase);
  }

  void dispose() {
    _phaseController.close();
  }
}
