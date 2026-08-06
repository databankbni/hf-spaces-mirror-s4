import 'dart:async';
import 'package:google_mobile_ads/google_mobile_ads.dart';
import '../services/ad_service.dart';

/// Callback types for ad events.
typedef RewardedAdCallback = void Function(bool success, int rewardAmount);
typedef InterstitialCallback = void Function(bool shown);

/// ARS ad manager — handles Rewarded Ads, Interstitial Ads, and Banner Ads
/// on top of the existing Native Ad service.
///
/// Architecture:
/// - Preloads rewarded ads so they're ready when user hits 90% watch progress
/// - Preloads interstitials for screen transitions
/// - Rewarded ad shown BEFORE claiming video reward (AdMob policy)
/// - Interstitial shown every N screen navigations
/// - Banner ad shown at bottom of feed
class AdManager {
  static final AdManager _instance = AdManager._internal();
  factory AdManager() => _instance;
  AdManager._internal();

  bool _initialized = false;

  // ── Ad Unit IDs ────────────────────────────────────────────────────────
  // Using test IDs by default. Replace with real AdMob unit IDs before production.
  static const String _testRewardedAdUnitId = 'ca-app-pub-3940256099942544/5224354917';
  static const String _testInterstitialAdUnitId = 'ca-app-pub-3940256099942544/1033173712';
  static const String _testBannerAdUnitId = 'ca-app-pub-3940256099942544/6300978111';

  String _rewardedAdUnitId = _testRewardedAdUnitId;
  String _interstitialAdUnitId = _testInterstitialAdUnitId;
  String _bannerAdUnitId = _testBannerAdUnitId;

  // ── Ad pools ───────────────────────────────────────────────────────────
  RewardedAd? _preloadedRewardedAd;
  InterstitialAd? _preloadedInterstitialAd;
  BannerAd? _bannerAd;

  // ── State ──────────────────────────────────────────────────────────────
  bool _isShowingAd = false;
  int _screenTransitionCount = 0;
  int _interstitialInterval = 3; // Show interstitial every 3 transitions

  // ═══════════════════════════════════════════════════════════════════════════
  // INITIALIZATION
  // ═══════════════════════════════════════════════════════════════════════════

  /// Initialize the Ad Manager. Call once after AdService.initialize().
  Future<void> initialize() async {
    if (_initialized) return;
    _initialized = true;

    // Preload initial ads
    _preloadRewardedAd();
    _preloadInterstitialAd();
  }

  /// Configure production ad unit IDs.
  void configure({
    String? rewardedAdUnitId,
    String? interstitialAdUnitId,
    String? bannerAdUnitId,
  }) {
    if (rewardedAdUnitId != null) _rewardedAdUnitId = rewardedAdUnitId;
    if (interstitialAdUnitId != null) _interstitialAdUnitId = interstitialAdUnitId;
    if (bannerAdUnitId != null) _bannerAdUnitId = bannerAdUnitId;
  }

  /// Update the interstitial ad interval (default: 3).
  void setInterstitialInterval(int interval) {
    _interstitialInterval = interval;
  }

  /// Preload a rewarded ad so it's ready when needed.
  void preloadRewardedAd() => _preloadRewardedAd();

  /// Preload an interstitial ad for upcoming transitions.
  void preloadInterstitialAd() => _preloadInterstitialAd();

  // ═══════════════════════════════════════════════════════════════════════════
  // REWARDED ADS
  // ═══════════════════════════════════════════════════════════════════════════

  /// Check if a rewarded ad is ready to show.
  bool get isRewardedAdReady => _preloadedRewardedAd != null;

  /// Show a rewarded ad. The callback is called with success/failure.
  /// Returns true if the ad started showing, false if no ad was ready.
  bool showRewardedAd(RewardedAdCallback callback) {
    if (_isShowingAd) return false;
    if (_preloadedRewardedAd == null) {
      callback(false, 0);
      _preloadRewardedAd();
      return false;
    }

    _isShowingAd = true;
    final ad = _preloadedRewardedAd!;
    _preloadedRewardedAd = null;

    ad.fullScreenContentCallback = FullScreenContentCallback(
      onAdDismissedFullScreenContent: (ad) {
        ad.dispose();
        _isShowingAd = false;
        _preloadRewardedAd();
      },
      onAdFailedToShowFullScreenContent: (ad, error) {
        ad.dispose();
        _isShowingAd = false;
        callback(false, 0);
        _preloadRewardedAd();
      },
      onAdShowedFullScreenContent: (_) {},
    );

    ad.show(onUserEarnedReward: (ad, reward) {
      // RewardItem.amount is non-null in the current google_mobile_ads API.
      callback(true, reward.amount.toInt());
    });

    return true;
  }

  /// Show rewarded ad as an async operation (await-friendly).
  /// Returns true if the user watched the full ad and earned the reward.
  Future<bool> showRewardedAdAsync() async {
    final completer = Completer<bool>();
    showRewardedAd((success, _) {
      completer.complete(success);
    });
    return completer.future;
  }

  // ═══════════════════════════════════════════════════════════════════════════
  // INTERSTITIAL ADS
  // ═══════════════════════════════════════════════════════════════════════════

  /// Check if an interstitial ad is ready.
  bool get isInterstitialAdReady => _preloadedInterstitialAd != null;

  /// Show an interstitial ad (usually on screen transition).
  /// Respects the interstitial interval counter.
  void showInterstitialIfNeeded(InterstitialCallback callback) {
    _screenTransitionCount++;

    if (_screenTransitionCount < _interstitialInterval) {
      callback(false);
      return;
    }

    if (_preloadedInterstitialAd == null) {
      _screenTransitionCount = 0;
      callback(false);
      _preloadInterstitialAd();
      return;
    }

    _screenTransitionCount = 0;
    final ad = _preloadedInterstitialAd!;
    _preloadedInterstitialAd = null;

    ad.fullScreenContentCallback = FullScreenContentCallback(
      onAdDismissedFullScreenContent: (ad) {
        ad.dispose();
        callback(true);
        _preloadInterstitialAd();
      },
      onAdFailedToShowFullScreenContent: (ad, error) {
        ad.dispose();
        callback(false);
        _preloadInterstitialAd();
      },
      onAdShowedFullScreenContent: (_) {},
    );

    ad.show();
  }

  // ═══════════════════════════════════════════════════════════════════════════
  // BANNER ADS
  // ═══════════════════════════════════════════════════════════════════════════

  /// Create a banner ad widget. Call this from your widget tree.
  BannerAd? createBannerAd() {
    if (_bannerAd != null) return _bannerAd;

    final ad = BannerAd(
      adUnitId: _bannerAdUnitId,
      size: AdSize.banner,
      request: const AdRequest(),
      listener: BannerAdListener(
        onAdLoaded: (_) {},
        onAdFailedToLoad: (ad, error) {
          ad.dispose();
        },
        onAdClicked: (_) {},
        onAdImpression: (_) {},
        onAdClosed: (_) {},
        onAdOpened: (_) {},
      ),
    );

    ad.load();
    _bannerAd = ad;
    return ad;
  }

  /// Dispose the current banner ad.
  void disposeBannerAd() {
    _bannerAd?.dispose();
    _bannerAd = null;
  }

  // ═══════════════════════════════════════════════════════════════════════════
  // CLEANUP
  // ═══════════════════════════════════════════════════════════════════════════

  /// Dispose all preloaded ads.
  void dispose() {
    _preloadedRewardedAd?.dispose();
    _preloadedRewardedAd = null;
    _preloadedInterstitialAd?.dispose();
    _preloadedInterstitialAd = null;
    _bannerAd?.dispose();
    _bannerAd = null;
    _initialized = false;
  }

  // ═══════════════════════════════════════════════════════════════════════════
  // INTERNALS
  // ═══════════════════════════════════════════════════════════════════════════

  void _preloadRewardedAd() {
    if (_preloadedRewardedAd != null) return;
    if (!AdService().isInitialized) return;

    RewardedAd.load(
      adUnitId: _rewardedAdUnitId,
      request: const AdRequest(),
      rewardedAdLoadCallback: RewardedAdLoadCallback(
        onAdLoaded: (ad) {
          _preloadedRewardedAd = ad;
        },
        onAdFailedToLoad: (error) {
          // Retry after a delay
          Future.delayed(const Duration(seconds: 15), () {
            _preloadRewardedAd();
          });
        },
      ),
    );
  }

  void _preloadInterstitialAd() {
    if (_preloadedInterstitialAd != null) return;
    if (!AdService().isInitialized) return;

    InterstitialAd.load(
      adUnitId: _interstitialAdUnitId,
      request: const AdRequest(),
      adLoadCallback: InterstitialAdLoadCallback(
        onAdLoaded: (ad) {
          _preloadedInterstitialAd = ad;
        },
        onAdFailedToLoad: (error) {
          Future.delayed(const Duration(seconds: 15), () {
            _preloadInterstitialAd();
          });
        },
      ),
    );
  }
}
