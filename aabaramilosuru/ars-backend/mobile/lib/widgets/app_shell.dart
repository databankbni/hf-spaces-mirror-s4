import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../models/video_model.dart';
import '../presentation/discover_screen/discover_screen.dart';
import '../presentation/feed_screen/feed_screen.dart' show VideoFeedScreen, VideoFeedScreenState;
import '../presentation/inbox_screen/inbox_screen.dart';
import '../presentation/profile_screen/profile_screen.dart';
import '../services/auth_service.dart';
import '../services/video_audio_manager.dart';
import '../theme/app_theme.dart';
import './nav/nav_bar_widgets.dart';
import 'auth_modal_widget.dart';

class AppShell extends StatefulWidget {
  final List<VideoModel> initialVideos;

  const AppShell({super.key, this.initialVideos = const []});

  @override
  State<AppShell> createState() => AppShellState();
}

class AppShellState extends State<AppShell> with TickerProviderStateMixin {
  int _currentIndex = 0;
  bool _hideNavBar = false;

  // Lazy tab build: only visited tabs are mounted.
  // ── Idle wrapper: when no transition is active, we render the current
  // tab naked (no Opacity/Transform). This guarantees the first frame
  // after Flutter comes up is fully opaque and free of any flicker that
  // would result from a Tween value reading 0.0 on construction.
  final List<bool> _visitedTabs = [true, false, false, false, false];
  bool _prebuildScheduled = false;

  final GlobalKey<VideoFeedScreenState> _feedScreenKey = GlobalKey<VideoFeedScreenState>();
  final GlobalKey<ProfileScreenState> _profileScreenKey = GlobalKey<ProfileScreenState>();

  final List<GlobalKey<NavigatorState>> _navigatorKeys = [
    GlobalKey<NavigatorState>(),
    GlobalKey<NavigatorState>(),
    GlobalKey<NavigatorState>(),
    GlobalKey<NavigatorState>(),
    GlobalKey<NavigatorState>(),
  ];

  // Tab transition: 150 ms fade + slight slide.
  // We initialize value to 1.0 so the very first frame the AppShell paints
  // (immediately after the native splash redirects to /app-shell) is fully
  // opaque — no opacity 0 / first-frame flicker on cold start. When the
  // user taps a tab we explicitly `.forward(from: 0)`.
  late final AnimationController _tabTransitionController =
      AnimationController(
        vsync: this,
        duration: const Duration(milliseconds: 150),
      )..value = 1.0;
  late final Animation<double> _tabFadeAnim =
      CurvedAnimation(parent: _tabTransitionController, curve: Curves.easeOut);
  late final Animation<Offset> _tabSlideAnim = Tween<Offset>(
    begin: const Offset(0.05, 0.0),
    end: Offset.zero,
  ).animate(
      CurvedAnimation(parent: _tabTransitionController, curve: Curves.easeOutCubic));

  int _previousIndex = 0;

  @override
  void initState() {
    super.initState();
    // The tab transition controller is initialised to value=1.0 in its
    // declaration below, so the very first frame paints fully opaque.
    _schedulePrebuild();
  }

  void _schedulePrebuild() {
    if (_prebuildScheduled) return;
    _prebuildScheduled = true;
    // Prebuild all tabs after a short delay so the feed video can play first.
    Future.delayed(const Duration(seconds: 3), () {
      prebuildAllTabs();
    });
  }

  void switchToTab(int index) {
    _visitedTabs[index] = true;
    setState(() => _currentIndex = index);
    _tabTransitionController.forward(from: 0);
  }

  void prebuildAllTabs() {
    if (!mounted) return;
    setState(() {
      for (int i = 0; i < _visitedTabs.length; i++) {
        _visitedTabs[i] = true;
      }
    });
  }

  void setHideNavBar(bool value) {
    if (_hideNavBar != value) {
      setState(() => _hideNavBar = value);
    }
  }

  void _onNavTap(int index) async {
    try {
      HapticFeedback.selectionClick();
    } catch (_) {}

    if (!AuthService().isLoggedIn && (index == 2 || index == 3 || index == 4)) {
      final reasons = {
        2: 'Log in to upload your videos',
        3: 'Log in to view your inbox',
        4: 'Log in to view your profile',
      };
      final result = await showAuthModal(context, reason: reasons[index]);
      if (result == true) {
        prebuildAllTabs();
        if (index != 2) {
          setState(() => _currentIndex = index);
          _tabTransitionController.forward(from: 0);
        }
      }
      return;
    }

    if (index == 2) {
      _notifyFeedVisibility(false);
      await Navigator.pushNamed(context, '/upload-screen');
      switchToTab(4);
      return;
    }

    if (_currentIndex == index) {
      _navigatorKeys[index].currentState?.popUntil((route) => route.isFirst);
      if (index == 0) _notifyFeedVisibility(true);
      if (index == 4) _profileScreenKey.currentState?.refreshLikedAndSaved();
      return;
    }

    _previousIndex = _currentIndex;
    _visitedTabs[index] = true;
    _tabTransitionController.forward(from: 0);
    setState(() => _currentIndex = index);
    _notifyFeedVisibility(index == 0);
    if (index == 4) {
      Future.microtask(() => _profileScreenKey.currentState?.refreshLikedAndSaved());
    }
  }

  void _notifyFeedVisibility(bool visible) {
    if (visible) {
      _feedScreenKey.currentState?.setVisible(true);
      VideoAudioManager.instance.resume();
    } else {
      _feedScreenKey.currentState?.setVisible(false);
      VideoAudioManager.instance.pauseAll();
    }
  }

  Widget _buildTabNavigator(int index, Widget screen) {
    return Navigator(
      key: _navigatorKeys[index],
      onGenerateRoute: (settings) =>
          MaterialPageRoute(builder: (_) => screen, settings: settings),
    );
  }

  @override
  Widget build(BuildContext context) {
    final isAnimating = _tabTransitionController.isAnimating;
    return PopScope(
      canPop: false,
      onPopInvokedWithResult: (didPop, result) async {
        if (didPop) return;
        final navigatorKey = _navigatorKeys[_currentIndex];
        if (navigatorKey.currentState?.canPop() == true) {
          navigatorKey.currentState?.pop();
        }
      },
      child: Scaffold(
        backgroundColor: AppTheme.background,
        extendBody: true,
        body: Stack(
          children: [
            // ── Previous tab: only mounted while a transition is active ──
            // Avoids a "Duplicate GlobalKey" error during the Stack
            // composition by skipping it when previous == current.
            if (isAnimating && _previousIndex != _currentIndex)
              RepaintBoundary(
                child: Opacity(
                  opacity: _tabTransitionController.value < 1.0 ? 1.0 : 0.0,
                  child: _buildTabContent(_previousIndex),
                ),
              ),
            // ── Current tab: animation wrapper only during transitions ──
            // Idle = naked (opacity 1, transform none). Active = fade + slide.
            RepaintBoundary(
              child: AnimatedBuilder(
                animation: _tabTransitionController,
                builder: (context, _) {
                  if (!isAnimating) {
                    // Idle: render naked — guarantees full opacity on first
                    // frame and prevents any Tween.value 0.0 flicker.
                    return _buildTabContent(_currentIndex);
                  }
                  return Opacity(
                    opacity: _tabFadeAnim.value,
                    child: Transform.translate(
                      offset: _tabSlideAnim.value,
                      child: _buildTabContent(_currentIndex),
                    ),
                  );
                },
              ),
            ),
          ],
        ),
        bottomNavigationBar: _hideNavBar
            ? null
            : PersistentNavBar(currentIndex: _currentIndex, onTap: _onNavTap),
      ),
    );
  }

  /// Placeholder widget for the upload tab — since tapping the upload button
  /// immediately navigates to the upload screen, this is rarely visible.
  Widget _uploadPlaceholder() {
    return const Scaffold(
      backgroundColor: Color(0xFF0A0A0A),
      body: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.add_circle_outline, size: 64, color: Color(0x33FFFFFF)),
            SizedBox(height: 16),
            Text(
              'Create',
              style: TextStyle(
                color: Color(0x66FFFFFF),
                fontSize: 16,
                fontWeight: FontWeight.w500,
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildTabContent(int index) {
    switch (index) {
      case 0:
        return _buildTabNavigator(0, VideoFeedScreen(key: _feedScreenKey, initialVideos: widget.initialVideos));
      case 1:
        return _visitedTabs[1] ? _buildTabNavigator(1, const DiscoverScreen()) : const SizedBox.shrink();
      case 2:
        // Upload tab — transitional tab that immediately navigates to /upload-screen
        // when tapped. Show a placeholder in the rare case it's rendered.
        return _visitedTabs[2] ? _buildTabNavigator(2, _uploadPlaceholder()) : const SizedBox.shrink();
      case 3:
        return _visitedTabs[3] ? _buildTabNavigator(3, const InboxScreen()) : const SizedBox.shrink();
      case 4:
        return _visitedTabs[4]
            ? _buildTabNavigator(4, ProfileScreen(key: _profileScreenKey))
            : const SizedBox.shrink();
      default:
        return const SizedBox.shrink();
    }
  }
}
