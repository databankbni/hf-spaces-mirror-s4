import 'package:flutter/material.dart';

class TopGradientOverlay extends StatelessWidget {
  const TopGradientOverlay({super.key});

  @override
  Widget build(BuildContext context) {
    return IgnorePointer(
      child: Container(
        decoration: const BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
            colors: [
              Color(0x42000000), // ~26% black — gentler than black54
              Colors.transparent,
            ],
            stops: [0.0, 0.55],
          ),
        ),
      ),
    );
  }
}

class BottomGradientOverlay extends StatelessWidget {
  const BottomGradientOverlay({super.key});

  @override
  Widget build(BuildContext context) {
    return IgnorePointer(
      child: Container(
        decoration: const BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.bottomCenter,
            end: Alignment.topCenter,
            colors: [
              Color(0x55000000), // ~33% black — keeps caption readable
              Colors.transparent,
            ],
            stops: [0.0, 0.55],
          ),
        ),
      ),
    );
  }
}
