/* ========================================
   Notifications Page - JavaScript
   ======================================== */

let notifications = [];
let currentFilter = 'all';

document.addEventListener('DOMContentLoaded', function() {
    Common.initPage(async () => {
        await loadData();
    });
});
    }
}

 catch (error) {
        console.error('Failed to load modals:', error);
    }
}

async function loadData() {
    showLoading();
    try {
        const response = await API.notifications.getAll();
        if (response.success) {
            // API returns { data: { notifications: [...], total, page } }
            notifications = response.data?.notifications || response.data || [];
        }
        render();
    } catch (error) {
        console.error('Failed to load notifications:', error);
        notifications = [];
        render();
        Toast.show('Failed to load notifications from server', 'error');
    }
}

function showLoading() {
    const container = document.getElementById('contentContainer');
    if (!container) return;
    container.innerHTML = `
        <div class="loading-state">
            <div class="spinner"></div>
            <p>Loading notifications...</p>
        </div>`;
}

function render() {
    const container = document.getElementById('contentContainer');
    if (!container) return;

    const unreadCount = notifications.filter(n => n.unread).length;

    let filteredNotifications = notifications;
    if (currentFilter === 'unread') {
        filteredNotifications = notifications.filter(n => n.unread);
    } else if (currentFilter === 'read') {
        filteredNotifications = notifications.filter(n => !n.unread);
    }

    container.innerHTML = `
        <div class="notification-header">
            <div>
                <h2 style="font-size: 18px; font-weight: 600; color: var(--text-primary); margin-bottom: 4px;">
                    ${unreadCount} Unread Notifications
                </h2>
            </div>
            <div class="notification-actions">
                <button class="notification-btn secondary" onclick="markAllRead()">
                    <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <polyline points="20 6 9 17 4 12"/>
                    </svg>
                    Mark All Read
                </button>
                <button class="notification-btn primary" onclick="sendNotification()">
                    <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>
                    </svg>
                    Send Notification
                </button>
            </div>
        </div>
        
        <div class="notification-filters">
            <button class="filter-chip ${currentFilter === 'all' ? 'active' : ''}" onclick="switchFilter('all')">
                All (${notifications.length})
            </button>
            <button class="filter-chip ${currentFilter === 'unread' ? 'active' : ''}" onclick="switchFilter('unread')">
                Unread (${unreadCount})
            </button>
            <button class="filter-chip ${currentFilter === 'read' ? 'active' : ''}" onclick="switchFilter('read')">
                Read (${notifications.length - unreadCount})
            </button>
        </div>
        
        <div class="notification-list">
            ${filteredNotifications.length > 0 
                ? filteredNotifications.map(n => renderNotification(n)).join('')
                : renderEmptyState()
            }
        </div>
    `;
}

function renderNotification(notification) {
    return `
        <div class="notification-item ${notification.unread ? 'unread' : ''}" onclick="viewNotification(${notification.id})">
            <div class="notification-icon ${notification.type || 'info'}">
                ${getIcon(notification.type || 'info')}
            </div>
            <div class="notification-content">
                <div class="notification-title">${notification.title || ''}</div>
                <div class="notification-message">${notification.message || ''}</div>
                <div class="notification-meta">
                    <span class="notification-time">${notification.time || notification.created_at || ''}</span>
                    <span class="notification-badge ${notification.badge || 'system'}">${notification.badge || 'system'}</span>
                </div>
            </div>
            <button class="notification-delete-btn" onclick="event.stopPropagation(); deleteNotification(${notification.id})" title="Delete">
                &times;
            </button>
        </div>
    `;
}

function renderEmptyState() {
    return `
        <div class="notification-empty">
            <svg class="notification-empty-icon" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>
            </svg>
            <p>No notifications found</p>
        </div>
    `;
}

function getIcon(type) {
    const icons = {
        info: '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>',
        success: '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>',
        warning: '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>',
        error: '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>'
    };
    return icons[type] || icons.info;
}

function switchFilter(filter) {
    currentFilter = filter;
    render();
}

function viewNotification(id) {
    const notification = notifications.find(n => n.id === id);
    if (notification && notification.unread) {
        notification.unread = false;
        render();
    }
    if (notification) {
        Toast.show(`Viewing: ${notification.title}`, 'info');
    }
}

async function markAllRead() {
    try {
        await API.notifications.markAllAsRead();
        notifications.forEach(n => n.unread = false);
        render();
        Toast.show('All notifications marked as read', 'success');
    } catch (error) {
        console.error('Failed to mark all as read:', error);
        Toast.show('Failed to mark notifications as read', 'error');
    }
}

function sendNotification() {
    // Create a notification composer modal
    let formModal = document.getElementById('notificationFormModal');
    if (formModal) {
        formModal.remove();
    }

    formModal = document.createElement('div');
    formModal.id = 'notificationFormModal';
    formModal.className = 'modal-overlay';
    formModal.innerHTML = `
        <div class="modal" style="max-width: 500px;">
            <div class="modal-header">
                <h3 class="modal-title">Send Notification</h3>
                <button class="modal-close" onclick="Modal.close('notificationFormModal')">
                    <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
                    </svg>
                </button>
            </div>
            <div class="modal-body">
                <div class="form-group" style="margin-bottom: var(--space-4);">
                    <label class="form-label">Title</label>
                    <input type="text" id="notifFormTitle" class="form-input" placeholder="Notification title">
                </div>
                <div class="form-group" style="margin-bottom: var(--space-4);">
                    <label class="form-label">Message</label>
                    <textarea id="notifFormMessage" class="form-input" rows="3" placeholder="Notification message"></textarea>
                </div>
                <div class="form-group" style="margin-bottom: var(--space-4);">
                    <label class="form-label">Type</label>
                    <select id="notifFormType" class="form-input">
                        <option value="info">Info</option>
                        <option value="success">Success</option>
                        <option value="warning">Warning</option>
                        <option value="error">Error</option>
                    </select>
                </div>
                <div class="form-group" style="margin-bottom: var(--space-4);">
                    <label class="form-label">Target</label>
                    <select id="notifFormTarget" class="form-input">
                        <option value="all">All Users</option>
                        <option value="verified">Verified Users</option>
                        <option value="creators">Creators</option>
                    </select>
                </div>
            </div>
            <div class="modal-footer">
                <button class="btn btn-secondary" onclick="Modal.close('notificationFormModal')">Cancel</button>
                <button class="btn btn-primary" id="notifFormSendBtn">Send Notification</button>
            </div>
        </div>
    `;
    document.body.appendChild(formModal);

    Modal.open('notificationFormModal');

    // Focus title input
    setTimeout(() => document.getElementById('notifFormTitle')?.focus(), 100);

    // Send handler
    document.getElementById('notifFormSendBtn').addEventListener('click', async () => {
        const title = document.getElementById('notifFormTitle').value.trim();
        const message = document.getElementById('notifFormMessage').value.trim();
        const type = document.getElementById('notifFormType').value;
        const target = document.getElementById('notifFormTarget').value;

        if (!title) {
            Toast.show('Title is required', 'warning');
            return;
        }

        if (!message) {
            Toast.show('Message is required', 'warning');
            return;
        }

        const sendBtn = document.getElementById('notifFormSendBtn');
        sendBtn.disabled = true;
        sendBtn.textContent = 'Sending...';

        try {
            const data = { title, message, type, target };
            const response = await API.notifications.send(data);
            if (response.success) {
                Toast.show('Notification sent successfully', 'success');
                Modal.close('notificationFormModal');
                await loadData();
            } else {
                Toast.show(response.message || 'Failed to send notification', 'error');
                sendBtn.disabled = false;
                sendBtn.textContent = 'Send Notification';
            }
        } catch (error) {
            console.error('Failed to send notification:', error);
            Toast.show('Failed to send notification', 'error');
            sendBtn.disabled = false;
            sendBtn.textContent = 'Send Notification';
        }
    });
}

async function deleteNotification(id) {
    try {
        const response = await API.notifications.delete(id);
        if (response.success) {
            notifications = notifications.filter(n => n.id !== id);
            render();
            Toast.show('Notification deleted', 'success');
        }
    } catch (error) {
        console.error('Failed to delete notification:', error);
        Toast.show('Failed to delete notification', 'error');
    }
}

// Make functions available globally
window.switchFilter = switchFilter;
window.viewNotification = viewNotification;
window.markAllRead = markAllRead;
window.sendNotification = sendNotification;
window.deleteNotification = deleteNotification;
