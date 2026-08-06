/* ========================================
   Topbar Component Logic
   ======================================== */

const Topbar = {
    container: null,
    
    // Load topbar HTML
    load: async function(containerSelector = '.topbar-container') {
        const container = document.querySelector(containerSelector);
        if (!container) {
            console.error('Topbar container not found');
            return;
        }
        
        this.container = container;
        
        try {
            // Resolve path relative to admin root regardless of page depth
            const adminRoot = this._getAdminRoot();
            const response = await fetch(`${adminRoot}shared/components/topbar/topbar.html`);
            const html = await response.text();
            
            container.innerHTML = html;
            
            this.init();
        } catch (error) {
            console.error('Failed to load topbar:', error);
        }
    },

    // Compute the admin root path from the current URL
    _getAdminRoot: function() {
        const path = window.location.pathname;
        const parts = path.split('/').filter(Boolean);
        const pagesIdx = parts.indexOf('pages');
        if (pagesIdx === -1) {
            return './';
        }
        const depth = parts.length - pagesIdx - 1;
        return '../'.repeat(depth + 1);
    },
    
    // Initialize topbar
    init: function() {
        this.setupToggle();
        this.setupSearch();
        this.setupThemeToggle();
        this.setupNotifications();
        this.setupProfile();
        this.updateTime();
        this.setPageName();
    },
    
    // Setup mobile toggle
    setupToggle: function() {
        const headerToggle = document.getElementById('headerToggle');
        const sidebar = document.getElementById('sidebar');
        
        if (!headerToggle || !sidebar) return;
        
        headerToggle.addEventListener('click', () => {
            sidebar.classList.toggle('open');
        });
    },
    
    // Setup search
    setupSearch: function() {
        const searchInput = document.getElementById('globalSearch');
        
        if (!searchInput) return;
        
        // Prevent browser autofill — clear on load
        searchInput.value = '';
        
        searchInput.addEventListener('click', () => {
            const commandOverlay = document.getElementById('commandOverlay');
            commandOverlay?.classList.add('open');
        });
        
        // Keyboard shortcut
        document.addEventListener('keydown', (e) => {
            if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
                e.preventDefault();
                searchInput.focus();
            }
        });
    },
    
    // Setup theme toggle
    setupThemeToggle: function() {
        const themeToggle = document.getElementById('themeToggle');
        
        if (!themeToggle) return;
        
        themeToggle.addEventListener('click', () => {
            const currentTheme = document.documentElement.getAttribute('data-theme');
            const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
            
            document.documentElement.setAttribute('data-theme', newTheme);
            localStorage.setItem(CONFIG.STORAGE_KEYS.THEME, newTheme);
            
            Toast.show(`Switched to ${newTheme} theme`, 'success');
        });
    },
    
    // Setup notifications
    setupNotifications: function() {
        const notificationToggle = document.getElementById('notificationToggle');
        const notificationPanel = document.getElementById('notificationPanel');
        
        if (!notificationToggle || !notificationPanel) return;
        
        notificationToggle.addEventListener('click', (e) => {
            e.stopPropagation();
            notificationPanel.classList.toggle('show');
            // Close profile dropdown if open
            const profileDropdown = document.getElementById('profileDropdown');
            if (profileDropdown) profileDropdown.classList.remove('show');
        });
        
        // Close on outside click
        document.addEventListener('click', (e) => {
            if (notificationPanel.classList.contains('show') &&
                !notificationPanel.contains(e.target) &&
                !notificationToggle.contains(e.target)) {
                notificationPanel.classList.remove('show');
            }
        });
    },
    
    // Setup profile button with dropdown
    setupProfile: function() {
        const profileBtn = document.getElementById('profileBtn');
        const profileDropdown = document.getElementById('profileDropdown');
        
        if (!profileBtn) return;
        
        if (profileDropdown) {
            // Toggle dropdown on click
            profileBtn.addEventListener('click', (e) => {
                e.stopPropagation();
                profileDropdown.classList.toggle('show');
                // Close notification panel if open
                const notifPanel = document.getElementById('notificationPanel');
                if (notifPanel) notifPanel.classList.remove('show');
            });
            
            // Close on outside click
            document.addEventListener('click', (e) => {
                if (profileDropdown.classList.contains('show') &&
                    !profileDropdown.contains(e.target) &&
                    !profileBtn.contains(e.target)) {
                    profileDropdown.classList.remove('show');
                }
            });
        } else {
            // Fallback: open profile modal if dropdown doesn't exist
            profileBtn.addEventListener('click', () => {
                if (typeof Profile !== 'undefined' && Profile.openProfileModal) {
                    Profile.openProfileModal();
                }
            });
        }
        
        this.updateAvatar();
        this.updateProfileDropdown();
    },
    
    // Update profile dropdown info
    updateProfileDropdown: function() {
        const admin = Auth.getAdmin();
        if (!admin) return;
        
        const avatarEl = document.getElementById('profileDropdownAvatar');
        const nameEl = document.getElementById('profileDropdownName');
        const roleEl = document.getElementById('profileDropdownRole');
        
        if (avatarEl) {
            avatarEl.textContent = Common.getInitials(admin.name || admin.username || 'A');
        }
        if (nameEl) {
            nameEl.textContent = admin.name || admin.username || 'Admin';
        }
        if (roleEl) {
            roleEl.textContent = admin.role || 'Administrator';
        }
    },
    
    // Update avatar
    updateAvatar: function() {
        const admin = Auth.getAdmin();
        const avatarEl = document.getElementById('topbarAvatar');
        
        if (!avatarEl || !admin) return;
        
        if (admin.avatar_url) {
            avatarEl.style.backgroundImage = `url(${admin.avatar_url})`;
            avatarEl.style.backgroundSize = 'cover';
            avatarEl.textContent = '';
        } else {
            avatarEl.textContent = Common.getInitials(admin.name || admin.username || 'A');
        }
    },
    
    // Update time display
    updateTime: function() {
        const timeEl = document.getElementById('currentDate');
        
        if (!timeEl) return;
        
        const update = () => {
            const now = new Date();
            timeEl.textContent = now.toLocaleDateString('en-US', {
                weekday: 'short',
                month: 'short',
                day: 'numeric',
                hour: '2-digit',
                minute: '2-digit'
            });
        };
        
        update();
        setInterval(update, 60000);
    },
    
    // Set current page name in breadcrumb
    setPageName: function() {
        const pageNameEl = document.getElementById('currentPageName');
        
        if (!pageNameEl) return;
        
        const currentPage = window.location.pathname.split('/').pop().replace('.html', '') || 'dashboard';
        
        const pageNames = {
            dashboard: 'Dashboard',
            users: 'Users',
            videos: 'Videos',
            sounds: 'Sounds',
            livestreams: 'Live Streams',
            hashtags: 'Hashtags',
            moderation: 'Moderation',
            withdrawals: 'Withdrawals',
            coins: 'Coins',
            gifts: 'Gifts',
            ads: 'Ads',
            analytics: 'Analytics',
            security: 'Security',
            logs: 'Admin Logs',
            admins: 'Admins',
            settings: 'Settings',
            notifications: 'Notifications'
        };
        
        pageNameEl.textContent = pageNames[currentPage] || 'Page';
    },
    
    // Show notification badge
    showNotificationBadge: function(count = 0) {
        const dot = document.getElementById('notificationDot');
        
        if (!dot) return;
        
        if (count > 0) {
            dot.classList.add('show');
            dot.textContent = count > 9 ? '9+' : count;
        } else {
            dot.classList.remove('show');
        }
    },
    
    // Update breadcrumb
    updateBreadcrumb: function(items = []) {
        const breadcrumb = document.querySelector('.header-breadcrumb');
        
        if (!breadcrumb) return;
        
        let html = '';
        
        items.forEach((item, index) => {
            if (index > 0) {
                html += '<span class="breadcrumb-separator">/</span>';
            }
            
            if (item.active) {
                html += `<span class="breadcrumb-item active">${item.text}</span>`;
            } else {
                html += `<a href="${item.url}" class="breadcrumb-item">${item.text}</a>`;
            }
        });
        
        breadcrumb.innerHTML = html;
    }
};

// Export
window.Topbar = Topbar;