// Nepal-themed design tokens for ARS Nepal.
// Consistent spacing, radius, animation, and icon sizes.
import 'package:flutter/material.dart';

class DesignTokens {
  DesignTokens._();

  // ── Spacing ─────────────────────────────────────────────────────────────
  static const double spaceXxs = 2;
  static const double spaceXs = 4;
  static const double spaceSm = 8;
  static const double spaceMd = 12;
  static const double spaceLg = 16;
  static const double spaceXl = 20;
  static const double spaceXxl = 24;
  static const double spaceXxxl = 32;
  static const double spaceXxxxl = 48;

  // ── Border Radius ───────────────────────────────────────────────────────
  static const double radiusXs = 4;
  static const double radiusSm = 6;
  static const double radiusMd = 8;
  static const double radiusLg = 12;
  static const double radiusXl = 16;
  static const double radiusXxl = 24;
  static const double radiusFull = 9999;

  // ── Icon Sizes ──────────────────────────────────────────────────────────
  static const double iconXs = 14;
  static const double iconSm = 16;
  static const double iconMd = 20;
  static const double iconLg = 24;
  static const double iconXl = 28;
  static const double iconXxl = 32;
  static const double iconXxxl = 48;
  static const double iconXxxxl = 64;

  // ── Animation Durations ─────────────────────────────────────────────────
  static const Duration animFast = Duration(milliseconds: 150);
  static const Duration animNormal = Duration(milliseconds: 250);
  static const Duration animSlow = Duration(milliseconds: 400);
  static const Duration animXslow = Duration(milliseconds: 600);

  // ── Avatar Sizes ────────────────────────────────────────────────────────
  static const double avatarXs = 24;
  static const double avatarSm = 32;
  static const double avatarMd = 40;
  static const double avatarLg = 48;
  static const double avatarXl = 56;
  static const double avatarXxl = 72;
  static const double avatarXxxl = 96;

  // ── Screen Padding ──────────────────────────────────────────────────────
  static const double screenHorizontal = 16;
  static const double screenVertical = 16;

  // ── Feed Specific ──────────────────────────────────────────────────────
  static const double feedActionIcon = 28;
  static const double feedActionLabel = 11;
  static const double feedBottomPadding = 120;

  // ── Card Dimensions ────────────────────────────────────────────────────
  static const double cardMinHeight = 100;
  static const double cardElevation = 2;

  // ── Shadow ─────────────────────────────────────────────────────────────
  static List<BoxShadow> shadowSm(Color color) => [
    BoxShadow(
      color: color.withValues(alpha: 0.08),
      blurRadius: 4,
      offset: const Offset(0, 1),
    ),
  ];

  static List<BoxShadow> shadowMd(Color color) => [
    BoxShadow(
      color: color.withValues(alpha: 0.12),
      blurRadius: 8,
      offset: const Offset(0, 2),
    ),
  ];

  static List<BoxShadow> shadowLg(Color color) => [
    BoxShadow(
      color: color.withValues(alpha: 0.16),
      blurRadius: 16,
      offset: const Offset(0, 4),
    ),
  ];

  static List<BoxShadow> shadowGlow(Color color) => [
    BoxShadow(
      color: color.withValues(alpha: 0.3),
      blurRadius: 20,
      spreadRadius: 1,
    ),
  ];

  // ── Gradient Helpers ───────────────────────────────────────────────────
  static const LinearGradient nepalFlag = LinearGradient(
    colors: [Color(0xFFDC143C), Color(0xFF003893)],
    begin: Alignment.centerLeft,
    end: Alignment.centerRight,
  );

  static const LinearGradient nepalGradient = LinearGradient(
    colors: [Color(0xFFFF0066), Color(0xFFDC143C), Color(0xFF7B68EE)],
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
  );

  static const LinearGradient primaryGradient = LinearGradient(
    colors: [Color(0xFFDC143C), Color(0xFFFF4500)],
    begin: Alignment.centerLeft,
    end: Alignment.centerRight,
  );

  static const LinearGradient avatarRing = LinearGradient(
    colors: [Color(0xFFFF0066), Color(0xFF7B68EE), Color(0xFF00C8FF)],
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
  );

  static const LinearGradient cardOverlay = LinearGradient(
    colors: [Colors.transparent, Color(0xB3000000)],
    begin: Alignment.topCenter,
    end: Alignment.bottomCenter,
  );

  // ── Insets ─────────────────────────────────────────────────────────────
  static const EdgeInsets screenPadding = EdgeInsets.symmetric(
    horizontal: screenHorizontal,
  );

  static const EdgeInsets cardPadding = EdgeInsets.all(spaceLg);
  static const EdgeInsets listPadding = EdgeInsets.symmetric(
    horizontal: spaceLg,
    vertical: spaceXs,
  );
}
