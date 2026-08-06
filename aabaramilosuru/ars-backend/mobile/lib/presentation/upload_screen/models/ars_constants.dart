import 'package:flutter/material.dart';

// ─── ARS Color Constants ─────────────────────────────────────────────────

class ArsColors {
  ArsColors._();

  static const Color primary = Color(0xFFFE2C55);
  static const Color white = Color(0xFFFFFFFF);
  static const Color black = Color(0xFF000000);
  static const Color overlayDark = Color(0x66000000); // 40% black
  static const Color inactiveText = Color(0x99FFFFFF); // 60% white
  static const Color secondaryText = Color(0xB3FFFFFF); // 70% white
  static const Color progressTrack = Color(0x33FFFFFF); // 20% white
}

// ─── ARS Dimension Constants ─────────────────────────────────────────────

class ArsDimensions {
  ArsDimensions._();

  // Capture button
  static const double captureOuterDiameter = 80.0;
  static const double captureInnerDiameter = 70.0;
  static const double captureOuterStroke = 4.0;
  static const double captureRecordingSquareSize = 30.0;
  static const double captureRecordingBorderRadius = 7.0;

  // Right tools
  static const double toolIconSize = 26.0;
  static const double toolLabelSize = 10.0;
  static const double toolVerticalGap = 22.0;
  static const double rightPanelPadding = 12.0;

  // Mode selector
  static const double modeActiveSize = 15.0;
  static const double modeInactiveSize = 13.0;
  static const double modeUnderlineHeight = 3.0;
  static const double modeUnderlineWidth = 20.0;

  // Gallery thumbnail
  static const double galleryThumbnailSize = 46.0;
  static const double galleryBorderRadius = 8.0;
  static const double galleryBorderWidth = 2.0;

  // Progress bar
  static const double progressBarHeight = 3.0;

  // Preview screen
  static const double previewActionButtonHeight = 50.0;
  static const double previewActionButtonRadius = 25.0;
  static const double previewActionGap = 10.0;
  static const double previewActionHorizontalPadding = 14.0;

  // Publish screen
  static const double publishThumbnailWidth = 120.0;
  static const double publishThumbnailHeight = 160.0;
  static const double publishThumbnailRadius = 8.0;
}
