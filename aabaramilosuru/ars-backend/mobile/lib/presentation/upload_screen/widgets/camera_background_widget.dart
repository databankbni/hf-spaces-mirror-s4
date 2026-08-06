import 'package:camera/camera.dart';
import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:permission_handler/permission_handler.dart';

import '../../../theme/app_theme.dart';

// ─── Camera Background Widget ─────────────────────────────────────────────────

class CameraBackgroundWidget extends StatelessWidget {
  final bool isLoadingCamera;
  final bool permissionDenied;
  final bool cameraInitialized;
  final CameraController? cameraController;
  final bool isSwitchingCamera;
  final ColorFilter? activeColorFilter;

  const CameraBackgroundWidget({
    super.key,
    required this.isLoadingCamera,
    required this.permissionDenied,
    required this.cameraInitialized,
    required this.cameraController,
    required this.isSwitchingCamera,
    required this.activeColorFilter,
  });

  @override
  Widget build(BuildContext context) {
    if (isLoadingCamera) {
      return Container(
        color: Colors.black,
        child: const Center(
          child: CircularProgressIndicator(color: AppTheme.primary),
        ),
      );
    }
    if (permissionDenied) {
      return const PermissionDeniedWidget();
    }

    Widget cameraWidget;
    if (cameraInitialized && cameraController != null && cameraController!.value.isInitialized) {
      cameraWidget = _buildCameraPreview();
    } else {
      cameraWidget = Container(color: Colors.black);
    }

    final colorFilter = activeColorFilter;
    Widget filtered = colorFilter != null
        ? ColorFiltered(colorFilter: colorFilter, child: cameraWidget)
        : cameraWidget;

    return Stack(
      fit: StackFit.expand,
      children: [
        filtered,
        // Subtle overlay during switch (no spinner, keeps old preview visible)
        if (isSwitchingCamera)
          Container(color: Colors.black.withAlpha(60)),
      ],
    );
  }

  Widget _buildCameraPreview() {
    final controller = cameraController!;
    final size = controller.value.previewSize;
    
    if (size == null) {
      return CameraPreview(controller);
    }

    // Camera preview - fill screen, no mirror needed (Android handles it natively)
    return SizedBox.expand(
      child: FittedBox(
        fit: BoxFit.cover,
        child: SizedBox(
          width: size.height,
          height: size.width,
          child: CameraPreview(controller),
        ),
      ),
    );
  }
}

// ─── Permission Denied Widget ─────────────────────────────────────────────────

class PermissionDeniedWidget extends StatelessWidget {
  const PermissionDeniedWidget({super.key});

  @override
  Widget build(BuildContext context) {
    return Container(
      color: Colors.black,
      child: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              width: 80,
              height: 80,
              decoration: BoxDecoration(
                color: AppTheme.primary.withAlpha(40),
                shape: BoxShape.circle,
              ),
              child: const Icon(
                Icons.camera_alt_rounded,
                color: AppTheme.primary,
                size: 40,
              ),
            ),
            const SizedBox(height: 16),
            Text(
              'Camera permission required',
              style: GoogleFonts.manrope(
                fontSize: 16,
                fontWeight: FontWeight.w700,
                color: Colors.white,
              ),
            ),
            const SizedBox(height: 8),
            Text(
              'Please allow camera access to continue',
              style: GoogleFonts.manrope(fontSize: 13, color: Colors.white60),
            ),
            const SizedBox(height: 24),
            GestureDetector(
              onTap: () async => await openAppSettings(),
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 28, vertical: 12),
                decoration: BoxDecoration(
                  gradient: AppTheme.primaryGradient,
                  borderRadius: BorderRadius.circular(24),
                ),
                child: Text(
                  'Open Settings',
                  style: GoogleFonts.manrope(
                    fontSize: 14,
                    fontWeight: FontWeight.w700,
                    color: Colors.white,
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
