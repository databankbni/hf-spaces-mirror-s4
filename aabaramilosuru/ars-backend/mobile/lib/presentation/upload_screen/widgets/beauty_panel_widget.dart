import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import '../../../theme/app_theme.dart';

class BeautyEffect {
  final String name;
  final IconData icon;
  final double defaultValue;

  const BeautyEffect({
    required this.name,
    required this.icon,
    this.defaultValue = 0.0,
  });
}

const List<BeautyEffect> kBeautyEffects = [
  BeautyEffect(name: 'Smooth', icon: Icons.blur_on_rounded),
  BeautyEffect(name: 'Brighten', icon: Icons.brightness_high_rounded),
  BeautyEffect(name: 'Contrast', icon: Icons.contrast_rounded),
  BeautyEffect(name: 'Warmth', icon: Icons.wb_sunny_rounded),
  BeautyEffect(name: 'Vignette', icon: Icons.photo_camera_back_rounded),
];

class BeautyPanelWidget extends StatefulWidget {
  final VoidCallback onClose;
  final void Function(String effect, double value) onChanged;

  const BeautyPanelWidget({
    super.key,
    required this.onClose,
    required this.onChanged,
  });

  @override
  State<BeautyPanelWidget> createState() => _BeautyPanelWidgetState();
}

class _BeautyPanelWidgetState extends State<BeautyPanelWidget> {
  final Map<String, double> _values = {};
  int _selectedIndex = 0;

  @override
  void initState() {
    super.initState();
    for (final effect in kBeautyEffects) {
      _values[effect.name] = effect.defaultValue;
    }
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      height: 220,
      decoration: const BoxDecoration(
        color: Color(0xFF161616),
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      child: Column(
        children: [
          // Handle bar + close
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
            child: Row(
              children: [
                const Spacer(),
                Container(
                  width: 36,
                  height: 4,
                  decoration: BoxDecoration(
                    color: Colors.white.withAlpha(60),
                    borderRadius: BorderRadius.circular(2),
                  ),
                ),
                const Spacer(),
                GestureDetector(
                  onTap: widget.onClose,
                  child: Container(
                    width: 32,
                    height: 32,
                    decoration: BoxDecoration(
                      color: Colors.white.withAlpha(20),
                      shape: BoxShape.circle,
                    ),
                    child: const Icon(
                      Icons.close_rounded,
                      color: Colors.white,
                      size: 18,
                    ),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 8),
          Text(
            'Beauty & Filters',
            style: GoogleFonts.manrope(
              fontSize: 15,
              fontWeight: FontWeight.w700,
              color: Colors.white,
            ),
          ),
          const SizedBox(height: 16),
          // Effects list
          SizedBox(
            height: 56,
            child: ListView.separated(
              scrollDirection: Axis.horizontal,
              padding: const EdgeInsets.symmetric(horizontal: 16),
              itemCount: kBeautyEffects.length,
              separatorBuilder: (_, __) => const SizedBox(width: 12),
              itemBuilder: (context, index) {
                final effect = kBeautyEffects[index];
                final isSelected = _selectedIndex == index;
                return GestureDetector(
                  onTap: () => setState(() => _selectedIndex = index),
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 16),
                    decoration: BoxDecoration(
                      gradient: isSelected
                          ? AppTheme.primaryGradient
                          : null,
                      color: isSelected ? null : Colors.white.withAlpha(15),
                      borderRadius: BorderRadius.circular(20),
                      border: Border.all(
                        color: isSelected
                            ? Colors.transparent
                            : Colors.white.withAlpha(20),
                      ),
                    ),
                    child: Row(
                      children: [
                        Icon(
                          effect.icon,
                          color: isSelected ? Colors.white : Colors.white54,
                          size: 18,
                        ),
                        const SizedBox(width: 8),
                        Text(
                          effect.name,
                          style: GoogleFonts.manrope(
                            fontSize: 13,
                            fontWeight: FontWeight.w600,
                            color: isSelected ? Colors.white : Colors.white54,
                          ),
                        ),
                      ],
                    ),
                  ),
                );
              },
            ),
          ),
          const SizedBox(height: 16),
          // Slider
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 20),
            child: Row(
              children: [
                const Icon(Icons.remove_rounded, color: Colors.white38, size: 18),
                Expanded(
                  child: SliderTheme(
                    data: SliderThemeData(
                      activeTrackColor: AppTheme.primary,
                      inactiveTrackColor: Colors.white.withAlpha(20),
                      thumbColor: Colors.white,
                      overlayColor: AppTheme.primary.withAlpha(30),
                      trackHeight: 3,
                      thumbShape: const RoundSliderThumbShape(enabledThumbRadius: 8),
                    ),
                    child: Slider(
                      value: _values[kBeautyEffects[_selectedIndex].name] ?? 0.0,
                      min: 0.0,
                      max: 1.0,
                      onChanged: (val) {
                        setState(() {
                          _values[kBeautyEffects[_selectedIndex].name] = val;
                        });
                        widget.onChanged(kBeautyEffects[_selectedIndex].name, val);
                      },
                    ),
                  ),
                ),
                const Icon(Icons.add_rounded, color: Colors.white38, size: 18),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
