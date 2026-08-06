import 'package:flutter/material.dart';
import 'package:cached_network_image/cached_network_image.dart';
import '../theme/app_theme.dart';
import '../theme/design_tokens.dart';

/// ARS Nepal cached image with Nepal-themed placeholder and error states.
class ArsImage extends StatelessWidget {
  final String? imageUrl;
  final double width;
  final double height;
  final BoxFit fit;
  final double borderRadius;
  final String? placeholderText;
  final Color? backgroundColor;
  final Widget Function(BuildContext, String)? placeholder;
  final Widget Function(BuildContext, String, Object)? errorWidget;
  final EdgeInsetsGeometry? margin;

  const ArsImage({
    super.key,
    this.imageUrl,
    required this.width,
    required this.height,
    this.fit = BoxFit.cover,
    this.borderRadius = 0,
    this.placeholderText,
    this.backgroundColor,
    this.placeholder,
    this.errorWidget,
    this.margin,
  });

  /// Circular avatar with gradient ring.
  factory ArsImage.avatar({
    String? imageUrl,
    double size = DesignTokens.avatarXl,
    String? name,
  }) {
    return ArsImage(
      imageUrl: imageUrl,
      width: size,
      height: size,
      fit: BoxFit.cover,
      borderRadius: size / 2,
      placeholderText: name?.isNotEmpty == true ? name![0].toUpperCase() : null,
    );
  }

  @override
  Widget build(BuildContext context) {
    Widget imageWidget;

    if (imageUrl != null && imageUrl!.isNotEmpty) {
      imageWidget = ClipRRect(
        borderRadius: BorderRadius.circular(borderRadius),
        child: CachedNetworkImage(
          imageUrl: imageUrl!,
          width: width,
          height: height,
          fit: fit,
          placeholder: placeholder ?? (context, url) => _buildPlaceholder(),
          errorWidget: errorWidget ?? (context, url, error) => _buildError(),
        ),
      );
    } else {
      imageWidget = _buildPlaceholder();
    }

    if (margin != null) {
      return Padding(
        padding: margin!,
        child: imageWidget,
      );
    }

    return imageWidget;
  }

  Widget _buildPlaceholder() {
    return Container(
      width: width,
      height: height,
      decoration: BoxDecoration(
        color: backgroundColor ?? AppTheme.surfaceVariant,
        borderRadius: BorderRadius.circular(borderRadius),
      ),
      child: placeholderText != null
          ? Center(
              child: Text(
                placeholderText!,
                style: TextStyle(
                  fontSize: width * 0.35,
                  fontWeight: FontWeight.w700,
                  color: AppTheme.textMuted.withValues(alpha: 0.5),
                ),
              ),
            )
          : const Center(
              child: Icon(
                Icons.person_rounded,
                size: 24,
                color: Color(0xFF666666),
              ),
            ),
    );
  }

  Widget _buildError() {
    return Container(
      width: width,
      height: height,
      decoration: BoxDecoration(
        color: AppTheme.surfaceVariant,
        borderRadius: BorderRadius.circular(borderRadius),
      ),
      child: Center(
        child: Icon(
          Icons.broken_image_outlined,
          size: width * 0.3,
          color: AppTheme.textMuted.withValues(alpha: 0.4),
        ),
      ),
    );
  }
}

/// Nepal flag gradient avatar ring wrapper.
class ArsAvatarWithRing extends StatelessWidget {
  final String? imageUrl;
  final double size;
  final String? name;
  final bool showVerified;
  final Widget? badge;

  const ArsAvatarWithRing({
    super.key,
    this.imageUrl,
    this.size = DesignTokens.avatarXl,
    this.name,
    this.showVerified = false,
    this.badge,
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      width: size + 4,
      height: size + 4,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        gradient: showVerified
            ? const LinearGradient(
                colors: [Color(0xFFFF0066), Color(0xFF7B68EE), Color(0xFF00C8FF)],
              )
            : const LinearGradient(
                colors: [Color(0xFFDC143C), Color(0xFF003893)],
              ),
      ),
      child: Padding(
        padding: const EdgeInsets.all(2),
        child: ArsImage.avatar(
          imageUrl: imageUrl,
          size: size,
          name: name,
        ),
      ),
    );
  }
}
