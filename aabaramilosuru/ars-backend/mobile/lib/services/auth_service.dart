import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../models/user_model.dart';
import './api_service.dart';

class AuthService extends ChangeNotifier {
  static final AuthService _instance = AuthService._internal();
  factory AuthService() => _instance;
  AuthService._internal();

  UserModel? _currentUser;
  bool _isLoading = false;
  String? _error;

  static const String _cachedUserKey = 'cached_user';

  UserModel? get currentUser => _currentUser;
  /// Whether we have a cached user session.
  ///
  /// Only checks cached user (loaded from SharedPreferences instantly),
  /// NOT the token. The token is verified in background by `_verifyWithServer()`.
  /// This ensures the UI shows the feed immediately on cold start.
  bool get isLoggedIn => _currentUser != null;

  /// Whether we have a stored token (regardless of currentUser being loaded)
  bool get hasToken => ApiService.instance.isAuthenticated;
  bool get isLoading => _isLoading;
  String? get error => _error;

  /// Initialize auth state.
  ///
  /// 1. Loads tokens from SharedPreferences.
  /// 2. Loads cached user from SharedPreferences IMMEDIATELY (zero network wait).
  /// 3. Silently verifies with server in background — UI is already interactive.
  Future<void> initialize() async {
    await ApiService.instance.loadTokens();

    // Phase 1: Load cached user instantly (saved from last session)
    await _loadCachedUser();

    if (ApiService.instance.isAuthenticated) {
      // Phase 2: Silently verify with server in background
      // UI already shows the cached user — no waiting for network
      _verifyWithServer();
    }
  }

  /// Load cached user from SharedPreferences (instant, no network).
  Future<void> _loadCachedUser() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final cached = prefs.getString(_cachedUserKey);
      if (cached != null) {
        final json = jsonDecode(cached) as Map<String, dynamic>;
        _currentUser = UserModel.fromJson(json);
        notifyListeners();
      }
    } catch (_) {
      // Cache corrupted or missing — ignore, server will provide
    }
  }

  /// Silently fetch fresh user data from server (non-blocking).
  Future<void> _verifyWithServer() async {
    try {
      final freshUser = await ApiService.instance.getMe();
      _currentUser = freshUser;
      await _saveUserToCache(freshUser);
      notifyListeners();
    } catch (_) {
      // Network error — keep using cached user.
      // Don't clear tokens — the interceptor handles refresh.
      if (ApiService.instance.token == null) {
        await ApiService.instance.clearTokens();
        await _clearCachedUser();
      }
    }
  }

  /// Save user to SharedPreferences for instant load on next app start.
  Future<void> _saveUserToCache(UserModel user) async {
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(_cachedUserKey, jsonEncode(user.toJson()));
    } catch (_) {}
  }

  /// Clear cached user from SharedPreferences.
  Future<void> _clearCachedUser() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.remove(_cachedUserKey);
    } catch (_) {}
  }

  Future<bool> login({required String email, required String password}) async {
    _isLoading = true;
    _error = null;
    notifyListeners();
    try {
      final data = await ApiService.instance.login(
        email: email,
        password: password,
      );

      // Handle various response formats:
      // Format 1: data['token'], data['user']
      // Format 2: data['data']['access_token'], data['data']['admin']
      // Format 3: data['data']['access_token'], data['data']['user']

      String? token;
      String? refreshToken;
      Map<String, dynamic>? userData;

      // Try Format 1 first (standard)
      token = data['token'] as String?;
      refreshToken = data['refreshToken'] as String?;
      userData = data['user'] as Map<String, dynamic>?;

      // If not found, try Format 2 (admin format)
      if (token == null && data['data'] != null) {
        final dataSection = data['data'] as Map<String, dynamic>;
        token = dataSection['access_token'] as String?;
        refreshToken = dataSection['refresh_token'] as String?;

        // User data could be in 'admin' or 'user' field
        userData =
            dataSection['admin'] as Map<String, dynamic>? ??
            dataSection['user'] as Map<String, dynamic>?;
      }

      // If still not found, try top-level 'data' as user data
      userData ??= data['data'] as Map<String, dynamic>?;

      if (token == null) {
        throw Exception('No token in response');
      }

      if (userData == null) {
        throw Exception('No user data in response');
      }

      await ApiService.instance.saveTokens(token, refreshToken);
      _currentUser = UserModel.fromJson(userData);
      await _saveUserToCache(_currentUser!);
      _isLoading = false;
      notifyListeners();
      return true;
    } catch (e) {
      _error = _parseError(e);
      _isLoading = false;
      notifyListeners();
      return false;
    }
  }

  Future<bool> register({
    required String email,
    required String password,
    required String username,
    String? displayName,
  }) async {
    _isLoading = true;
    _error = null;
    notifyListeners();
    try {
      final data = await ApiService.instance.register(
        email: email,
        password: password,
        username: username,
        displayName: displayName,
      );

      // Handle response format: token and refreshToken at top level, user data in 'data' or 'user' field
      final token = data['token'] as String?;
      final refreshToken = data['refreshToken'] as String?;

      // User data might be in 'data' field (our format) or 'user' field (alternative format)
      final userData =
          data['data'] as Map<String, dynamic>? ??
          data['user'] as Map<String, dynamic>? ??
          data;

      if (token == null) {
        throw Exception('No token in response');
      }

      await ApiService.instance.saveTokens(token, refreshToken);
      _currentUser = UserModel.fromJson(userData);
      await _saveUserToCache(_currentUser!);
      _isLoading = false;
      notifyListeners();
      return true;
    } catch (e) {
      _error = _parseError(e);
      _isLoading = false;
      notifyListeners();
      return false;
    }
  }

  Future<bool> googleSignIn(String idToken) async {
    _isLoading = true;
    _error = null;
    notifyListeners();
    try {
      final data = await ApiService.instance.googleAuth(idToken);
      await ApiService.instance.saveTokens(
        data['token'] as String,
        data['refreshToken'] as String?,
      );
      _currentUser = UserModel.fromJson(data['user'] as Map<String, dynamic>);
      await _saveUserToCache(_currentUser!);
      _isLoading = false;
      notifyListeners();
      return true;
    } catch (e) {
      _error = _parseError(e);
      _isLoading = false;
      notifyListeners();
      return false;
    }
  }

  Future<void> logout() async {
    await ApiService.instance.logout();
    _currentUser = null;
    await _clearCachedUser();
    notifyListeners();
  }

  Future<bool> setupUsername(String username) async {
    _isLoading = true;
    _error = null;
    notifyListeners();
    try {
      await ApiService.instance.setupUsername(username);
      if (_currentUser != null) {
        _currentUser = _currentUser!.copyWith(username: username);
      }
      _isLoading = false;
      notifyListeners();
      return true;
    } catch (e) {
      _error = _parseError(e);
      _isLoading = false;
      notifyListeners();
      return false;
    }
  }

  Future<bool> updateProfile(Map<String, dynamic> data) async {
    _isLoading = true;
    _error = null;
    notifyListeners();
    try {
      final updated = await ApiService.instance.updateProfile(data);
      _currentUser = updated;
      await _saveUserToCache(updated);
      _isLoading = false;
      notifyListeners();
      return true;
    } catch (e) {
      _error = _parseError(e);
      _isLoading = false;
      notifyListeners();
      return false;
    }
  }

  // ─── OTP (Email Verification) ──────────────────────────────────────────

  Future<Map<String, dynamic>> sendOtp({
    required String email,
    String? displayName,
  }) async {
    _isLoading = true;
    _error = null;
    notifyListeners();
    try {
      final result = await ApiService.instance.sendOtp(
        email: email,
        displayName: displayName,
      );
      _isLoading = false;
      notifyListeners();
      return result;
    } catch (e) {
      _isLoading = false;
      _error = _parseError(e);
      notifyListeners();
      return {'success': false, 'message': _error};
    }
  }

  Future<Map<String, dynamic>> verifyOtp({
    required String email,
    required String otp,
  }) async {
    _isLoading = true;
    _error = null;
    notifyListeners();
    try {
      final result = await ApiService.instance.verifyOtp(
        email: email,
        otp: otp,
      );
      _isLoading = false;
      notifyListeners();
      return result;
    } catch (e) {
      _isLoading = false;
      _error = _parseError(e);
      notifyListeners();
      return {'success': false, 'message': _error};
    }
  }

  // ─── Forgot Password ────────────────────────────────────────────────────

  Future<Map<String, dynamic>> forgotPassword({required String email}) async {
    _isLoading = true;
    _error = null;
    notifyListeners();
    try {
      await ApiService.instance.forgotPassword(email);
      _isLoading = false;
      notifyListeners();
      return {'success': true, 'message': 'If this email is registered, a reset link has been sent.'};
    } catch (e) {
      _isLoading = false;
      _error = _parseError(e);
      notifyListeners();
      return {'success': false, 'message': _error};
    }
  }

  void clearError() {
    _error = null;
    notifyListeners();
  }

  /// Parse an exception into a user-friendly error message.
  /// Distinguishes server-specific errors from network issues
  /// so the user isn't falsely told they have no internet.
  String _parseError(dynamic e) {
    if (e is Exception) {
      final msg = e.toString();
      if (msg.contains('401')) return 'Invalid email or password';
      if (msg.contains('409')) return 'Email or username already exists';
      // Network-level errors — differentiate by type
      if (msg.contains('timeout')) {
        return 'Connection timed out. Please try again.';
      }
      if (msg.contains('connection refused')) {
        return 'Server is temporarily unavailable. Please try again.';
      }
      if (msg.contains('SocketException') || msg.contains('network')) {
        return 'No internet connection';
      }
      return 'Something went wrong. Please try again.';
    }
    return 'Something went wrong. Please try again.';
  }
}
