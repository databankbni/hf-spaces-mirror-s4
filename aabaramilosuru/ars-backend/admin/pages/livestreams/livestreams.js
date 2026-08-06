/* ========================================
   Live Streams Page - JavaScript
   ======================================== */

let livestreams = [];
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
        const response = await API.livestreams.getAll();
        if (response.success) {
            // API returns { data: { livestreams: [...] } } or { data: [...] }
            const lData = response.data;
            livestreams = lData?.livestreams || (Array.isArray(lData) ? lData : []);
        }
        render();
        bindEvents();
    } catch (error) {
        console.error('Failed to load livestreams data:', error);
        livestreams = [];
        render();
        Toast.show('Failed to load livestreams data from server', 'error');
    }
}

function showLoading() {
    const container = document.getElementById('contentContainer');
    if (!container) return;
    container.innerHTML = `
        <div class="loading-state">
            <div class="spinner"></div>
            <p>Loading livestreams...</p>
        </div>`;
}

function render() {
    const container = document.getElementById('contentContainer');
    if (!container) return;

    if (livestreams.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <p>No livestreams found</p>
            </div>`;
        return;
    }

    let filteredData = livestreams;
    if (currentFilter === 'live') {
        filteredData = livestreams.filter(s => s.isLive || s.status === 'active');
    } else if (currentFilter === 'ended') {
        filteredData = livestreams.filter(s => !s.isLive && s.status !== 'active');
    }

    const liveCount = livestreams.filter(s => s.isLive || s.status === 'active').length;
    const totalViewers = livestreams.filter(s => s.isLive || s.status === 'active').reduce((sum, s) => sum + (s.viewers || 0), 0);
    const totalLikes = livestreams.reduce((sum, s) => sum + (s.likes || 0), 0);

    container.innerHTML = `
        <div class="stream-stats-summary">
            <div class="summary-card">
                <div class="summary-icon purple">
                    <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <circle cx="12" cy="12" r="2"/><path d="M16.24 7.76a6 6 0 0 1 0 8.49m-8.48-.01a6 6 0 0 1 0-8.49"/>
                    </svg>
                </div>
                <div class="summary-value">${liveCount}</div>
                <div class="summary-label">Active Streams</div>
            </div>
            <div class="summary-card">
                <div class="summary-icon green">
                    <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>
                    </svg>
                </div>
                <div class="summary-value">${formatNumber(totalViewers)}</div>
                <div class="summary-label">Total Viewers</div>
            </div>
            <div class="summary-card">
                <div class="summary-icon blue">
                    <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"/>
                    </svg>
                </div>
                <div class="summary-value">${formatNumber(totalLikes)}</div>
                <div class="summary-label">Total Likes</div>
            </div>
            <div class="summary-card">
                <div class="summary-icon orange">
                    <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>
                    </svg>
                </div>
                <div class="summary-value">${livestreams.length}</div>
                <div class="summary-label">Total Sessions</div>
            </div>
        </div>
        
        <div class="stream-filters">
            <div class="filter-group">
                <span class="filter-label">Status:</span>
                <select class="filter-select" id="streamStatusFilter">
                    <option value="all" ${currentFilter === 'all' ? 'selected' : ''}>All Streams</option>
                    <option value="live" ${currentFilter === 'live' ? 'selected' : ''}>Live Now</option>
                    <option value="ended" ${currentFilter === 'ended' ? 'selected' : ''}>Ended</option>
                </select>
            </div>
        </div>
        
        <div class="stream-grid">
            ${filteredData.map(stream => renderStreamCard(stream)).join('')}
        </div>
    `;
}

function renderStreamCard(stream) {
    const userName = stream.user?.name || stream.user?.username || 'Unknown';
    const initial = userName.charAt(0).toUpperCase();
    const isLive = stream.isLive || stream.status === 'active';

    return `
        <div class="stream-card">
            <div class="stream-thumbnail">
                ${stream.thumbnail ? `<img src="${stream.thumbnail}" alt="${stream.title}">` : ''}
                ${isLive ? '<span class="live-badge">LIVE</span>' : ''}
                ${isLive ? `<span class="viewer-count">
                    <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>
                    </svg>
                    ${formatNumber(stream.viewers || 0)}
                </span>` : ''}
            </div>
            <div class="stream-info">
                <h3 class="stream-title">${stream.title || 'Untitled Stream'}</h3>
                <div class="stream-user">
                    <div class="stream-user-avatar">${initial}</div>
                    <span class="stream-user-name">${userName}</span>
                </div>
                <div class="stream-stats">
                    <div class="stream-stat">
                        <div class="stream-stat-value">${formatNumber(stream.likes || 0)}</div>
                        <div class="stream-stat-label">Likes</div>
                    </div>
                    <div class="stream-stat">
                        <div class="stream-stat-value">${formatNumber(stream.comments || 0)}</div>
                        <div class="stream-stat-label">Comments</div>
                    </div>
                    <div class="stream-stat">
                        <div class="stream-stat-value">${stream.duration || '00:00'}</div>
                        <div class="stream-stat-label">Duration</div>
                    </div>
                </div>
            </div>
            <div class="stream-actions">
                <button class="stream-action-btn primary" onclick="viewStream(${stream.id})">
                    <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>
                    </svg>
                    View
                </button>
                <button class="stream-action-btn secondary" onclick="endStream(${stream.id})">
                    ${isLive ? 'End' : 'Details'}
                </button>
            </div>
        </div>
    `;
}

function bindEvents() {
    setTimeout(() => {
        const filter = document.getElementById('streamStatusFilter');
        if (filter) {
            filter.addEventListener('change', (e) => {
                currentFilter = e.target.value;
                render();
            });
        }
    }, 100);
}

function viewStream(id) {
    const stream = livestreams.find(s => s.id === id);
    if (stream) {
        Toast.show(`Viewing stream: ${stream.title}`, 'info');
    }
}

function endStream(id) {
    const stream = livestreams.find(s => s.id === id);
    if (!stream) return;

    const isLive = stream.isLive || stream.status === 'active';
    if (isLive) {
        Modal.confirm({
            title: 'End Stream',
            message: `Are you sure you want to end "${stream.title}"?`,
            confirmText: 'End Stream',
            type: 'danger',
            onConfirm: async () => {
                try {
                    const response = await API.livestreams.end(id);
                    if (response.success) {
                        stream.isLive = false;
                        stream.status = 'ended';
                        render();
                        Toast.show('Stream ended successfully', 'success');
                    }
                } catch (error) {
                    console.error('Failed to end stream:', error);
                    Toast.show('Failed to end stream', 'error');
                }
            }
        });
    } else {
        Toast.show(`Viewing details for: ${stream.title}`, 'info');
    }
}

function formatNumber(num) {
    if (num >= 1000000) return (num / 1000000).toFixed(1) + 'M';
    if (num >= 1000) return (num / 1000).toFixed(1) + 'K';
    return num.toString();
}

// Make functions available globally
window.viewStream = viewStream;
window.endStream = endStream;
