import 'package:flutter/material.dart';
import '../../theme/app_theme.dart';
import '../../services/api_service.dart';
import '../../services/wake_lock_service.dart';
import '../../services/ars_video_cache_service.dart';
import '../../services/video_audio_manager.dart';
import '../../services/upload_progress_service.dart';
import '../../services/connectivity_service.dart';
import '../../services/feed_cache_service.dart';
import '../../services/video_download_service.dart';
import '../../services/ad_service.dart';
import '../../widgets/native_ad_widget.dart';
import '../../widgets/feed_branded_loading.dart';
import '../../config/app_config.dart';
import '../../models/video_model.dart';
import './widgets/feed_video_card_widget.dart';
import './widgets/feed_tab_bar_widget.dart';
import './ars_page_physics.dart' show SnappyPagePhysics;

class VideoFeedScreen extends StatefulWidget {
  final List<VideoModel> initialVideos;

  const VideoFeedScreen({super.key, this.initialVideos = const []});

  @override
  State<VideoFeedScreen> createState() => VideoFeedScreenState();
}

class VideoFeedScreenState extends State<VideoFeedScreen> with TickerProviderStateMixin, WidgetsBindingObserver {
  late TabController _tabController;
  late PageController _pageController;
  int _currentVideoIndex = 0;
  int _currentFeedIndex = 0;
  bool _isFeedVisible = true;

  // Video cache service for fast loading
  final ARSVideoCacheService _videoCache = ARSVideoCacheService();

  // Ad service for native ads
  final AdService _adService = AdService();

  // Connectivity monitoring
  final ConnectivityService _connectivity = ConnectivityService();
  bool _isOffline = false;

  List<VideoModel> _forYouVideos = [];
  List<VideoModel> _followingVideos = [];
  List<VideoModel> _trendingVideos = [];
  bool _isLoadingForYou = false;
  bool _isLoadingFollowing = false;
  bool _isLoadingTrending = false;
  bool _hasMoreForYou = true;
  bool _hasMoreFollowing = true;
  bool _hasMoreTrending = true;
  bool _hasError = false;
  String? _errorMessage;
  int _forYouPage = 1;
  int _followingPage = 1;
  int _trendingPage = 1;

  bool get _isLoading {
    switch (_tabController.index) {
      case 0:
        return _isLoadingForYou;
      case 1:
        return _isLoadingFollowing;
      case 2:
        return _isLoadingTrending;
      default:
        return _isLoadingForYou;
    }
  }

  List<VideoModel> get _currentVideos {
    switch (_tabController.index) {
      case 0:
        return _forYouVideos;
      case 1:
        return _followingVideos;
      case 2:
        return _trendingVideos;
      default:
        return _forYouVideos;
    }
  }

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _tabController = TabController(length: 3, vsync: this);
    _pageController = PageController();
    _tabController.addListener(() {
      if (_tabController.indexIsChanging) {
        setState(() {
          _currentVideoIndex = 0;
          _currentFeedIndex = 0;
          _pageController.jumpToPage(0);
        });
        if (_tabController.index == 1 && _followingVideos.isEmpty && !_isLoadingFollowing) {
          _loadFollowingFeed();
        }
        if (_tabController.index == 2 && _trendingVideos.isEmpty && !_isLoadingTrending) {
          _loadTrendingFeed();
        }
      }
    });
    WakeLockService.enable();

    // Listen for connectivity changes
    _connectivity.addListener(_onConnectivityChanged);
    _isOffline = !_connectivity.isOnline;

    // 🚀 Phase 1: show cached feed instantly (zero wait)
    // Phase 2: silently fetch fresh feed in background
    WidgetsBinding.instance.addPostFrameCallback((_) => _bootFeed());

    // Listen for upload completion to auto-refresh feed
    UploadProgressService.instance.addListener(_onUploadStateChanged);
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    UploadProgressService.instance.removeListener(_onUploadStateChanged);
    _connectivity.removeListener(_onConnectivityChanged);
    _tabController.dispose();
    _pageController.dispose();
    WakeLockService.disable();
    super.dispose();
  }

  // Pause video when app goes to background
  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.paused || state == AppLifecycleState.inactive) {
      VideoAudioManager.instance.pauseAll();
      setState(() => _isFeedVisible = false);
    } else if (state == AppLifecycleState.resumed) {
      if (_isFeedVisible) {
        VideoAudioManager.instance.resume();
      }
      setState(() => _isFeedVisible = true);
    }
  }

  // Called by AppShell when tab changes — pause video when leaving feed
  void setVisible(bool visible) {
    if (_isFeedVisible != visible) {
      setState(() => _isFeedVisible = visible);
    }
  }

  bool get _isUploading => UploadProgressService.instance.isActive;

  void _onUploadStateChanged() {
    final state = UploadProgressService.instance.state;
    if (state == UploadState.done) {
      _loadForYouFeed(page: 1);
    }
    if (mounted) setState(() {});
  }

  /// 2-phase boot:
  /// Phase 1 — load cached feed AND config IN PARALLEL (no sequential wait)
  /// Phase 2 — fetch fresh feed silently in background; replace when ready
  Future<void> _bootFeed() async {
    // Phase 1: load cache + config simultaneously — both are independent I/O
    final results = await Future.wait([
      FeedCacheService().loadFeed(),
      AppConfig.instance.ready,
    ]);
    final cached = results[0] as List<VideoModel>;

    if (cached.isNotEmpty && mounted) {
      setState(() {
        _forYouVideos = cached;
        _hasMoreForYou = true;
        _isLoadingForYou = false;
        _hasError = false;
      });
      final urls = cached
          .where((v) => v.videoUrl != null)
          .map((v) => v.videoUrl!)
          .toList();
      // Preload first 2 immediately so video 0 plays and video 1 is ready
      _videoCache.preloadWindow(urls, 0);
    }

    // 🚀 Kick off background download of videos to device storage
    if (cached.isNotEmpty) {
      final urls = cached
          .where((v) => v.videoUrl != null)
          .map((v) => v.videoUrl!)
          .toList();
      VideoDownloadService().preloadVideos(urls, count: 20);
    }

    // Phase 2: fresh fetch (silent if cache already shown)
    if (_connectivity.isOnline) {
      await _loadForYouFeed(page: 1, silent: cached.isNotEmpty);
    } else if (cached.isEmpty && mounted) {
      setState(() {
        _hasError = true;
        _errorMessage = 'No internet connection';
        _isLoadingForYou = false;
      });
    }
  }

  Future<void> _loadForYouFeed({int page = 1, bool silent = false}) async {
    if (!mounted) return;
    if (!silent) {
      setState(() {
        _isLoadingForYou = true;
        _hasError = false;
      });
    }
    try {
      final videos = await ApiService.instance.getForYouFeed(page: page);
      if (!mounted) return;
      setState(() {
        if (page == 1) {
          _forYouVideos = videos;
        } else {
          _forYouVideos.addAll(videos);
        }
        _hasMoreForYou = videos.length >= 10;
        _isLoadingForYou = false;
        _hasError = false;
        _errorMessage = null;
        _isOffline = false;
      });
      // Persist page 1 for offline use
      if (page == 1) {
        FeedCacheService().saveFeed(videos);
        // Preload ads so they're ready when user reaches ad slots
        _adService.preloadAds();
      }
      // 🚀 Download videos to device storage for offline playback
      if (page == 1 && videos.isNotEmpty) {
        final urls = videos
            .where((v) => v.videoUrl != null)
            .map((v) => v.videoUrl!)
            .toList();
        VideoDownloadService().preloadVideos(urls, count: 20);
      }
      // Preload: video 0 plays, video 1 ready instantly, +2..+5 in background
      if (videos.isNotEmpty) {
        final urls = videos
            .where((v) => v.videoUrl != null)
            .map((v) => v.videoUrl!)
            .toList();
        _videoCache.preloadWindow(urls, _currentVideoIndex);
      }
    } catch (e) {
      if (!mounted) return;
      final errorMsg = _getReadableError(e);
      setState(() {
        _isLoadingForYou = false;
        _hasError = _forYouVideos.isEmpty; // only show error if nothing to show
        _errorMessage = errorMsg;
        _isOffline = errorMsg == 'No internet connection';
      });
    }
  }

  Future<void> _loadFollowingFeed({bool refresh = false}) async {
    if (!mounted) return;
    if (refresh) {
      setState(() {
        _followingPage = 1;
        _hasMoreFollowing = true;
        _isLoadingFollowing = true;
      });
    } else {
      setState(() => _isLoadingFollowing = true);
    }
    try {
      final videos = await ApiService.instance.getFollowingFeed(
        page: _followingPage,
      );
      if (!mounted) return;
      setState(() {
        if (refresh || _followingPage == 1) {
          _followingVideos = videos;
        } else {
          _followingVideos.addAll(videos);
        }
        _hasMoreFollowing = videos.length >= 10;
        _isLoadingFollowing = false;
      });
    } catch (_) {
      if (mounted) setState(() => _isLoadingFollowing = false);
    }
  }

  Future<void> _loadTrendingFeed({bool refresh = false}) async {
    if (!mounted) return;
    if (refresh) {
      setState(() {
        _trendingPage = 1;
        _hasMoreTrending = true;
        _isLoadingTrending = true;
      });
    } else {
      setState(() => _isLoadingTrending = true);
    }
    try {
      final videos = await ApiService.instance.getTrendingFeed(
        page: _trendingPage,
      );
      if (!mounted) return;
      setState(() {
        if (refresh || _trendingPage == 1) {
          _trendingVideos = videos;
        } else {
          _trendingVideos.addAll(videos);
        }
        _hasMoreTrending = videos.length >= 10;
        _isLoadingTrending = false;
      });
    } catch (_) {
      if (mounted) setState(() => _isLoadingTrending = false);
    }
  }

  /// Calculate total feed items including ad slots.
  /// Ad slots are inserted at every N-th position.
  int _feedItemCount(int videoCount) {
    int ads = 0;
    for (int i = 1; i <= videoCount; i++) {
      if (AdService().shouldShowAd(i)) ads++;
    }
    return videoCount + ads;
  }

  /// Map a feed index to the actual video index (skip ad slots).
  int _feedToVideoIndex(int feedIndex) {
    int offset = 0;
    for (int i = 1; i <= feedIndex; i++) {
      if (AdService().shouldShowAd(i)) {
        offset++;
      }
    }
    return feedIndex - offset;
  }

  /// Build an ad card for native ads in the feed.
  Widget _buildAdCard({required Key key}) {
    return NativeAdWidget(
      key: key,
      ad: _adService.nextAd(),
    );
  }

  /// Called when user swipes to a new item in the feed.
  /// Follows TikTok's pattern: pause → play → preload → dispose → fetch.
  void _onPageChanged(int index) {
    final feedIndex = _isUploading ? index - 1 : index;
    if (feedIndex < 0) return;

    setState(() {
      _currentFeedIndex = feedIndex;

      // If this is an ad slot, don't update video index — keep last active video
      if (_adService.shouldShowAd(feedIndex)) {
        // Preload next ad to keep pool filled
        _adService.preloadAds(count: 1);
        return;
      }

      final videoIndex = _feedToVideoIndex(feedIndex);
      if (videoIndex >= _currentVideos.length) return;

      final previousIndex = _currentVideoIndex;
      _currentVideoIndex = videoIndex;

      // 1. Pause previous video immediately
      if (previousIndex != videoIndex) {
        _pauseVideo(previousIndex);
      }

      // 2. Seek to zero and play new video from the beginning
      _playVideo(videoIndex);

      // 3. Preload 3 ahead, keep 2 behind
      _preloadAhead(videoIndex);

      // 4. Dispose controllers outside the keep window to free memory
      _disposeBehind(videoIndex);

      // 5. Fetch more videos if running low (trigger at N-5)
      _fetchNextBatchIfNeeded(videoIndex);
    });
  }

  /// Pause the video that was previously playing.
  /// Force-pauses through the cache service to ensure immediate stop.
  void _pauseVideo(int previousIndex) {
    final videos = _currentVideos;
    if (previousIndex < videos.length) {
      final url = videos[previousIndex].videoUrl;
      if (url != null) {
        _videoCache.pauseController(url);
      }
    }
  }

  /// Seek to zero and play the video at the given index.
  /// Ensures the video starts from the beginning every time it becomes active.
  void _playVideo(int index) {
    final videos = _currentVideos;
    if (index >= videos.length) return;
    final url = videos[index].videoUrl;
    if (url != null) {
      _videoCache.seekToZeroAndPlay(url);
    }
  }

  /// Preload up to 3 videos ahead so the next swipe is instant.
  /// Keep 2 behind in case the user swipes back.
  void _preloadAhead(int currentIndex) {
    final videos = _currentVideos;
    if (videos.isEmpty || currentIndex >= videos.length) return;

    final urls = videos
        .where((v) => v.videoUrl != null)
        .map((v) => v.videoUrl!)
        .toList();

    _videoCache.preloadWindow(urls, currentIndex);
  }

  /// Dispose controllers more than 2 behind the current video to free memory.
  /// Keeps [currentIndex - 2 .. currentIndex + 4] alive at all times.
  void _disposeBehind(int currentIndex) {
    final videos = _currentVideos;
    if (videos.isEmpty || currentIndex >= videos.length) return;

    final urls = videos
        .where((v) => v.videoUrl != null)
        .map((v) => v.videoUrl!)
        .toList();

    _videoCache.disposeOutsideWindow(urls, currentIndex);
  }

  /// Fetch the next batch of videos when user is near the end of the list.
  void _fetchNextBatchIfNeeded(int currentIndex) {
    final videos = _currentVideos;
    if (currentIndex < videos.length - 5) return;

    if (_tabController.index == 0 && _hasMoreForYou && !_isLoadingForYou) {
      _forYouPage++;
      _loadForYouFeed(page: _forYouPage);
    } else if (_tabController.index == 1 &&
        _hasMoreFollowing &&
        !_isLoadingFollowing) {
      _followingPage++;
      _loadFollowingFeed();
    } else if (_tabController.index == 2 &&
        _hasMoreTrending &&
        !_isLoadingTrending) {
      _trendingPage++;
      _loadTrendingFeed();
    }
  }

  /// Returns a user-readable error message from any exception
  String _getReadableError(Object error) {
    final msg = error.toString().toLowerCase();
    if (msg.contains('socketexception') ||
        msg.contains('connection refused') ||
        msg.contains('network is unreachable') ||
        msg.contains('connection closed before') ||
        msg.contains('timeout') ||
        msg.contains('no address associated') ||
        msg.contains('host lookup') ||
        msg.contains('dns')) {
      return 'No internet connection';
    }
    if (msg.contains('500') || msg.contains('server error')) {
      return 'Server error. Try again later';
    }
    if (msg.contains('404')) {
      return 'Content not found';
    }
    if (msg.contains('unauthorized') || msg.contains('401')) {
      return 'Session expired. Please log in again';
    }
    return 'Couldn\'t load feed. Pull to retry';
  }

  /// Called when connectivity changes — auto-retry if we just reconnected
  void _onConnectivityChanged() {
    if (!mounted) return;
    final wasOffline = _isOffline;
    final nowOnline = _connectivity.isOnline;

    setState(() => _isOffline = !nowOnline);

    // Auto-retry feed loading when connection is restored
    if (wasOffline && nowOnline && _hasError) {
      _loadForYouFeed(page: 1);
    }
  }

  Future<void> _onRefresh() async {
    if (!_connectivity.isOnline) {
      if (mounted) {
        setState(() {
          _hasError = true;
          _errorMessage = 'No internet connection';
        });
      }
      return;
    }
    if (_tabController.index == 0) {
      await _loadForYouFeed(page: 1);
    } else if (_tabController.index == 1) {
      await _loadFollowingFeed(refresh: true);
    } else {
      await _loadTrendingFeed(refresh: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.black,
      extendBody: true,
      body: Stack(
        children: [
          // 🚀 Show feed PageView immediately (empty state handled gracefully)
          _currentVideos.isEmpty
              ? (_hasError
                  ? _ErrorState(
                      message: _errorMessage,
                      onRetry: () => _loadForYouFeed(page: 1),
                    )
                  : _isLoading
                      ? const FeedBrandedLoading()
                      : const _EmptyState())
              : RefreshIndicator(
                  onRefresh: _onRefresh,
                  color: AppTheme.primary,
                  backgroundColor: AppTheme.surface,
                  displacement: 40,
                  child          : PageView.builder(
                    controller: _pageController,
                    scrollDirection: Axis.vertical,
                    physics: const SnappyPagePhysics(),
                    onPageChanged: _onPageChanged,
                    // Native ads are inserted at regular intervals.
                    // itemCount includes videos + upload card + ad slots
                    itemCount: _feedItemCount(_currentVideos.length) + (_isUploading ? 1 : 0),
                    allowImplicitScrolling: true,
                    itemBuilder: (context, index) {
                      if (_isUploading && index == 0) {
                        return const _UploadingCardWidget();
                      }
                      final feedIndex = _isUploading ? index - 1 : index;
                      // Check if this slot should show an ad
                      if (_adService.shouldShowAd(feedIndex)) {
                        return _buildAdCard(
                          key: ValueKey('ad_$feedIndex'),
                        );
                      }
                      // Map feed index to actual video index (skip ad slots)
                      final videoIndex = _feedToVideoIndex(feedIndex);
                      if (videoIndex >= _currentVideos.length || videoIndex < 0) {
                        return const SizedBox.shrink();
                      }
                        // Use the item's own feedIndex, not _currentFeedIndex (which lags).
                      final isItemAd = _adService.shouldShowAd(feedIndex);
                      return FeedVideoCardWidget(
                        key: ValueKey(_currentVideos[videoIndex].id),
                        video: _currentVideos[videoIndex],
                        isActive: videoIndex == _currentVideoIndex && _isFeedVisible && !isItemAd,
                        onLike: () {},
                        onFollow: () {},
                        showActionButtons: true,
                      );
                    },
                  ),
                ),
          // Offline banner at top (when feed already loaded but lost connection)
          if (_isOffline && _currentVideos.isNotEmpty)
            Positioned(
              top: 0,
              left: 0,
              right: 0,
              child: SafeArea(
                bottom: false,
                child: _OfflineBanner(),
              ),
            ),
          // Tab bar at top
          Positioned(
            top: 0,
            left: 0,
            right: 0,
            child: SafeArea(
              bottom: false,
              child: _isOffline && _currentVideos.isNotEmpty
                  ? const SizedBox.shrink() // hide tab bar when offline banner shows
                  : FeedTabBarWidget(tabController: _tabController),
            ),
          ),
        ],
      ),
    );
  }
}

class _ErrorState extends StatelessWidget {
  final String? message;
  final VoidCallback onRetry;
  const _ErrorState({this.message, required this.onRetry});

  @override
  Widget build(BuildContext context) {
    final isOffline = message == 'No internet connection';
    return Container(
      color: Colors.black,
      child: Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(
              isOffline ? Icons.wifi_off_rounded : Icons.cloud_off_rounded,
              color: Colors.white.withAlpha(80),
              size: 56,
            ),
            const SizedBox(height: 20),
            Text(
              message ?? 'Couldn\'t load feed',
              textAlign: TextAlign.center,
              style: TextStyle(
                fontFamily: 'Manrope',
                fontSize: 16,
                color: Colors.white.withAlpha(180),
                fontWeight: FontWeight.w600,
              ),
            ),
            if (isOffline) const SizedBox(height: 8),
            if (isOffline)
              Text(
                'Connect to the internet to watch videos',
                textAlign: TextAlign.center,
                style: TextStyle(
                  fontFamily: 'Manrope',
                  fontSize: 13,
                  color: Colors.white.withAlpha(60),
                ),
              ),
            const SizedBox(height: 28),
            GestureDetector(
              onTap: onRetry,
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 28, vertical: 12),
                decoration: BoxDecoration(
                  gradient: AppTheme.primaryGradient,
                  borderRadius: BorderRadius.circular(24),
                ),
                child: Text(
                  isOffline ? 'Try Again' : 'Retry',
                  style: TextStyle(
                    fontFamily: 'Manrope',
                    color: Colors.white,
                    fontWeight: FontWeight.w700,
                    fontSize: 14,
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Shown when the feed has loaded but no videos are available.
class _EmptyState extends StatelessWidget {
  const _EmptyState();

  @override
  Widget build(BuildContext context) {
    return Container(
      color: Colors.black,
      child: Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(
              Icons.videocam_off_rounded,
              color: Colors.white.withAlpha(80),
              size: 56,
            ),
            const SizedBox(height: 20),
            Text(
              'No videos yet',
              textAlign: TextAlign.center,
              style: TextStyle(
                fontFamily: 'Manrope',
                fontSize: 16,
                color: Colors.white.withAlpha(180),
                fontWeight: FontWeight.w600,
              ),
            ),
            const SizedBox(height: 8),
            Text(
              'Check back later for new content',
              textAlign: TextAlign.center,
              style: TextStyle(
                fontFamily: 'Manrope',
                fontSize: 13,
                color: Colors.white.withAlpha(60),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Thin offline banner shown at the top when connection is lost
/// but feed content is already loaded and playing.
class _OfflineBanner extends StatelessWidget {
  const _OfflineBanner();

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: EdgeInsets.only(
        top: MediaQuery.of(context).padding.top + 8,
        bottom: 8,
        left: 16,
        right: 16,
      ),
      decoration: const BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [Color(0xCC000000), Colors.transparent],
        ),
      ),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Icon(
            Icons.wifi_off_rounded,
            color: Colors.white.withAlpha(150),
            size: 16,
          ),
          const SizedBox(width: 8),
          Text(
            'No internet connection',
            style: TextStyle(
              fontFamily: 'Manrope',
              fontSize: 12,
              color: Colors.white.withAlpha(150),
              fontWeight: FontWeight.w500,
            ),
          ),
        ],
      ),
    );
  }
}

class _UploadingCardWidget extends StatelessWidget {
  const _UploadingCardWidget();

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: UploadProgressService.instance,
      builder: (context, _) {
        final service = UploadProgressService.instance;
        final progress = service.progress;
        final state = service.state;
        final percentage = (progress * 100).toInt();

        String statusText;
        if (state == UploadState.compressing) {
          statusText = 'Processing...';
        } else if (state == UploadState.uploading) {
          statusText = 'Uploading $percentage%';
        } else if (state == UploadState.done) {
          statusText = 'Done!';
        } else {
          statusText = 'Preparing...';
        }

        return Container(
          color: Colors.black,
          child: Center(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                SizedBox(
                  width: 80,
                  height: 80,
                  child: Stack(
                    alignment: Alignment.center,
                    children: [
                      CircularProgressIndicator(
                        value: state == UploadState.compressing ? null : progress,
                        strokeWidth: 3,
                        color: AppTheme.primary,
                        backgroundColor: Colors.white.withAlpha(30),
                      ),
                  Text(
                    state == UploadState.compressing ? '...' : '$percentage%',
                    style: TextStyle(
                      fontFamily: 'Manrope',
                      fontSize: 18,
                      fontWeight: FontWeight.w700,
                      color: Colors.white,
                    ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 16),
                Text(
                  statusText,
                  style: TextStyle(
                    fontFamily: 'Manrope',
                    fontSize: 14,
                    fontWeight: FontWeight.w600,
                    color: Colors.white70,
                  ),
                ),
                const SizedBox(height: 8),
                Text(
                  'Your video will appear here',
                  style: TextStyle(
                    fontFamily: 'Manrope',
                    fontSize: 12,
                    color: Colors.white38,
                  ),
                ),
              ],
            ),
          ),
        );
      },
    );
  }
}
