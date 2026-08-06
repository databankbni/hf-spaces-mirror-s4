/**
 * ARS Nepal Admin Panel - Common Initialization
 * Session check, sidebar badges, global UI
 */

const Common = {
    /**
     * Initialize common features on all authenticated pages
     */
    init: function() {
        this.validateSession();
        this.loadSidebarBadges();
        this.setupAutoRefresh();
        this.highlightActiveSidebarItem();
        this.initializeLogout();
        this.initializeProfileClick();
        this.initializeModalBackdrop();
    },
    
    /**
     * Validate session - check token exists and not expired
     */
    validateSession: function() {
        const token = localStorage.getItem('access_token');
        const tokenExpiry = localStorage.getItem('token_expiry');
        
        if (!token) {
            window.location.href = 'index.html';
            return false;
        }
        
        if (tokenExpiry && new Date(tokenExpiry) < new Date()) {
            Auth.clearSession();
            window.location.href = 'index.html?expired=true';
            return false;
        }
        
        return true;
    },
    
    /**
     * Load sidebar badge counts
     */
    loadSidebarBadges: async function() {
        try {
            // Get pending reports count
            const reportsResponse = await API.reports.getStats();
            const pendingReports = reportsResponse.data?.pending || 0;
            
            // Update moderation badge
            const modBadge = document.querySelector('.nav-item[href*="moderation"] .nav-badge');
            if (modBadge) {
                modBadge.textContent = pendingReports;
                modBadge.style.display = pendingReports > 0 ? 'block' : 'none';
            }
            
            // Get pending withdrawals count
            const withdrawalsResponse = await API.withdrawals.getStats();
            const pendingWithdrawals = withdrawalsResponse.data?.pending || 0;
            
            // Update withdrawals badge
            const wdBadge = document.querySelector('.nav-item[href*="withdrawals"] .nav-badge');
            if (wdBadge) {
                wdBadge.textContent = pendingWithdrawals;
                wdBadge.style.display = pendingWithdrawals > 0 ? 'block' : 'none';
            }
            
            // Get pending appeals count
            const appealsResponse = await API.reports.getAppeals({ status: 'pending' });
            const pendingAppeals = appealsResponse.data?.total || 0;
            
            // Update appeals badge in moderation
            const appealsBadge = document.querySelector('.nav-item[href*="moderation"] .nav-badge');
            if (appealsBadge) {
                const total = pendingReports + pendingAppeals;
                appealsBadge.textContent = total;
                appealsBadge.style.display = total > 0 ? 'block' : 'none';
            }
        } catch (error) {
            console.error('Error loading badge counts:', error);
        }
    },
    
    /**
     * Setup auto refresh for badge counts
     */
    setupAutoRefresh: function() {
        // Refresh badge counts every 60 seconds
        setInterval(() => {
            this.loadSidebarBadges();
        }, 60000);
    },
    
    /**
     * Highlight active sidebar item
     */
    highlightActiveSidebarItem: function() {
        const currentPage = window.location.pathname.split('/').pop() || 'dashboard.html';
        const navItems = document.querySelectorAll('.nav-item');
        
        navItems.forEach(item => {
            const href = item.getAttribute('href');
            if (href && href.includes(currentPage)) {
                item.classList.add('active');
            } else {
                item.classList.remove('active');
            }
        });
    },
    
    /**
     * Initialize logout button
     */
    initializeLogout: function() {
        const logoutBtn = document.getElementById('logoutBtn');
        if (logoutBtn) {
            logoutBtn.addEventListener('click', function(e) {
                e.preventDefault();
                Common.showConfirmDialog(
                    'Logout',
                    'Are you sure you want to logout?',
                    () => Auth.logout()
                );
            });
        }
    },
    
    /**
     * Initialize profile click handler
     */
    initializeProfileClick: function() {
        const userProfile = document.getElementById('userProfile');
        if (userProfile) {
            userProfile.style.cursor = 'pointer';
            userProfile.title = 'Click to view profile';
            userProfile.addEventListener('click', function(e) {
                e.preventDefault();
                // Check if Profile object exists (loaded on page)
                if (window.Profile && typeof Profile.openProfileModal === 'function') {
                    Profile.openProfileModal();
                } else {
                    // Redirect to settings page if Profile not loaded
                    window.location.href = 'pages/settings/settings.html';
                }
            });
        }
     },
     
     /**
      * Initialize modal backdrop click handler
      */
     initializeModalBackdrop: function() {
         // Close modal when clicking on backdrop (outside the modal)
         document.addEventListener('click', function(e) {
             // Check if clicked element is a modal-overlay
             if (e.target && e.target.classList && e.target.classList.contains('modal-overlay')) {
                 // Get the modal ID and close it
                 const modalId = e.target.id;
                 if (modalId) {
                     closeModal(modalId);
                 }
             }
         });
     },
     
     /**
      * Format number with K/M suffix
     */
    formatNumber: function(num) {
        if (num === null || num === undefined) return '0';
        num = parseInt(num) || 0;
        if (num >= 1000000) return (num / 1000000).toFixed(1) + 'M';
        if (num >= 1000) return (num / 1000).toFixed(1) + 'K';
        return num.toString();
    },
    
    /**
     * Format currency (NPR)
     */
    formatCurrency: function(amount) {
        if (amount === null || amount === undefined) return 'Rs 0';
        amount = parseInt(amount) || 0;
        return 'Rs ' + amount.toLocaleString('en-IN');
    },
    
    /**
     * Format date (Jan 15, 2024)
     */
    formatDate: function(dateString) {
        if (!dateString) return '-';
        const date = new Date(dateString);
        return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
    },
    
    /**
     * Format time ago (2 hours ago / Just now / Yesterday)
     */
    formatTimeAgo: function(dateString) {
        if (!dateString) return '-';
        const date = new Date(dateString);
        const now = new Date();
        const diff = now - date;
        const minutes = Math.floor(diff / 60000);
        const hours = Math.floor(diff / 3600000);
        const days = Math.floor(diff / 86400000);
        
        if (minutes < 1) return 'Just now';
        if (minutes < 60) return `${minutes}m ago`;
        if (hours < 24) return `${hours}h ago`;
        if (days === 1) return 'Yesterday';
        if (days < 7) return `${days}d ago`;
        return this.formatDate(dateString);
    },
    
    /**
     * Show toast notification
     */
    showToast: function(message, type = 'success') {
        const container = document.getElementById('toastContainer');
        if (!container) {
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
            default:
                iconSvg = '<circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/>';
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
        
        // Auto remove
        const duration = type === 'error' ? 5000 : 3000;
        setTimeout(() => toast.remove(), duration);
    },
    
    /**
     * Show confirm dialog
     */
    showConfirmDialog: function(title, message, onConfirm) {
        return new Promise((resolve) => {
            const modal = document.createElement('div');
            modal.className = 'modal confirm-modal';
            modal.id = 'confirmDialogModal';
            modal.innerHTML = `
                <div class="modal-backdrop"></div>
                <div class="modal-content" style="max-width: 400px;">
                    <div class="modal-header">
                        <h3>${title}</h3>
                        <button class="modal-close" onclick="Common.closeModal('confirmDialogModal')">
                            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
                        </button>
                    </div>
                    <div class="modal-body">
                        <p style="color: var(--text-secondary);">${message}</p>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" id="confirmCancelBtn">Cancel</button>
                        <button class="btn btn-danger" id="confirmOkBtn">Confirm</button>
                    </div>
                </div>
            `;
            
            document.body.appendChild(modal);
            
            const closeModal = () => {
                modal.remove();
                resolve(false);
            };
            
            document.getElementById('confirmCancelBtn').addEventListener('click', closeModal);
            document.getElementById('confirmOkBtn').addEventListener('click', () => {
                modal.remove();
                resolve(true);
                if (onConfirm) onConfirm();
            });
            modal.querySelector('.modal-backdrop').addEventListener('click', closeModal);
        });
    },
    
    /**
     * Show input dialog
     */
    showInputDialog: function(title, message, placeholder, onConfirm) {
        return new Promise((resolve) => {
            const modal = document.createElement('div');
            modal.className = 'modal';
            modal.id = 'inputDialogModal';
            modal.innerHTML = `
                <div class="modal-backdrop"></div>
                <div class="modal-content" style="max-width: 400px;">
                    <div class="modal-header">
                        <h3>${title}</h3>
                        <button class="modal-close" onclick="Common.closeModal('inputDialogModal')">
                            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
                        </button>
                    </div>
                    <div class="modal-body">
                        <p style="color: var(--text-secondary); margin-bottom: 12px;">${message}</p>
                        <input type="text" class="form-input" id="inputDialogField" placeholder="${placeholder}">
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" id="inputCancelBtn">Cancel</button>
                        <button class="btn btn-primary" id="inputOkBtn">Confirm</button>
                    </div>
                </div>
            `;
            
            document.body.appendChild(modal);
            document.getElementById('inputDialogField').focus();
            
            const closeModal = () => {
                modal.remove();
                resolve(null);
            };
            
            document.getElementById('inputCancelBtn').addEventListener('click', closeModal);
            document.getElementById('inputOkBtn').addEventListener('click', () => {
                const value = document.getElementById('inputDialogField').value;
                modal.remove();
                resolve(value);
                if (onConfirm) onConfirm(value);
            });
            modal.querySelector('.modal-backdrop').addEventListener('click', closeModal);
        });
    },
    
    /**
     * Show ban modal
     */
    showBanModal: function(userId, username, onConfirm) {
        return new Promise((resolve) => {
            const modal = document.createElement('div');
            modal.className = 'modal';
            modal.id = 'banModal';
            modal.innerHTML = `
                <div class="modal-backdrop"></div>
                <div class="modal-content" style="max-width: 450px;">
                    <div class="modal-header">
                        <h3>Ban User</h3>
                        <button class="modal-close" onclick="Common.closeModal('banModal')">
                            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
                        </button>
                    </div>
                    <div class="modal-body">
                        <p style="margin-bottom: 16px;">Ban <strong>${username}</strong>? Please provide a reason.</p>
                        <div class="form-group">
                            <label class="form-label">Reason (required)</label>
                            <textarea class="form-input" id="banReason" rows="3" placeholder="Enter reason for ban..."></textarea>
                        </div>
                        <div class="form-group">
                            <label class="form-label">Duration</label>
                            <select class="form-select" id="banDuration">
                                <option value="1">1 Day</option>
                                <option value="3">3 Days</option>
                                <option value="7">7 Days</option>
                                <option value="30">30 Days</option>
                                <option value="permanent">Permanent</option>
                            </select>
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" id="banCancelBtn">Cancel</button>
                        <button class="btn btn-danger" id="banConfirmBtn">Ban User</button>
                    </div>
                </div>
            `;
            
            document.body.appendChild(modal);
            
            const closeModal = () => {
                modal.remove();
                resolve(null);
            };
            
            document.getElementById('banCancelBtn').addEventListener('click', closeModal);
            document.getElementById('banConfirmBtn').addEventListener('click', () => {
                const reason = document.getElementById('banReason').value.trim();
                const duration = document.getElementById('banDuration').value;
                
                if (!reason) {
                    document.getElementById('banReason').classList.add('error');
                    return;
                }
                
                modal.remove();
                resolve({ reason, duration });
                if (onConfirm) onConfirm(reason, duration);
            });
            modal.querySelector('.modal-backdrop').addEventListener('click', closeModal);
        });
    },
    
    /**
     * Close modal by ID
     */
    closeModal: function(modalId) {
        const modal = document.getElementById(modalId);
        if (modal) modal.remove();
    },
    
    /**
     * Set button loading state
     */
    setButtonLoading: function(button, isLoading) {
        if (!button) return;
        
        if (isLoading) {
            button.disabled = true;
            button.dataset.originalText = button.innerHTML;
            button.innerHTML = '<span class="loading-spinner" style="width: 16px; height: 16px;"></span>';
        } else {
            button.disabled = false;
            button.innerHTML = button.dataset.originalText || button.innerHTML;
        }
    },
    
    /**
     * Show skeleton rows
     */
    showSkeletonRows: function(container, count = 5) {
        if (!container) return;
        
        let html = '';
        for (let i = 0; i < count; i++) {
            html += `
                <tr class="skeleton-row">
                    <td><div class="skeleton skeleton-avatar"></div></td>
                    <td><div class="skeleton skeleton-text"></div></td>
                    <td><div class="skeleton skeleton-text short"></div></td>
                    <td><div class="skeleton skeleton-text"></div></td>
                    <td><div class="skeleton skeleton-text short"></div></td>
                </tr>
            `;
        }
        container.innerHTML = html;
    },
    
    /**
     * Show empty state
     */
    showEmptyState: function(container, message, icon = 'folder') {
        if (!container) return;
        
        const icons = {
            'folder': '<path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>',
            'users': '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
            'video': '<polygon points="23 7 16 12 23 17 23 7"/><rect x="1" y="5" width="15" height="14" rx="2" ry="2"/>',
            'search': '<circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>'
        };
        
        container.innerHTML = `
            <tr>
                <td colspan="100">
                    <div class="empty-state" style="padding: 40px;">
                        <div class="empty-state-icon">
                            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="48" height="48">
                                ${icons[icon] || icons.folder}
                            </svg>
                        </div>
                        <div class="empty-state-title">No Data Found</div>
                        <div class="empty-state-desc">${message || 'No data available'}</div>
                    </div>
                </td>
            </tr>
        `;
    },
    
    /**
     * Show error state
     */
    showErrorState: function(container, message, onRetry) {
        if (!container) return;
        
        container.innerHTML = `
            <tr>
                <td colspan="100">
                    <div class="error-state" style="padding: 40px; text-align: center;">
                        <div style="color: #ef4444; margin-bottom: 12px;">
                            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="48" height="48">
                                <circle cx="12" cy="12" r="10"/>
                                <line x1="12" y1="8" x2="12" y2="12"/>
                                <line x1="12" y1="16" x2="12.01" y2="16"/>
                            </svg>
                        </div>
                        <div style="color: var(--text-primary); margin-bottom: 16px;">${message || 'Something went wrong'}</div>
                        <button class="btn btn-primary" onclick="(${onRetry})()">
                            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="16" height="16" style="margin-right: 8px;">
                                <polyline points="23 4 23 10 17 10"/>
                                <path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/>
                            </svg>
                            Retry
                        </button>
                    </div>
                </td>
            </tr>
        `;
    },
    
    /**
     * Debounce function
     */
    debounce: function(func, wait) {
        let timeout;
        return function(...args) {
            clearTimeout(timeout);
            timeout = setTimeout(() => func.apply(this, args), wait);
        };
    },
    
    /**
     * Get URL params
     */
    getUrlParams: function() {
        return new URLSearchParams(window.location.search);
    },
    
    /**
     * Get user initials for avatar
     */
    getInitials: function(name) {
        if (!name) return '?';
        return name.split(' ').map(n => n[0]).join('').toUpperCase().slice(0, 2);
    },
    
    /**
     * Generate random color for avatar
     */
    getAvatarColor: function(str) {
        if (!str) return '#6366F1';
        let hash = 0;
        for (let i = 0; i < str.length; i++) {
            hash = str.charCodeAt(i) + ((hash << 5) - hash);
        }
        const colors = ['#6366F1', '#10B981', '#F59E0B', '#EF4444', '#8B5CF6', '#EC4899', '#06B6D4'];
        return colors[Math.abs(hash) % colors.length];
    }
};

// Export
window.Common = Common;