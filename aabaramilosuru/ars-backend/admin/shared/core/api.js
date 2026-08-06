/* ========================================
   API - All API Calls for ARS Nepal Admin
   ======================================== */

const API = {
    // Get auth header
    getAuthHeader: function() {
        const token = Auth.getToken();
        return token ? { 'Authorization': `Bearer ${token}` } : {};
    },
    
    // Handle API response
    handleResponse: function(response) {
        if (response.data.success) {
            return response.data;
        }
        // API uses 'error' field, not 'message'
        throw new Error(response.data.error || response.data.message || 'Request failed');
    },
    
    // Handle API error
    handleError: function(error) {
        if (error.response) {
            // 401 = token expired/invalid → redirect to login
            if (error.response.status === 401) {
                localStorage.removeItem('access_token');
                localStorage.removeItem('admin');
                const path = window.location.pathname;
                const parts = path.split('/').filter(Boolean);
                const pagesIdx = parts.indexOf('pages');
                const loginPath = pagesIdx === -1
                    ? 'index.html'
                    : '../'.repeat(parts.length - pagesIdx - 1 + 1) + 'index.html';
                window.location.href = loginPath;
                return;
            }
            // API uses 'error' field, not 'message'
            const message = error.response.data?.error || error.response.data?.message || 'Server error';
            throw new Error(message);
        }
        if (error.request) {
            throw new Error('Network error - cannot reach server');
        }
        throw error;
    },
    
    // Auth API
    auth: {
        login: async function(email, password, rememberMe = false) {
            try {
                const response = await axios.post(`${CONFIG.API_BASE_URL}/admin/auth/login`, {
                    email,
                    password,
                    remember_me: rememberMe
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        verify: async function() {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/auth/verify`, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        logout: async function() {
            try {
                const response = await axios.post(`${CONFIG.API_BASE_URL}/admin/auth/logout`, {}, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        changePassword: async function(currentPassword, newPassword) {
            try {
                const response = await axios.post(
                    `${CONFIG.API_BASE_URL}/admin/auth/change-password`,
                    { current_password: currentPassword, new_password: newPassword },
                    { headers: API.getAuthHeader() }
                );
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        }
    },
    
    // Dashboard API
    dashboard: {
        get: async function(period = 'daily') {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/dashboard`, {
                    params: { period },
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        }
    },
    
    // Users API
    users: {
        getAll: async function(params = {}) {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/users`, {
                    params,
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        getById: async function(id) {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/users/${id}`, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        ban: async function(id, reason, expiresAt = null) {
            try {
                const response = await axios.post(`${CONFIG.API_BASE_URL}/admin/users/${id}/ban`, 
                    { reason, expires_at: expiresAt },
                    { headers: API.getAuthHeader() }
                );
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        unban: async function(id) {
            try {
                const response = await axios.post(`${CONFIG.API_BASE_URL}/admin/users/${id}/unban`, {}, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        verify: async function(id, verified = true) {
            try {
                const response = await axios.post(`${CONFIG.API_BASE_URL}/admin/users/${id}/verify`, 
                    { verified },
                    { headers: API.getAuthHeader() }
                );
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        delete: async function(id) {
            try {
                const response = await axios.delete(`${CONFIG.API_BASE_URL}/admin/users/${id}`, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },

        update: async function(id, data) {
            try {
                const response = await axios.put(`${CONFIG.API_BASE_URL}/admin/users/${id}`, data, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        }
    },
    
    // Videos API
    videos: {
        getAll: async function(params = {}) {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/videos`, {
                    params,
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        getById: async function(id) {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/videos/${id}`, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        updateStatus: async function(id, status) {
            try {
                const response = await axios.put(`${CONFIG.API_BASE_URL}/admin/videos/${id}/status`, 
                    { status },
                    { headers: API.getAuthHeader() }
                );
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        setTrending: async function(id, isTrending) {
            try {
                const response = await axios.post(`${CONFIG.API_BASE_URL}/admin/videos/${id}/trending`, 
                    { is_trending: isTrending },
                    { headers: API.getAuthHeader() }
                );
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        setFeatured: async function(id, isFeatured) {
            try {
                const response = await axios.post(`${CONFIG.API_BASE_URL}/admin/videos/${id}/featured`, 
                    { is_featured: isFeatured },
                    { headers: API.getAuthHeader() }
                );
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        delete: async function(id) {
            try {
                const response = await axios.delete(`${CONFIG.API_BASE_URL}/admin/videos/${id}`, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        }
    },
    
    // Sounds API
    sounds: {
        getAll: async function(params = {}) {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/sounds`, {
                    params,
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },

        getStats: async function() {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/sounds/stats`, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },

        update: async function(id, data) {
            try {
                const response = await axios.put(`${CONFIG.API_BASE_URL}/admin/sounds/${id}`, data, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },

        toggleTrending: async function(id, isTrending) {
            try {
                const response = await axios.post(`${CONFIG.API_BASE_URL}/admin/sounds/${id}/trending`,
                    { is_trending: isTrending },
                    { headers: API.getAuthHeader() }
                );
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },

        toggleBlock: async function(id, isBlocked) {
            try {
                const response = await axios.post(`${CONFIG.API_BASE_URL}/admin/sounds/${id}/block`,
                    { is_blocked: isBlocked },
                    { headers: API.getAuthHeader() }
                );
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },

        delete: async function(id) {
            try {
                const response = await axios.delete(`${CONFIG.API_BASE_URL}/admin/sounds/${id}`, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        }
    },
    
    // Hashtags API
    hashtags: {
        getAll: async function(params = {}) {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/hashtags`, {
                    params,
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        updateTrending: async function(id, data) {
            try {
                const response = await axios.put(`${CONFIG.API_BASE_URL}/admin/hashtags/${id}/trending`, data, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        }
    },
    
    // Reports/Moderation API
    reports: {
        getAll: async function(params = {}) {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/reports`, {
                    params,
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        resolve: async function(id, action, note = '') {
            try {
                const response = await axios.post(`${CONFIG.API_BASE_URL}/admin/reports/${id}/resolve`,
                    { action, note },
                    { headers: API.getAuthHeader() }
                );
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        }
    },
    
    // Withdrawals API
    withdrawals: {
        getAll: async function(params = {}) {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/withdrawals`, {
                    params,
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        approve: async function(id) {
            try {
                const response = await axios.post(`${CONFIG.API_BASE_URL}/admin/withdrawals/${id}/approve`, {}, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        reject: async function(id, reason) {
            try {
                const response = await axios.post(`${CONFIG.API_BASE_URL}/admin/withdrawals/${id}/reject`,
                    { reason },
                    { headers: API.getAuthHeader() }
                );
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        }
    },
    
    // Coins API
    coins: {
        getPackages: async function() {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/packages`, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        getTransactions: async function(params = {}) {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/transactions`, {
                    params,
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        createPackage: async function(data) {
            try {
                const response = await axios.post(`${CONFIG.API_BASE_URL}/admin/packages`, data, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        updatePackage: async function(id, data) {
            try {
                const response = await axios.put(`${CONFIG.API_BASE_URL}/admin/packages/${id}`, data, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        deletePackage: async function(id) {
            try {
                const response = await axios.delete(`${CONFIG.API_BASE_URL}/admin/packages/${id}`, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },

        getStats: async function() {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/coins/stats`, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        }
    },
    
    // Gifts API
    gifts: {
        getAll: async function(params = {}) {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/gifts`, {
                    params,
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        create: async function(data) {
            try {
                const response = await axios.post(`${CONFIG.API_BASE_URL}/admin/gifts`, data, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        update: async function(id, data) {
            try {
                const response = await axios.put(`${CONFIG.API_BASE_URL}/admin/gifts/${id}`, data, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        delete: async function(id) {
            try {
                const response = await axios.delete(`${CONFIG.API_BASE_URL}/admin/gifts/${id}`, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        }
    },
    
    // Ads API
    ads: {
        getAll: async function(params = {}) {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/ads`, {
                    params,
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        update: async function(id, data) {
            try {
                const response = await axios.put(`${CONFIG.API_BASE_URL}/admin/ads/${id}`, data, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        }
    },
    
    // Analytics API
    analytics: {
        get: async function(period = 'daily') {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/analytics`, {
                    params: { period },
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },

        // Alias used by dashboard.js
        getDashboard: async function(period = 'daily') {
            return API.analytics.get(period);
        }
    },
    
    // Admins API
    admins: {
        getAll: async function(params = {}) {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/admins`, {
                    params,
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        getById: async function(id) {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/admins/${id}`, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        create: async function(data) {
            try {
                const response = await axios.post(`${CONFIG.API_BASE_URL}/admin/admins`, data, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        update: async function(id, data) {
            try {
                const response = await axios.put(`${CONFIG.API_BASE_URL}/admin/admins/${id}`, data, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        delete: async function(id) {
            try {
                const response = await axios.delete(`${CONFIG.API_BASE_URL}/admin/admins/${id}`, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        }
    },
    
    // Livestreams API
    livestreams: {
        getAll: async function(params = {}) {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/livestreams`, {
                    params,
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        getById: async function(id) {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/livestreams/${id}`, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        end: async function(id) {
            try {
                const response = await axios.post(`${CONFIG.API_BASE_URL}/admin/livestreams/${id}/end`, {}, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        }
    },
    
    // Logs API
    logs: {
        getAll: async function(params = {}) {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/logs`, {
                    params,
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        }
    },
    
    // Security API
    security: {
        getFailedLogins: async function(params = {}) {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/security/failed-logins`, {
                    params,
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        getBlockedIPs: async function() {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/security/blocked-ips`, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        blockIP: async function(ip) {
            try {
                const response = await axios.post(`${CONFIG.API_BASE_URL}/admin/security/block-ip`, { ip }, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        unblockIP: async function(ip) {
            try {
                const response = await axios.post(`${CONFIG.API_BASE_URL}/admin/security/unblock-ip`, { ip }, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        }
    },
    
    // Settings API
    settings: {
        get: async function() {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/settings`, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        update: async function(data) {
            try {
                const response = await axios.put(`${CONFIG.API_BASE_URL}/admin/settings`, data, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        // Alias used by settings.js
        getSettings: async function() {
            return API.settings.get();
        },
        
        // Alias used by settings.js
        updateSettings: async function(data) {
            return API.settings.update(data);
        },
        
        addBannedWord: async function(word, category = 'inappropriate', severity = 'medium') {
            try {
                const response = await axios.post(`${CONFIG.API_BASE_URL}/admin/settings/banned-words`,
                    { word, category, severity },
                    { headers: API.getAuthHeader() }
                );
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        deleteBannedWord: async function(id) {
            try {
                const response = await axios.delete(`${CONFIG.API_BASE_URL}/admin/settings/banned-words/${id}`, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        getAppVersion: async function() {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/app-version`, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        updateAppVersion: async function(data) {
            try {
                const response = await axios.put(`${CONFIG.API_BASE_URL}/admin/app-version`, data, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        }
    },
    
    // Notifications API
    notifications: {
        getAll: async function(params = {}) {
            try {
                const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/notifications`, {
                    params,
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        send: async function(data) {
            try {
                const response = await axios.post(`${CONFIG.API_BASE_URL}/admin/notifications/send`, data, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        delete: async function(id) {
            try {
                const response = await axios.delete(`${CONFIG.API_BASE_URL}/admin/notifications/${id}`, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        },
        
        markAllAsRead: async function() {
            try {
                const response = await axios.post(`${CONFIG.API_BASE_URL}/admin/notifications/read-all`, {}, {
                    headers: API.getAuthHeader()
                });
                return API.handleResponse(response);
            } catch (error) {
                return API.handleError(error);
            }
        }
    }
};

// Export for use in other files
window.API = API;