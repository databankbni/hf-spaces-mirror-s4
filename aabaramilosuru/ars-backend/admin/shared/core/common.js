/* ========================================
   Common - Utility Functions
   ======================================== */

// Prevent browser autofill on search inputs — targeted, non-polling approach
(function() {
    const AUTOCOMPLETE_OFF_INPUTS = [
        'input[type="search"]',
        'input[id="globalSearch"]',
        'input[id="userSearch"]',
        'input[id="videoSearch"]',
        'input[id="withdrawalSearch"]',
    ];
    const selector = AUTOCOMPLETE_OFF_INPUTS.join(',');
    
    function applyAutocompleteOff() {
        document.querySelectorAll(selector).forEach(function(input) {
            input.setAttribute('autocomplete', 'off');
        });
    }
    
    // Run on DOM ready
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', applyAutocompleteOff);
    } else {
        applyAutocompleteOff();
    }
})();

const Common = {
    // Cache for shared HTML templates to avoid redundant fetches
    _htmlCache: {},
    
    // Load and cache HTML from a URL (shared by all pages for modals)
    loadHTML: async function(url) {
        if (this._htmlCache[url]) return this._htmlCache[url];
        const response = await fetch(url);
        this._htmlCache[url] = await response.text();
        return this._htmlCache[url];
    },
    
    // Initialize common features
    init: function() {
        this.initTheme();
        this.initSidebar();
        this.initNotifications();
        this.initCommandPalette();
        this.initTimeDisplay();
    },
    
    // ── XSS Sanitization ──────────────────────────────────────────────
    escapeHtml: function(str) {
        if (str === null || str === undefined) return '';
        const div = document.createElement('div');
        div.appendChild(document.createTextNode(String(str)));
        return div.innerHTML;
    },
    
    escapeAttr: function(str) {
        if (str === null || str === undefined) return '';
        return String(str)
            .replace(/&/g, '&amp;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;');
    },
    
    // Theme Management
    initTheme: function() {
        const savedTheme = localStorage.getItem(CONFIG.STORAGE_KEYS.THEME) || 'dark';
        document.documentElement.setAttribute('data-theme', savedTheme);
        
        const themeToggle = document.getElementById('themeToggle');
        if (themeToggle) {
            themeToggle.addEventListener('click', () => this.toggleTheme());
        }
    },
    
    toggleTheme: function() {
        const currentTheme = document.documentElement.getAttribute('data-theme');
        const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
        document.documentElement.setAttribute('data-theme', newTheme);
        localStorage.setItem(CONFIG.STORAGE_KEYS.THEME, newTheme);
    },
    
    // Sidebar Management
    initSidebar: function() {
        const sidebar = document.getElementById('sidebar');
        const sidebarToggle = document.getElementById('sidebarToggle');
        const headerToggle = document.getElementById('headerToggle');
        
        // Load saved state
        const savedState = localStorage.getItem(CONFIG.STORAGE_KEYS.SIDEBAR_STATE);
        if (savedState === 'collapsed') {
            sidebar?.classList.add('collapsed');
            document.querySelector('.main-container')?.classList.add('expanded');
        }
        
        // Toggle buttons
        const toggleSidebar = () => {
            sidebar?.classList.toggle('collapsed');
            document.querySelector('.main-container')?.classList.toggle('expanded');
            const isCollapsed = sidebar?.classList.contains('collapsed');
            localStorage.setItem(CONFIG.STORAGE_KEYS.SIDEBAR_STATE, isCollapsed ? 'collapsed' : 'expanded');
        };
        
        sidebarToggle?.addEventListener('click', toggleSidebar);
        headerToggle?.addEventListener('click', toggleSidebar);
    },
    
    // Notifications
    initNotifications: function() {
        const notificationToggle = document.getElementById('notificationToggle');
        const notificationPanel = document.getElementById('notificationPanel');
        const notificationClose = document.getElementById('notificationClose');
        
        notificationToggle?.addEventListener('click', () => {
            notificationPanel?.classList.toggle('open');
        });
        
        notificationClose?.addEventListener('click', () => {
            notificationPanel?.classList.remove('open');
        });
        
        // Close on outside click
        document.addEventListener('click', (e) => {
            if (notificationPanel?.classList.contains('open') &&
                !notificationPanel.contains(e.target) &&
                !notificationToggle.contains(e.target)) {
                notificationPanel.classList.remove('open');
            }
        });
    },
    
    // Command Palette
    initCommandPalette: function() {
        const commandOverlay = document.getElementById('commandOverlay');
        const commandInput = document.getElementById('commandInput');
        const commandClose = document.getElementById('commandClose');
        const globalSearch = document.getElementById('globalSearch');
        
        const openPalette = () => {
            commandOverlay?.classList.add('open');
            commandInput?.focus();
        };
        
        const closePalette = () => {
            commandOverlay?.classList.remove('open');
            if (commandInput) commandInput.value = '';
        };
        
        // Open with Ctrl+K or Cmd+K
        document.addEventListener('keydown', (e) => {
            if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
                e.preventDefault();
                openPalette();
            }
            if (e.key === 'Escape' && commandOverlay?.classList.contains('open')) {
                closePalette();
            }
        });
        
        globalSearch?.addEventListener('click', openPalette);
        commandClose?.addEventListener('click', closePalette);
        
        commandOverlay?.addEventListener('click', (e) => {
            if (e.target === commandOverlay) closePalette();
        });
    },
    
    // Time Display
    initTimeDisplay: function() {
        const timeDisplay = document.getElementById('currentDate');
        if (!timeDisplay) return;
        
        const updateTime = () => {
            const now = new Date();
            timeDisplay.textContent = now.toLocaleDateString('en-US', {
                weekday: 'short',
                month: 'short',
                day: 'numeric',
                hour: '2-digit',
                minute: '2-digit'
            });
        };
        
        updateTime();
        setInterval(updateTime, 60000);
    },
    
    // Show Toast Notification — delegates to Toast singleton
    showToast: function(message, type = 'info', duration = 3000) {
        if (typeof Toast !== 'undefined') {
            Toast.show(message, type, duration);
        }
    },
    
    // Format Number
    formatNumber: function(num) {
        if (num >= 1000000) {
            return (num / 1000000).toFixed(1) + 'M';
        }
        if (num >= 1000) {
            return (num / 1000).toFixed(1) + 'K';
        }
        return num.toString();
    },
    
    // Format Date
    formatDate: function(date, format = 'short') {
        const d = new Date(date);
        const formats = {
            short: 'MMM DD, YYYY',
            long: 'MMMM DD, YYYY',
            time: 'HH:mm',
            datetime: 'MMM DD, YYYY HH:mm',
            iso: 'YYYY-MM-DD'
        };
        
        const options = {
            year: 'numeric',
            month: 'short',
            day: 'numeric'
        };
        
        if (format === 'time') {
            options.hour = '2-digit';
            options.minute = '2-digit';
        } else if (format === 'datetime') {
            options.hour = '2-digit';
            options.minute = '2-digit';
        }
        
        return d.toLocaleDateString('en-US', options);
    },
    
    // Format Time Ago
    timeAgo: function(date) {
        const seconds = Math.floor((new Date() - new Date(date)) / 1000);
        
        const intervals = {
            year: 31536000,
            month: 2592000,
            week: 604800,
            day: 86400,
            hour: 3600,
            minute: 60
        };
        
        for (const [unit, secondsInUnit] of Object.entries(intervals)) {
            const interval = Math.floor(seconds / secondsInUnit);
            if (interval >= 1) {
                return `${interval} ${unit}${interval > 1 ? 's' : ''} ago`;
            }
        }
        
        return 'Just now';
    },
    
    // Debounce
    debounce: function(func, wait) {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    },
    
    // Throttle
    throttle: function(func, limit) {
        let inThrottle;
        return function(...args) {
            if (!inThrottle) {
                func.apply(this, args);
                inThrottle = true;
                setTimeout(() => inThrottle = false, limit);
            }
        };
    },
    
    // Generate Random ID
    generateId: function() {
        return Math.random().toString(36).substr(2, 9);
    },
    
    // Copy to Clipboard
    copyToClipboard: function(text) {
        navigator.clipboard.writeText(text).then(() => {
            this.showToast('Copied to clipboard', 'success');
        }).catch(() => {
            this.showToast('Failed to copy', 'error');
        });
    },
    
    // Download JSON
    downloadJSON: function(data, filename) {
        const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        a.click();
        URL.revokeObjectURL(url);
    },
    
    // Export to CSV
    exportToCSV: function(data, filename) {
        const headers = Object.keys(data[0] || {});
        const csvContent = [
            headers.join(','),
            ...data.map(row => headers.map(h => JSON.stringify(row[h] ?? '')).join(','))
        ].join('\n');
        
        const blob = new Blob([csvContent], { type: 'text/csv' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        a.click();
        URL.revokeObjectURL(url);
    },
    
    // Validate Email
    validateEmail: function(email) {
        const regex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
        return regex.test(email);
    },
    
    // Validate URL
    validateURL: function(url) {
        try {
            new URL(url);
            return true;
        } catch {
            return false;
        }
    },
    
    // Get Initials
    getInitials: function(name) {
        if (!name) return '?';
        return name.split(' ').map(n => n[0]).join('').toUpperCase().slice(0, 2);
    },
    
    // Slugify
    slugify: function(text) {
        return text
            .toLowerCase()
            .replace(/[^\w\s-]/g, '')
            .replace(/[\s_-]+/g, '-')
            .replace(/^-+|-+$/g, '');
    },
    
    // Truncate Text
    truncate: function(text, length = 50) {
        if (text.length <= length) return text;
        return text.slice(0, length) + '...';
    },
    
    // Parse Query String
    parseQueryString: function() {
        const params = new URLSearchParams(window.location.search);
        const result = {};
        for (const [key, value] of params) {
            result[key] = value;
        }
        return result;
    },
    
    // Build Query String
    buildQueryString: function(params) {
        return new URLSearchParams(params).toString();
    },
    
    // ── Shared Page Initialization ────────────────────────────────────
    // Centralizes the common pattern: auth check → sidebar → topbar → modals → init
    initPage: async function(pageInitFn) {
        if (!Auth.isAuthenticated()) {
            window.location.href = this.getLoginPath();
            return false;
        }
        try {
            await Sidebar.load('#sidebarContainer');
            await Topbar.load('#topbarContainer');
            await this.loadModals();
            if (typeof pageInitFn === 'function') {
                await pageInitFn();
            }
            return true;
        } catch (error) {
            console.error('Page initialization failed:', error);
            Toast.show('Failed to load page', 'error');
            return false;
        }
    },
    
    // Dynamic path to login index.html from any page depth
    getLoginPath: function() {
        const path = window.location.pathname;
        const parts = path.split('/').filter(Boolean);
        const pagesIdx = parts.indexOf('pages');
        if (pagesIdx === -1) return 'index.html';
        const depth = parts.length - pagesIdx - 1;
        return '../'.repeat(depth + 1) + 'index.html';
    },
    
    // Load modals HTML once — shared across all pages
    loadModals: async function() {
        try {
            const adminRoot = this._getAdminRoot();
            const response = await fetch(adminRoot + 'shared/components/modals/modals.html');
            const html = await response.text();
            const container = document.getElementById('modalsContainer');
            if (container) container.innerHTML = html;
        } catch (error) {
            console.error('Failed to load modals:', error);
        }
    },
    
    // Compute admin root from current URL depth
    _getAdminRoot: function() {
        const path = window.location.pathname;
        const parts = path.split('/').filter(Boolean);
        const pagesIdx = parts.indexOf('pages');
        if (pagesIdx === -1) return './';
        const depth = parts.length - pagesIdx - 1;
        return '../'.repeat(depth + 1);
    },
    
    // Scroll to Element
    scrollToElement: function(element, offset = 0) {
        const top = element.getBoundingClientRect().top + window.pageYOffset - offset;
        window.scrollTo({ top, behavior: 'smooth' });
    },
    
    // Check if Element is in Viewport
    isInViewport: function(element) {
        const rect = element.getBoundingClientRect();
        return (
            rect.top >= 0 &&
            rect.left >= 0 &&
            rect.bottom <= (window.innerHeight || document.documentElement.clientHeight) &&
            rect.right <= (window.innerWidth || document.documentElement.clientWidth)
        );
    }
};

// Export for use in other files
window.Common = Common;