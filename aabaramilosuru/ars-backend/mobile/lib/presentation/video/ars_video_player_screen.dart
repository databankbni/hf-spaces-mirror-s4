import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../../models/video_model.dart';
import '../../services/video_audio_manager.dart';
import '../feed_screen/widgets/feed_video_card_widget.dart';

/// ARS full-screen video player — same as feed home.
/// Pushed on **root navigator** so the bottom nav bar is hidden.
/// Uses FeedVideoCardWidget with its built-in action buttons and bottom info
/// so the experience is identical to the home feed.
class ArsVideoPlayerScreen extends StatefulWidget {
  final List<VideoModel> videos;
  final int initialIndex;

  const ArsVideoPlayerScreen({
    super.key,
    required this.videos,
    this.initialIndex = 0,
  });

  @override
  State<ArsVideoPlayerScreen> createState() =>
      _ArsVideoPlayerScreenState();
}

class _ArsVideoPlayerScreenState extends State<ArsVideoPlayerScreen> {
  late PageController _pageController;
  int _currentIndex = 0;

  @override
  void initState() {
    super.initState();
    _currentIndex = widget.initialIndex;
    _pageController = PageController(initialPage: widget.initialIndex);
    SystemChrome.setEnabledSystemUIMode(SystemUiMode.immersiveSticky);
  }

  @override
  void dispose() {
    // ═══ Stop ALL audio immediately when leaving the player ═══
    VideoAudioManager.instance.pauseAll();
    _pageController.dispose();
    SystemChrome.setEnabledSystemUIMode(SystemUiMode.edgeToEdge);
    super.dispose();
  }

  void _goBack() {
    // Stop audio before popping to prevent sound bleed
    VideoAudioManager.instance.pauseAll();
    Navigator.of(context).pop();
  }

  void _onPageChanged(int index) {
    setState(() => _currentIndex = index);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.black,
      body: Stack(
        fit: StackFit.expand,
        children: [
          // ═══ Video PageView — FeedVideoCardWidget with built-in UI ═══
          PageView.builder(
            controller: _pageController,
            scrollDirection: Axis.vertical,
            physics: widget.videos.length <= 1
                ? const NeverScrollableScrollPhysics()
                : null,
            onPageChanged: _onPageChanged,
            itemCount: widget.videos.length,
            itemBuilder: (context, index) {
              return FeedVideoCardWidget(
                key: ValueKey(widget.videos[index].id),
                video: widget.videos[index],
                isActive: index == _currentIndex,
                showActionButtons: true,
                showBottomInfo: true,
              );
            },
          ),

          // ═══ Back button — top-left, frosted glass, always visible ═══
          Positioned(
              top: 0,
              left: 0,
              child: SafeArea(
                bottom: false,
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
                  child: GestureDetector(
                    onTap: _goBack,
                    child: Container(
                      width: 40,
                      height: 40,
                      decoration: BoxDecoration(
                        color: Colors.black.withAlpha(140),
                        shape: BoxShape.circle,
                        border: Border.all(
                          color: Colors.white.withAlpha(30),
                          width: 0.5,
                        ),
                      ),
                      child: const Icon(
                        Icons.arrow_back_rounded,
                        color: Colors.white,
                        size: 22,
                      ),
                    ),
                  ),
                ),
              ),
            ),
        ],
      ),
    );
  }
}
