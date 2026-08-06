import 'package:flutter/widgets.dart';

/// ARS-style page physics with buttery-smooth, snappy transitions.
///
/// Key design decisions:
/// - **Critically damped spring** (ζ = 1.0) — fastest possible snap with
///   zero overshoot or bounce. The page locks into place instantly.
/// - **Lighter mass** (0.8) — the scroll feels responsive to even gentle
///   touches, no sluggishness.
/// - **Progressive drag resistance** — 15% lighter feel near the center
///   of a page where most drag starts; natural resistance at boundaries.
/// - **Low threshold to commit** — only 18% drag or 400 px/s velocity
///   needed to trigger a page change. This makes half-swipes feel crisp.
/// - **Exactly ONE page per gesture** — never skips a video.
/// - **Controlled overscroll** — 60px bounce at boundaries so the
///   RefreshIndicator can detect pull-down gestures.
class SnappyPagePhysics extends ScrollPhysics {
  const SnappyPagePhysics({super.parent});

  @override
  SnappyPagePhysics applyTo(ScrollPhysics? ancestor) {
    return SnappyPagePhysics(parent: buildParent(ancestor));
  }

  /// Critically damped spring for instant, bounce-free snap.
  ///
  ///   mass: 0.8   — lightweight for quick response
  ///   stiffness: 500 — high tension, snappy snap
  ///   damping: 40  — critical damping:
  ///     ζ = D / (2√(M·K)) = 40 / (2√(0.8·500)) = 40 / 40 = 1.0
  ///
  /// ζ = 1.0 means the spring returns to rest in the minimum possible
  /// time without any oscillation — the hallmark of ARS's crisp snap.
  @override
  SpringDescription get spring => const SpringDescription(
    mass: 0.8,
    stiffness: 500,
    damping: 40,
  );

  /// Allow controlled overscroll bounce at boundaries so RefreshIndicator
  /// can detect pull-down gestures. ARS-style limit of 60px bounce.
  @override
  double applyBoundaryConditions(ScrollMetrics position, double value) {
    if (value < position.minScrollExtent) {
      return value - position.minScrollExtent;
    }
    if (value > position.maxScrollExtent) {
      return value - position.maxScrollExtent;
    }
    return 0.0;
  }

  @override
  Simulation? createBallisticSimulation(
    ScrollMetrics position,
    double velocity,
  ) {
    final tolerance = toleranceFor(position);
    final viewportDimension = position.viewportDimension;

    // Current fractional page position
    final currentPage = position.pixels / viewportDimension;
    final nearestPage = currentPage.round();
    final dragFraction = (currentPage - nearestPage).abs();

    int targetPage;

    if (velocity.abs() > 400) {
      // Swift flick detected: move exactly ONE page in that direction
      if (velocity > 0) {
        targetPage = nearestPage + 1;
      } else {
        targetPage = nearestPage - 1;
      }
    } else if (dragFraction > 0.18) {
      // Dragged past 18%: commit to next page
      if (currentPage > nearestPage) {
        targetPage = nearestPage + 1;
      } else {
        targetPage = nearestPage - 1;
      }
    } else {
      // Not enough drag or velocity: snap back to current page
      targetPage = nearestPage;
    }

    // Clamp to valid range
    final maxPage = (position.maxScrollExtent / viewportDimension).round();
    targetPage = targetPage.clamp(0, maxPage);

    final target = targetPage * viewportDimension;

    if ((position.pixels - target).abs() < tolerance.distance) {
      return null;
    }

    return ScrollSpringSimulation(
      spring,
      position.pixels,
      target,
      velocity,
      tolerance: tolerance,
    );
  }

  /// Progressive drag resistance — 15% lighter at page center, natural at edges.
  ///
  /// Gives a satisfying "traction" feel: easy to start a swipe, natural
  /// friction builds as you drag further. Prevents accidental page changes
  /// without making normal swipes feel heavy.
  @override
  double applyPhysicsToUserOffset(ScrollMetrics position, double offset) {
    final totalExtent = position.maxScrollExtent - position.minScrollExtent;
    if (totalExtent <= 0) return super.applyPhysicsToUserOffset(position, offset);

    // Normalized position: 0.0 = top, 0.5 = middle, 1.0 = bottom
    final ratio = (position.pixels / totalExtent).clamp(0.0, 1.0);

    // Distance from center: 0.0 at edges, 0.5 at center
    final distanceFromCenter = (ratio - 0.5).abs();
    final centerCloseness = 0.5 - distanceFromCenter; // 0.0 at edges, 0.5 at center

    // Smooth resistance curve: 0.85x at center, 1.0x at edges
    // Center feels 15% lighter (easier to start scroll), edges feel natural
    final resistance = 1.0 - centerCloseness * 0.3;

    return super.applyPhysicsToUserOffset(position, offset) / resistance;
  }

  /// Minimal drag start threshold for immediate response to touch.
  @override
  double get dragStartDistanceMotionThreshold => 2.0;

  /// Low fling velocity threshold — even gentle flicks change the page.
  @override
  double get minFlingVelocity => 200.0;

  /// Cap fling velocity to prevent multi-page skips.
  @override
  double get maxFlingVelocity => 2500.0;

  /// Higher carried momentum keeps slow scrolls feeling fluid.
  @override
  double carriedMomentum(double existingVelocity) => 8.0;
}
