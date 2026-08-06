import 'dart:async';
import 'package:connectivity_plus/connectivity_plus.dart';

enum NetworkType { none, wifi, mobile, unknown }

class NetworkMonitor {
  static final NetworkMonitor _instance = NetworkMonitor._();
  factory NetworkMonitor() => _instance;
  NetworkMonitor._();

  final Connectivity _connectivity = Connectivity();
  final StreamController<NetworkType> _networkTypeController =
      StreamController<NetworkType>.broadcast();

  NetworkType _currentType = NetworkType.unknown;
  int _cumulativeMobileBytes = 0;
  final List<double> _recentSpeeds = [];
  final int _maxRecentSpeeds = 10;

  void Function()? onDisconnect;
  void Function()? onReconnect;

  Stream<NetworkType> get networkTypeStream => _networkTypeController.stream;
  NetworkType get currentType => _currentType;
  bool get isConnected => _currentType != NetworkType.none;
  int get cumulativeMobileBytes => _cumulativeMobileBytes;

  StreamSubscription<List<ConnectivityResult>>? _subscription;

  Future<void> initialize() async {
    final results = await _connectivity.checkConnectivity();
    _updateType(results);

    _subscription = _connectivity.onConnectivityChanged.listen(_updateType);
  }

  void _updateType(List<ConnectivityResult> results) {
    final previous = _currentType;
    final result = results.isNotEmpty ? results.first : ConnectivityResult.none;

    switch (result) {
      case ConnectivityResult.wifi:
        _currentType = NetworkType.wifi;
        break;
      case ConnectivityResult.mobile:
        _currentType = NetworkType.mobile;
        break;
      case ConnectivityResult.none:
        _currentType = NetworkType.none;
        break;
      default:
        _currentType = NetworkType.unknown;
    }

    _networkTypeController.add(_currentType);

    if (previous == NetworkType.none && _currentType != NetworkType.none) {
      onReconnect?.call();
    } else if (_currentType == NetworkType.none) {
      onDisconnect?.call();
    }
  }

  void trackBandwidth(int bytes, Duration duration) {
    if (duration.inSeconds > 0) {
      final speed = bytes / duration.inSeconds;
      _recentSpeeds.add(speed);
      if (_recentSpeeds.length > _maxRecentSpeeds) {
        _recentSpeeds.removeAt(0);
      }
    }
  }

  void trackMobileBytes(int bytes) {
    if (_currentType == NetworkType.mobile) {
      _cumulativeMobileBytes += bytes;
    }
  }

  double? get estimatedBandwidth {
    if (_recentSpeeds.isEmpty) return null;
    return _recentSpeeds.reduce((a, b) => a + b) / _recentSpeeds.length;
  }

  void resetMobileBytes() {
    _cumulativeMobileBytes = 0;
  }

  void dispose() {
    _subscription?.cancel();
    _networkTypeController.close();
  }
}
