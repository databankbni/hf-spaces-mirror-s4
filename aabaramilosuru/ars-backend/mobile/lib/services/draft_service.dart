import 'dart:convert';
import 'dart:io';
import 'package:flutter/foundation.dart';
import 'package:path_provider/path_provider.dart';
import 'package:shared_preferences/shared_preferences.dart';

class DraftModel {
  final String id;
  final String description;
  final String filePath;
  final bool isVideo;
  final DateTime savedAt;
  final String? thumbnailPath;
  final bool isFrontCamera;

  DraftModel({
    required this.id,
    required this.description,
    required this.filePath,
    required this.isVideo,
    required this.savedAt,
    this.thumbnailPath,
    this.isFrontCamera = false,
  });

  Map<String, dynamic> toJson() => {
    'id': id,
    'description': description,
    'filePath': filePath,
    'isVideo': isVideo,
    'savedAt': savedAt.toIso8601String(),
    'thumbnailPath': thumbnailPath,
    'isFrontCamera': isFrontCamera,
  };

  factory DraftModel.fromJson(Map<String, dynamic> json) => DraftModel(
    id: json['id'] as String,
    description: json['description'] as String,
    filePath: json['filePath'] as String,
    isVideo: json['isVideo'] as bool,
    savedAt: DateTime.parse(json['savedAt'] as String),
    thumbnailPath: json['thumbnailPath'] as String?,
    isFrontCamera: json['isFrontCamera'] as bool? ?? false,
  );
}

class DraftService {
  static const String _key = 'arsnepal_drafts';

  /// Notifier incremented whenever drafts are added or deleted.
  /// Widgets can listen to this to refresh their draft count.
  static final ValueNotifier<int> draftsChangedNotifier = ValueNotifier(0);

  /// Get the drafts directory in app storage
  static Future<Directory> _getDraftsDirectory() async {
    final appDir = await getApplicationDocumentsDirectory();
    final draftsDir = Directory('${appDir.path}/drafts');
    if (!await draftsDir.exists()) {
      await draftsDir.create(recursive: true);
    }
    return draftsDir;
  }

  /// Copy a file to app storage and return the new path
  static Future<String> _copyToAppStorage(String sourcePath, String draftId) async {
    if (kIsWeb) return sourcePath;
    
    final draftsDir = await _getDraftsDirectory();
    final sourceFile = File(sourcePath);
    
    if (!await sourceFile.exists()) return sourcePath;
    
    final extension = sourcePath.split('.').last;
    final destPath = '${draftsDir.path}/$draftId.$extension';
    
    await sourceFile.copy(destPath);
    return destPath;
  }

  static Future<List<DraftModel>> loadDrafts() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString(_key);
    if (raw == null) return [];
    try {
      final list = jsonDecode(raw) as List<dynamic>;
      final drafts = list
          .map((e) => DraftModel.fromJson(e as Map<String, dynamic>))
          .toList()
        ..sort((a, b) => b.savedAt.compareTo(a.savedAt));
      
      // Filter out drafts whose files no longer exist
      if (!kIsWeb) {
        final validDrafts = <DraftModel>[];
        for (final draft in drafts) {
          if (await File(draft.filePath).exists()) {
            validDrafts.add(draft);
          }
        }
        return validDrafts;
      }
      return drafts;
    } catch (_) {
      return [];
    }
  }

  /// Save a draft, copying the media file to app storage
  static Future<void> saveDraft(DraftModel draft) async {
    final prefs = await SharedPreferences.getInstance();
    final drafts = await loadDrafts();
    
    // Copy file to app storage
    final storedPath = await _copyToAppStorage(draft.filePath, draft.id);
    
    final storedDraft = DraftModel(
      id: draft.id,
      description: draft.description,
      filePath: storedPath,
      isVideo: draft.isVideo,
      savedAt: draft.savedAt,
      thumbnailPath: draft.thumbnailPath,
    );
    
    drafts.insert(0, storedDraft);
    await prefs.setString(
      _key,
      jsonEncode(drafts.map((d) => d.toJson()).toList()),
    );
    draftsChangedNotifier.value++;
  }

  /// Delete a draft and remove its file from app storage
  static Future<void> deleteDraft(String id) async {
    final prefs = await SharedPreferences.getInstance();
    final drafts = await loadDrafts();
    
    // Find the draft to delete its file
    final draftToDelete = drafts.where((d) => d.id == id).toList();
    for (final draft in draftToDelete) {
      if (!kIsWeb) {
        final file = File(draft.filePath);
        if (await file.exists()) {
          try {
            await file.delete();
          } catch (_) {}
        }
      }
    }
    
    drafts.removeWhere((d) => d.id == id);
    await prefs.setString(
      _key,
      jsonEncode(drafts.map((d) => d.toJson()).toList()),
    );
    draftsChangedNotifier.value++;
  }

  /// Get the count of saved drafts
  static Future<int> getDraftCount() async {
    final drafts = await loadDrafts();
    return drafts.length;
  }
}
