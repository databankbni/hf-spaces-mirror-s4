/* ========================================
   Auth - Authentication & Session Management
   ======================================== */

const Auth = {
    // Check if user is authenticated
    isAuthenticated: function() {
        const token = this.getToken();
        const admin = this.getAdmin();
        return token && admin;
    },
    
    // Get stored token
    getToken: function() {
        return localStorage.getItem(CONFIG.STORAGE_KEYS.TOKEN);
    },
    
    // Get stored admin data
    getAdmin: function() {
        const adminData = localStorage.getItem(CONFIG.STORAGE_KEYS.ADMIN);
        if (adminData) {
            try {
                return JSON.parse(adminData);
            } catch (e) {
                return null;
            }
        }
        return null;
    },
    
    // Login function
    login: async function(email, password, rememberMe = false) {
        try {
            const response = await axios.post(`${CONFIG.API_BASE_URL}/admin/auth/login`, {
                email: email,
                password: password
            });
            
            if (response.data.success) {
                // Store token (backend returns data.access_token)
                const token = response.data.data?.access_token || response.data.token;
                localStorage.setItem(CONFIG.STORAGE_KEYS.TOKEN, token);
                
                // Store admin data (backend returns data.admin)
                const admin = response.data.data?.admin || response.data.admin;
                localStorage.setItem(CONFIG.STORAGE_KEYS.ADMIN, JSON.stringify(admin));
                
                // Remember email if checked
                if (rememberMe) {
                    localStorage.setItem(CONFIG.STORAGE_KEYS.REMEMBERED_EMAIL, email);
                } else {
                    localStorage.removeItem(CONFIG.STORAGE_KEYS.REMEMBERED_EMAIL);
                }
                
                return response.data;
            } else {
                throw new Error(response.data.error || 'Login failed');
            }
        } catch (error) {
            if (error.response) {
                throw new Error(error.response.data.error || 'Login failed');
            }
            throw error;
        }
    },
    
    // Logout function
    logout: function() {
        // Get token BEFORE clearing storage
        const token = this.getToken();
        
        // Try to notify server (ignore errors)
        if (token) {
            try {
                axios.post(`${CONFIG.API_BASE_URL}/admin/auth/logout`, {}, {
                    headers: { 'Authorization': `Bearer ${token}` }
                });
            } catch (e) {
                // Ignore errors
            }
        }
        
        // Clear all auth data
        localStorage.removeItem(CONFIG.STORAGE_KEYS.TOKEN);
        localStorage.removeItem(CONFIG.STORAGE_KEYS.ADMIN);
        
        // Redirect to login — resolve admin root dynamically
        const path = window.location.pathname;
        const parts = path.split('/').filter(Boolean);
        const pagesIdx = parts.indexOf('pages');
        let loginPath;
        if (pagesIdx === -1) {
            loginPath = 'index.html';
        } else {
            const depth = parts.length - pagesIdx - 1;
            loginPath = '../'.repeat(depth + 1) + 'index.html';
        }
        window.location.href = loginPath;
    },
    
    // Validate session
    validateSession: async function() {
        if (!this.isAuthenticated()) {
            this.logout();
            return false;
        }
        
        try {
            const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/auth/verify`, {
                headers: {
                    'Authorization': `Bearer ${this.getToken()}`
                }
            });
            
            if (!response.data.success) {
                this.logout();
                return false;
            }
            
            return true;
        } catch (error) {
            this.logout();
            return false;
        }
    },
    
    // Refresh token
    refreshToken: async function() {
        // For now, just verify the token is still valid
        // The backend doesn't have a refresh endpoint, so we verify manually
        try {
            const response = await axios.get(`${CONFIG.API_BASE_URL}/admin/auth/verify`, {
                headers: {
                    'Authorization': `Bearer ${this.getToken()}`
                }
            });
            
            if (response.data.success) {
                return true;
            }
            return false;
        } catch (error) {
            return false;
        }
    },
    
    // Change password
    changePassword: async function(currentPassword, newPassword) {
        try {
            const response = await axios.post(
                `${CONFIG.API_BASE_URL}/admin/auth/change-password`,
                {
                    current_password: currentPassword,
                    new_password: newPassword
                },
                {
                    headers: {
                        'Authorization': `Bearer ${this.getToken()}`
                    }
                }
            );
            
            return response.data;
        } catch (error) {
            throw new Error(error.response?.data?.error || 'Failed to change password');
        }
    },
    
    // Update profile
    updateProfile: async function(data) {
        try {
            const response = await axios.put(
                `${CONFIG.API_BASE_URL}/admin/profile`,
                data,
                {
                    headers: {
                        'Authorization': `Bearer ${this.getToken()}`
                    }
                }
            );
            
            if (response.data.success) {
                // Update stored admin data
                const admin = this.getAdmin();
                const updatedAdmin = response.data.data?.admin || response.data.admin;
                Object.assign(admin, updatedAdmin);
                localStorage.setItem(CONFIG.STORAGE_KEYS.ADMIN, JSON.stringify(admin));
            }
            
            return response.data;
        } catch (error) {
            throw new Error(error.response?.data?.error || 'Failed to update profile');
        }
    },
    
    // Check role permission
    hasRole: function(role) {
        const admin = this.getAdmin();
        if (!admin) return false;
        
        const roleHierarchy = {
            [CONFIG.ROLES.SUPER_ADMIN]: 3,
            [CONFIG.ROLES.ADMIN]: 2,
            [CONFIG.ROLES.MODERATOR]: 1
        };
        
        const adminLevel = roleHierarchy[admin.role] || 0;
        const requiredLevel = roleHierarchy[role] || 0;
        
        return adminLevel >= requiredLevel;
    },
    
    // Check if super admin
    isSuperAdmin: function() {
        return this.hasRole(CONFIG.ROLES.SUPER_ADMIN);
    },
    
    // Get admin name
    getAdminName: function() {
        const admin = this.getAdmin();
        return admin ? (admin.name || admin.username || 'Admin') : 'Admin';
    },
    
    // Get admin role display
    getAdminRole: function() {
        const admin = this.getAdmin();
        if (!admin) return 'Administrator';
        
        const roleMap = {
            [CONFIG.ROLES.SUPER_ADMIN]: 'Super Admin',
            [CONFIG.ROLES.ADMIN]: 'Administrator',
            [CONFIG.ROLES.MODERATOR]: 'Moderator'
        };
        
        return roleMap[admin.role] || 'Administrator';
    },
    
    // Get admin avatar
    getAdminAvatar: function() {
        const admin = this.getAdmin();
        if (admin && admin.avatar_url) {
            return admin.avatar_url;
        }
        return null;
    }
};

// Export for use in other files
window.Auth = Auth;