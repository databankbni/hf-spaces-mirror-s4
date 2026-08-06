/* ========================================
   Sidebar Component Logic
   ======================================== */

const Sidebar = {
    container: null,
    
    // Load sidebar HTML
    load: async function(containerSelector = '.sidebar-container') {
        const container = document.querySelector(containerSelector);
        if (!container) {
            console.error('Sidebar container not found');
            return;
        }
        
        this.container = container;
        
        try {
            // Resolve path relative to admin root regardless of page depth
            const adminRoot = this._getAdminRoot();
            const response = await fetch(`${adminRoot}shared/components/sidebar/sidebar.html`);
            const html = await response.text();
            
            container.innerHTML = html;

            // Fix all relative paths in the injected HTML to use the correct admin root
            container.querySelectorAll('[href],[src]').forEach(el => {
                ['href', 'src'].forEach(attr => {
                    const val = el.getAttribute(attr);
                    if (val && val.startsWith('../../')) {
                        el.setAttribute(attr, adminRoot + val.replace('../../', ''));
                    }
                });
            });
            
            // Initialize after load
            this.init();
        } catch (error) {
            console.error('Failed to load sidebar:', error);
        }
    },

    // Compute the admin root path from the current URL
    _getAdminRoot: function() {
        const path = window.location.pathname;
        // Count how many levels deep we are from admin root
        // admin/index.html → root is ./
        // admin/pages/dashboard/dashboard.html → root is ../../
        const parts = path.split('/').filter(Boolean);
        // Find 'pages' in the path
        const pagesIdx = parts.indexOf('pages');
        if (pagesIdx === -1) {
            return './';
        }
        // We are pagesIdx+2 levels deep (pages/pagename/file.html)
        const depth = parts.length - pagesIdx - 1; // levels below pages dir
        return '../'.repeat(depth + 1);
    },
    
    // Initialize sidebar
    init: function() {
        this.setupToggle();
        this.setActiveItem();
        this.setAdminInfo();
        this.setupLogout();
    },
    
    // Setup toggle button
    setupToggle: function() {
        const sidebar = document.getElementById('sidebar');
        const toggleBtn = document.getElementById('sidebarToggle');
        
        if (!toggleBtn) return;
        
        toggleBtn.addEventListener('click', () => {
            sidebar.classList.toggle('collapsed');
            
            // Update main container margin
            const mainContainer = document.querySelector('.main-container');
            if (mainContainer) {
                mainContainer.classList.toggle('expanded');
            }
            
            // Save state
            const isCollapsed = sidebar.classList.contains('collapsed');
            localStorage.setItem(CONFIG.STORAGE_KEYS.SIDEBAR_STATE, isCollapsed ? 'collapsed' : 'expanded');
        });
        
        // Load saved state
        const savedState = localStorage.getItem(CONFIG.STORAGE_KEYS.SIDEBAR_STATE);
        if (savedState === 'collapsed') {
            sidebar.classList.add('collapsed');
            const mainContainer = document.querySelector('.main-container');
            if (mainContainer) {
                mainContainer.classList.add('expanded');
            }
        }
    },
    
    // Set active navigation item
    setActiveItem: function() {
        const currentPage = this.getCurrentPage();
        const navItems = document.querySelectorAll('.nav-item');
        
        navItems.forEach(item => {
            const page = item.dataset.page;
            if (page === currentPage) {
                item.classList.add('active');
            } else {
                item.classList.remove('active');
            }
        });
    },
    
    // Get current page name
    getCurrentPage: function() {
        const path = window.location.pathname;
        const page = path.split('/').pop().replace('.html', '');
        return page || 'dashboard';
    },
    
    // Set admin info
    setAdminInfo: function() {
        const admin = Auth.getAdmin();
        
        if (admin) {
            const nameEl = document.getElementById('adminName');
            const roleEl = document.getElementById('adminRole');
            const avatarEl = document.getElementById('sidebarAvatar');
            
            if (nameEl) {
                nameEl.textContent = admin.name || admin.username || 'Admin';
            }
            
            if (roleEl) {
                const roleMap = {
                    [CONFIG.ROLES.SUPER_ADMIN]: 'Super Admin',
                    [CONFIG.ROLES.ADMIN]: 'Administrator',
                    [CONFIG.ROLES.MODERATOR]: 'Moderator'
                };
                roleEl.textContent = roleMap[admin.role] || 'Administrator';
            }
            
            if (avatarEl && admin.avatar_url) {
                avatarEl.style.backgroundImage = `url(${admin.avatar_url})`;
                avatarEl.style.backgroundSize = 'cover';
                avatarEl.textContent = '';
            } else if (avatarEl) {
                avatarEl.textContent = Common.getInitials(admin.name || admin.username || 'A');
            }
        }
    },
    
    // Setup logout button
    setupLogout: function() {
        const logoutBtn = document.getElementById('logoutBtn');
        
        if (logoutBtn) {
            logoutBtn.addEventListener('click', (e) => {
                e.preventDefault();
                Auth.logout();
            });
        }
    },
    
    // Update admin info dynamically
    updateAdminInfo: function(admin) {
        const nameEl = document.getElementById('adminName');
        const roleEl = document.getElementById('adminRole');
        const avatarEl = document.getElementById('sidebarAvatar');
        
        if (nameEl && admin.name) {
            nameEl.textContent = admin.name;
        }
        
        if (roleEl && admin.role) {
            const roleMap = {
                [CONFIG.ROLES.SUPER_ADMIN]: 'Super Admin',
                [CONFIG.ROLES.ADMIN]: 'Administrator',
                [CONFIG.ROLES.MODERATOR]: 'Moderator'
            };
            roleEl.textContent = roleMap[admin.role] || 'Administrator';
        }
        
        if (avatarEl) {
            if (admin.avatar_url) {
                avatarEl.style.backgroundImage = `url(${admin.avatar_url})`;
                avatarEl.style.backgroundSize = 'cover';
                avatarEl.textContent = '';
            } else {
                avatarEl.style.backgroundImage = '';
                avatarEl.textContent = Common.getInitials(admin.name || 'A');
            }
        }
    },
    
    // Collapse sidebar
    collapse: function() {
        const sidebar = document.getElementById('sidebar');
        if (sidebar) {
            sidebar.classList.add('collapsed');
            const mainContainer = document.querySelector('.main-container');
            if (mainContainer) {
                mainContainer.classList.add('expanded');
            }
        }
    },
    
    // Expand sidebar
    expand: function() {
        const sidebar = document.getElementById('sidebar');
        if (sidebar) {
            sidebar.classList.remove('collapsed');
            const mainContainer = document.querySelector('.main-container');
            if (mainContainer) {
                mainContainer.classList.remove('expanded');
            }
        }
    },
    
    // Toggle sidebar
    toggle: function() {
        const sidebar = document.getElementById('sidebar');
        if (sidebar) {
            sidebar.classList.toggle('collapsed');
        }
    }
};

// Export
window.Sidebar = Sidebar;