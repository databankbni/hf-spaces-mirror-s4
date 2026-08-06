/* ========================================
   Config - App Configuration & Constants
   ======================================== */

const CONFIG = {
    // API Configuration — auto-detects dev vs production
    API_BASE_URL: (function() {
        const host = window.location.hostname;
        if (host === 'localhost' || host === '127.0.0.1') {
            return 'http://localhost:5000/api';
        }
        // Try to read from meta tag (set by backend), fallback to same-origin
        const meta = document.querySelector('meta[name="api-base-url"]');
        if (meta) return meta.getAttribute('content');
        // Same-origin: backend serves admin so /api is on same host
        return window.location.origin + '/api';
    })(),
    API_TIMEOUT: 30000,
    
    // App Info
    APP_NAME: 'Aaba Ramilo Suru',
    APP_SHORT_NAME: 'ARS',
    APP_VERSION: '1.0.0',
    
    // Pagination
    DEFAULT_PAGE_SIZE: 10,
    PAGE_SIZES: [10, 25, 50, 100],
    
    // Cache
    CACHE_DURATION: 5 * 60 * 1000, // 5 minutes
    
    // Storage Keys
    STORAGE_KEYS: {
        ADMIN: 'admin',
        TOKEN: 'access_token',
        REFRESH_TOKEN: 'refresh_token',
        THEME: 'ars_theme',
        SIDEBAR_STATE: 'ars_sidebar',
        REMEMBERED_EMAIL: 'ars_remembered_email',
        NOTIFICATIONS: 'ars_notifications'
    },
    
    // Routes (pages/ subdirectories)
    ROUTES: {
        LOGIN: 'index.html',
        DASHBOARD: 'pages/dashboard/dashboard.html',
        USERS: 'pages/users/users.html',
        VIDEOS: 'pages/videos/videos.html',
        SOUNDS: 'pages/sounds/sounds.html',
        LIVESTREAMS: 'pages/livestreams/livestreams.html',
        HASHTAGS: 'pages/hashtags/hashtags.html',
        MODERATION: 'pages/moderation/moderation.html',
        WITHDRAWALS: 'pages/withdrawals/withdrawals.html',
        COINS: 'pages/coins/coins.html',
        GIFTS: 'pages/gifts/gifts.html',
        ADS: 'pages/ads/ads.html',
        ANALYTICS: 'pages/analytics/analytics.html',
        SECURITY: 'pages/security/security.html',
        LOGS: 'pages/logs/logs.html',
        ADMINS: 'pages/admins/admins.html',
        SETTINGS: 'pages/settings/settings.html',
        NOTIFICATIONS: 'pages/notifications/notifications.html',
        USER_DETAIL: 'user_detail.html',
        VIDEO_DETAIL: 'video_detail.html'
    },
    
    // User Roles
    ROLES: {
        SUPER_ADMIN: 'super_admin',
        ADMIN: 'admin',
        MODERATOR: 'moderator'
    },
    
    // User Status
    USER_STATUS: {
        ACTIVE: 'active',
        INACTIVE: 'inactive',
        BANNED: 'banned',
        VERIFIED: 'verified'
    },
    
    // Video Status
    VIDEO_STATUS: {
        PUBLISHED: 'published',
        DRAFT: 'draft',
        PENDING: 'pending',
        REJECTED: 'rejected',
        DELETED: 'deleted'
    },
    
    // Report Types
    REPORT_TYPES: {
        VIDEO: 'video',
        USER: 'user',
        COMMENT: 'comment'
    },
    
    // Report Reasons
    REPORT_REASONS: {
        SPAM: 'spam',
        INAPPROPRIATE: 'inappropriate',
        COPYRIGHT: 'copyright',
        HARASSMENT: 'harassment',
        VIOLENCE: 'violence',
        FAKE: 'fake',
        OTHER: 'other'
    },
    
    // Withdrawal Status
    WITHDRAWAL_STATUS: {
        PENDING: 'pending',
        APPROVED: 'approved',
        REJECTED: 'rejected',
        COMPLETED: 'completed',
        FAILED: 'failed'
    },
    
    // Notification Types
    NOTIFICATION_TYPES: {
        SYSTEM: 'system',
        USER: 'user',
        REPORT: 'report',
        WITHDRAWAL: 'withdrawal',
        PROMOTION: 'promotion'
    },
    
    // Chart Colors
    CHART_COLORS: {
        PRIMARY: '#6366f1',
        SECONDARY: '#8b5cf6',
        ACCENT: '#06b6d4',
        SUCCESS: '#10b981',
        WARNING: '#f59e0b',
        ERROR: '#ef4444',
        INFO: '#3b82f6'
    },
    
    // Date Formats
    DATE_FORMATS: {
        SHORT: 'MMM DD, YYYY',
        LONG: 'MMMM DD, YYYY',
        TIME: 'HH:mm',
        DATETIME: 'MMM DD, YYYY HH:mm',
        ISO: 'YYYY-MM-DD'
    },
    
    // Animation Durations
    ANIMATION: {
        FAST: 150,
        NORMAL: 250,
        SLOW: 350
    },
    
    // Debounce & Throttle
    DEBOUNCE_DELAY: 300,
    THROTTLE_DELAY: 200
};

// Export for use in other files
window.CONFIG = CONFIG;