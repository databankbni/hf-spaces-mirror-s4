# Video Upload Flow — End to End

This document traces the journey of a user's video from **recording** to **appearing in the feed**, covering both the Flutter mobile app and the Python Flask backend.

---

## Table of Contents

1. [Architecture Overview](#1-architecture-overview)
2. [Phase 1: Capture / Select Media](#2-phase-1-capture--select-media)
3. [Phase 2: Preview & Edit](#3-phase-2-preview--edit)
4. [Phase 3: Publish (Post Screen)](#4-phase-3-publish-post-screen)
5. [Phase 4: Client-Side Upload Pipeline](#5-phase-4-client-side-upload-pipeline)
6. [Phase 5: Backend Chunked Upload](#6-phase-5-backend-chunked-upload)
7. [Phase 6: Backend Video Processing Pipeline](#7-phase-6-backend-video-processing-pipeline)
8. [Phase 7: Feed Appearance](#8-phase-7-feed-appearance)
9. [File Reference](#9-file-reference)
10. [Data Flow Diagram](#10-data-flow-diagram)

---

## 1. Architecture Overview

```
┌──────────────────────────────────────────────┐
│              Flutter Mobile App               │
│                                               │
│  ┌──────────┐  ┌──────────┐  ┌────────────┐  │
│  │ Upload   │──▶ Preview  │──▶ ARSPublish  │  │
│  │ Screen   │  │ Screen   │  │ Screen      │  │
│  └──────────┘  └──────────┘  └──────┬───────┘  │
│                                      │          │
│  ┌───────────────────────────────────▼────────┐ │
│  │        UploadProgressService               │ │
│  │  (Compress → Upload chunks → Complete)     │ │
│  └───────────────────┬────────────────────────┘ │
│                      │ HTTPS POST               │
└──────────────────────┼──────────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────────┐
│              Flask Backend API                    │
│                                                  │
│  ┌──────────┐  ┌──────────────────┐  ┌────────┐  │
│  │ /upload/ │  │ UploadSession    │  │ Chunk  │  │
│  │ init     │──▶ Manager          │──▶ Reass. │  │
│  ├──────────┤  ├──────────────────┤  ├────────┤  │
│  │ /upload/ │  │ R2 Service       │  │ Job    │  │
│  │ chunk    │  │ (Cloudflare R2)  │  │ Queue  │  │
│  ├──────────┤  └──────────────────┘  ├────────┤  │
│  │ /upload/ │                        │ Video  │  │
│  │ complete │                        │ Proc.  │  │
│  └──────────┘                        └────────┘  │
│                                                  │
│  ┌──────────────────────┐  ┌──────────────────┐  │
│  │  HLS Encoder         │  │ Sound Extraction │  │
│  │  (360p, 480p, 720p)  │  │ + Fingerprint    │  │
│  └──────────────────────┘  └──────────────────┘  │
│                                                  │
│  ┌──────────────────────────────────────────────┐│
│  │           Supabase (PostgreSQL)              ││
│  │  videos, upload_sessions, sounds, users      ││
│  └──────────────────────────────────────────────┘│
└──────────────────────────────────────────────────┘
```

---

## 2. Phase 1: Capture / Select Media

**File:** `mobile/lib/presentation/upload_screen/upload_screen.dart`

The user opens the upload screen. Two ways to get media:

### A. Record using Camera

```dart
class UploadScreen extends StatefulWidget {
  // Uses CameraController from camera package
  // ResolutionPreset.high for quality
  // Supports front/back camera flip via _flipCamera()
  // Flash: off / on / auto
  // Timer: 3s / 5s / 10s countdown before recording
  // Modes: Photo / 15s video / 60s video
}
```

- Requests `camera`, `microphone`, `photos`, `videos` permissions
- Initialises camera with `ResolutionPreset.high`
- Recording loop: records until max duration, auto-stops at limit
- On stop: saves to `XFile`, navigates to `PreviewVideoScreen`

### B. Pick from Gallery

```dart
// _pickFromGallery() opens MediaPickerScreen
final MediaPickerResult? result = await MediaPickerScreen.show(context);
```

- Shows device gallery with video/photo grid
- Returns file path, aspect ratio, dimensions
- Navigates to `PreviewVideoScreen` with the selected media

---

## 3. Phase 2: Preview & Edit

**File:** `mobile/lib/presentation/upload_screen/preview_video_screen.dart`

The user sees a full-screen preview of their media with editing tools:

```
┌─────────────────────────────────┐
│  ← Back    🔉 Add sound  🎵    │  ← Top bar with sound picker
├─────────────────────────────────┤
│                                 │
│         VIDEO / PHOTO           │  ← Full-screen preview
│         PREVIEW                 │
│                                 │
│      ┌──────────────────┐       │
│      │ Text             │       │
│      │ Stickers         │       │  ← Right-side edit tools
│      │ Effects          │       │
│      │ Filters          │       │
│      │ Voice            │       │
│      │ More             │       │
│      └──────────────────┘       │
├─────────────────────────────────┤
│  [ Your Story ]   [ Next ➡ ]   │  ← Bottom actions
└─────────────────────────────────┘
```

**Key features:**
- **Sound picker**: Opens `SoundPickerScreen` — user selects a sound/music track
- **Edit tools**: Text, Stickers, Effects, Filters, Voice (currently stubbed)
- **Play/pause toggle**: Tap to pause/resume video preview
- **"Next" button**: Navigates to `ARSPublishScreen` with:
  - `mediaFile` (the `XFile`)
  - `isVideo` flag
  - `thumbnailBytes` (for photos)
  - `isFrontCamera` flag
  - `selectedSound` (optional)

---

## 4. Phase 3: Publish (Post Screen)

**File:** `mobile/lib/presentation/upload_screen/preview_video_screen.dart` (class `ARSPublishScreen`)

> ⚠️ **Two Upload Paths Exist**: The publish screen currently uses `UploadProgressService` (simple API upload via `ApiService.instance.uploadVideo()`). There is also a more advanced `UploadService` + `UploadQueue` that implements full chunked upload with resume support — this is a separate, more robust pipeline that can be wired in for production use.

The user fills in details before posting:

```
┌─────────────────────────────────┐
│          ← Post                 │
├─────────────────────────────────┤
│  Tell your story...          ┌─┐│
│                              │ ││  ← Description textarea
│                              │ ││     + thumbnail preview
│                              │ ││
│  #fyp  #viral  #arsnepal    └─┘│  ← Hashtag chips (tap to add)
│                                 │
│  ─────────────────────────────  │
│  🎵 Selected Sound    ✓ 24 uses│  ← Sound info (if selected)
│  👤 Tag people                │
│  📍 Add location              │
│  🔒 Who can view     Everyone │  ← Privacy setting
│  💬 Allow comments         ═══ │  ← Toggle switch
│  👥 Allow duets           ═══ │  ← Toggle switch
│                                 │
├─────────────────────────────────┤
│  [  📝 Draft ]  [ ☁️ Post  ]   │  ← Bottom buttons
└─────────────────────────────────┘
```

**When user taps "Post":**

```dart
Future<void> _handlePost() async {
  // 1. Guard: check no upload already in progress
  if (UploadProgressService.instance.isActive) { return; }

  // 2. Pop all upload screens (publish → preview → upload)
  Navigator.of(context).pop(); // pop publish
  Navigator.of(context).pop(); // pop preview
  Navigator.of(context).pop(); // pop upload

  // 3. Delegate to UploadProgressService
  UploadProgressService.instance.startUpload(
    filePath: filePath,
    isVideo: isVideo,
    description: description,
    thumbnailBytes: thumbnailBytes,  // only for images
    soundId: soundId,
  );
}
```

**Alternative: Save as Draft**

```dart
// Saves to DraftService (SharedPreferences)
final draft = DraftModel(id: ..., description: ..., filePath: ..., isVideo: ..., savedAt: ...);
await DraftService.saveDraft(draft);
```

---

## 5. Phase 4: Client-Side Upload Pipeline

### 5A. UploadProgressService (High-Level Orchestrator)

**File:** `mobile/lib/services/upload_progress_service.dart`

A singleton that coordinates the upload. States:

```
idle → compressing → uploading → done
                                  → failed (auto-saves draft)
```

```dart
UploadProgressService.instance.startUpload(
  filePath: filePath,
  isVideo: isVideo,
  description: description,
  thumbnailBytes: thumbnailBytes,
  soundId: soundId,
);
```

**Steps:**

1. **Compress video** (if video):
   ```dart
   final compressedFile = await ARSVideoCompressionService().compressTo720p(File(filePath));
   if (compressedFile != null) uploadPath = compressedFile.path;
   ```
   - Uses `video_compress` package
   - Generates thumbnail at 1.5s (avoids black first frame)

2. **Handle image thumbnail** (if photo):
   ```dart
   thumbnailPath = await _handleImageThumbnail(filePath, thumbnailBytes);
   ```

3. **Upload via ApiService:**
   ```dart
   await ApiService.instance.uploadVideo(
     filePath: uploadPath,
     description: description,
     soundId: soundId,
     thumbnailPath: thumbnailPath,
     onProgress: _onUploadProgress,  // updates progress %
   );
   ```

4. **On success**: state = `done`, resets after 3s
5. **On failure**: state = `failed`, auto-saves as draft

### 5B. ApiService.uploadVideo — Simple Upload Path

**File:** `mobile/lib/services/api/video_api.dart`

```dart
Future<Map<String, dynamic>> uploadVideo({...}) async {
  final formData = FormData.fromMap({
    'video': await MultipartFile.fromFile(filePath),
    'description': description,
    if (soundId != null) 'sound_id': soundId,
    if (thumbnailPath != null) 'thumbnail': await MultipartFile.fromFile(thumbnailPath),
    'privacy': privacy,
    'allow_comments': allowComments.toString(),
  });
  final res = await dio.post('/videos', data: formData, onSendProgress: onProgress);
  return res.data;
}
```

This hits the simple upload endpoint at `POST /api/upload/video` on the backend (registered via Flask Blueprint at `/api/upload`).

> ⚠️ **Note**: The mobile code calls `POST /videos` (Dio base URL + path). The actual backend route is `POST /api/upload/video`. These may route to different handlers depending on the server configuration.

### 5C. UploadService — Full Chunked Upload Pipeline (Alternative Path)

**File:** `mobile/lib/services/upload/upload_service.dart`

A more advanced pipeline with chunked upload, resume, and retry logic.

```
idle → ready → validating → compressing → uploading → completing → done → failed
```

**Pipeline:**

```mermaid
sequenceDiagram
  participant App
  participant UploadService
  participant Validator
  participant CompressionEngine
  participant ThumbnailCompressor
  participant NetworkMonitor
  participant ChunkManager
  participant Backend

  App->>UploadService: startUpload(task)
  UploadService->>Validator: validateFile(path)
  Validator-->>UploadService: valid ✓

  UploadService->>NetworkMonitor: checkNetwork()
  NetworkMonitor-->>UploadService: WiFi / Cellular

  UploadService->>CompressionEngine: selectQuality(network, duration)
  CompressionEngine-->>UploadService: 480p / 540p / 720p

  UploadService->>CompressionEngine: compress(file)
  CompressionEngine-->>UploadService: compressed File

  UploadService->>ThumbnailCompressor: generateThumbnail(path)
  ThumbnailCompressor-->>UploadService: thumbnail path

  UploadService->>Backend: POST /api/upload/init
  Backend-->>UploadService: { upload_id, chunk_size, total_chunks }

  UploadService->>ChunkManager: splitFile()
  ChunkManager-->>UploadService: [ChunkInfo...]

  loop For each batch (max 3 concurrent)
    UploadService->>Backend: POST /api/upload/{id}/chunk/{n}
    Backend-->>UploadService: 200 OK
    UploadService->>ProgressTracker: recordProgress(bytes)
  end

  UploadService->>Backend: POST /api/upload/{id}/complete
  Backend-->>UploadService: { video_id, video_url }
  UploadService->>ProgressTracker: phase = processing
  UploadService-->>App: onCompleted(task)
```

**Key components:**

| Component | File | Purpose |
|-----------|------|---------|
| `Validator` | `mobile/lib/services/upload/validator.dart` | Checks file size, type, existence |
| `CompressionEngine` | `mobile/lib/services/upload/compression_engine.dart` | Compresses to target resolution (480p/540p/720p) based on network type and duration |
| `ThumbnailCompressor` | `mobile/lib/services/upload/thumbnail_compressor.dart` | Generates thumbnail at 1.5s, compresses to <200KB |
| `NetworkMonitor` | `mobile/lib/services/upload/network_monitor.dart` | Detects WiFi vs cellular to pick compression level |
| `ChunkManager` | `mobile/lib/services/upload/chunk_manager.dart` | Splits file into 5MB chunks with MD5 checksums, persists state for resume |
| `ProgressTracker` | `mobile/lib/services/upload/progress_tracker.dart` | Tracks speed (MB/s), ETA, bytes transferred |
| `UploadQueue` | `mobile/lib/services/upload/upload_queue.dart` | Manages queue of pending uploads, processes sequentially |

**Chunk Manager details (`ChunkManager`):**
- Default chunk size: **5 MB** (`5 * 1024 * 1024`)
- Splits file into `ChunkInfo` objects with index, offset, size, MD5 checksum
- Persists state to `SharedPreferences` for resume support
- Supports: `splitFile()`, `readChunk(index)`, `persistState()`, `restoreState()`, `clearState()`
- Uploads **3 chunks concurrently** (`_maxConcurrentChunks = 3`)
- Retries failed chunks up to **5 times** with exponential backoff (1s → 2s → 4s → ... → 30s max)

**Compression Engine details (`CompressionEngine`):**

| Network | ≤60s video | >60s video |
|---------|-----------|------------|
| WiFi    | 720p (1280×720) | 540p (960×540) |
| Cellular| 480p (854×480) | 480p (854×480) |

- Resolution is locked after first selection to avoid quality changes mid-upload
- Falls back to source file if compression doesn't reduce size

---

## 6. Phase 5: Backend Chunked Upload

**File:** `backend/routes/user/uploads.py`

The Flask backend handles chunked uploads via these endpoints:

### 6A. Initialize Upload Session

```
POST /api/upload/init
Authorization: Bearer <JWT>
Body: {
  "filename": "video_2024.mp4",
  "file_size": 52428800,
  "total_chunks": 10,
  "checksum": "abc123...",
  "description": "My awesome video",
  "sound_id": "optional",
  "privacy": "public",
  "allow_comments": true
}
```

**Response:**
```json
{
  "success": true,
  "data": {
    "upload_id": "upl_a1b2c3d4...",
    "chunk_size": 5242880,
    "total_chunks": 10,
    "file_size": 52428800,
    "filename": "video_2024.mp4",
    "expires_at": "2024-03-15T12:00:00+00:00"
  }
}
```

**Backend logic (`UploadSessionManager`):**
- Generates unique upload ID with `upl_` prefix
- Creates session record in `upload_sessions` table in Supabase
- Session TTL: **24 hours**
- Max file size: **500 MB**
- Validates JWT `sub` claim as user ID

### 6B. Upload Individual Chunks

```
POST /api/upload/{upload_id}/chunk/{chunk_index}
Authorization: Bearer <JWT>
Headers: X-Chunk-Checksum: <md5>
Body: multipart/form-data { chunk: <binary> }
```

**Backend logic:**
- Validates chunk index is within range
- Verifies MD5 checksum against `X-Chunk-Checksum` header
- Stores chunk in R2 at `ars/uploads/{upload_id}/chunk_{index:03d}`
- Updates `received_chunks` array in the session record
- Handles duplicate chunks gracefully (returns 409, idempotent)

**Database schema (`upload_sessions` table):**
```sql
CREATE TABLE upload_sessions (
    id TEXT PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    filename TEXT NOT NULL,
    file_size BIGINT NOT NULL,
    total_chunks INTEGER NOT NULL,
    received_chunks INTEGER[] NOT NULL DEFAULT '{}',
    checksum TEXT NOT NULL,
    description TEXT DEFAULT '',
    sound_id UUID REFERENCES sounds(id),
    privacy TEXT NOT NULL DEFAULT 'public',
    allow_comments BOOLEAN NOT NULL DEFAULT true,
    status TEXT NOT NULL DEFAULT 'in_progress',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    video_id UUID REFERENCES videos(id)
);
```

### 6C. Check Upload Status (Resume Support)

```
GET /api/upload/{upload_id}/status
Authorization: Bearer <JWT>
```

Returns list of `received_chunks` and `missing_chunks` — used by the mobile app to resume interrupted uploads by skipping already-uploaded chunks.

### 6D. Complete Upload

```
POST /api/upload/{upload_id}/complete
Authorization: Bearer <JWT>
Body: multipart/form-data {
  thumbnail: <file>,
  description: "...",
  sound_id: "..."
}
```

**Backend logic:**
1. Verifies all chunks are received
2. Calls `ChunkReassemblyService.reassemble()` to:
   - Download all chunks from R2 in order (chunk_000, chunk_001, ...)
   - Concatenate chunks into the original file
   - Generate a new `video_id` (UUID v4)
   - Upload reassembled video to R2 at `users/{shard}/{user_uuid}/videos/{video_id}/original.mp4`
   - Upload thumbnail (if provided) to R2
   - Create video record in Supabase `videos` table
3. Marks session as `completed` in DB
4. **Enqueues video processing job** for background processing:
   ```python
   job_queue.enqueue_video_fast_process(video_id, user_id, title)
   ```

---

## 7. Phase 6: Backend Video Processing Pipeline

**File:** `backend/jobs/job_queue.py`

The job queue runs in a background thread and processes videos asynchronously. Two jobs run sequentially:

### Job A: Fast Path — HLS Conversion (PLAYABLE in <5s)

```mermaid
sequenceDiagram
  participant Complete as Upload Complete
  participant JobA as Job A: Fast Path
  participant R2 as Cloudflare R2
  participant HLS as HLS Encoder
  participant DB as Supabase

  Complete->>JobA: enqueue_video_fast_process(video_id, user_id)
  JobA->>DB: processing_status = "processing"
  JobA->>R2: download original.mp4
  R2-->>JobA: video file (temp)

  JobA->>HLS: process_video_to_hls(video, temp_dir)
  HLS-->>JobA: HLS output (playlists + segments)

  par Upload to R2 (8 threads)
    JobA->>R2: upload master.m3u8
    JobA->>R2: upload 360p/playlist.m3u8
    JobA->>R2: upload 360p/segment_0.ts
    JobA->>R2: upload 480p/playlist.m3u8
    JobA->>R2: upload 480p/segment_0.ts
    JobA->>R2: upload 720p/playlist.m3u8
    JobA->>R2: upload 720p/segment_0.ts
    and more...
  end

  JobA->>DB: hls_manifest_url = <CDN URL>
  JobA->>DB: processing_status = "ready"
  JobA->>JobB: enqueue_video_audio_process(video_id, user_id)

  Note over JobA,DB: VIDEO IS NOW PLAYABLE IN FEED 🎉
```

**Job A — What it does:**
1. Downloads original video from R2 to temp directory
2. Sets `processing_status = "processing"` in Supabase
3. Runs `hls_encoder.process_video_to_hls()` which:
   - Probes video format via ffprobe
   - If already h264/aac → **remux** (fast, no re-encode)
   - If not → **encode** to h264/aac
   - Generates master.m3u8 with 360p, 480p, 720p variants
   - Segments into ~6s .ts chunks
4. Uploads all HLS files to R2 in **parallel** (8 threads)
5. Updates DB: `hls_manifest_url`, `video_url`, `processing_status = "ready"`
6. Enqueues **Job B** for audio processing

### Job B: Audio Processing (Background)

```mermaid
sequenceDiagram
  participant JobA as Job A (done)
  participant JobB as Job B: Audio
  participant R2 as Cloudflare R2
  participant Audio as Sound Extraction
  participant FP as Fingerprint Service
  participant DB as Supabase

  JobA->>JobB: enqueue_video_audio_process(video_id, user_id)
  JobB->>R2: download original.mp4
  R2-->>JobB: video file (temp)

  JobB->>Audio: extract_audio(video, audio.mp3)
  Audio-->>JobB: audio.mp3 (or no audio)

  alt Has Audio
    JobB->>FP: process_audio(audio.mp3, video_id, title, user_id)
    FP->>FP: Generate fingerprint (chromaprint)
    FP->>DB: Check for duplicate in sounds table

    alt Duplicate Found
      FP-->>JobB: existing sound_id (deduplicated!)
    else New Sound
      FP->>R2: upload audio to R2
      FP->>DB: create new sound record
      FP-->>JobB: new sound_id
    end

    JobB->>DB: sound_id = <result>, processing_status = "completed"
  else No Audio
    JobB->>DB: processing_status = "completed" (no sound)
  end
```

**Job B — What it does:**
1. Downloads video from R2
2. Extracts audio via `sound_extraction_service` (ffmpeg)
3. Fingerprints audio via `fingerprint_service` (chromaprint acoustid)
4. Checks for duplicate sounds:
   - If match found → reuses existing sound ID (deduplication!)
   - If no match → uploads audio to R2, creates new sound record
5. Updates DB: `sound_id`, `processing_status = "completed"`

### Full Processing Timeline

```
[0s]  Upload complete → enqueue Job A
[<5s] Job A finishes → video PLAYABLE in feed
[<60s] Job B finishes → sound dedup complete, status = "completed"
       (varies by video duration)
```

### Stale Session Cleanup

- Runs every **1 hour** via scheduler
- Expires upload sessions older than 24 hours
- Cleans up chunk files from R2

---

## 8. Phase 7: Feed Appearance

**File:** `mobile/lib/presentation/feed_screen/feed_screen.dart`

The feed screen listens for upload completion:

```dart
@override
void initState() {
  super.initState();
  UploadProgressService.instance.addListener(_onUploadStateChanged);
}

void _onUploadStateChanged() {
  final state = UploadProgressService.instance.state;
  if (state == UploadState.done) {
    fetchVideos(); // Refresh feed to show new video
  }
}
```

Also shows an uploading card at the top of the feed while upload is in progress:

```dart
if (_isUploading && index == 0) {
  return const _UploadingCardWidget(); // Animated progress card
}
```

---

## 9. File Reference

### Mobile App (Flutter/Dart)

| File | Purpose |
|------|---------|
| `mobile/lib/presentation/upload_screen/upload_screen.dart` | Camera recording & gallery pick entry point |
| `mobile/lib/presentation/upload_screen/preview_video_screen.dart` | Video/photo preview, sound picker, ARSPublishScreen |
| `mobile/lib/presentation/upload_screen/widgets/media_picker_screen.dart` | Gallery grid picker |
| `mobile/lib/presentation/upload_screen/widgets/camera_bottom_area_widget.dart` | Bottom camera controls (record button, tabs) |
| `mobile/lib/presentation/upload_screen/widgets/camera_top_bar_widget.dart` | Top bar (close, flash indicator, timer) |
| `mobile/lib/presentation/upload_screen/widgets/camera_right_tools_widget.dart` | Right-side tools (flash, timer, flip, speed, filters, beautify) |
| `mobile/lib/services/upload_progress_service.dart` | High-level upload orchestrator (singleton, state machine) |
| `mobile/lib/services/upload/upload_service.dart` | Full upload pipeline (validation, compression, chunking, completion) |
| `mobile/lib/services/upload/compression_engine.dart` | Video compression to 480p/540p/720p based on network |
| `mobile/lib/services/upload/chunk_manager.dart` | 5MB chunk splitting, MD5 checksums, resume persistence |
| `mobile/lib/services/upload/progress_tracker.dart` | Speed, ETA, bytes tracking |
| `mobile/lib/services/upload/upload_queue.dart` | Upload queue with sequential processing |
| `mobile/lib/services/upload/thumbnail_compressor.dart` | Thumbnail generation & compression (<200KB) |
| `mobile/lib/services/upload/network_monitor.dart` | WiFi vs cellular detection |
| `mobile/lib/services/upload/validator.dart` | File validation (size, type, existence) |
| `mobile/lib/services/api/video_api.dart` | API client for upload, CRUD, interactions |
| `mobile/lib/services/api_service.dart` | API singleton with token management |
| `mobile/lib/services/ars_video_compression_service.dart` | Simple 720p compression wrapper |
| `mobile/lib/services/draft_service.dart` | Draft persistence (SharedPreferences) |

### Backend (Python/Flask)

| File | Purpose |
|------|---------|
| `backend/routes/user/uploads.py` | Flask API endpoints: `/api/upload/video` (simple), `/api/upload/init` (chunked), `/api/upload/{id}/chunk/{n}`, `/api/upload/{id}/complete`, `/api/upload/{id}/status` |
| `backend/services/upload_session_manager.py` | Chunked upload session lifecycle management |
| `backend/services/chunk_reassembly_service.py` | Chunk concatenation, video record creation |
| `backend/services/video_processor_service.py` | Video transcoding, thumbnail generation, full pipeline |
| `backend/services/hls_encoder_service.py` | HLS segmentation, multi-quality encoding |
| `backend/services/sound_extraction_service.py` | Audio extraction from video |
| `backend/services/fingerprint_service.py` | Sound fingerprinting & deduplication |
| `backend/services/r2_service.py` | Cloudflare R2 S3 storage client |
| `backend/services/image_processor_service.py` | Avatar & cover image processing |
| `backend/jobs/job_queue.py` | Background job queue (Job A fast-path, Job B audio) |
| `backend/services/cleanup_service.py` | Stale session & temp file cleanup |
| `backend/utils/image_processor.py` | Image resize & compression utilities |
| `backend/utils/video_processor.py` | FFmpeg thumbnail & metadata utilities |
| `backend/utils/file_validator.py` | File validation (type, size, content) |
| `backend/utils/r2_path_helper.py` | R2 path generation with sharding |
| `backend/utils/temp_cleaner.py` | Temp file save & cleanup |
| `backend/config.py` | App configuration (R2, JWT, DB, upload limits) |
| `backend/migrations/create_upload_sessions_table.py` | DB migration for upload_sessions table |

---

## 10. Data Flow Diagram

```
USER ACTIONS                     SYSTEM PROCESSING                     STORAGE
══════════════                   ═══════════════════                   ═══════

┌─ Upload Screen ──┐
│ Record / Pick    │
│ video from       │
│ gallery          │
└────────┬─────────┘
         │ XFile
         ▼
┌─ Preview Screen ─┐
│ Preview media    │
│ Add sound        │
│ Edit tools       │
└────────┬─────────┘
         │
         ▼
┌─ ARSPublishScreen ┐
│ Description       │
│ Hashtags          │
│ Privacy settings  │
│ Post / Draft      │
└────────┬─────────┘
         │ "Post" tapped
         ▼
┌─ UploadProgressService ───────┐
│                               │
│  1. Compress video (720p)     │──▶ File compressed
│                               │
│  2. Generate thumbnail (1.5s) │──▶ thumbnail.jpg
│                               │
│  3. Call ApiService.upload    │
│    or UploadService.chunked   │──▶ POST /api/upload/init
│                               │──▶ POST .../chunk/0..N
│                               │──▶ POST .../complete
└────────┬──────────────────────┘
         │
         ▼
┌─ Flask Backend ─────────────────────────────────────┐
│                                                      │
│  POST /api/upload/init                               │
│    └─ UploadSessionManager.create_session()          │──▶ Supabase: upload_sessions
│                                                      │
│  POST /api/upload/{id}/chunk/{n} (×N)               │
│    └─ Store chunk in R2                              │──▶ R2: ars/uploads/{id}/chunk_{n}
│    └─ Update received_chunks array                   │──▶ Supabase: upload_sessions
│                                                      │
│  POST /api/upload/{id}/complete                      │
│    └─ ChunkReassemblyService.reassemble()             │
│       ├─ Download all chunks from R2                 │◀── R2: chunks
│       ├─ Concatenate into single file                │
│       ├─ Upload original video to R2                 │──▶ R2: users/{shard}/.../original.mp4
│       ├─ Upload thumbnail to R2                      │──▶ R2: .../thumbnail.jpg
│       ├─ Create video record in DB                   │──▶ Supabase: videos
│       └─ Enqueue Job A (fast path)                   │
│                                                      │
│  ┌─ Background Jobs ─────────────────────────────┐   │
│  │                                                │   │
│  │  Job A: Fast Path (ENQUEUED)                   │   │
│  │  ┌─────────────────────────────────────────┐   │   │
│  │  │ 1. Download original from R2            │◀──│───│── R2
│  │  │ 2. HLS remux/encode (360p, 480p, 720p)  │   │   │
│  │  │ 3. Upload HLS artifacts in parallel (8) │──▶│───│── R2: hls/
│  │  │ 4. Update DB: status = "ready"          │──▶│───│── Supabase
│  │  │ 5. Enqueue Job B                        │   │   │
│  │  └─────────────────────────────────────────┘   │   │
│  │           ★ VIDEO PLAYABLE IN FEED ★           │   │
│  │                                                │   │
│  │  Job B: Audio Processing (ENQUEUED)            │   │
│  │  ┌─────────────────────────────────────────┐   │   │
│  │  │ 1. Download original from R2            │◀──│───│── R2
│  │  │ 2. Extract audio via ffmpeg             │   │   │
│  │  │ 3. Fingerprint & dedup                  │   │   │
│  │  │ 4. If new sound: upload audio to R2     │──▶│───│── R2: shared/sounds/
│  │  │ 5. Update DB: sound_id, status="completed"│──▶│─│── Supabase
│  │  └─────────────────────────────────────────┘   │   │
│  └────────────────────────────────────────────────┘   │
└────────────────────────────────────────────────────────┘
         │
         ▼
┌─ Feed Screen ────────────┐
│                          │
│  UploadProgressService   │
│  listener detects "done" │
│  → fetchVideos()         │──▶ GET /api/feed/for-you
│                          │
│  New video appears in    │
│  PageView feed           │
│                          │
│  Video plays via HLS     │◀── R2 CDN: hls/manifest.m3u8
│  (master.m3u8)           │
└──────────────────────────┘
```

---

## Key Constants

| Constant | Value | Where |
|----------|-------|-------|
| Chunk size | 5 MB | `ChunkManager.defaultChunkSize` |
| Max concurrent chunks | 3 | `UploadService._maxConcurrentChunks` |
| Max retries per chunk | 5 | `UploadService._maxRetries` |
| Upload parallel threads | 8 | `JobQueue._upload_hls_parallel` |
| Max video file size | 500 MB | `UploadSessionManager.MAX_FILE_SIZE_BYTES` |
| Session TTL | 24 hours | `UploadSessionManager.SESSION_TTL_HOURS` |
| HLS segment duration | ~6s | `HLSEncoderService` |
| Compression: WiFi ≤60s | 720p | `CompressionEngine.selectQuality` |
| Compression: WiFi >60s | 540p | `CompressionEngine.selectQuality` |
| Compression: Cellular | 480p | `CompressionEngine.selectQuality` |
| Thumbnail position | 1.5s | `UploadProgressService._generateVideoThumbnail` |
| Max thumbnail size | 200 KB | `ThumbnailCompressor.maxThumbnailBytes` |

---

## Resume & Reliability Features

1. **Chunk-level retry** — Up to 5 retries with exponential backoff
2. **Duplicate chunk handling** — Backend returns 409 for duplicate chunks (idempotent)
3. **Session resume** — Mobile app queries `GET /api/upload/{id}/status`, skips already-uploaded chunks
4. **Session expiration** — Stale sessions expired after 24 hours, chunks cleaned up
5. **Auto-save draft** — When upload fails, the video is automatically saved as a draft
6. **Checksum validation** — Each chunk has MD5 checksum verified by both client and server
7. **HLS adaptive bitrate** — If user has slow network, player auto-selects lower quality
8. **Parallel upload** — 8 threads for HLS uploads, 3 concurrent chunks for video upload
