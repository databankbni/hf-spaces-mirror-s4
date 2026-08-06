import 'dart:async';
import 'package:connectivity_plus/connectivity_plus.dart';
import 'package:flutter/foundation.dart';

/// Monitors device connectivity and notifies listeners when the network
/// state changes. Used to show offline banners and auto-retry feed loads.
class ConnectivityService extends ChangeNotifier {
  static final ConnectivityService _instance = ConnectivityService._internal();
  factory ConnectivityService() => _instance;
  ConnectivityService._internal() {
    _init();
  }

  final Connectivity _connectivity = Connectivity();
  StreamSubscription<List<ConnectivityResult>>? _subscription;

  bool _isOnline = true;
  bool get isOnline => _isOnline;

  /// True if connectivity was just restored (to trigger auto-retry)
  bool _wasJustReconnected = false;
  bool get wasJustReconnected => _wasJustReconnected;

  void _init() {
    // Check initial connectivity
    _connectivity.checkConnectivity().then((results) {
      _updateStatus(results);
    });

    // Listen for changes
    _subscription = _connectivity.onConnectivityChanged.listen(_updateStatus);
  }

  void _updateStatus(List<ConnectivityResult> results) {
    final nowOnline = results.isNotEmpty &&
        !results.contains(ConnectivityResult.none);

    if (!_isOnline && nowOnline) {
      _wasJustReconnected = true;
    } else {
      _wasJustReconnected = false;
    }

    if (_isOnline != nowOnline) {
      _isOnline = nowOnline;
      notifyListeners();
    }
  }

  @override
  void dispose() {
    _subscription?.cancel();
    super.dispose();
  }
}
