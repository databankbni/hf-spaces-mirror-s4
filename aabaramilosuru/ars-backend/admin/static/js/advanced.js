/* ============================================================
   ARS NEPAL ADMIN - ADVANCED UI JAVASCRIPT
   Interactive Features & Components
   ============================================================ */

// Advanced UI Module
const AdvancedUI = (function() {
    'use strict';

    // State
    let currentTheme = localStorage.getItem('theme') || 'dark';
    let sidebarCollapsed = localStorage.getItem('sidebarCollapsed') === 'true';
    let commandPaletteOpen = false;
    let notificationPanelOpen = false;
    let selectedCommandIndex = 0;
    let commandItems = [];

    // Initialize
    function init() {
        initTheme();
        initSidebar();
        initCommandPalette();
        initCommandPaletteEvents();
        initNotificationCenter();
        initKeyboardShortcuts();
        initTooltips();
    }

    // Theme System
    function initTheme() {
        document.documentElement.setAttribute('data-theme', currentTheme);
        updateThemeIcon();
    }

    function toggleTheme() {
        currentTheme = currentTheme === 'dark' ? 'light' : 'dark';
        document.documentElement.setAttribute('data-theme', currentTheme);
        localStorage.setItem('theme', currentTheme);
        updateThemeIcon();
        showToast('Theme Changed', `Switched to ${currentTheme} mode`, 'info');
    }

    function updateThemeIcon() {
        const icon = document.querySelector('.theme-toggle svg');
        if (icon) {
            icon.innerHTML = currentTheme === 'dark' 
                ? '<path d="M12 3v1m0 16v1m9-9h-1M4 12H3m15.364 6.364l-.707-.707M6.343 6.343l-.707-.707m12.728 0l-.707.707M6.343 17.657l-.707.707M16 12a4 4 0 11-8 0 4 4 0 018 0z"/>'
                : '<path d="M20.354 15.354A9 9 0 018.646 3.646 9.003 9.003 0 0012 21a9.003 9.003 0 008.354-5.646z"/>';
        }
    }

    // Sidebar
    function initSidebar() {
        const sidebar = document.getElementById('sidebar');
        if (!sidebar) return;

        if (sidebarCollapsed) {
            sidebar.classList.add('collapsed');
        }

        // Toggle button
        const toggleBtn = document.getElementById('sidebarToggle');
        if (toggleBtn) {
            toggleBtn.addEventListener('click', toggleSidebar);
        }

        // Header toggle
        const headerToggle = document.getElementById('headerToggle');
        if (headerToggle) {
            headerToggle.addEventListener('click', toggleSidebar);
        }
    }

    function toggleSidebar() {
        const sidebar = document.getElementById('sidebar');
        if (!sidebar) return;

        sidebarCollapsed = !sidebarCollapsed;
        sidebar.classList.toggle('collapsed');
        localStorage.setItem('sidebarCollapsed', sidebarCollapsed);
    }

    // Command Palette
    function initCommandPalette() {
        commandItems = [
            { title: 'Dashboard', desc: 'Go to Dashboard', icon: 'grid', link: 'pages/dashboard/dashboard.html' },
            { title: 'Users', desc: 'Manage Users', icon: 'users', link: 'pages/users/users.html' },
            { title: 'Videos', desc: 'Manage Videos', icon: 'video', link: 'pages/videos/videos.html' },
            { title: 'Moderation', desc: 'Content Moderation', icon: 'shield', link: 'pages/moderation/moderation.html' },
            { title: 'Notifications', desc: 'Send Notifications', icon: 'bell', link: 'pages/notifications/notifications.html' },
            { title: 'Analytics', desc: 'View Analytics', icon: 'chart', link: 'pages/analytics/analytics.html' },
            { title: 'Settings', desc: 'Platform Settings', icon: 'settings', link: 'pages/settings/settings.html' },
            { title: 'Toggle Theme', desc: 'Switch dark/light mode', icon: 'moon', action: 'toggleTheme' },
            { title: 'Toggle Sidebar', desc: 'Collapse/expand sidebar', icon: 'sidebar', action: 'toggleSidebar' },
            { title: 'Refresh Data', desc: 'Reload current page data', icon: 'refresh', action: 'refreshData' },
        ];

        renderCommandItems();
    }

    function renderCommandItems(filter = '') {
        const list = document.getElementById('commandList');
        if (!list) return;

        const filtered = commandItems.filter(item => 
            item.title.toLowerCase().includes(filter.toLowerCase()) ||
            item.desc.toLowerCase().includes(filter.toLowerCase())
        );

        list.innerHTML = filtered.map((item, index) => `
            <div class="command-palette-item" data-index="${index}" data-link="${item.link || ''}" data-action="${item.action || ''}">
                <div class="command-palette-item-icon">
                    ${getCommandIcon(item.icon)}
                </div>
                <div class="command-palette-item-content">
                    <div class="command-palette-item-title">${item.title}</div>
                    <div class="command-palette-item-desc">${item.desc}</div>
                </div>
            </div>
        `).join('');

        // Add click handlers
        list.querySelectorAll('.command-palette-item').forEach(el => {
            el.addEventListener('click', () => executeCommand(parseInt(el.dataset.index)));
        });

        selectedCommandIndex = 0;
        updateCommandSelection();
    }

    function getCommandIcon(icon) {
        const icons = {
            grid: '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/></svg>',
            users: '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
            video: '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="23 7 16 12 23 17 23 7"/><rect x="1" y="5" width="15" height="14" rx="2" ry="2"/></svg>',
            shield: '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>',
            bell: '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>',
            chart: '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg>',
            settings: '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>',
            moon: '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>',
            sidebar: '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="2" ry="2"/><line x1="9" y1="3" x2="9" y2="21"/></svg>',
            refresh: '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="23 4 23 10 17 10"/><polyline points="1 20 1 14 7 14"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/></svg>',
        };
        return icons[icon] || icons.grid;
    }

    function openCommandPalette() {
        const overlay = document.getElementById('commandOverlay');
        const palette = document.getElementById('commandPalette');
        const input = document.getElementById('commandInput');
        
        if (!overlay || !palette || !input) return;

        overlay.classList.add('active');
        palette.classList.add('active');
        input.value = '';
        input.focus();
        renderCommandItems();
        commandPaletteOpen = true;
    }
    
    function initCommandPaletteEvents() {
        const overlay = document.getElementById('commandOverlay');
        const palette = document.getElementById('commandPalette');
        
        if (!overlay || !palette) return;
        
        // Close when clicking on overlay (outside the palette)
        overlay.addEventListener('click', function(e) {
            if (e.target === overlay) {
                closeCommandPalette();
            }
        });
        
        // Close when clicking on close button
        const closeBtn = document.getElementById('commandClose');
        if (closeBtn) {
            closeBtn.addEventListener('click', closeCommandPalette);
        }
    }

    function closeCommandPalette() {
        const overlay = document.getElementById('commandOverlay');
        const palette = document.getElementById('commandPalette');
        
        if (overlay) overlay.classList.remove('active');
        if (palette) palette.classList.remove('active');
        commandPaletteOpen = false;
        
        // Clear search input
        const input = document.getElementById('commandInput');
        if (input) input.value = '';
    }

    function executeCommand(index) {
        const item = commandItems[index];
        if (!item) return;

        if (item.link) {
            window.location.href = item.link;
        } else if (item.action) {
            switch (item.action) {
                case 'toggleTheme':
                    toggleTheme();
                    break;
                case 'toggleSidebar':
                    toggleSidebar();
                    break;
                case 'refreshData':
                    window.location.reload();
                    break;
            }
        }
        closeCommandPalette();
    }

    function updateCommandSelection() {
        const items = document.querySelectorAll('.command-palette-item');
        items.forEach((el, i) => {
            el.classList.toggle('selected', i === selectedCommandIndex);
        });
    }

    function navigateCommands(direction) {
        const items = document.querySelectorAll('.command-palette-item');
        if (items.length === 0) return;

        selectedCommandIndex += direction;
        if (selectedCommandIndex < 0) selectedCommandIndex = items.length - 1;
        if (selectedCommandIndex >= items.length) selectedCommandIndex = 0;
        
        updateCommandSelection();
        items[selectedCommandIndex].scrollIntoView({ block: 'nearest' });
    }

    // Notification Center
    // Store notifications in localStorage for persistence across tabs
    const NotificationSystem = {
        notifications: [],
        
        init() {
            this.loadFromStorage();
            this.render();
            this.updateBadge();
        },
        
        loadFromStorage() {
            const stored = localStorage.getItem('ars_notifications');
            if (stored) {
                this.notifications = JSON.parse(stored);
            } else {
                // Default notifications - 3 types: all, unread, system
                this.notifications = [
                    // ALL type - Blue (general notifications)
                    { id: 1, type: 'info', title: 'New User Registration', message: 'John Doe just created a new account', time: '2 min ago', unread: true, createdAt: Date.now() },
                    { id: 2, type: 'info', title: 'New Video Upload', message: 'User "NepalTech" uploaded a new video', time: '5 min ago', unread: true, createdAt: Date.now() - 300000 },
                    { id: 3, type: 'info', title: 'Video Approved', message: 'Video "Summer Vibes" has been approved', time: '15 min ago', unread: true, createdAt: Date.now() - 900000 },
                    { id: 4, type: 'info', title: 'User Verified', message: 'User "Kritika" account has been verified', time: '30 min ago', unread: false, createdAt: Date.now() - 1800000 },
                    // SYSTEM type - Yellow/Red (warnings & errors)
                    { id: 5, type: 'warning', title: 'Report Received', message: 'New content report needs review', time: '1 hour ago', unread: false, createdAt: Date.now() - 3600000 },
                    { id: 6, type: 'warning', title: 'Low Storage', message: 'Server storage is at 80% capacity', time: '2 hours ago', unread: false, createdAt: Date.now() - 7200000 },
                    { id: 7, type: 'error', title: 'Server Error', message: 'Database connection timeout', time: '3 hours ago', unread: false, createdAt: Date.now() - 10800000 },
                ];
                this.saveToStorage();
            }
        },
        
        saveToStorage() {
            localStorage.setItem('ars_notifications', JSON.stringify(this.notifications));
        },
        
        addNotification(type, title, message) {
            const notification = {
                id: Date.now(),
                type: type,
                title: title,
                message: message,
                time: 'Just now',
                unread: true,
                createdAt: Date.now()
            };
            this.notifications.unshift(notification);
            // Keep only last 50 notifications
            if (this.notifications.length > 50) {
                this.notifications = this.notifications.slice(0, 50);
            }
            this.saveToStorage();
            this.render();
            this.updateBadge();
        },
        
        markAsRead(id) {
            const notification = this.notifications.find(n => n.id === id);
            if (notification) {
                notification.unread = false;
                this.saveToStorage();
                this.render();
                this.updateBadge();
            }
        },
        
        markAllAsRead() {
            this.notifications.forEach(n => n.unread = false);
            this.saveToStorage();
            this.render();
            this.updateBadge();
        },
        
        clearAll() {
            this.notifications = [];
            this.saveToStorage();
            this.render();
            this.updateBadge();
        },
        
        getUnreadCount() {
            return this.notifications.filter(n => n.unread).length;
        },
        
        updateBadge() {
            const dot = document.querySelector('#notificationToggle .notification-dot');
            const count = this.getUnreadCount();
            if (dot) {
                if (count > 0) {
                    dot.style.display = 'block';
                    // Show number if more than 9
                    if (count > 9) {
                        dot.textContent = '9+';
                    } else {
                        dot.textContent = '';
                    }
                } else {
                    dot.style.display = 'none';
                }
            }
        },
        
        filterByType(type) {
            if (type === 'all') return this.notifications;
            if (type === 'unread') return this.notifications.filter(n => n.unread);
            if (type === 'system') return this.notifications.filter(n => n.type === 'warning' || n.type === 'error');
            return this.notifications;
        },
        
        render(filterType = 'all') {
            const list = document.getElementById('notificationList');
            if (!list) return;
            
            if (this.notifications.length === 0) {
                list.innerHTML = `
                    <div class="notification-empty">
                        <svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                            <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"></path>
                            <path d="M13.73 21a2 2 0 0 1-3.46 0"></path>
                        </svg>
                        <p>No notifications yet</p>
                    </div>
                `;
                return;
            }
            
            const filtered = this.filterByType(filterType);
            
            if (filtered.length === 0) {
                list.innerHTML = `
                    <div class="notification-empty">
                        <svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                            <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"></path>
                            <path d="M13.73 21a2 2 0 0 1-3.46 0"></path>
                        </svg>
                        <p>No notifications</p>
                    </div>
                `;
                return;
            }
            
            list.innerHTML = filtered.map(n => `
                <div class="notification-item ${n.unread ? 'unread' : ''}" data-id="${n.id}" onclick="NotificationSystem.markAsRead(${n.id})">
                    <div class="notification-icon ${n.type}">
                        ${getNotificationIcon(n.type)}
                    </div>
                    <div class="notification-content">
                        <div class="notification-title">${n.title}</div>
                        <div class="notification-message">${n.message}</div>
                        <div class="notification-time">${n.time}</div>
                    </div>
                </div>
            `).join('');
        }
    };
    
    // Make it globally accessible
    window.NotificationSystem = NotificationSystem;

    function initNotificationCenter() {
        const toggleBtn = document.getElementById('notificationToggle');
        const closeBtn = document.getElementById('notificationClose');
        const panel = document.getElementById('notificationPanel');
        const markAllBtn = document.getElementById('markAllRead');
        const clearAllBtn = document.getElementById('clearAll');

        // Initialize notification system
        NotificationSystem.init();

        if (toggleBtn) {
            toggleBtn.addEventListener('click', toggleNotificationPanel);
        }
        if (closeBtn) {
            closeBtn.addEventListener('click', toggleNotificationPanel);
        }
        if (markAllBtn) {
            markAllBtn.addEventListener('click', function() {
                NotificationSystem.markAllAsRead();
            });
        }
        if (clearAllBtn) {
            clearAllBtn.addEventListener('click', function() {
                NotificationSystem.clearAll();
            });
        }

        // Filter buttons
        document.querySelectorAll('.filter-btn').forEach(btn => {
            btn.addEventListener('click', function() {
                document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
                this.classList.add('active');
                const filterType = this.dataset.filter;
                NotificationSystem.render(filterType);
            });
        });

        // Close notification panel when clicking on main content
        document.addEventListener('click', function(e) {
            const panel = document.getElementById('notificationPanel');
            const toggleBtn = document.getElementById('notificationToggle');
            if (notificationPanelOpen && panel && !panel.contains(e.target) && !toggleBtn.contains(e.target)) {
                toggleNotificationPanel();
            }
        });
    }

    function toggleNotificationPanel() {
        const panel = document.getElementById('notificationPanel');
        
        if (!panel) return;

        notificationPanelOpen = !notificationPanelOpen;
        panel.classList.toggle('active', notificationPanelOpen);
        
        // Don't add blur overlay for notification panel - just slide in from right
    }

    function renderNotifications() {
        // Now handled by NotificationSystem
        NotificationSystem.render();
    }

    function getNotificationIcon(type) {
        const icons = {
            info: '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>',
            success: '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>',
            warning: '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>',
            error: '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>',
        };
        return icons[type] || icons.info;
    }

    // Keyboard Shortcuts
    function initKeyboardShortcuts() {
        document.addEventListener('keydown', function(e) {
            // Ctrl+K or Cmd+K - Command Palette
            if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
                e.preventDefault();
                if (commandPaletteOpen) {
                    closeCommandPalette();
                } else {
                    openCommandPalette();
                }
            }

            // Escape - Close panels
            if (e.key === 'Escape') {
                if (commandPaletteOpen) closeCommandPalette();
                if (notificationPanelOpen) toggleNotificationPanel();
            }

            // Command palette navigation
            if (commandPaletteOpen) {
                if (e.key === 'ArrowDown') {
                    e.preventDefault();
                    navigateCommands(1);
                }
                if (e.key === 'ArrowUp') {
                    e.preventDefault();
                    navigateCommands(-1);
                }
                if (e.key === 'Enter') {
                    e.preventDefault();
                    executeCommand(selectedCommandIndex);
                }
            }
        });

        // Search input in command palette
        const input = document.getElementById('commandInput');
        if (input) {
            input.addEventListener('input', function() {
                renderCommandItems(this.value);
            });
        }
    }

    // Tooltips
    function initTooltips() {
        document.addEventListener('mouseover', function(e) {
            const tooltipEl = e.target.closest('[data-tooltip]');
            if (tooltipEl && !tooltipEl._tooltip) {
                const text = tooltipEl.dataset.tooltip;
                const tooltip = document.createElement('div');
                tooltip.className = 'tooltip';
                tooltip.textContent = text;
                document.body.appendChild(tooltip);
                
                const rect = tooltipEl.getBoundingClientRect();
                tooltip.style.cssText = `
                    position: fixed;
                    top: ${rect.top - tooltip.offsetHeight - 8}px;
                    left: ${rect.left + (rect.width / 2) - (tooltip.offsetWidth / 2)}px;
                    background: var(--bg-card);
                    border: 1px solid var(--border);
                    padding: 6px 12px;
                    border-radius: 6px;
                    font-size: 12px;
                    color: var(--text-primary);
                    z-index: 1000;
                    pointer-events: none;
                    opacity: 0;
                    animation: tooltipIn 0.2s ease forwards;
                `;
                
                tooltipEl._tooltip = tooltip;
                
                tooltipEl.addEventListener('mouseleave', function() {
                    if (tooltipEl._tooltip) {
                        tooltipEl._tooltip.remove();
                        tooltipEl._tooltip = null;
                    }
                });
            }
        });
    }

    // Toast Notifications
    function showToast(title, message, type = 'info') {
        const container = document.getElementById('toastContainer');
        if (!container) return;

        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        toast.innerHTML = `
            <div class="toast-icon">
                ${getNotificationIcon(type)}
            </div>
            <div class="toast-content">
                <div class="toast-title">${title}</div>
                <div class="toast-message">${message}</div>
            </div>
            <button class="toast-close">
                <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
                </svg>
            </button>
        `;

        container.appendChild(toast);

        const closeBtn = toast.querySelector('.toast-close');
        closeBtn.addEventListener('click', () => removeToast(toast));

        setTimeout(() => removeToast(toast), 5000);
    }

    function removeToast(toast) {
        toast.classList.add('removing');
        setTimeout(() => toast.remove(), 300);
    }

    // Skeleton Loader
    function showSkeleton(element, type = 'text') {
        const skeleton = document.createElement('div');
        skeleton.className = `skeleton skeleton-${type}`;
        
        switch (type) {
            case 'card':
                skeleton.className = 'skeleton-card skeleton-stat-card';
                break;
            case 'chart':
                skeleton.className = 'skeleton-card skeleton-chart';
                break;
            case 'avatar':
                skeleton.className = 'skeleton-avatar';
                break;
            case 'text':
            default:
                skeleton.className = 'skeleton skeleton-text';
                break;
        }

        if (element) {
            element.innerHTML = '';
            element.appendChild(skeleton);
        }
        
        return skeleton;
    }

    function removeSkeleton(skeleton) {
        if (skeleton && skeleton.parentNode) {
            skeleton.parentNode.removeChild(skeleton);
        }
    }

    // Public API
    return {
        init,
        toggleTheme,
        toggleSidebar,
        openCommandPalette,
        closeCommandPalette,
        showToast,
        showSkeleton,
        removeSkeleton,
    };
})();

// Initialize on DOM ready
document.addEventListener('DOMContentLoaded', function() {
    AdvancedUI.init();
});

// Add CSS for tooltips
const tooltipStyles = `
.tooltip {
    animation: tooltipIn 0.2s ease;
}
@keyframes tooltipIn {
    from { opacity: 0; transform: translateY(4px); }
    to { opacity: 1; transform: translateY(0); }
}
`;
const styleSheet = document.createElement('style');
styleSheet.textContent = tooltipStyles;
document.head.appendChild(styleSheet);

// Global function to add notifications from anywhere
window.addNotification = function(type, title, message) {
    if (window.NotificationSystem) {
        NotificationSystem.addNotification(type, title, message);
    }
};