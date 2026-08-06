import 'package:flutter/material.dart';
import '../theme/design_tokens.dart';

/// ARS Nepal glassmorphism card with optional gradient accent border.
class ArsCard extends StatelessWidget {
  final Widget child;
  final EdgeInsetsGeometry? padding;
  final double? height;
  final double? width;
  final VoidCallback? onTap;
  final Color? accentColor;
  final bool hasBorder;
  final EdgeInsetsGeometry? margin;

  const ArsCard({
    super.key,
    required this.child,
    this.padding,
    this.height,
    this.width,
    this.onTap,
    this.accentColor,
    this.hasBorder = true,
    this.margin,
  });

  @override
  Widget build(BuildContext context) {
    final card = Container(
      height: height,
      width: width,
      margin: margin ?? EdgeInsets.zero,
      padding: padding ?? DesignTokens.cardPadding,
      decoration: BoxDecoration(
        color: Theme.of(context).colorScheme.surface.withValues(alpha: 0.6),
        borderRadius: BorderRadius.circular(DesignTokens.radiusXl),
        border: hasBorder
            ? Border.all(
                color: accentColor?.withValues(alpha: 0.15) ??
                    Colors.white.withValues(alpha: 0.06),
              )
            : null,
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.2),
            blurRadius: 16,
            offset: const Offset(0, 4),
          ),
        ],
      ),
      child: ClipRRect(
        borderRadius: BorderRadius.circular(DesignTokens.radiusXl),
        child: child,
      ),
    );

    if (onTap != null) {
      return GestureDetector(
        onTap: () {
          HapticFeedback.lightImpact();
          onTap?.call();
        },
        child: card,
      );
    }

    return card;
  }
}

/// Gradient-accented card with Nepal flag top border.
class ArsCardAccent extends StatelessWidget {
  final Widget child;
  final EdgeInsetsGeometry? padding;
  final double? height;
  final VoidCallback? onTap;

  const ArsCardAccent({
    super.key,
    required this.child,
    this.padding,
    this.height,
    this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    return ClipRRect(
      borderRadius: BorderRadius.circular(DesignTokens.radiusXl),
      child: Container(
        height: height,
        decoration: BoxDecoration(
          color: Theme.of(context).colorScheme.surface.withValues(alpha: 0.6),
          borderRadius: BorderRadius.circular(DesignTokens.radiusXl),
          border: Border.all(color: Colors.white.withValues(alpha: 0.06)),
        ),
        child: Column(
          children: [
            // Gradient accent line at top
            Container(
              height: 3,
              decoration: const BoxDecoration(
                gradient: DesignTokens.nepalGradient,
              ),
            ),
            // Content
            Expanded(
              child: Padding(
                padding: padding ?? DesignTokens.cardPadding,
                child: child,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
