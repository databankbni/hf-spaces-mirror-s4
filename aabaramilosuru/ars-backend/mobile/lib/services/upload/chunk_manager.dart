import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';
import 'package:crypto/crypto.dart';
import 'package:shared_preferences/shared_preferences.dart';

enum ChunkState { pending, uploading, completed, failed }

class ChunkInfo {
  final int index;
  final int offset;
  final int size;
  final String checksum;
  ChunkState state;
  int retryCount;

  ChunkInfo({
    required this.index,
    required this.offset,
    required this.size,
    required this.checksum,
    this.state = ChunkState.pending,
    this.retryCount = 0,
  });

  Map<String, dynamic> toJson() => {
    'index': index,
    'offset': offset,
    'size': size,
    'checksum': checksum,
    'state': state.index,
    'retryCount': retryCount,
  };

  factory ChunkInfo.fromJson(Map<String, dynamic> json) => ChunkInfo(
    index: json['index'] as int,
    offset: json['offset'] as int,
    size: json['size'] as int,
    checksum: json['checksum'] as String,
    state: ChunkState.values[json['state'] as int],
    retryCount: json['retryCount'] as int? ?? 0,
  );
}

class ChunkManager {
  static const int defaultChunkSize = 5 * 1024 * 1024;

  final String uploadId;
  final String filePath;
  final int chunkSize;
  List<ChunkInfo> chunks = [];

  ChunkManager({
    required this.uploadId,
    required this.filePath,
    this.chunkSize = defaultChunkSize,
  });

  Future<void> splitFile() async {
    final file = File(filePath);
    final fileLength = await file.length();
    final totalChunks = (fileLength / chunkSize).ceil();

    chunks.clear();
    for (int i = 0; i < totalChunks; i++) {
      final offset = i * chunkSize;
      final size = i == totalChunks - 1 ? fileLength - offset : chunkSize;

      final chunkBytes = await _readChunkBytes(file, offset, size);
      final checksum = md5.convert(chunkBytes).toString();

      chunks.add(
        ChunkInfo(index: i, offset: offset, size: size, checksum: checksum),
      );
    }
  }

  Future<Uint8List> readChunk(int index) async {
    if (index < 0 || index >= chunks.length) {
      throw ArgumentError('Invalid chunk index: $index');
    }
    final info = chunks[index];
    final file = File(filePath);
    return _readChunkBytes(file, info.offset, info.size);
  }

  Future<Uint8List> _readChunkBytes(File file, int offset, int size) async {
    final raf = await file.open(mode: FileMode.read);
    try {
      await raf.setPosition(offset);
      return await raf.read(size);
    } finally {
      await raf.close();
    }
  }

  Future<void> persistState() async {
    final prefs = await SharedPreferences.getInstance();
    final data = chunks.map((c) => c.toJson()).toList();
    await prefs.setString('upload_chunks_$uploadId', jsonEncode(data));
    await prefs.setString('upload_file_$uploadId', filePath);
  }

  Future<bool> restoreState() async {
    final prefs = await SharedPreferences.getInstance();
    final data = prefs.getString('upload_chunks_$uploadId');
    final storedPath = prefs.getString('upload_file_$uploadId');

    if (data == null || storedPath == null) return false;

    final list = jsonDecode(data) as List<dynamic>;
    chunks = list
        .map((e) => ChunkInfo.fromJson(e as Map<String, dynamic>))
        .toList();
    return true;
  }

  List<ChunkInfo> getIncompleteChunks() {
    return chunks.where((c) => c.state != ChunkState.completed).toList();
  }

  Future<void> clearState() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove('upload_chunks_$uploadId');
    await prefs.remove('upload_file_$uploadId');
  }

  int get totalChunks => chunks.length;
  int get completedChunks =>
      chunks.where((c) => c.state == ChunkState.completed).length;
  int get failedChunks =>
      chunks.where((c) => c.state == ChunkState.failed).length;
  bool get isComplete => completedChunks == totalChunks;
}
