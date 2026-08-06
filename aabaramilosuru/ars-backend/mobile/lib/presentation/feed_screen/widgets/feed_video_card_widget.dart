import 'dart:async';
import 'dart:math' as math;

import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:video_player/video_player.dart';
import 'package:cached_network_image/cached_network_image.dart';

import '../../../theme/app_theme.dart';
import '../../../models/video_model.dart';
import '../../../services/api_service.dart';
import '../../../services/ars_video_cache_service.dart';
import '../../../services/video_download_service.dart';
import '../../../services/video_audio_manager.dart';
import '../../../services/auth_service.dart';
import '../../../services/reward_service.dart';
import '../../../services/ad_manager.dart';
import '../../../widgets/auth_modal_widget.dart';
import '../../video/comments_sheet.dart';
import '../../video/share_sheet.dart';
import 'feed_action_buttons.dart';
import 'feed_branded_placeholder.dart';
import 'feed_gradient_overlays.dart';
import '../../../models/user_level.dart' show UserLevel;

/// Video card for the home feed.
///
/// Robustness goals (this is the rebuild that fixes "black home feed"):
///   • Background is a soft gradient — even if BOTH the thumbnail
///     and the video surface fail to render, the card stays visible.
///   • Thumbnail is shown until the underlying VideoPlayer reports a
///     valid first-frame size. We never silently swap a black texture
///     over a still-loading frame.
///   • A safety timer force-keeps the thumbnail for at least 4 s, so
///     even on a slow network the user always sees *something*.
class FeedVideoCardWidget extends StatefulWidget {
  final VideoModel video;
  final bool isActive;
  final VoidCallback? onLike;
  final VoidCallback? onFollow;
  final bool showActionButtons;
  final bool showBottomInfo;

  const FeedVideoCardWidget({
    super.key,
    required this.video,
    required this.isActive,
    this.onLike,
    this.onFollow,
    this.showActionButtons = true,
    this.showBottomInfo = true,
  });

  @override
  State<FeedVideoCardWidget> createState() => _FeedVideoCardWidgetState();
}

class _FeedVideoCardWidgetState extends State<FeedVideoCardWidget>
    with TickerProviderStateMixin, AutomaticKeepAliveClientMixin {
  @override
  bool get wantKeepAlive => true;

  // ── Video state ──────────────────────────────────────────────────────────
  VideoPlayerController? _controller;
  bool _isInitialized = false;
  String? _effectiveUrl;
  bool _isPlaying = false;
  bool _isMuted = false;
  bool _showThumbnail = true;
  bool _isBuffering = false;

  bool _isPlayingFromCache = false;

  bool _firstFrameRendered = false;
  bool _awaitingFirstFrame = false;

  // ── Overlay state ────────────────────────────────────────────────────────
  bool _showOverlay = false;
  bool _showPlayIcon = false;
  bool _showHeartAnim = false;
  /// Rendered over the thumbnail when the controller never produced
  /// a valid frame within the safety window.
  bool _showStuckOverlay = false;

  late AnimationController _soundSpinController;

  /// Safety net: never hide thumbnail faster than this, even if
  /// the video controller reports "playing but 0×0".
  Timer? _thumbnailSafetyTimer;

  DateTime? _watchStartTime;

  double _watchProgress = 0.0;
  bool _rewardClaimed = false;
  late AnimationController _heartAnimController;
  late Animation<double> _heartScale;
  late Animation<double> _heartOpacity;
  late AnimationController _heartParticlesController;

  late AnimationController _playIconController;
  late Animation<double> _playIconScale;
  late Animation<double> _playIconOpacity;

  late AnimationController _avatarRingController;

  late AnimationController _overlayFadeController;
  late Animation<double> _overlayFade;

  late VideoModel _video;

  @override
  void initState() {
    super.initState();
    _video = widget.video;

    _overlayFadeController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 350),
    );
    _overlayFade = CurvedAnimation(
      parent: _overlayFadeController,
      curve: Curves.easeOutCubic,
    );

    _heartAnimController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 900),
    );

    _heartParticlesController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 600),
    );

    _playIconController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 350),
    );
    _playIconScale = Tween<double>(begin: 0.0, end: 1.0).animate(
      CurvedAnimation(parent: _playIconController, curve: Curves.easeOutBack),
    );
    _playIconOpacity = Tween<double>(begin: 1.0, end: 0.0).animate(
      CurvedAnimation(parent: _playIconController, curve: Curves.easeOutCubic),
    );

    _avatarRingController = AnimationController(
      vsync: this,
      duration: const Duration(seconds: 4),
    )..repeat();

    _soundSpinController = AnimationController(
      vsync: this,
      duration: const Duration(seconds: 4),
    );


    if (widget.isActive) {
      final url = _playbackUrl;
      if (url.isNotEmpty) {
        final cached = ARSVideoCacheService().isCached(url);
        if (cached) {
          _showThumbnail = true;
          _firstFrameRendered = false;
          _awaitingFirstFrame = true;
        }
      }
    }

    _isMuted = VideoAudioManager.instance.isMuted;
    _updateSoundSpin(widget.isActive && !_isMuted);

    _heartScale = TweenSequence([
      TweenSequenceItem(tween: Tween(begin: 0.0, end: 1.5), weight: 30),
      TweenSequenceItem(tween: Tween(begin: 1.5, end: 1.0), weight: 25),
      TweenSequenceItem(tween: Tween(begin: 1.0, end: 1.2), weight: 15),
      TweenSequenceItem(tween: Tween(begin: 1.2, end: 0.8), weight: 30),
    ]).animate(_heartAnimController);

    _heartOpacity = TweenSequence([
      TweenSequenceItem(tween: Tween(begin: 0.0, end: 1.0), weight: 15),
      TweenSequenceItem(tween: Tween(begin: 1.0, end: 1.0), weight: 55),
      TweenSequenceItem(tween: Tween(begin: 1.0, end: 0.0), weight: 30),
    ]).animate(_heartAnimController);

    if (_video.hlsManifestUrl != null || _video.videoUrl != null) {
      _startWatchTimer();
      if (mounted) {
        setState(() => _showOverlay = true);
        _overlayFadeController.forward();
      }
      _initVideo();
    }
  }

  @override
  void didUpdateWidget(FeedVideoCardWidget oldWidget) {
    super.didUpdateWidget(oldWidget);
    _video = widget.video;

    final newUrl = _playbackUrl;
    final oldUrl = _resolveUrl(oldWidget.video);

    // Case 1: the underlying video changed (different URL) → re-init.
    if (newUrl != oldUrl && newUrl.isNotEmpty) {
      _startWatchTimer();
      _initVideo();
      _overlayFadeController.forward();
      return;
    }

    // Case 2: same video, isActive flipped → drive play/pause
    // synchronously. This is the hot path on scroll and on
    // app-resume / tab-restore.
    if (widget.isActive != oldWidget.isActive) {
      if (widget.isActive) {
        _ensurePlaying();
      } else {
        _pauseAndReset();
      }
    }
  }

  String _resolveUrl(VideoModel v) {
    if (v.hlsManifestUrl != null && v.hlsManifestUrl!.isNotEmpty) {
      return v.hlsManifestUrl!;
    }
    return v.videoUrl ?? '';
  }

  /// Synchronous path called when the same video becomes active again
  /// after a scroll, tab restore, or app resume. Skips the await on
  /// `ARSVideoCacheService().getController()` so the play() fires on
  /// the same frame the widget becomes visible — eliminates the
  /// "fast scroll lag" bug.
  void _ensurePlaying() {
    _startWatchTimer();
    final ctrl = _controller;
    if (ctrl == null || !ctrl.value.isInitialized) {
      // No controller yet → kick off a fresh init path.
      if (_playbackUrl.isNotEmpty) {
        _initVideo();
        _overlayFadeController.forward();
      }
      return;
    }
    try {
      VideoAudioManager.instance.claim(ctrl);
      _isMuted = VideoAudioManager.instance.isMuted;
      ctrl.setVolume(_isMuted ? 0.0 : 1.0);
      if (!ctrl.value.isPlaying) {
        // Belt-and-suspenders: seek to 0 first, then play. On some
        // Android HLS streams the surface is detached after pause,
        // and seekTo(0) is what re-binds the texture.
        try {
          ctrl.seekTo(Duration.zero);
        } catch (_) {}
        // BUG FIX: play() returns a Future; wrap so transient decoder
        // errors don't bubble unhandled. _schedulePlayProbe gives us a
        // single recovery shot if isPlaying never flips true.
        ctrl.play().catchError((_) {});
        _schedulePlayProbe();
      }
    } catch (_) {}

    _startThumbnailSafetyTimer();
    _overlayFadeController.forward();
    setState(() {
      _firstFrameRendered = false;
      _awaitingFirstFrame = true;
      _showStuckOverlay = false;
      if (mounted) {
        _isPlaying = true;
        _showOverlay = true;
      }
    });
  }

  /// Synchronous pause/seek-to-zero when the card becomes inactive
  /// (scroll past, tab change, app background).
  void _pauseAndReset() {
    _stopWatchTimerAndRecord();
    final ctrl = _controller;
    if (ctrl != null) {
      try {
        VideoAudioManager.instance.release(ctrl);
      } catch (_) {}
      try {
        ctrl.pause();
      } catch (_) {}
      try {
        ctrl.seekTo(Duration.zero);
      } catch (_) {}
    }
    _overlayFadeController.reverse();
    setState(() {
      _isPlaying = false;
      _showOverlay = false;
    });
  }

  /// Best URL for playback — HLS preferred for adaptive bitrate,
  /// fall back to the original MP4 URL.
  String get _playbackUrl {
    if (_video.hlsManifestUrl != null && _video.hlsManifestUrl!.isNotEmpty) {
      return _video.hlsManifestUrl!;
    }
    return _video.videoUrl ?? '';
  }

  Future<void> _initVideo() async {
    final url = _playbackUrl;
    if (url.isEmpty) {
      // No URL — keep thumbnail forever (better than black video).
      return;
    }
    _effectiveUrl = url;
    try {
      _firstFrameRendered = false;
      _awaitingFirstFrame = false;

      _controller = await ARSVideoCacheService().getController(url);
      _isPlayingFromCache = VideoDownloadService().isDownloaded(url);

      _isMuted = VideoAudioManager.instance.isMuted;
      _controller!.setVolume(_isMuted ? 0.0 : 1.0);

      _controller!.removeListener(_onVideoStateChanged);
      _controller!.removeListener(_onFirstFrame);
      _controller!.addListener(_onVideoStateChanged);
      _controller!.addListener(_onFirstFrame);
      // BUG FIX: VideoPlayerController.addListener only fires on CHANGE.
      // If the controller is already past our hide-threshold when we attach,
      // the first-frame event is missed and the thumbnail stays forever.
      // Probe synchronously so the listener path isn't raced by the async
      // initialize() window we just awaited.
      _onFirstFrame();
      if (widget.isActive && mounted) {
        VideoAudioManager.instance.claim(_controller!);
        if (!_controller!.value.isPlaying) {
          // BUG FIX: some Android HLS surfaces stay detached for ~200-400ms
          // after initialize(); without a probe the player never reports
          // isPlaying and the user sees a frozen black tile. _schedulePlayProbe
          // re-issues seekTo(0)+play() if we still aren't playing after 600ms.
          _controller!.play().catchError((_) {});
          _schedulePlayProbe();
        }
        _startThumbnailSafetyTimer();
        setState(() {
          _isInitialized = true;
          _isPlaying = true;
          _awaitingFirstFrame = true;
          _showThumbnail = true; // keep until _onFirstFrame confirms
        });
      } else if (mounted) {
        setState(() => _isInitialized = true);
      }
    } catch (_) {
      if (mounted) setState(() => _isInitialized = false);
      // Keep thumbnail visible — never expose a black video texture.
    }
  }

  /// Safety timer.
  ///
  /// IMPORTANT: we do NOT force-hide the thumbnail here. On some
  /// Android HLS streams the controller briefly reports `isPlaying=true`
  /// but the surface stays at 0×0 — if we ripped the thumbnail away,
  /// the user would see a pure-black video tile until refresh.
  ///
  /// Instead, after 4 s show a "tap to retry" affordance over the
  /// thumbnail (which is still visible).
  void _startThumbnailSafetyTimer() {
    _thumbnailSafetyTimer?.cancel();
    _thumbnailSafetyTimer = Timer(const Duration(seconds: 4), () {
      if (mounted && _showThumbnail && _isInitialized && _controller != null) {
        final stillEmpty = _controller!.value.size.width == 0 ||
            _controller!.value.size.height == 0;
        if (stillEmpty && !_firstFrameRendered) {
          setState(() => _showStuckOverlay = true);
        }
      }
    });
  }

  /// BUG FIX: belt-and-suspenders recovery for stuck HLS playback.
  ///
  /// After we issue `controller.play()`, on some Android HLS streams the
  /// surface stays detached and `isPlaying` never flips to true. After
  /// 600 ms, if we still aren't playing AND we're visible, re-bind the
  /// surface via seekTo(0) + play() one more time.
  void _schedulePlayProbe() {
    Future.delayed(const Duration(milliseconds: 600), () {
      if (!mounted || _controller == null || !_isInitialized) return;
      if (!widget.isActive) return; // no point probing an off-screen card
      final stillStuck =
          !_controller!.value.isPlaying &&
          _controller!.value.position == Duration.zero;
      if (!stillStuck) return;
      try {
        _controller!.seekTo(Duration.zero);
      } catch (_) {}
      _controller!.play().catchError((_) {});
    });
  }

  @override
  void dispose() {
    _thumbnailSafetyTimer?.cancel();
    _stopWatchTimerAndRecord();
    _heartAnimController.dispose();
    _heartParticlesController.dispose();
    _playIconController.dispose();
    _overlayFadeController.dispose();
    _avatarRingController.dispose();
    _soundSpinController.dispose();
    _controller?.removeListener(_onVideoStateChanged);
    _controller?.removeListener(_onFirstFrame);
    if (_effectiveUrl != null) {
      ARSVideoCacheService().releaseController(_effectiveUrl!);
    }
    _controller = null;
    super.dispose();
  }

  void _onVideoStateChanged() {
    if (_controller == null || !mounted) return;
    final isBuffering = _controller!.value.isBuffering;
    if (_isBuffering != isBuffering) {
      setState(() => _isBuffering = isBuffering);
    }

    if (_isPlaying != _controller!.value.isPlaying) {
      setState(() {
        _isPlaying = _controller!.value.isPlaying;
      });
      _updateSoundSpin(_controller!.value.isPlaying);
    }

    if (_isPlaying && !_rewardClaimed && _controller!.value.isInitialized) {
      final duration = _controller!.value.duration;
      if (duration > Duration.zero) {
        final pos = _controller!.value.position;
        final progress = pos.inMilliseconds / duration.inMilliseconds;
        if ((progress - _watchProgress).abs() > 0.02 || progress >= 0.9) {
          _watchProgress = progress.clamp(0.0, 1.0);
          _checkAndClaimReward();
        }
      }
    }
  }

  void _onFirstFrame() {
    if (_controller == null || !mounted || _firstFrameRendered) return;
    final v = _controller!.value;
    // BUG FIX: a stale `size > 0` flag from HLS manifest metadata used to
    // hide the thumbnail before the GPU surface actually painted its first
    // decoded frame — leaving an empty / black video tile that looked like
    // "stuck thumbnail". Now we require BOTH that the surface has a non-zero
    // size AND that playback has actually advanced past zero (proves the
    // decoder surface is live).
    final surfaceBound = v.size.width > 0 && v.size.height > 0;
    final playbackAdvanced = v.position > Duration.zero;
    if (!(surfaceBound && playbackAdvanced)) {
      // Web quirk: the position counter can lag behind the decoded surface.
      // If we already have a real surface size and playback is active, trust
      // that frames will paint and fade the thumbnail out instead of leaving
      // it stuck over a playing video (the "red/black screen with sound" bug).
      if (kIsWeb && surfaceBound && v.isPlaying) {
        _firstFrameRendered = true;
        _awaitingFirstFrame = false;
        _thumbnailSafetyTimer?.cancel();
        Future.delayed(const Duration(milliseconds: 300), () {
          if (mounted) setState(() => _showThumbnail = false);
        });
        return;
      }
      if (_isInitialized) _awaitingFirstFrame = true;
      return;
    }
    _firstFrameRendered = true;
    _awaitingFirstFrame = false;
    _thumbnailSafetyTimer?.cancel();
    // 120 ms grace so the VideoPlayer surface has time to actually paint.
    // 50 ms was too short on slow HLS streams → black tile flash.
    Future.delayed(const Duration(milliseconds: 120), () {
      if (mounted) {
        setState(() => _showThumbnail = false);
      }
    });
  }

  void _startWatchTimer() => _watchStartTime = DateTime.now();

  void _stopWatchTimerAndRecord() {
    if (_watchStartTime == null) return;
    final elapsed = DateTime.now().difference(_watchStartTime!);
    _watchStartTime = null;
    if (elapsed.inSeconds >= 1) {
      ApiService.instance.recordVideoView(_video.id);
    }
  }

  void _togglePlay() {
    if (!_isInitialized || _controller == null) return;
    HapticFeedback.selectionClick();
    if (_isPlaying) {
      _controller?.pause();
    } else {
      _controller?.play();
    }
    setState(() {
      _isPlaying = !_isPlaying;
      _showPlayIcon = true;
    });
    _updateSoundSpin(_isPlaying);
    _playIconController.forward(from: 0);
    Future.delayed(const Duration(milliseconds: 700), () {
      if (mounted) setState(() => _showPlayIcon = false);
    });
  }

  void _onDoubleTap() {
    _triggerLike();
    _heartAnimController.forward(from: 0);
    _heartParticlesController.forward(from: 0);
    setState(() => _showHeartAnim = true);
    Future.delayed(const Duration(milliseconds: 900), () {
      if (mounted) setState(() => _showHeartAnim = false);
    });
  }

  void _triggerLike() async {
    if (!AuthService().isLoggedIn) {
      final result = await showAuthModal(context, reason: 'Log in to like videos');
      if (result != true) return;
    }
    HapticFeedback.mediumImpact();
    final wasLiked = _video.isLiked;
    setState(() {
      _video = _video.copyWith(
        isLiked: !wasLiked,
        likesCount: wasLiked ? _video.likesCount - 1 : _video.likesCount + 1,
      );
    });
    widget.onLike?.call();
    try {
      if (wasLiked) {
        await ApiService.instance.unlikeVideo(_video.id);
      } else {
        await ApiService.instance.likeVideo(_video.id);
      }
    } catch (_) {
      if (mounted) {
        setState(() {
          _video = _video.copyWith(
            isLiked: wasLiked,
            likesCount: wasLiked ? _video.likesCount + 1 : _video.likesCount - 1,
          );
        });
      }
    }
  }

  void _toggleMute() {
    setState(() => _isMuted = !_isMuted);
    VideoAudioManager.instance.setMuted(_isMuted);
    _updateSoundSpin(_isPlaying);
    HapticFeedback.selectionClick();
  }

  void _checkAndClaimReward() {
    if (_rewardClaimed || !_isInitialized || _controller == null) return;
    if (_watchProgress < 0.9) return;

    _rewardClaimed = true;

    if (AdManager().isRewardedAdReady) {
      AdManager().showRewardedAdAsync().then((rewarded) {
        _grantReward();
      }).catchError((_) {
        _grantReward();
      });
    } else {
      AdManager().preloadRewardedAd();
      _grantReward();
    }
  }

  void _grantReward() {
    RewardService()
        .updateProgress(
          videoId: _video.id,
          positionMs: _controller!.value.position.inMilliseconds.toDouble(),
          durationMs: _controller!.value.duration.inMilliseconds.toDouble(),
        )
        .catchError((_) => const RewardResult());
  }

  /// Sound disc spins only when video is actively playing AND unmuted.
  void _updateSoundSpin(bool isPlaying) {
    if (isPlaying && !_isMuted) {
      _soundSpinController.repeat();
    } else {
      _soundSpinController.stop();
    }
  }

  void _openComments() {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (_) => CommentsSheet(
        video: _video,
        onCommentCountChanged: (count) {
          if (mounted) setState(() => _video = _video.copyWith(commentsCount: count));
        },
      ),
    );
  }

  void _openShare() {
    showModalBottomSheet(
      context: context,
      backgroundColor: Colors.transparent,
      builder: (_) => ShareSheet(video: _video),
    );
  }

  String _formatCount(int count) {
    if (count >= 1000000) return '${(count / 1000000).toStringAsFixed(1)}M';
    if (count >= 1000) return '${(count / 1000).toStringAsFixed(1)}K';
    return count.toString();
  }

  // ═══════════════════════════════════════════════════════════════════════════
  // BUILD
  // ═══════════════════════════════════════════════════════════════════════════

  @override
  Widget build(BuildContext context) {
    super.build(context);
    return GestureDetector(
      onTap: _togglePlay,
      onDoubleTap: _onDoubleTap,
      child: Container(
        // CRITICAL: gradient base layer — guarantees the card never
        // collapses to pure black, even before any content has loaded.
        decoration: BoxDecoration(
          gradient: LinearGradient(
            colors: [
              const Color(0xFF0F0F12),
              AppTheme.primary.withValues(alpha: 0.06),
              const Color(0xFF0A0A0E),
            ],
            stops: const [0.0, 0.6, 1.0],
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
          ),
        ),
        child: Stack(
          fit: StackFit.expand,
          children: [
            // ═══ LAYER 0: Video ═══
            // Cover-fit WITHOUT FittedBox+AspectRatio: that combination passes
            // unbounded constraints to RenderAspectRatio, which throws every
            // frame on web. The exception leaves the video platform-view
            // unlaid-out (black screen, audio only) and breaks painting of the
            // overlay UI (hidden action icons). We compute the cover rect by
            // hand so the video always gets tight bounded constraints.
            if (_isInitialized && _controller != null)
              Builder(builder: (context) {
                final size = _controller!.value.size;
                final videoRatio = (size.width > 0 && size.height > 0)
                    ? size.width / size.height
                    : 9.0 / 16.0;

                Widget videoLayer = VideoPlayer(_controller!);

                if (_video.isFrontCamera) {
                  videoLayer = Transform(
                    alignment: Alignment.center,
                    transform: Matrix4.diagonal3Values(-1.0, 1.0, 1.0),
                    child: videoLayer,
                  );
                }

                return ClipRect(
                  child: SizedBox.expand(
                    child: LayoutBuilder(
                      builder: (context, constraints) {
                        final boxW = constraints.maxWidth;
                        final boxH = constraints.maxHeight;
                        double childW = boxW;
                        double childH = boxH;
                        if (boxW > 0 && boxH > 0) {
                          final boxRatio = boxW / boxH;
                          if (videoRatio > boxRatio) {
                            // Video wider than the box → fill height, crop sides.
                            childH = boxH;
                            childW = boxH * videoRatio;
                          } else {
                            // Video taller than the box → fill width, crop top/bottom.
                            childW = boxW;
                            childH = boxW / videoRatio;
                          }
                        }
                        return OverflowBox(
                          maxWidth: childW,
                          maxHeight: childH,
                          alignment: Alignment.center,
                          child: SizedBox(
                            width: childW,
                            height: childH,
                            child: videoLayer,
                          ),
                        );
                      },
                    ),
                  ),
                );
              }),

            // ═══ LAYER 1: Thumbnail (kept until first frame renders) ═══
            if (_showThumbnail || _awaitingFirstFrame)
              RepaintBoundary(child: _buildThumbnail()),

            // ═══ LAYER 2: Top gradient overlay ═══
            const TopGradientOverlay(),

            // ═══ LAYER 3: Bottom gradient overlay (caption readability) ═══
            const BottomGradientOverlay(),

            // ═══ LAYER 4: Bottom info with smooth fade ═══════════════════
            if (widget.showBottomInfo)
              Positioned(
                left: 16,
                right: 80,
                bottom: 100,
                child: RepaintBoundary(
                  child: FadeTransition(
                    opacity: _overlayFade,
                    child: _buildBottomInfo(),
                  ),
                ),
              ),

            // ═══ LAYER 5: Progress bar ═══════════════════════════════════
            if (_isInitialized && _controller != null && _showOverlay)
              Positioned(
                bottom: 90,
                left: 0,
                right: 0,
                child: FadeTransition(
                  opacity: _overlayFade,
                  child: VideoProgressIndicator(
                    _controller!,
                    allowScrubbing: true,
                    colors: VideoProgressColors(
                      playedColor: AppTheme.primary,
                      bufferedColor: Colors.white.withValues(alpha: 0.6),
                      backgroundColor: Colors.white.withValues(alpha: 0.3),
                    ),
                    padding: EdgeInsets.zero,
                  ),
                ),
              ),

            // ═══ LAYER 6: Action buttons ═════════════════════════════════
            if (widget.showActionButtons)
              Positioned(
                right: 8,
                bottom: 90,
                child: FadeTransition(
                  opacity: _overlayFade,
                  child: GestureDetector(
                    behavior: HitTestBehavior.opaque,
                    onTap: () {}, // absorb tap so video doesn't toggle play
                    child: _buildActionButtons(),
                  ),
                ),
              ),

            // ═══ LAYER 6b: Offline badge ═════════════════════════════════
            if (_isPlayingFromCache && _isInitialized)
              Positioned(
                top: MediaQuery.of(context).padding.top + 60,
                right: 12,
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                  decoration: BoxDecoration(
                    color: Colors.black.withValues(alpha: 0.65),
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: Colors.white.withValues(alpha: 0.25)),
                  ),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(
                        Icons.wifi_off_rounded,
                        color: Colors.white.withValues(alpha: 0.85),
                        size: 12,
                      ),
                      const SizedBox(width: 4),
                      Text(
                        'Offline',
                        style: TextStyle(
                          fontSize: 11,
                          fontWeight: FontWeight.w600,
                          color: Colors.white.withValues(alpha: 0.85),
                        ),
                      ),
                    ],
                  ),
                ),
              ),

            // ═══ LAYER 7: Buffering indicator ════════════════════════════
            if (_isBuffering && _isPlaying && !_showThumbnail)
              Center(
                child: SizedBox(
                  width: 36,
                  height: 36,
                  child: CircularProgressIndicator(
                    strokeWidth: 2.5,
                    color: Colors.white.withValues(alpha: 0.85),
                  ),
                ),
              ),

            // ═══ LAYER 7b: Stuck-video retry overlay ═══════════════════════
            if (_showStuckOverlay && _isInitialized && _controller != null)
              Positioned.fill(
                child: GestureDetector(
                  onTap: () {
                    setState(() {
                      _showStuckOverlay = false;
                      _firstFrameRendered = false;
                      _awaitingFirstFrame = false;
                      _showThumbnail = true;
                    });
                    final ctrl = _controller;
                    if (ctrl != null) {
                      try {
                        ctrl.seekTo(Duration.zero);
                      } catch (_) {}
                      ctrl.play();
                    }
                    _startThumbnailSafetyTimer();
                  },
                  child: Container(
                    color: Colors.black.withValues(alpha: 0.45),
                    child: const Center(
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Icon(Icons.refresh_rounded,
                              color: Colors.white, size: 36),
                          SizedBox(height: 8),
                          Text(
                            'Tap to retry',
                            style: TextStyle(
                              color: Colors.white,
                              fontWeight: FontWeight.w700,
                              fontSize: 13,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              ),

            // ═══ LAYER 8: Play/pause overlay ══════════════════════════════
            if (_showPlayIcon)
              Center(
                child: AnimatedBuilder(
                  animation: _playIconController,
                  builder: (_, __) {
                    return Opacity(
                      opacity: _playIconOpacity.value,
                      child: Transform.scale(
                        scale: _playIconScale.value,
                        child: Container(
                          width: 72,
                          height: 72,
                          decoration: BoxDecoration(
                            color: Colors.black.withValues(alpha: 0.55),
                            shape: BoxShape.circle,
                          ),
                          child: Icon(
                            _isPlaying ? Icons.pause_rounded : Icons.play_arrow_rounded,
                            color: Colors.white,
                            size: 40,
                          ),
                        ),
                      ),
                    );
                  },
                ),
              ),

            // ═══ LAYER 9: Double-tap heart burst ═════════════════════════
            // RepaintBoundary isolates the 60-fps heart animation from the
            // underlying video texture layer, preventing the animation from
            // forcing continuous full-stack repaints during a double-tap.
            if (_showHeartAnim)
              RepaintBoundary(
                child: Center(
                  child: AnimatedBuilder(
                    animation: Listenable.merge([_heartAnimController, _heartParticlesController]),
                    builder: (_, __) {
                      return Stack(
                        alignment: Alignment.center,
                        children: [
                          Opacity(
                            opacity: _heartOpacity.value,
                            child: Transform.scale(
                              scale: _heartScale.value,
                              child: const Icon(
                                Icons.favorite_rounded,
                                color: Colors.white,
                                size: 100,
                              ),
                            ),
                          ),
                          ...List.generate(4, (i) {
                            final angle = (i / 4) * math.pi * 2;
                            final distance = _heartParticlesController.value * 60;
                            return Opacity(
                              opacity: 1.0 - _heartParticlesController.value,
                              child: Transform.translate(
                                offset: Offset(
                                  math.cos(angle) * distance,
                                  math.sin(angle) * distance,
                                ),
                                child: Transform.scale(
                                  scale: 0.3 + _heartParticlesController.value * 0.3,                                      child: Icon(
                                        Icons.favorite_rounded,
                                        // Soft love-pink — was crimson (0xFFDC143C),
                                        // which read as a hard error color when the
                                        // user double-tapped a stuck card.
                                        color: const Color(0xFFFF8FAB),
                                        size: 30,
                                      ),
                                ),
                              ),
                            );
                          }),
                        ],
                      );
                    },
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }

  Widget _buildActionButtons() {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        AnimatedAvatarWithFollow(
          avatarUrl: _video.avatarUrl,
          isFollowing: _video.isFollowing,
          ringController: _avatarRingController,
          level: UserLevel.calculate(
            followers: _video.likesCount,
            likes: _video.likesCount,
            views: _video.viewsCount,
          ),
          onFollow: () async {
            if (!AuthService().isLoggedIn) {
              final result = await showAuthModal(context, reason: 'Log in to follow creators');
              if (result != true) return;
            }
            setState(() => _video = _video.copyWith(isFollowing: !_video.isFollowing));
            widget.onFollow?.call();
            try {
              await ApiService.instance.followUser(_video.userId);
            } catch (_) {
              if (mounted) setState(() => _video = _video.copyWith(isFollowing: !_video.isFollowing));
            }
          },
        ),
        const SizedBox(height: 20),
        AnimatedActionButton(
          icon: _video.isLiked ? Icons.favorite_rounded : Icons.favorite_border_rounded,
          activeIcon: Icons.favorite_rounded,
          isActive: _video.isLiked,
          activeColor: AppTheme.primary,
          label: _formatCount(_video.likesCount),
          onTap: _triggerLike,
        ),
        const SizedBox(height: 20),
        AnimatedActionButton(
          icon: Icons.chat_bubble_outline_rounded,
          activeIcon: Icons.chat_bubble_rounded,
          label: _formatCount(_video.commentsCount),
          onTap: _openComments,
        ),
        const SizedBox(height: 20),
        AnimatedActionButton(
          icon: Icons.reply_rounded,
          label: _formatCount(_video.sharesCount),
          onTap: _openShare,
          flipHorizontal: true,
        ),
        const SizedBox(height: 20),
        AnimatedActionButton(
          icon: Icons.bookmark_border_rounded,
          activeIcon: Icons.bookmark_rounded,
          isActive: _video.isSaved,
          activeColor: AppTheme.gold,
          label: 'Save',
          onTap: () async {
            if (!AuthService().isLoggedIn) {
              final result = await showAuthModal(context, reason: 'Log in to save videos');
              if (result != true) return;
            }
            final wasSaved = _video.isSaved;
            setState(() => _video = _video.copyWith(isSaved: !wasSaved));
            try {
              if (wasSaved) {
                await ApiService.instance.unsaveVideo(_video.id);
              } else {
                await ApiService.instance.saveVideo(_video.id);
              }
            } catch (_) {
              if (mounted) setState(() => _video = _video.copyWith(isSaved: wasSaved));
            }
          },
        ),
        const SizedBox(height: 20),
        GestureDetector(
          onTap: _toggleMute,
          child: AnimatedBuilder(
            animation: _soundSpinController,
            builder: (context, _) {
              return Transform.rotate(
                angle: _isMuted ? 0 : _soundSpinController.value * math.pi * 2,
                child: Container(
                  width: _isMuted ? 36 : 42,
                  height: _isMuted ? 36 : 42,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    color: Colors.grey[900],
                    border: Border.all(
                      color: _isMuted ? Colors.white12 : Colors.white24,
                      width: _isMuted ? 4 : 6,
                    ),
                  ),
                  child: Icon(
                    _isMuted ? Icons.volume_off_rounded : Icons.music_note_rounded,
                    color: _isMuted ? Colors.white38 : Colors.white,
                    size: _isMuted ? 14 : 16,
                  ),
                ),
              );
            },
          ),
        ),
      ],
    );
  }

  Widget _buildBottomInfo() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        Row(
          children: [
            Flexible(
              child: Text(
                '@${_video.username}',
                style: const TextStyle(
                  fontFamily: 'Manrope',
                  fontSize: 15,
                  fontWeight: FontWeight.w700,
                  color: Colors.white,
                  shadows: [Shadow(color: Color(0x88000000), blurRadius: 4)],
                ),
                overflow: TextOverflow.ellipsis,
              ),
            ),
            if (_video.isVerified) ...[
              const SizedBox(width: 4),
              Container(
                width: 16,
                height: 16,
                decoration: BoxDecoration(
                  gradient: AppTheme.nepalNavGradient,
                  shape: BoxShape.circle,
                  boxShadow: [
                    BoxShadow(
                      color: AppTheme.primaryLight.withValues(alpha: 0.8),
                      blurRadius: 4,
                    ),
                  ],
                ),
                child: const Icon(Icons.verified_rounded, color: Colors.white, size: 11),
              ),
            ],
          ],
        ),
        const SizedBox(height: 6),
        Text(
          _video.description,
          style: const TextStyle(
            fontFamily: 'Manrope',
            fontSize: 13,
            color: Colors.white,
            shadows: [Shadow(color: Color(0x88000000), blurRadius: 4)],
          ),
          maxLines: 2,
          overflow: TextOverflow.ellipsis,
        ),
        const SizedBox(height: 8),
        Row(
          children: [
            Container(
              width: 24,
              height: 24,
              decoration: BoxDecoration(
                gradient: AppTheme.nepalNavGradient,
                borderRadius: BorderRadius.circular(6),
              ),
              child: const Icon(Icons.music_note_rounded, color: Colors.white, size: 14),
            ),
            const SizedBox(width: 8),
            Expanded(
              child: Text(
                _video.soundName ?? 'Original Sound',
                style: const TextStyle(
                  fontFamily: 'Manrope',
                  fontSize: 12,
                  color: Colors.white,
                ),
                overflow: TextOverflow.ellipsis,
              ),
            ),
          ],
        ),
      ],
    );
  }

  Widget _buildThumbnail() {
    final url = _video.thumbnailUrl;
    // Subtle fallback shown on thumbnail load errors (e.g. CORS-blocked
    // fetches on web). Deliberately NOT the bright BrandedPlaceholder —
    // a red glow reads as an error screen when it sits over a playing video.
    Widget fallback = ColoredBox(
      color: const Color(0xFF15151A),
      child: Center(
        child: Container(
          width: 52,
          height: 52,
          alignment: Alignment.center,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            color: Colors.white.withValues(alpha: 0.08),
            border: Border.all(color: Colors.white.withValues(alpha: 0.22)),
          ),
          child: Icon(
            Icons.play_arrow_rounded,
            color: Colors.white.withValues(alpha: 0.55),
            size: 30,
          ),
        ),
      ),
    );
    if (url == null || url.isEmpty) {
      return BrandedPlaceholder(isBuffering: _isBuffering, isActive: widget.isActive);
    }
    return SizedBox.expand(
      child: CachedNetworkImage(
        imageUrl: url,
        fit: BoxFit.cover,
        fadeInDuration: Duration.zero,
        fadeOutDuration: Duration.zero,
        placeholder: (_, __) => BrandedPlaceholder(isActive: widget.isActive),
        errorWidget: (_, __, ___) => fallback,
      ),
    );
  }
}
