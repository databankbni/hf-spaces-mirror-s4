import 'package:flutter/material.dart';
import './config/app_config.dart';
import './theme/app_theme.dart';
import './routes/app_routes.dart';
import './services/auth_service.dart';
import './services/api_service.dart';
import './services/ars_video_cache_service.dart';
import './services/feed_cache_service.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();

  // ── INSTANT FRAME ─────────────────────────────────
  // Render the app frame BEFORE any async operation completes.
  // Auth, feed preload, video preload all run in background.
  // The feed screen shows a proper loading skeleton while data loads.
  
  // Register session expiry handler — navigates to login when tokens expire
  ApiService.setSessionExpiredHandler((message) {
    // Navigate to login screen on next frame
    Future.microtask(() {
      AuthService().logout();
    });
  });
  
  // Kick off all background work (none awaited)
  AuthService().initialize().catchError((_) {});       // auth - fastest (~50ms)
  AppConfig.instance.load().catchError((_) {});          // config
  _preloadCachedControllers();                           // video controllers (fire & forget)
  ApiService.instance.prefetchFeed().catchError((_) {}); // fresh feed data

  // ═══ RENDER INSTANTLY - no awaits ═══════════════════════════════
  runApp(const MyApp());
}

/// Load cached feed URLs and preload VideoPlayerControllers for first 5 videos.
/// Runs in background - controllers are ready by the time feed screen mounts.
Future<void> _preloadCachedControllers() async {
  try {
    final cached = await FeedCacheService().loadFeed();
    if (cached.isEmpty) return;
    final urls = cached
        .where((v) => v.playbackUrl.isNotEmpty)
        .map((v) => v.playbackUrl)
        .toList();
    if (urls.isEmpty) return;
    ARSVideoCacheService().prefetchStartup(urls);
  } catch (_) {
    // Silently fail - feed screen handles missing controllers
  }
}

class MyApp extends StatelessWidget {
  const MyApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      debugShowCheckedModeBanner: false,
      // Apply the dark theme so any unguarded Scaffold / Container renders
      // in the warm-dark underay (Color 0xFF0A0A0A) instead of pure black
      // on the first frame. Combined with the Android windowBackground fix
      // (values/styles.xml), this prevents the cold-start "black flash".
      theme: AppTheme.darkTheme,
      initialRoute: AppRoutes.appShell,
      routes: AppRoutes.routes,
    );
  }
}
