/**
 * ARS Nepal Admin Panel - API Service
 * Base URL, JWT token management, and API calls
 */

// Configuration
const API_CONFIG = {
    baseURL: 'https://api.ars.qzz.io/api',
    timeout: 30000
};

// Create axios instance
const api = axios.create({
    baseURL: API_CONFIG.baseURL,
    timeout: API_CONFIG.timeout,
    headers: {
        'Content-Type': 'application/json'
    }
});

// Request interceptor - add auth header
api.interceptors.request.use(
    config => {
        const token = localStorage.getItem('access_token');
        if (token) {
            config.headers['Authorization'] = `Bearer ${token}`;
        }
        return config;
    },
    error => Promise.reject(error)
);

// Response interceptor - handle errors
api.interceptors.response.use(
    response => response.data,
    error => {
        if (error.response) {
            switch (error.response.status) {
                case 401:
                    // Token expired or invalid
                    localStorage.removeItem('access_token');
                    localStorage.removeItem('refresh_token');
                    localStorage.removeItem('admin');
                    localStorage.removeItem('token_expiry');
                    if (!window.location.href.includes('index.html')) {
                        window.location.href = 'index.html';
                    }
                    return Promise.reject(new Error('Session expired. Please login again.'));
                case 403:
                    return Promise.reject(new Error(error.response.data?.error || 'Access denied'));
                case 404:
                    return Promise.reject(new Error(error.response.data?.error || 'Not found'));
                case 500:
                    return Promise.reject(new Error('Server error. Please try again.'));
                default:
                    return Promise.reject(new Error(error.response.data?.error || 'An error occurred'));
            }
        }
        return Promise.reject(new Error('Network error. Please check your connection.'));
    }
);

// Auth API (USES ADMINS TABLE - SEPARATE FROM USERS)
const AuthAPI = {
    login: (email, password, rememberMe = false) => 
        api.post('/admin/auth/login', { email, password, remember_me: rememberMe }),
    
    logout: () => 
        api.post('/admin/auth/logout'),
    
    verify: () =>
        api.get('/admin/auth/verify'),
    
    changePassword: (currentPassword, newPassword) => 
        api.post('/admin/auth/change-password', { current_password: currentPassword, new_password: newPassword })
};

// Dashboard API
const DashboardAPI = {
    getDashboard: (period = 'daily') => 
        api.get(`/admin/dashboard?period=${period}`),
    
    getStats: () => 
        api.get('/admin/dashboard/stats')
};

// Users API
const UsersAPI = {
    getUsers: (params = {}) => {
        const query = new URLSearchParams(params).toString();
        return api.get(`/admin/users?${query}`);
    },
    
    getUser: (id) => 
        api.get(`/admin/users/${id}`),
    
    updateUser: (id, data) => 
        api.put(`/admin/users/${id}`, data),
    
    banUser: (id, reason, duration = 'permanent') => 
        api.post(`/admin/users/${id}/ban`, { reason, duration }),
    
    unbanUser: (id) => 
        api.post(`/admin/users/${id}/unban`),
    
    verifyUser: (id) => 
        api.post(`/admin/users/${id}/verify`),
    
    unverifyUser: (id) => 
        api.post(`/admin/users/${id}/unverify`),
    
    deleteUser: (id) => 
        api.delete(`/admin/users/${id}`),
    
    getStats: () => 
        api.get('/admin/users/stats'),
    
    getUserVideos: (id) => 
        api.get(`/admin/users/${id}/videos`)
};

// Videos API
const VideosAPI = {
    getVideos: (params = {}) => {
        const query = new URLSearchParams(params).toString();
        return api.get(`/admin/videos?${query}`);
    },
    
    getVideo: (id) => 
        api.get(`/admin/videos/${id}`),
    
    updateStatus: (id, status, reason = '') => 
        api.put(`/admin/videos/${id}/status`, { status, reason }),
    
    setTrending: (id) => 
        api.post(`/admin/videos/${id}/trending`),
    
    removeTrending: (id) => 
        api.delete(`/admin/videos/${id}/trending`),
    
    setFeatured: (id) => 
        api.post(`/admin/videos/${id}/featured`),
    
    removeFeatured: (id) => 
        api.delete(`/admin/videos/${id}/featured`),
    
    deleteVideo: (id) => 
        api.delete(`/admin/videos/${id}`),
    
    getStats: () => 
        api.get('/admin/videos/stats')
};

// Reports API
const ReportsAPI = {
    getReports: (params = {}) => {
        const query = new URLSearchParams(params).toString();
        return api.get(`/admin/reports?${query}`);
    },
    
    getReport: (id) => 
        api.get(`/admin/reports/${id}`),
    
    resolveReport: (id, resolution, notes = '') => 
        api.post(`/admin/reports/${id}/resolve`, { resolution, notes }),
    
    assignReport: (id, moderatorId) => 
        api.post(`/admin/reports/${id}/assign`, { moderator_id: moderatorId }),
    
    getStats: () => 
        api.get('/admin/reports/stats'),
    
    // Appeals
    getAppeals: (params = {}) => {
        const query = new URLSearchParams(params).toString();
        return api.get(`/admin/appeals?${query}`);
    },
    
    getAppeal: (id) => 
        api.get(`/admin/appeals/${id}`),
    
    approveAppeal: (id, notes = '') => 
        api.post(`/admin/appeals/${id}/approve`, { notes }),
    
    rejectAppeal: (id, notes = '') => 
        api.post(`/admin/appeals/${id}/reject`, { notes })
};

// Notifications API
const NotificationsAPI = {
    send: (data) => 
        api.post('/admin/notifications/send', data),
    
    getNotifications: (params = {}) => {
        const query = new URLSearchParams(params).toString();
        return api.get(`/admin/notifications?${query}`);
    },
    
    getNotification: (id) => 
        api.get(`/admin/notifications/${id}`),
    
    deleteNotification: (id) => 
        api.delete(`/admin/notifications/${id}`),
    
    resendNotification: (id) => 
        api.post(`/admin/notifications/${id}/resend`),
    
    getGroups: () => 
        api.get('/admin/notifications/groups'),
    
    // Templates
    getTemplates: () => 
        api.get('/admin/notification-templates'),
    
    createTemplate: (data) => 
        api.post('/admin/notification-templates', data),
    
    updateTemplate: (id, data) => 
        api.put(`/admin/notification-templates/${id}`, data),
    
    deleteTemplate: (id) => 
        api.delete(`/admin/notification-templates/${id}`)
};

// Analytics API
const AnalyticsAPI = {
    getAnalytics: (period = 'daily') => 
        api.get(`/admin/analytics?period=${period}`),
    
    getGrowth: (days = 7) => 
        api.get(`/admin/analytics/growth?days=${days}`),
    
    getVideoUploads: (days = 7) => 
        api.get(`/admin/analytics/video-uploads?days=${days}`),
    
    getDemographics: () => 
        api.get('/admin/analytics/demographics'),
    
    getTopVideos: (limit = 5) => 
        api.get(`/admin/analytics/top-videos?limit=${limit}`),
    
    getTopCreators: (limit = 5) => 
        api.get(`/admin/analytics/top-creators?limit=${limit}`),
    
    exportData: (format = 'json', period = 'daily') => 
        api.get(`/admin/analytics/export?format=${format}&period=${period}`)
};

// Settings API
const SettingsAPI = {
    getSettings: () => 
        api.get('/admin/settings'),
    
    updateSettings: (settings) => 
        api.put('/admin/settings', settings),
    
    initializeSettings: () => 
        api.post('/admin/settings/initialize'),
    
    getBannedWords: (category = '') => 
        api.get(`/admin/settings/banned-words?category=${category}`),
    
    addBannedWord: (word, category = 'inappropriate', severity = 'medium') => 
        api.post('/admin/settings/banned-words', { word, category, severity }),
    
    deleteBannedWord: (id) => 
        api.delete(`/admin/settings/banned-words/${id}`),
    
    exportSettings: () => 
        api.get('/admin/settings/export'),
    
    // App Version Management
    getAppVersion: () => 
        api.get('/admin/app-version'),
    
    updateAppVersion: (data) => 
        api.put('/admin/app-version', data),
    
    getVersionHistory: () => 
        api.get('/admin/app-version/history')
};

// Sounds API
const SoundsAPI = {
    getSounds: (page = 1, search = '', filter = 'all', per_page = 20) => {
        const params = new URLSearchParams({ page, per_page });
        if (search) params.append('search', search);
        if (filter && filter !== 'all') params.append('filter', filter);
        return api.get(`/admin/sounds?${params.toString()}`);
    },
    
    getSound: (id) => 
        api.get(`/admin/sounds/${id}`),
    
    createSound: (data) => 
        api.post('/admin/sounds', data),
    
    updateSound: (id, data) => 
        api.put(`/admin/sounds/${id}`, data),
    
    deleteSound: (id) => 
        api.delete(`/admin/sounds/${id}`),
    
    toggleTrending: (id, is_trending) => 
        api.post(`/admin/sounds/${id}/trending`, { is_trending }),
    
    toggleBlock: (id, is_blocked) => 
        api.post(`/admin/sounds/${id}/block`, { is_blocked }),
    
    getSoundVideos: (id) => 
        api.get(`/admin/sounds/${id}/videos`),
    
    getStats: () => 
        api.get('/admin/sounds/stats')
};

// Withdrawals API
const WithdrawalsAPI = {
    getWithdrawals: (page = 1, search = '', status = 'all', method = 'all') => {
        const params = new URLSearchParams({ page });
        if (search) params.append('search', search);
        if (status && status !== 'all') params.append('status', status);
        if (method && method !== 'all') params.append('method', method);
        return api.get(`/admin/withdrawals?${params.toString()}`);
    },
    
    approve: (id) => 
        api.post(`/admin/withdrawals/${id}/approve`),
    
    reject: (id, reason) => 
        api.post(`/admin/withdrawals/${id}/reject`, { reason }),
    
    markPaid: (id) => 
        api.post(`/admin/withdrawals/${id}/mark-paid`),
    
    getStats: () => 
        api.get('/admin/withdrawals/stats')
};

// Coins API
const CoinsAPI = {
    getPackages: () => 
        api.get('/admin/coin-packages'),
    
    createPackage: (data) => 
        api.post('/admin/coin-packages', data),
    
    updatePackage: (id, data) => 
        api.put(`/admin/coin-packages/${id}`, data),
    
    deletePackage: (id) => 
        api.delete(`/admin/coin-packages/${id}`),
    
    togglePackage: (id, is_active) => 
        api.post(`/admin/coin-packages/${id}/toggle`, { is_active }),
    
    getTransactions: (page = 1, filter = 'all') => {
        const params = new URLSearchParams({ page });
        if (filter && filter !== 'all') params.append('filter', filter);
        return api.get(`/admin/coin-transactions?${params.toString()}`);
    },
    
    getStats: () => 
        api.get('/admin/coin-packages/stats')
};

// Gifts API
const GiftsAPI = {
    getGifts: () => 
        api.get('/admin/gifts'),
    
    createGift: (data) => 
        api.post('/admin/gifts', data),
    
    updateGift: (id, data) => 
        api.put(`/admin/gifts/${id}`, data),
    
    deleteGift: (id) => 
        api.delete(`/admin/gifts/${id}`),
    
    toggleGift: (id, is_active) => 
        api.post(`/admin/gifts/${id}/toggle`, { is_active }),
    
    getTransactions: (page = 1) => {
        const params = new URLSearchParams({ page });
        return api.get(`/admin/gift-transactions?${params.toString()}`);
    },
    
    getStats: () => 
        api.get('/admin/gifts/stats')
};

// Ads API
const AdsAPI = {
    getAds: (page = 1, status = 'all', search = '') => {
        const params = new URLSearchParams({ page });
        if (status && status !== 'all') params.append('status', status);
        if (search) params.append('search', search);
        return api.get(`/admin/ads?${params.toString()}`);
    },
    
    approve: (id) => 
        api.post(`/admin/ads/${id}/approve`),
    
    reject: (id, reason) => 
        api.post(`/admin/ads/${id}/reject`, { reason }),
    
    pause: (id) => 
        api.post(`/admin/ads/${id}/pause`),
    
    resume: (id) => 
        api.post(`/admin/ads/${id}/resume`),
    
    deleteAd: (id) => 
        api.delete(`/admin/ads/${id}`),
    
    getStats: (id) => 
        api.get(`/admin/ads/${id}/stats`),
    
    getOverallStats: () => 
        api.get('/admin/ads/stats')
};

// Livestreams API
const LivestreamsAPI = {
    getActive: () => 
        api.get('/admin/livestreams/active'),
    
    getHistory: (page = 1) => {
        const params = new URLSearchParams({ page });
        return api.get(`/admin/livestreams/history?${params.toString()}`);
    },
    
    forceStop: (id) => 
        api.post(`/admin/livestreams/${id}/force-stop`),
    
    getDetails: (id) => 
        api.get(`/admin/livestreams/${id}/details`),
    
    getStats: () => 
        api.get('/admin/livestreams/stats')
};

// Hashtags API
const HashtagsAPI = {
    getHashtags: (page = 1, search = '', filter = 'all', sortBy = 'usage_count') => {
        const params = new URLSearchParams({ page, sort_by: sortBy });
        if (search) params.append('search', search);
        if (filter && filter !== 'all') params.append('filter', filter);
        return api.get(`/admin/hashtags?${params.toString()}`);
    },
    
    create: (data) => 
        api.post('/admin/hashtags', data),
    
    delete: (id) => 
        api.delete(`/admin/hashtags/${id}`),
    
    toggleTrending: (id, is_trending) => 
        api.post(`/admin/hashtags/${id}/trending`, { is_trending }),
    
    toggleFeatured: (id, is_featured) => 
        api.post(`/admin/hashtags/${id}/featured`, { is_featured }),
    
    toggleBlock: (id, is_blocked) => 
        api.post(`/admin/hashtags/${id}/block`, { is_blocked }),
    
    updateTrendingOrder: (order) => 
        api.put('/admin/hashtags/trending-order', { order }),
    
    getStats: () => 
        api.get('/admin/hashtags/stats')
};

// Admins API
const AdminsAPI = {
    getAdmins: () => 
        api.get('/admin/admins'),
    
    createAdmin: (data) => 
        api.post('/admin/admins', data),
    
    updateAdmin: (id, data) => 
        api.put(`/admin/admins/${id}`, data),
    
    deleteAdmin: (id) => 
        api.delete(`/admin/admins/${id}`),
    
    toggleAdmin: (id, is_active) => 
        api.post(`/admin/admins/${id}/toggle`, { is_active }),
    
    resetPassword: (id) => 
        api.post(`/admin/admins/${id}/reset-password`)
};

// Logs API
const LogsAPI = {
    getLogs: (page = 1, action = 'all', admin = '', search = '') => {
        const params = new URLSearchParams({ page });
        if (action && action !== 'all') params.append('action', action);
        if (admin) params.append('admin', admin);
        if (search) params.append('search', search);
        return api.get(`/admin/logs?${params.toString()}`);
    },
    
    getDetails: (id) => 
        api.get(`/admin/logs/${id}/details`),
    
    exportLogs: (action = 'all', admin = '') => {
        const params = new URLSearchParams();
        if (action && action !== 'all') params.append('action', action);
        if (admin) params.append('admin', admin);
        return api.get(`/admin/logs/export?${params.toString()}`);
    },
    
    getStats: () => 
        api.get('/admin/logs/stats')
};

// Security API
const SecurityAPI = {
    getStats: () => 
        api.get('/admin/security/stats'),
    
    getFailedLogins: (page = 1) => {
        const params = new URLSearchParams({ page });
        return api.get(`/admin/security/failed-logins?${params.toString()}`);
    },
    
    getSuspiciousAccounts: (page = 1) => {
        const params = new URLSearchParams({ page });
        return api.get(`/admin/security/suspicious-accounts?${params.toString()}`);
    },
    
    getBlockedIPs: () => 
        api.get('/admin/security/blocked-ips'),
    
    blockIP: (ip_address, reason) => 
        api.post('/admin/security/block-ip', { ip_address, reason }),
    
    unblockIP: (ip_address) => 
        api.delete(`/admin/security/blocked-ips/${ip_address}`),
    
    getAutoBanRules: () => 
        api.get('/admin/security/auto-ban-rules'),
    
    updateAutoBanRules: (rules) => 
        api.put('/admin/security/auto-ban-rules', { rules })
};

// Toast notifications
const Toast = {
    show: (message, type = 'success', duration = 5000) => {
        const container = document.getElementById('toastContainer');
        if (!container) {
            // Create toast container if not exists
            const newContainer = document.createElement('div');
            newContainer.id = 'toastContainer';
            newContainer.className = 'toast-container';
            document.body.appendChild(newContainer);
        }
        
        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        
        let iconSvg = '';
        switch(type) {
            case 'success':
                iconSvg = '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/>';
                break;
            case 'error':
                iconSvg = '<circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/>';
                break;
            case 'warning':
                iconSvg = '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>';
                break;
            case 'info':
                iconSvg = '<circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/>';
                break;
        }
        
        toast.innerHTML = `
            <svg class="toast-icon" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                ${iconSvg}
            </svg>
            <div class="toast-content">
                <div class="toast-message">${message}</div>
            </div>
            <button class="toast-close" onclick="this.parentElement.remove()">
                <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="16" height="16">
                    <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
                </svg>
            </button>
        `;
        
        document.getElementById('toastContainer').appendChild(toast);
        
        // Auto remove after specified duration
        setTimeout(() => toast.remove(), duration);
    },
    
    success: (message) => Toast.show(message, 'success', 3000),
    error: (message) => Toast.show(message, 'error', 5000),
    warning: (message) => Toast.show(message, 'warning', 4000),
    info: (message) => Toast.show(message, 'info', 4000)
};

// Modal helpers
function openModal(id) {
    const modal = document.getElementById(id);
    if (modal) {
        // Remove inline styles that might be hiding the modal
        modal.style.display = 'flex';
        modal.style.visibility = 'visible';
        modal.style.opacity = '1';
        modal.classList.remove('closing');
        modal.classList.add('open');
    }
}

function closeModal(id) {
    const modal = document.getElementById(id);
    if (modal) {
        // Add closing state for animation
        modal.classList.add('closing');
        
        // After animation completes, remove the open class and force hide
        setTimeout(() => {
            modal.classList.remove('open');
            modal.classList.remove('closing');
            modal.style.display = 'none !important';
            modal.style.visibility = 'hidden';
            modal.style.opacity = '0';
        }, 200);
    }
}

// Also make sure to reset display when opening
window.addEventListener('click', function(e) {
    if (e.target && e.target.classList && e.target.classList.contains('modal-close')) {
        const modal = e.target.closest('.modal-overlay');
        if (modal) {
            closeModal(modal.id);
        }
    }
});

// Format helpers
const Formatters = {
    number: (num) => {
        if (num >= 1000000) return (num / 1000000).toFixed(1) + 'M';
        if (num >= 1000) return (num / 1000).toFixed(1) + 'K';
        return num.toString();
    },
    
    date: (dateString) => {
        if (!dateString) return '-';
        const date = new Date(dateString);
        return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
    },
    
    timeAgo: (dateString) => {
        if (!dateString) return '-';
        const date = new Date(dateString);
        const now = new Date();
        const diff = now - date;
        const minutes = Math.floor(diff / 60000);
        const hours = Math.floor(diff / 3600000);
        const days = Math.floor(diff / 86400000);
        
        if (minutes < 60) return `${minutes}m ago`;
        if (hours < 24) return `${hours}h ago`;
        if (days < 7) return `${days}d ago`;
        return Formatters.date(dateString);
    }
};

// Export
window.API = {
    config: API_CONFIG,
    auth: AuthAPI,
    dashboard: DashboardAPI,
    users: UsersAPI,
    videos: VideosAPI,
    sounds: SoundsAPI,
    withdrawals: WithdrawalsAPI,
    coins: CoinsAPI,
    gifts: GiftsAPI,
    ads: AdsAPI,
    livestreams: LivestreamsAPI,
    hashtags: HashtagsAPI,
    admins: AdminsAPI,
    logs: LogsAPI,
    security: SecurityAPI,
    reports: ReportsAPI,
    notifications: NotificationsAPI,
    analytics: AnalyticsAPI,
    settings: SettingsAPI,
    toast: Toast,
    formatters: Formatters,
    openModal,
    closeModal
};