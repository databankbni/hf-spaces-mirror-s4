import 'package:flutter/material.dart';

import '../presentation/upload_screen/upload_screen.dart';
import '../presentation/profile_screen/edit_profile_screen.dart';
import '../presentation/auth/username_setup_screen.dart';
import '../presentation/auth/forgot_password_screen.dart';
import '../presentation/coins_screen/coins_screen.dart';
import '../widgets/app_shell.dart';

class AppRoutes {
  /// Directly open video feed - no splash delay.
  static const String initial = '/app-shell';
  static const String appShell = '/app-shell';
  static const String uploadScreen = '/upload-screen';
  static const String usernameSetup = '/username-setup';
  static const String forgotPassword = '/forgot-password';
  static const String editProfile = '/edit-profile';
  static const String coinsScreen = '/coins';

  static Map<String, WidgetBuilder> routes = {
    appShell: (context) => const AppShell(),
    uploadScreen: (context) => const UploadScreen(),
    usernameSetup: (context) => const UsernameSetupScreen(),
    forgotPassword: (context) => const ForgotPasswordScreen(),
    editProfile: (context) => const EditProfileScreen(),
    coinsScreen: (context) => const CoinsScreen(),
  };
}
