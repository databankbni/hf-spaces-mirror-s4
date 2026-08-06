import 'package:flutter/material.dart';
import '../theme/app_theme.dart';
import '../theme/design_tokens.dart';

/// ARS Nepal themed divider with optional label.
class ArsDivider extends StatelessWidget {
  final String? label;
  final double thickness;
  final double indent;

  const ArsDivider({
    super.key,
    this.label,
    this.thickness = 1,
    this.indent = 0,
  });

  @override
  Widget build(BuildContext context) {
    if (label != null) {
      return Row(
        children: [
          Expanded(child: _line()),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16),
            child: Text(
              label!,
              style: TextStyle(
                fontSize: 12,
                color: AppTheme.textMuted.withValues(alpha: 0.7),
                fontWeight: FontWeight.w500,
                letterSpacing: 0.5,
              ),
            ),
          ),
          Expanded(child: _line()),
        ],
      );
    }
    return _line();
  }

  Widget _line() {
    return Container(
      height: thickness,
      decoration: BoxDecoration(
        gradient: LinearGradient(
          colors: [
            Colors.transparent,
            AppTheme.muted.withValues(alpha: 0.3),
            Colors.transparent,
          ],
        ),
      ),
    );
  }
}

/// Nepal flag gradient divider.
class ArsGradientDivider extends StatelessWidget {
  final double height;

  const ArsGradientDivider({super.key, this.height = 2});

  @override
  Widget build(BuildContext context) {
    return Container(
      height: height,
      decoration: const BoxDecoration(
        gradient: DesignTokens.nepalGradient,
      ),
    );
  }
}
