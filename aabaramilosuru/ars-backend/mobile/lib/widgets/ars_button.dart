import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../theme/app_theme.dart';
import '../theme/design_tokens.dart';

/// ARS Nepal premium button with Nepal flag gradient, loading state, and animations.
class ArsButton extends StatefulWidget {
  final String label;
  final VoidCallback? onPressed;
  final bool isLoading;
  final bool isDisabled;
  final bool isOutlined;
  final bool isText;
  final bool isSmall;
  final bool isFullWidth;
  final IconData? icon;
  final Color? color;
  final double? height;

  const ArsButton({
    super.key,
    required this.label,
    this.onPressed,
    this.isLoading = false,
    this.isDisabled = false,
    this.isOutlined = false,
    this.isText = false,
    this.isSmall = false,
    this.isFullWidth = false,
    this.icon,
    this.color,
    this.height,
  });

  @override
  State<ArsButton> createState() => _ArsButtonState();
}

class _ArsButtonState extends State<ArsButton> with SingleTickerProviderStateMixin {
  late AnimationController _pulseController;
  bool _isPressed = false;

  @override
  void initState() {
    super.initState();
    _pulseController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 300),
    );
    if (widget.isLoading) _pulseController.repeat(reverse: true);
  }

  @override
  void didUpdateWidget(ArsButton oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.isLoading && !_pulseController.isAnimating) {
      _pulseController.repeat(reverse: true);
    } else if (!widget.isLoading) {
      _pulseController.reset();
    }
  }

  @override
  void dispose() {
    _pulseController.dispose();
    super.dispose();
  }

  bool get _isEnabled => !widget.isDisabled && !widget.isLoading && widget.onPressed != null;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    final btnHeight = widget.height ?? (widget.isSmall ? 40.0 : 52.0);
    final btnWidth = widget.isFullWidth ? double.infinity : null;

    final btnContent = widget.isLoading
        ? SizedBox(
            width: 22,
            height: 22,
            child: CircularProgressIndicator(
              strokeWidth: 2.5,
              valueColor: AlwaysStoppedAnimation<Color>(
                widget.isOutlined ? AppTheme.primary : Colors.white,
              ),
            ),
          )
        : Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              if (widget.icon != null) ...[
                Icon(widget.icon, size: widget.isSmall ? 16 : 20),
                const SizedBox(width: 8),
              ],
              Text(
                widget.label,
                style: TextStyle(
                  fontSize: widget.isSmall ? 13 : 15,
                  fontWeight: FontWeight.w700,
                  letterSpacing: 0.3,
                ),
              ),
            ],
          );

    final baseWidget = AnimatedBuilder(
      animation: _pulseController,
      builder: (context, _) {
        final scale = _isPressed ? 0.97 : (1.0 + _pulseController.value * 0.03);
        return Transform.scale(
          scale: scale,
          child: Container(
            height: btnHeight,
            constraints: btnWidth != null ? BoxConstraints(minWidth: btnWidth) : null,
            padding: EdgeInsets.symmetric(horizontal: widget.isSmall ? 20 : 28),
            decoration: _buildDecoration(theme),
            child: Center(child: btnContent),
          ),
        );
      },
    );

    return GestureDetector(
      onTapDown: _isEnabled ? (_) => setState(() => _isPressed = true) : null,
      onTapUp: _isEnabled
          ? (_) {
              setState(() => _isPressed = false);
              widget.onPressed?.call();
              HapticFeedback.lightImpact();
            }
          : null,
      onTapCancel: _isEnabled ? () => setState(() => _isPressed = false) : null,
      child: baseWidget,
    );
  }

  BoxDecoration _buildDecoration(ThemeData theme) {
    final borderRadius = BorderRadius.circular(DesignTokens.radiusLg);

    if (widget.isText) {
      return BoxDecoration(borderRadius: borderRadius);
    }

    if (widget.isOutlined) {
      return BoxDecoration(
        borderRadius: borderRadius,
        border: Border.all(
          color: _isEnabled
              ? (widget.color ?? AppTheme.primary).withValues(alpha: 0.6)
              : theme.colorScheme.outline.withValues(alpha: 0.3),
          width: 1.5,
        ),
      );
    }

    // Solid gradient button
    return BoxDecoration(
      borderRadius: borderRadius,
      gradient: widget.color != null
          ? LinearGradient(colors: [widget.color!, widget.color!.withValues(alpha: 0.8)])
          : DesignTokens.primaryGradient,
      boxShadow: _isEnabled
          ? [
              BoxShadow(
                color: (widget.color ?? AppTheme.primary).withValues(alpha: 0.3),
                blurRadius: 12,
                offset: const Offset(0, 4),
              ),
            ]
          : null,
    );
  }
}
