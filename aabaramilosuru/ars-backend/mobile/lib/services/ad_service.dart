import 'dart:async';
import 'package:google_mobile_ads/google_mobile_ads.dart';

/// Test native ad unit ID for development.
/// Replace with your real AdMob native ad unit ID before production.
const String _nativeAdUnitId = 'ca-app-pub-3940256099942544/2247696110';

/// ARS-style ad service — preloads native ads so they're ready instantly.
///
/// Architecture:
/// - Maintains a small pool of pre-loaded NativeAd instances
/// - Fills the pool as ads are consumed
/// - Every 5th video slot gets a native ad inserted
/// - Ads are preloaded in background so they render immediately
class AdService {
  static final AdService _instance = AdService._internal();
  factory AdService() => _instance;
  AdService._internal();

  bool _initialized = false;

  /// Pool of preloaded native ads ready to display.
  final List<NativeAd> _adPool = [];

  static const int _poolSize = 3;
  static const int _adInterval = 5; // show an ad every 5 videos

  /// Whether the service has been initialized.
  bool get isInitialized => _initialized;

  /// Whether ads are available in the pool.
  bool get hasAdReady => _adPool.isNotEmpty;

  /// How often to insert an ad (every N videos).
  int get adInterval => _adInterval;

  /// Initialize AdMob SDK. Call once at app startup.
  Future<void> initialize() async {
    if (_initialized) return;

    try {
      await MobileAds.instance.initialize();
      _initialized = true;

      // Preload initial pool of native ads
      _fillPool();
    } catch (_) {
      // Silent fail — ads will gracefully not appear
    }
  }

  /// Returns true if the [feedIndex] should show an ad instead of a video.
  /// Ads are inserted at a regular interval (every N videos).
  bool shouldShowAd(int feedIndex) {
    return _initialized && feedIndex > 0 && feedIndex % _adInterval == 0;
  }

  /// Get the next available native ad from the pool.
  /// Returns null if no ad is ready.
  NativeAd? nextAd() {
    if (_adPool.isEmpty) return null;
    final ad = _adPool.removeAt(0);
    // Trigger a background load to keep the pool filled
    _loadOneAd();
    return ad;
  }

  /// Preload more ads into the pool — called on feed init and when ads are consumed.
  void preloadAds({int count = 1}) {
    for (int i = 0; i < count; i++) {
      _loadOneAd();
    }
  }

  // ── Pool Management ───────────────────────────────────────────────────────

  void _fillPool() {
    while (_adPool.length < _poolSize) {
      _loadOneAd();
    }
  }

  void _loadOneAd() {
    if (!_initialized || _adPool.length >= _poolSize) return;

    final ad = NativeAd(
      adUnitId: _nativeAdUnitId,
      listener: NativeAdListener(
        onAdLoaded: (ad) {
          final nativeAd = ad as NativeAd;
          if (!_adPool.contains(nativeAd) && _adPool.length < _poolSize) {
            _adPool.add(nativeAd);
          }
        },
        onAdFailedToLoad: (ad, error) {
          ad.dispose();
        },
        onAdClicked: (_) {},
        onAdImpression: (_) {},
        onAdClosed: (_) {},
        onAdOpened: (_) {},
      ),
      nativeTemplateStyle: NativeTemplateStyle(
        templateType: TemplateType.medium,
        cornerRadius: 12.0,
      ),
      request: const AdRequest(),
    );

    ad.load();
  }

  /// Dispose all cached ads and reset the service.
  void dispose() {
    for (final ad in _adPool) {
      ad.dispose();
    }
    _adPool.clear();
    _initialized = false;
  }
}
