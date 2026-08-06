import 'package:flutter/material.dart';
import 'package:google_sign_in/google_sign_in.dart';

import '../config/app_config.dart';
import '../presentation/auth/forgot_password_screen.dart';
import '../services/auth_service.dart';
import 'auth_modal_content.dart';

Future<bool?> showAuthModal(BuildContext context, {String? reason}) {
  return showModalBottomSheet<bool>(
    context: context,
    isScrollControlled: true,
    backgroundColor: Colors.transparent,
    barrierColor: Colors.black.withAlpha(140),
    builder: (ctx) => _AuthBottomSheet(reason: reason),
  );
}

class _AuthBottomSheet extends StatefulWidget {
  final String? reason;
  const _AuthBottomSheet({this.reason});

  @override
  State<_AuthBottomSheet> createState() => _AuthBottomSheetState();
}

class _AuthBottomSheetState extends State<_AuthBottomSheet> {
  bool _isSignUp = true;
  bool _obscurePassword = true;
  bool _obscureConfirm = true;
  bool _isLoading = false;
  bool _isOtpStep = false;
  bool _otpVerified = false;

  final _emailController = TextEditingController();
  final _passwordController = TextEditingController();
  final _nameController = TextEditingController();
  final _confirmPasswordController = TextEditingController();
  final _otpController = TextEditingController();
  String? _errorMessage;

  @override
  void initState() {
    super.initState();
  }

  @override
  void dispose() {
    _emailController.dispose();
    _passwordController.dispose();
    _nameController.dispose();
    _confirmPasswordController.dispose();
    _otpController.dispose();
    super.dispose();
  }

  void _switchTab(bool toSignUp) {
    if (_isSignUp == toSignUp) return;
    setState(() {
      _isSignUp = toSignUp;
      _isOtpStep = false;
      _otpVerified = false;
      _errorMessage = null;
    });
  }

  String get _buttonLabel {
    if (_isSignUp) {
      if (_isOtpStep) return 'Verify & Create Account';
      return 'Continue';
    }
    return 'Log In';
  }

  Future<void> _handleGoogleSignIn() async {
    setState(() {
      _isLoading = true;
      _errorMessage = null;
    });
    try {
      final googleSignIn = GoogleSignIn(
        serverClientId: AppConfig.instance.googleWebClientId,
      );
      await googleSignIn.signOut();
      final account = await googleSignIn.signIn();
      if (account == null) {
        if (mounted) setState(() => _isLoading = false);
        return;
      }
      final auth = await account.authentication;
      final idToken = auth.idToken;
      if (idToken == null) {
        if (mounted) {
          setState(() {
            _isLoading = false;
            _errorMessage =
                'Failed to get Google ID token. Check your Google Cloud Console configuration.';
          });
        }
        return;
      }
      final success = await AuthService().googleSignIn(idToken);
      if (!mounted) return;
      if (success) {
        Navigator.of(context).pop(true);
      } else {
        setState(() {
          _isLoading = false;
          _errorMessage = AuthService().error ?? 'Google sign-in failed';
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _isLoading = false;
          _errorMessage = 'Google Sign-In failed: ${e.toString()}';
        });
      }
    }
  }

  Future<void> _submit() async {
    final email = _emailController.text.trim();
    final password = _passwordController.text;

    if (email.isEmpty || password.isEmpty) {
      setState(() => _errorMessage = 'Please fill in all fields');
      return;
    }
    if (!email.contains('@')) {
      setState(() => _errorMessage = 'Please enter a valid email address');
      return;
    }
    if (!_isSignUp) {
      setState(() { _isLoading = true; _errorMessage = null; });
      final success = await AuthService().login(email: email, password: password);
      if (!mounted) return;
      if (success) {
        setState(() => _isLoading = false);
        Navigator.of(context).pop(true);
      } else {
        setState(() {
          _isLoading = false;
          _errorMessage = AuthService().error ?? 'Authentication failed';
        });
      }
      return;
    }

    final confirm = _confirmPasswordController.text;
    if (password != confirm) {
      setState(() => _errorMessage = 'Passwords do not match');
      return;
    }

    if (!_isOtpStep) {
      setState(() { _isLoading = true; _errorMessage = null; });
      final name = _nameController.text.trim();
      final result = await AuthService().sendOtp(
        email: email,
        displayName: name.isNotEmpty ? name : null,
      );
      if (!mounted) return;
      setState(() => _isLoading = false);
      if (result['success'] == true) {
        setState(() { _isOtpStep = true; _errorMessage = null; });
      } else {
        setState(() {
          _errorMessage = result['message']?.toString() ?? 'Failed to send verification code';
        });
      }
      return;
    }

    final otp = _otpController.text.trim();
    if (!_otpVerified) {
      if (otp.isEmpty || otp.length < 4) {
        setState(() => _errorMessage = 'Please enter the verification code');
        return;
      }
      setState(() { _isLoading = true; _errorMessage = null; });
      final verifyResult = await AuthService().verifyOtp(email: email, otp: otp);
      if (!mounted) return;
      if (verifyResult['success'] != true) {
        setState(() {
          _isLoading = false;
          _errorMessage = verifyResult['message']?.toString() ?? 'Invalid verification code';
        });
        return;
      }
      _otpVerified = true;
    }

    setState(() { _isLoading = true; _errorMessage = null; });
    final name = _nameController.text.trim();
    final tempUsername = email
        .split('@')
        .first
        .replaceAll(RegExp(r'[^a-zA-Z0-9_]'), '_');
    final success = await AuthService().register(
      email: email,
      password: password,
      username: tempUsername,
      displayName: name.isNotEmpty ? name : null,
    );
    if (!mounted) return;
    if (success) {
      setState(() => _isLoading = false);
      Navigator.of(context).pop(true);
    } else {
      setState(() {
        _isLoading = false;
        _errorMessage = AuthService().error ?? 'Account creation failed';
      });
    }
  }

  void _onResendOtp() async {
    setState(() { _isLoading = true; _errorMessage = null; });
    final name = _nameController.text.trim();
    final result = await AuthService().sendOtp(
      email: _emailController.text.trim(),
      displayName: name.isNotEmpty ? name : null,
    );
    if (!mounted) return;
    setState(() => _isLoading = false);
    if (result['success'] != true) {
      setState(() {
        _errorMessage = result['message']?.toString() ?? 'Failed to resend code';
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final bottomInset = MediaQuery.of(context).viewInsets.bottom;
    return AuthModalSheetContent(
      isSignUp: _isSignUp,
      isOtpStep: _isOtpStep,
      obscurePassword: _obscurePassword,
      obscureConfirm: _obscureConfirm,
      isLoading: _isLoading,
      errorMessage: _errorMessage,
      reason: widget.reason,
      bottomInset: bottomInset,
      buttonLabel: _buttonLabel,
      onSubmit: _submit,
      onGoogleTap: _handleGoogleSignIn,
      onSwitchToLogin: () => _switchTab(false),
      onSwitchToSignUp: () => _switchTab(true),
      onResendOtp: _onResendOtp,
      onChangeEmail: () {
        setState(() {
          _isOtpStep = false;
          _otpVerified = false;
          _errorMessage = null;
          _otpController.clear();
        });
      },
      onForgotPassword: () {
        Navigator.of(context).pop(false);
        Navigator.of(context).push(
          MaterialPageRoute(builder: (_) => const ForgotPasswordScreen()),
        );
      },
      onObscurePasswordChanged: (v) => setState(() => _obscurePassword = v),
      onObscureConfirmChanged: (v) => setState(() => _obscureConfirm = v),
      emailController: _emailController,
      passwordController: _passwordController,
      nameController: _nameController,
      confirmPasswordController: _confirmPasswordController,
      otpController: _otpController,
    );
  }
}
