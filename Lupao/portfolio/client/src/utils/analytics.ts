// analytics.ts – simple event tracking wrapper
// In a real project you'd integrate with Google Analytics, Plausible, etc.

export type EventCategory = string;
export type EventAction = string;
export type EventLabel = string;
export interface AnalyticsEvent {
  category: EventCategory;
  action: EventAction;
  label?: EventLabel;
  value?: number;
}

/**
 * Track a custom event.
 * For now we just log to console – replace with real analytics provider.
 */
export function trackEvent(event: AnalyticsEvent) {
  if (typeof window !== 'undefined' && (window as any).gtag) {
    (window as any).gtag('event', event.action, {
      event_category: event.category,
      event_label: event.label,
      value: event.value,
    });
  } else {
    // Fallback: console.log for development
    console.log('Analytics event:', event);
  }
}

/**
 * Initialise analytics – call once on app start.
 */
export function initAnalytics() {
  // Placeholder for any setup (e.g., loading GA script)
  console.log('Analytics initialised');
}
