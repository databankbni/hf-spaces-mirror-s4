import 'dart:convert';
import 'package:flutter/services.dart';

class AppConfig {
  static AppConfig? _instance;
  static AppConfig get instance => _instance ??= AppConfig._();
  AppConfig._();

  Map<String, dynamic> _config = _defaults();
  late final Future<void> ready = _load();

  /// Production default — env.json overrides if present.
  /// Using the production URL as default means the app starts instantly
  /// without blocking on asset file I/O during cold start.
  /// The URL is updated silently in background when env.json finishes loading.
  static Map<String, dynamic> _defaults() => {
    'API_BASE_URL': 'https://api.ars.qzz.io/api',
    'GOOGLE_WEB_CLIENT_ID': '',
  };

  /// Start loading env.json silently (not awaited by caller).
  /// The app already has production defaults, so there's no rush.
  /// When env.json finishes, it overrides config values if different.
  Future<void> load() => ready;

  Future<void> _load() async {
    try {
      final jsonString = await rootBundle.loadString('env.json');
      _config = json.decode(jsonString) as Map<String, dynamic>;
    } catch (_) {}
  }

  String get apiBaseUrl =>
      _config['API_BASE_URL'] as String? ?? 'https://api.ars.qzz.io/api';

  String get googleWebClientId =>
      _config['GOOGLE_WEB_CLIENT_ID'] as String? ?? '';
}
