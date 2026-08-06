import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:google_fonts/google_fonts.dart';

import '../models/camera_effect.dart';

// ─── Effects Panel Widget ─────────────────────────────────────────────────────

class EffectsPanelWidget extends StatelessWidget {
  final int selectedEffectIndex;
  final Animation<double> panelAnimation;
  final VoidCallback onTogglePanel;
  final ValueChanged<int> onSelectEffect;
  final VoidCallback onClearEffect;

  const EffectsPanelWidget({
    super.key,
    required this.selectedEffectIndex,
    required this.panelAnimation,
    required this.onTogglePanel,
    required this.onSelectEffect,
    required this.onClearEffect,
  });

  @override
  Widget build(BuildContext context) {
    return Positioned.fill(
      child: GestureDetector(
        onTap: onTogglePanel,
        child: AnimatedBuilder(
          animation: panelAnimation,
          builder: (context, child) {
            return Container(
              color: Colors.black.withAlpha(
                (180 * panelAnimation.value).round(),
              ),
              child: child,
            );
          },
          child: Column(
            mainAxisAlignment: MainAxisAlignment.end,
            children: [
              Expanded(child: GestureDetector(onTap: onTogglePanel)),
              GestureDetector(
                onTap: () {},
                child: AnimatedBuilder(
                  animation: panelAnimation,
                  builder: (context, child) {
                    final slide = 1.0 - panelAnimation.value;
                    return Transform.translate(
                      offset: Offset(0, slide * 300),
                      child: child,
                    );
                  },
                  child: Container(
                    decoration: BoxDecoration(
                      color: const Color(0xFF111111).withAlpha(240),
                      borderRadius: const BorderRadius.vertical(
                        top: Radius.circular(20),
                      ),
                    ),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Padding(
                          padding: const EdgeInsets.only(top: 10, bottom: 4),
                          child: Container(
                            width: 40,
                            height: 4,
                            decoration: BoxDecoration(
                              color: Colors.white24,
                              borderRadius: BorderRadius.circular(2),
                            ),
                          ),
                        ),
                        Padding(
                          padding: const EdgeInsets.symmetric(
                            horizontal: 16,
                            vertical: 8,
                          ),
                          child: Row(
                            children: [
                              Text(
                                'Effects',
                                style: GoogleFonts.manrope(
                                  fontSize: 16,
                                  fontWeight: FontWeight.w700,
                                  color: Colors.white,
                                ),
                              ),
                              const Spacer(),
                              if (selectedEffectIndex > 0)
                                GestureDetector(
                                  onTap: onClearEffect,
                                  child: Container(
                                    padding: const EdgeInsets.symmetric(
                                      horizontal: 12,
                                      vertical: 5,
                                    ),
                                    decoration: BoxDecoration(
                                      color: Colors.white12,
                                      borderRadius: BorderRadius.circular(12),
                                    ),
                                    child: Text(
                                      'Clear',
                                      style: GoogleFonts.manrope(
                                        fontSize: 12,
                                        fontWeight: FontWeight.w600,
                                        color: Colors.white70,
                                      ),
                                    ),
                                  ),
                                ),
                              const SizedBox(width: 8),
                              GestureDetector(
                                onTap: onTogglePanel,
                                child: const Icon(
                                  Icons.close,
                                  color: Colors.white70,
                                  size: 22,
                                ),
                              ),
                            ],
                          ),
                        ),
                        SizedBox(
                          height: 200,
                          child: ListView.builder(
                            scrollDirection: Axis.horizontal,
                            padding: const EdgeInsets.symmetric(
                              horizontal: 12,
                              vertical: 8,
                            ),
                            itemCount: kEffects.length,
                            itemBuilder: (context, index) {
                              return _buildEffectItem(index);
                            },
                          ),
                        ),
                        const SizedBox(height: 16),
                      ],
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildEffectItem(int index) {
    final effect = kEffects[index];
    final isSelected = selectedEffectIndex == index;

    return GestureDetector(
      onTap: () {
        onSelectEffect(index);
        HapticFeedback.selectionClick();
      },
      child: Container(
        width: 72,
        margin: const EdgeInsets.symmetric(horizontal: 6),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            AnimatedContainer(
              duration: const Duration(milliseconds: 200),
              width: 60,
              height: 60,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                gradient: isSelected
                    ? const LinearGradient(
                        colors: [Color(0xFFFF2D55), Color(0xFFFF6B35)],
                        begin: Alignment.topLeft,
                        end: Alignment.bottomRight,
                      )
                    : null,
                color: isSelected ? null : effect.color.withAlpha(60),
                border: Border.all(
                  color: isSelected
                      ? const Color(0xFFFF2D55)
                      : effect.color.withAlpha(120),
                  width: isSelected ? 2.5 : 1.5,
                ),
                boxShadow: isSelected
                    ? [
                        BoxShadow(
                          color: const Color(0xFFFF2D55).withAlpha(100),
                          blurRadius: 10,
                          spreadRadius: 2,
                        ),
                      ]
                    : null,
              ),
              child: Icon(
                effect.icon,
                color: isSelected ? Colors.white : effect.color,
                size: 26,
              ),
            ),
            const SizedBox(height: 6),
            Text(
              effect.name,
              textAlign: TextAlign.center,
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              style: GoogleFonts.manrope(
                fontSize: 10,
                fontWeight: isSelected ? FontWeight.w700 : FontWeight.w400,
                color: isSelected ? Colors.white : Colors.white60,
                height: 1.2,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
