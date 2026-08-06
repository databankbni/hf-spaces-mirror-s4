import 'dart:io' if (dart.library.io) 'dart:io';
import 'dart:ui' as ui;

import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:cached_network_image/cached_network_image.dart';
import '../../../theme/app_theme.dart';
import '../../../models/video_model.dart';
import '../../../services/draft_service.dart';
import '../../../presentation/video/ars_video_player_screen.dart';
import '../../../presentation/drafts_screen/drafts_screen.dart';

class ProfileContentTabsWidget extends StatelessWidget {
  final TabController tabController;
  final List<VideoModel> videos;
  final bool isOwnProfile;
  final List<VideoModel> likedVideos;
  final List<VideoModel> savedVideos;
  final bool isLoadingLiked;
  final bool isLoadingSaved;

  const ProfileContentTabsWidget({
    super.key,
    required this.tabController,
    required this.videos,
    required this.isOwnProfile,
    this.likedVideos = const [],
    this.savedVideos = const [],
    this.isLoadingLiked = false,
    this.isLoadingSaved = false,
  });

  @override
  Widget build(BuildContext context) {
    return TabBarView(
      controller: tabController,
      children: [
        _VideoGridSliver(videos: videos, isOwnProfile: isOwnProfile),
        _VideoGridSliver(
          videos: likedVideos,
          emptyMessage: 'No liked videos yet',
          isLoading: isLoadingLiked,
          isOwnProfile: false,
        ),
        isOwnProfile
            ? _VideoGridSliver(
                videos: savedVideos,
                emptyMessage: 'No saved videos yet',
                isLoading: isLoadingSaved,
                isOwnProfile: false,
              )
            : _buildPrivateSliver(),
      ],
    );
  }

  /// A non-scrollable tab for the private/locked view.
  Widget _buildPrivateSliver() {
    // Private tab: no scrollable content needed — just a centered lock icon.
    // Wrap in CustomScrollView so NestedScrollView.overlap works.
    return Builder(builder: (context) {
      return CustomScrollView(
        slivers: [
          SliverOverlapAbsorber(
            handle: NestedScrollView.sliverOverlapAbsorberHandleFor(context),
            sliver: SliverToBoxAdapter(child: Container(height: 0)),
          ),
          SliverFillRemaining(
            child: Center(
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  const Icon(
                    Icons.lock_outline_rounded,
                    color: AppTheme.textMuted,
                    size: 48,
                  ),
                  const SizedBox(height: 12),
                  Text(
                    'Private videos',
                    style: GoogleFonts.manrope(
                      fontSize: 15,
                      color: AppTheme.textMuted,
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      );
    });
  }
}

// ─── Reusable thumbnail builder ──────────────────────────────────────────────

Widget _buildGridThumbnail({
  required VideoModel video,
  required VoidCallback onTap,
  required String Function(int) formatCount,
}) {
  return GestureDetector(
    onTap: onTap,
    child: ClipRRect(
      borderRadius: BorderRadius.circular(4),
      child: Stack(
        fit: StackFit.expand,
        children: [
          video.thumbnailUrl != null && video.thumbnailUrl!.isNotEmpty
              ? CachedNetworkImage(
                  imageUrl: video.thumbnailUrl!,
                  fit: BoxFit.cover,
                  placeholder: (_, __) =>
                      Container(color: AppTheme.surfaceVariant),
                  errorWidget: (_, __, ___) =>
                      Container(color: AppTheme.surfaceVariant, child: const Icon(
                        Icons.play_circle_outline_rounded,
                        color: AppTheme.textMuted,
                        size: 24,
                      )),
                )
              : Container(
                  color: AppTheme.surfaceVariant,
                  child: const Icon(
                    Icons.play_circle_outline_rounded,
                    color: AppTheme.textMuted,
                    size: 24,
                  ),
                ),
          Positioned.fill(
            child: DecoratedBox(
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topCenter,
                  end: Alignment.bottomCenter,
                  colors: [
                    Colors.transparent,
                    Colors.black.withAlpha(160),
                  ],
                ),
              ),
            ),
          ),
          Positioned(
            bottom: 6,
            left: 6,
            child: Row(
              children: [
                Container(
                  width: 16,
                  height: 16,
                  decoration: BoxDecoration(
                    color: AppTheme.primary.withAlpha(180),
                    shape: BoxShape.circle,
                  ),
                  child: const Icon(
                    Icons.play_arrow_rounded,
                    color: Colors.white,
                    size: 12,
                  ),
                ),
                const SizedBox(width: 4),
                Text(
                  formatCount(video.viewsCount),
                  style: GoogleFonts.manrope(
                    fontSize: 11,
                    color: Colors.white,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    ),
  );
}

// ─── Sliver-based video grid (for all tabs) ──────────────────────────────────

class _VideoGridSliver extends StatefulWidget {
  final List<VideoModel> videos;
  final String emptyMessage;
  final bool isLoading;
  final bool isOwnProfile;

  const _VideoGridSliver({
    required this.videos,
    this.emptyMessage = 'No videos yet',
    this.isLoading = false,
    this.isOwnProfile = false,
  });

  @override
  State<_VideoGridSliver> createState() => _VideoGridSliverState();
}

class _VideoGridSliverState extends State<_VideoGridSliver> with WidgetsBindingObserver {
  int _draftCount = 0;
  String? _latestDraftPath;
  bool _latestDraftIsVideo = false;

  @override
  void initState() {
    super.initState();
    if (widget.isOwnProfile) {
      _loadDraftCount();
      DraftService.draftsChangedNotifier.addListener(_onDraftsChanged);
      WidgetsBinding.instance.addObserver(this);
    }
  }

  @override
  void dispose() {
    if (widget.isOwnProfile) {
      DraftService.draftsChangedNotifier.removeListener(_onDraftsChanged);
      WidgetsBinding.instance.removeObserver(this);
    }
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed && widget.isOwnProfile) {
      _loadDraftCount();
    }
  }

  void _onDraftsChanged() => _loadDraftCount();

  Future<void> _loadDraftCount() async {
    if (!widget.isOwnProfile) return;
    final drafts = await DraftService.loadDrafts();
    final count = drafts.length;
    String? latestPath;
    bool latestIsVideo = false;
    if (drafts.isNotEmpty) {
      latestPath = drafts.first.filePath;
      latestIsVideo = drafts.first.isVideo;
    }
    if (mounted) {
      setState(() {
        _draftCount = count;
        _latestDraftPath = latestPath;
        _latestDraftIsVideo = latestIsVideo;
      });
    }
  }

  void _openVideoPlayer(List<VideoModel> vids, int startIndex) {
    Navigator.of(context, rootNavigator: true).push(
      MaterialPageRoute(
        builder: (_) => ArsVideoPlayerScreen(videos: vids, initialIndex: startIndex),
      ),
    );
  }

  String _formatCount(int count) {
    if (count >= 1000000) return '${(count / 1000000).toStringAsFixed(1)}M';
    if (count >= 1000) return '${(count / 1000).toStringAsFixed(1)}K';
    return count.toString();
  }

  @override
  Widget build(BuildContext context) {
    final showDrafts = widget.isOwnProfile && _draftCount > 0;
    final totalItems = widget.videos.length + (showDrafts ? 1 : 0);

    // ── Empty state ───────────────────────────────────────────────────
    if (widget.isLoading) {
      return const Center(child: CircularProgressIndicator(color: AppTheme.primary));
    }

    // ── Sliver grid with overlap absorber for NestedScrollView ────────
    return Builder(builder: (ctx) {
      return CustomScrollView(
        slivers: [
          SliverOverlapAbsorber(
            handle: NestedScrollView.sliverOverlapAbsorberHandleFor(ctx),
            sliver: SliverToBoxAdapter(child: Container(height: 0)),
          ),
          if (widget.videos.isEmpty && !showDrafts)
            SliverFillRemaining(
              child: Center(
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    const Icon(Icons.video_library_outlined,
                        color: AppTheme.textMuted, size: 48),
                    const SizedBox(height: 12),
                    Text(widget.emptyMessage,
                        style: GoogleFonts.manrope(
                            fontSize: 15, color: AppTheme.textMuted)),
                  ],
                ),
              ),
            )
          else
            SliverPadding(
              padding: const EdgeInsets.all(1),
              sliver: SliverGrid(
                gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                  crossAxisCount: 3,
                  crossAxisSpacing: 1,
                  mainAxisSpacing: 1,
                  childAspectRatio: 9 / 16,
                ),
                delegate: SliverChildBuilderDelegate(
                  (context, index) {
                    // Drafts folder card
                    if (showDrafts && index == 0) {
                      return _DraftsFolderCard(
                        draftCount: _draftCount,
                        latestDraftPath: _latestDraftPath,
                        latestDraftIsVideo: _latestDraftIsVideo,
                        onTap: () {
                          Navigator.of(context, rootNavigator: true)
                              .push(MaterialPageRoute(
                                  builder: (_) => const DraftsScreen()))
                              .then((_) => _loadDraftCount());
                        },
                      );
                    }

                    final videoIndex = showDrafts ? index - 1 : index;
                    final video = widget.videos[videoIndex];
                    return _buildGridThumbnail(
                      video: video,
                      onTap: () => _openVideoPlayer(widget.videos, videoIndex),
                      formatCount: _formatCount,
                    );
                  },
                  childCount: totalItems,
                ),
              ),
            ),
          // Bottom safe area padding
          const SliverToBoxAdapter(
            child: SizedBox(height: 90),
          ),
        ],
      );
    });
  }
}

// ─── Drafts Folder Card ───────────────────────────────────────────────────────

class _DraftsFolderCard extends StatelessWidget {
  final int draftCount;
  final String? latestDraftPath;
  final bool latestDraftIsVideo;
  final VoidCallback onTap;

  const _DraftsFolderCard({
    required this.draftCount,
    required this.onTap,
    this.latestDraftPath,
    this.latestDraftIsVideo = false,
  });

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: Stack(
        fit: StackFit.expand,
        children: [
          if (latestDraftPath != null && !latestDraftIsVideo)
            ImageFiltered(
              imageFilter: ui.ImageFilter.blur(sigmaX: 3, sigmaY: 3),
              child: Image.file(
                File(latestDraftPath!),
                fit: BoxFit.cover,
                errorBuilder: (_, __, ___) =>
                    Container(color: const Color(0xFF1A1A1A)),
              ),
            )
          else
            Container(color: const Color(0xFF1A1A1A)),
          Container(color: Colors.black.withAlpha(140)),
          Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Container(
                width: 48,
                height: 48,
                decoration: BoxDecoration(
                  color: Colors.white.withAlpha(20),
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: Colors.white.withAlpha(50), width: 1),
                ),
                child: const Icon(Icons.bookmark_rounded,
                    color: Colors.white, size: 24),
              ),
              const SizedBox(height: 10),
              Text('Drafts',
                  style: GoogleFonts.manrope(
                      fontSize: 14,
                      fontWeight: FontWeight.w700,
                      color: Colors.white)),
              const SizedBox(height: 2),
              Text('$draftCount',
                  style: GoogleFonts.manrope(
                      fontSize: 12,
                      fontWeight: FontWeight.w600,
                      color: Colors.white70)),
            ],
          ),
        ],
      ),
    );
  }
}
