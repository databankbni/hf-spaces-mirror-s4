import 'package:flutter/material.dart';
import '../theme/design_tokens.dart';

/// ARS Nepal premium app bar with gradient styling and optional actions.
class ArsAppBar extends StatelessWidget implements PreferredSizeWidget {
  final String title;
  final List<Widget>? actions;
  final Widget? leading;
  final bool centerTitle;
  final bool transparent;
  final double height;

  const ArsAppBar({
    super.key,
    required this.title,
    this.actions,
    this.leading,
    this.centerTitle = true,
    this.transparent = false,
    this.height = 56,
  });

  @override
  Size get preferredSize => Size.fromHeight(height + MediaQueryData().padding.top);

  @override
  Widget build(BuildContext context) {
    final padding = MediaQuery.of(context).padding;
    return Container(
      padding: EdgeInsets.only(top: padding.top),
      height: height + padding.top,
      decoration: BoxDecoration(
        gradient: transparent ? null : DesignTokens.nepalGradient,
      ),
      child: Row(
        children: [
          if (leading != null)
            Padding(
              padding: const EdgeInsets.only(left: 4),
              child: leading!,
            )
          else
            const SizedBox(width: 8),
          if (centerTitle) const Spacer(),
          Expanded(
            child: Text(
              title,
              textAlign: centerTitle ? TextAlign.center : TextAlign.start,
              style: const TextStyle(
                fontSize: 18,
                fontWeight: FontWeight.w700,
                color: Colors.white,
                letterSpacing: 0.3,
              ),
              overflow: TextOverflow.ellipsis,
            ),
          ),
          if (actions != null) ...actions!,
          if (actions != null) const SizedBox(width: 8),
          if (!centerTitle) const Spacer(),
        ],
      ),
    );
  }
}
