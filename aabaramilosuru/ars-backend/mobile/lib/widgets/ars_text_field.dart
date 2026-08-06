import 'package:flutter/material.dart';
import '../theme/app_theme.dart';
import '../theme/design_tokens.dart';

/// ARS Nepal premium text field with validation, icon, and Nepal-themed styling.
class ArsTextField extends StatefulWidget {
  final TextEditingController controller;
  final String label;
  final String? hint;
  final String? errorText;
  final String? helperText;
  final IconData? prefixIcon;
  final IconData? suffixIcon;
  final VoidCallback? onSuffixTap;
  final bool isObscure;
  final bool isPassword;
  final TextInputType? keyboardType;
  final TextInputAction? textInputAction;
  final ValueChanged<String>? onChanged;
  final VoidCallback? onSubmitted;
  final int? maxLines;
  final int? maxLength;
  final bool enabled;
  final bool autoFocus;
  final FocusNode? focusNode;

  const ArsTextField({
    super.key,
    required this.controller,
    required this.label,
    this.hint,
    this.errorText,
    this.helperText,
    this.prefixIcon,
    this.suffixIcon,
    this.onSuffixTap,
    this.isObscure = false,
    this.isPassword = false,
    this.keyboardType,
    this.textInputAction,
    this.onChanged,
    this.onSubmitted,
    this.maxLines = 1,
    this.maxLength,
    this.enabled = true,
    this.autoFocus = false,
    this.focusNode,
  });

  @override
  State<ArsTextField> createState() => _ArsTextFieldState();
}

class _ArsTextFieldState extends State<ArsTextField> {
  bool _obscured = false;
  bool _hasFocus = false;

  @override
  void initState() {
    super.initState();
    _obscured = widget.isObscure || widget.isPassword;
    widget.focusNode?.addListener(_onFocusChange);
  }

  @override
  void dispose() {
    widget.focusNode?.removeListener(_onFocusChange);
    super.dispose();
  }

  void _onFocusChange() => setState(() => _hasFocus = widget.focusNode?.hasFocus ?? false);

  @override
  Widget build(BuildContext context) {
    final hasError = widget.errorText != null && widget.errorText!.isNotEmpty;
    final borderColor = hasError
        ? AppTheme.error
        : _hasFocus
            ? AppTheme.primary
            : AppTheme.muted.withValues(alpha: 0.5);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        // Label
        Padding(
          padding: const EdgeInsets.only(bottom: 6, left: 4),
          child: Text(
            widget.label,
            style: TextStyle(
              fontSize: 13,
              fontWeight: FontWeight.w600,
              color: hasError ? AppTheme.error : AppTheme.textSecondary,
              letterSpacing: 0.3,
            ),
          ),
        ),
        // Input field
        Container(
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(DesignTokens.radiusLg),
            color: AppTheme.surfaceVariant,
            border: Border.all(color: borderColor, width: _hasFocus ? 1.5 : 1),
          ),
          child: Row(
            children: [
              if (widget.prefixIcon != null)
                Padding(
                  padding: const EdgeInsets.only(left: 14),
                  child: Icon(
                    widget.prefixIcon,
                    size: 20,
                    color: _hasFocus ? AppTheme.primary : AppTheme.textMuted,
                  ),
                ),
              Expanded(
                child: TextField(
                  controller: widget.controller,
                  obscureText: _obscured,
                  keyboardType: widget.keyboardType,
                  textInputAction: widget.textInputAction,
                  onChanged: widget.onChanged,
                  onSubmitted: (_) => widget.onSubmitted?.call(),
                  maxLines: widget.maxLines,
                  maxLength: widget.maxLength,
                  enabled: widget.enabled,
                  autofocus: widget.autoFocus,
                  focusNode: widget.focusNode,
                  style: const TextStyle(
                    fontSize: 15,
                    color: AppTheme.textPrimary,
                    height: 1.4,
                  ),
                  decoration: InputDecoration(
                    border: InputBorder.none,
                    contentPadding: EdgeInsets.only(
                      left: widget.prefixIcon != null ? 12 : 16,
                      right: 16,
                      top: 14,
                      bottom: 14,
                    ),
                    hintText: widget.hint,
                    hintStyle: TextStyle(
                      color: AppTheme.textMuted.withValues(alpha: 0.6),
                      fontSize: 15,
                    ),
                    counterText: '',
                  ),
                ),
              ),
              // Password toggle
              if (widget.isPassword)
                GestureDetector(
                  onTap: () => setState(() => _obscured = !_obscured),
                  child: Padding(
                    padding: const EdgeInsets.only(right: 12),
                    child: Icon(
                      _obscured ? Icons.visibility_off_rounded : Icons.visibility_rounded,
                      size: 20,
                      color: AppTheme.textMuted,
                    ),
                  ),
                ),
              // Custom suffix icon
              if (widget.suffixIcon != null && !widget.isPassword)
                GestureDetector(
                  onTap: widget.onSuffixTap,
                  child: Padding(
                    padding: const EdgeInsets.only(right: 12),
                    child: Icon(widget.suffixIcon, size: 20, color: AppTheme.textMuted),
                  ),
                ),
            ],
          ),
        ),
        // Error / helper text
        if (hasError || widget.helperText != null)
          Padding(
            padding: const EdgeInsets.only(top: 4, left: 4),
            child: Text(
              hasError ? widget.errorText! : widget.helperText!,
              style: TextStyle(
                fontSize: 11,
                color: hasError ? AppTheme.error : AppTheme.textMuted,
                fontWeight: hasError ? FontWeight.w500 : FontWeight.w400,
              ),
            ),
          ),
      ],
    );
  }
}
