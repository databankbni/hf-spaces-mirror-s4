import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../../theme/app_theme.dart';

class FeedTabBarWidget extends StatelessWidget {
  final TabController tabController;

  const FeedTabBarWidget({super.key, required this.tabController});

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [Colors.black.withAlpha(180), Colors.transparent],
        ),
      ),
      padding: const EdgeInsets.only(top: 8, bottom: 16),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          _FeedTab(label: 'Following', tabController: tabController, index: 1),
          const SizedBox(width: 8),
          _FeedTab(label: 'For You', tabController: tabController, index: 0),
          const SizedBox(width: 8),
          _FeedTab(label: 'Trending', tabController: tabController, index: 2),
        ],
      ),
    );
  }
}

class _FeedTab extends StatefulWidget {
  final String label;
  final TabController tabController;
  final int index;

  const _FeedTab({
    required this.label,
    required this.tabController,
    required this.index,
  });

  @override
  State<_FeedTab> createState() => _FeedTabState();
}

class _FeedTabState extends State<_FeedTab>
    with TickerProviderStateMixin {
  late AnimationController _indicatorAnimController;
  late AnimationController _pressAnimController;
  late Animation<double> _pressAnim;
  bool _wasActive = false;

  @override
  void initState() {
    super.initState();
    widget.tabController.addListener(_onTabChange);

    _indicatorAnimController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 350),
    );

    _pressAnimController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 120),
    );
    _pressAnim = Tween<double>(begin: 1.0, end: 0.92).animate(
      CurvedAnimation(parent: _pressAnimController, curve: Curves.easeInOutBack),
    );

    if (widget.tabController.index == widget.index) {
      _indicatorAnimController.value = 1.0;
      _wasActive = true;
    }
  }

  @override
  void didUpdateWidget(_FeedTab oldWidget) {
    super.didUpdateWidget(oldWidget);
    _syncState();
  }

  void _syncState() {
    final isActive = widget.tabController.index == widget.index;
    if (isActive && !_wasActive) {
      _indicatorAnimController.forward(from: 0.0);
      _wasActive = true;
    } else if (!isActive && _wasActive) {
      _indicatorAnimController.reverse();
      _wasActive = false;
    }
  }

  void _onTabChange() {
    if (mounted) {
      setState(() {});
      _syncState();
    }
  }

  @override
  void dispose() {
    widget.tabController.removeListener(_onTabChange);
    _indicatorAnimController.dispose();
    _pressAnimController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final isActive = widget.tabController.index == widget.index;

    return AnimatedBuilder(
      animation: Listenable.merge([_indicatorAnimController, _pressAnim]),
      builder: (context, _) {
        final indicatorWidth = _indicatorAnimController.value * 28.0;
        final pressScale = _pressAnim.value;

        return Transform.scale(
          scale: pressScale,
          child: GestureDetector(
            onTapDown: (_) => _pressAnimController.forward(),
            onTapUp: (_) {
              _pressAnimController.reverse();
              widget.tabController.animateTo(widget.index);
            },
            onTapCancel: () => _pressAnimController.reverse(),
            child: AnimatedContainer(
              duration: const Duration(milliseconds: 200),
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    widget.label,
                    style: GoogleFonts.manrope(
                      fontSize: 14,
                      fontWeight: isActive ? FontWeight.w800 : FontWeight.w500,
                      color: isActive ? Colors.white : Colors.white.withAlpha(140),
                    ),
                  ),
                  const SizedBox(height: 4),
                  // Underline with spring animation
                  AnimatedContainer(
                    duration: const Duration(milliseconds: 250),
                    curve: Curves.easeOutCubic,
                    height: indicatorWidth > 0 ? 2.5 : 0,
                    width: indicatorWidth > 0 ? indicatorWidth : 0,
                    decoration: BoxDecoration(
                      gradient: isActive ? AppTheme.primaryGradient : null,
                      borderRadius: BorderRadius.circular(2),
                      boxShadow: isActive
                          ? [
                              BoxShadow(
                                color: AppTheme.primary.withAlpha(100),
                                blurRadius: 4,
                                spreadRadius: 0,
                              ),
                            ]
                          : null,
                    ),
                  ),
                ],
              ),
            ),
          ),
        );
      },
    );
  }
}
