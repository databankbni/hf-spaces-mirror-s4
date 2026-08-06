/* ========================================
   Videos Page - JavaScript
   ======================================== */

let videos = [];
let filteredVideos = [];
let currentView = 'grid'; // 'grid' | 'table'
let searchQuery = '';
let statusFilter = 'all';

document.addEventListener('DOMContentLoaded', function () {
    Common.initPage(async () => {
        setupEventListeners();
        await loadVideos();
    });
});

function setupEventListeners() {
    document.getElementById('videoSearch')?.addEventListener('input', Common.debounce(function (e) {
        searchQuery = e.target.value.toLowerCase();
        applyFilters();
    }, 300));

    document.getElementById('statusFilter')?.addEventListener('change', function () {
        statusFilter = this.value;
        applyFilters();
    });

    document.getElementById('viewGrid')?.addEventListener('click', () => setView('grid'));
    document.getElementById('viewTable')?.addEventListener('click', () => setView('table'));
}

// User lookup map for video authors
let userMap = {};

async function loadVideos() {
    showSkeleton();
    
    try {
        // Load videos and users in parallel
        const [videosRes, usersRes] = await Promise.allSettled([
            API.videos.getAll({ limit: 50 }),
            API.users.getAll()
        ]);
        
        // Build user lookup map
        if (usersRes.status === 'fulfilled' && usersRes.value?.success) {
            const allUsers = usersRes.value.data?.users || usersRes.value.data || [];
            allUsers.forEach(u => {
                userMap[u.id] = u;
            });
        }
        
        if (videosRes.status === 'fulfilled' && videosRes.value?.success) {
            videos = videosRes.value.data?.videos || videosRes.value.data || [];
            // Attach username to each video
            videos.forEach(v => {
                const user = userMap[v.user_id];
                if (user) {
                    v.username = user.username || user.name || 'unknown';
                    v.author = user.username || user.name || 'unknown';
                }
            });
        } else {
            videos = [];
            Toast.show('Failed to load videos', 'error');
        }
    } catch (error) {
        console.error('Failed to load videos:', error);
        videos = [];
        Toast.show('Failed to load videos from server', 'error');
    }
    applyFilters();
}

function applyFilters() {
    filteredVideos = videos.filter(v => {
        const matchStatus = statusFilter === 'all' || v.status === statusFilter;
        const matchSearch = !searchQuery ||
            (v.title || '').toLowerCase().includes(searchQuery) ||
            (v.author || v.username || '').toLowerCase().includes(searchQuery);
        return matchStatus && matchSearch;
    });
    renderVideos();
}

function setView(view) {
    currentView = view;
    document.getElementById('viewGrid')?.classList.toggle('active', view === 'grid');
    document.getElementById('viewTable')?.classList.toggle('active', view === 'table');
    renderVideos();
}

function showSkeleton() {
    const container = document.getElementById('videosContainer');
    if (!container) return;
    container.innerHTML = `<div class="videos-grid">${Array(6).fill(`
        <div class="video-card">
            <div class="skeleton" style="height:180px;border-radius:var(--radius-lg) var(--radius-lg) 0 0;"></div>
            <div style="padding:var(--space-4);">
                <div class="skeleton" style="height:16px;margin-bottom:8px;"></div>
                <div class="skeleton" style="height:12px;width:60%;"></div>
            </div>
        </div>
    `).join('')}</div>`;
}

function renderVideos() {
    const container = document.getElementById('videosContainer');
    if (!container) return;

    if (filteredVideos.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                    <polygon points="23 7 16 12 23 17 23 7"/><rect x="1" y="5" width="15" height="14" rx="2" ry="2"/>
                </svg>
                <p>No videos found</p>
            </div>`;
        return;
    }

    if (currentView === 'table') {
        renderTableView(container);
    } else {
        renderGridView(container);
    }
}

function renderGridView(container) {
    container.innerHTML = `<div class="videos-grid">${filteredVideos.map((v, i) => `
        <div class="video-card stagger-item" style="animation-delay:${i * 0.04}s">
            <div class="video-thumbnail">
                <img src="${Common.escapeAttr(v.thumbnail_url || v.thumbnail || '')}" alt="${Common.escapeAttr(v.title || 'Video')}" loading="lazy">
                <span class="video-duration">${Common.escapeHtml(v.duration || '—')}</span>
                ${v.is_trending ? '<span class="video-badge trending">🔥 Trending</span>' : ''}
                ${v.is_featured ? '<span class="video-badge featured">⭐ Featured</span>' : ''}
            </div>
            <div class="video-info">
                <h3 class="video-title">${Common.escapeHtml(v.title || 'Untitled')}</h3>
                <div class="video-meta">
                    <span class="video-author">@${Common.escapeHtml(v.author || v.username || 'unknown')}</span>
                    <div class="video-stats">
                        <span>👁 ${Common.formatNumber(v.views || v.views_count || 0)}</span>
                        <span>❤️ ${Common.formatNumber(v.likes || v.likes_count || 0)}</span>
                    </div>
                </div>
                ${v.status ? `<span class="video-status-badge ${Common.escapeAttr(v.status)}">${Common.escapeHtml(v.status)}</span>` : ''}
            </div>
            <div class="video-actions">
                <button class="video-action-btn view" onclick="viewVideo('${Common.escapeAttr(v.id)}')">
                    <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>
                    View
                </button>
                <button class="video-action-btn trending-btn" onclick="toggleTrending('${Common.escapeAttr(v.id)}')" title="${v.is_trending ? 'Remove from trending' : 'Set trending'}">
                    🔥
                </button>
                <button class="video-action-btn delete" onclick="deleteVideo('${Common.escapeAttr(v.id)}')">
                    <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14H6L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4h6v2"/></svg>
                    Delete
                </button>
            </div>
        </div>
    `).join('')}</div>`;
}

function renderTableView(container) {
    container.innerHTML = `
        <div class="glass-table-container">
            <div class="table-responsive">
                <table class="data-table">
                    <thead>
                        <tr>
                            <th class="table-header-gradient" style="border-radius:8px 0 0 8px;">Video</th>
                            <th class="table-header-gradient">Author</th>
                            <th class="table-header-gradient">Views</th>
                            <th class="table-header-gradient">Likes</th>
                            <th class="table-header-gradient">Status</th>
                            <th class="table-header-gradient" style="border-radius:0 8px 8px 0;">Actions</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${filteredVideos.map((v, i) => `
                            <tr style="animation-delay:${i * 0.04}s">
                                <td>
                                    <div class="table-user">
                                        <div class="video-thumb-sm">
                                            <img src="${v.thumbnail_url || v.thumbnail || `https://picsum.photos/80/60?random=${v.id}`}" alt="" loading="lazy" onerror="this.src='https://picsum.photos/80/60?random=${v.id}'">
                                        </div>
                                        <span class="table-user-name">${Common.truncate(v.title || 'Untitled', 40)}</span>
                                    </div>
                                </td>
                                <td style="color:var(--text-muted);">@${v.author || v.username || 'unknown'}</td>
                                <td>${Common.formatNumber(v.views || v.views_count || 0)}</td>
                                <td>${Common.formatNumber(v.likes || v.likes_count || 0)}</td>
                                <td><span class="badge ${getStatusBadge(v.status)}">${v.status || 'published'}</span></td>
                                <td>
                                    <div class="action-buttons">
                                        <button class="action-btn view" onclick="viewVideo('${v.id}')" title="View">
                                            <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>
                                        </button>
                                        <button class="action-btn delete" onclick="deleteVideo('${v.id}')" title="Delete">
                                            <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14H6L5 6"/></svg>
                                        </button>
                                    </div>
                                </td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
        </div>`;
}

function getStatusBadge(status) {
    return { published: 'badge-success', pending: 'badge-warning', rejected: 'badge-error', draft: 'badge-info' }[status] || 'badge-success';
}

function viewVideo(id) {
    const v = videos.find(v => v.id === id);
    if (!v) return;

    // Remove existing modal if any
    let modal = document.getElementById('videoDetailModal');
    if (modal) modal.remove();

    const author = v.author || v.username || 'unknown';
    const videoUrl = v.video_url || '';
    const thumbnailUrl = v.thumbnail_url || v.thumbnail || '';
    const fileSize = v.file_size ? (v.file_size / (1024 * 1024)).toFixed(1) + ' MB' : '—';
    const createdAt = v.created_at ? Common.formatDate(v.created_at) : '—';

    modal = document.createElement('div');
    modal.id = 'videoDetailModal';
    modal.className = 'modal-overlay';
    modal.innerHTML = `
        <div class="modal" style="max-width: 700px; max-height: 90vh; overflow-y: auto;">
            <div class="modal-header">
                <h3 class="modal-title">${v.title || 'Video Details'}</h3>
                <button class="modal-close" onclick="closeVideoModal()">
                    <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
                    </svg>
                </button>
            </div>
            <div class="modal-body" style="padding: 0;">
                ${videoUrl ? `
                <div style="background: #000; border-radius: 8px; overflow: hidden; margin: 16px;">
                    <video controls style="width: 100%; max-height: 400px; display: block;" poster="${thumbnailUrl}">
                        <source src="${videoUrl}" type="video/mp4">
                        Your browser does not support video playback.
                    </video>
                </div>` : `
                <div style="background: var(--bg-tertiary); padding: 40px; text-align: center; margin: 16px; border-radius: 8px;">
                    <p style="color: var(--text-muted);">No video URL available</p>
                </div>`}
                
                <div style="padding: 0 20px 20px;">
                    <div style="display: flex; align-items: center; gap: 12px; margin-bottom: 16px; padding: 12px; background: var(--bg-secondary); border-radius: 8px;">
                        <div style="width: 40px; height: 40px; border-radius: 50%; background: var(--gradient-primary); display: flex; align-items: center; justify-content: center; color: white; font-weight: 600;">
                            ${author.charAt(0).toUpperCase()}
                        </div>
                        <div>
                            <div style="font-weight: 600; color: var(--text-primary);">@${author}</div>
                            <div style="font-size: 12px; color: var(--text-muted);">Uploaded ${createdAt}</div>
                        </div>
                    </div>
                    
                    ${v.description ? `<p style="color: var(--text-secondary); margin-bottom: 16px;">${v.description}</p>` : ''}
                    
                    <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 16px;">
                        <div style="text-align: center; padding: 12px; background: var(--bg-secondary); border-radius: 8px;">
                            <div style="font-size: 20px; font-weight: 700; color: var(--text-primary);">${Common.formatNumber(v.views || v.views_count || 0)}</div>
                            <div style="font-size: 12px; color: var(--text-muted);">Views</div>
                        </div>
                        <div style="text-align: center; padding: 12px; background: var(--bg-secondary); border-radius: 8px;">
                            <div style="font-size: 20px; font-weight: 700; color: var(--text-primary);">${Common.formatNumber(v.likes || v.likes_count || 0)}</div>
                            <div style="font-size: 12px; color: var(--text-muted);">Likes</div>
                        </div>
                        <div style="text-align: center; padding: 12px; background: var(--bg-secondary); border-radius: 8px;">
                            <div style="font-size: 20px; font-weight: 700; color: var(--text-primary);">${Common.formatNumber(v.comments || v.comments_count || 0)}</div>
                            <div style="font-size: 12px; color: var(--text-muted);">Comments</div>
                        </div>
                    </div>
                    
                    <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px; font-size: 13px;">
                        <div style="padding: 8px 12px; background: var(--bg-secondary); border-radius: 6px;">
                            <span style="color: var(--text-muted);">Status:</span> 
                            <span style="color: var(--text-primary); font-weight: 500;">${v.status || 'published'}</span>
                        </div>
                        <div style="padding: 8px 12px; background: var(--bg-secondary); border-radius: 6px;">
                            <span style="color: var(--text-muted);">Privacy:</span> 
                            <span style="color: var(--text-primary); font-weight: 500;">${v.privacy || 'public'}</span>
                        </div>
                        <div style="padding: 8px 12px; background: var(--bg-secondary); border-radius: 6px;">
                            <span style="color: var(--text-muted);">File Size:</span> 
                            <span style="color: var(--text-primary); font-weight: 500;">${fileSize}</span>
                        </div>
                        <div style="padding: 8px 12px; background: var(--bg-secondary); border-radius: 6px;">
                            <span style="color: var(--text-muted);">Trending:</span> 
                            <span style="color: var(--text-primary); font-weight: 500;">${v.is_trending ? '🔥 Yes' : 'No'}</span>
                        </div>
                    </div>
                </div>
            </div>
            <div class="modal-footer">
                <button class="btn btn-secondary" onclick="closeVideoModal()">Close</button>
                <button class="btn btn-primary" onclick="window.open('${videoUrl}', '_blank')">Open Original</button>
            </div>
        </div>
    `;
    document.body.appendChild(modal);
    Modal.open('videoDetailModal');
}

function closeVideoModal() {
    const modal = document.getElementById('videoDetailModal');
    if (modal) {
        // Pause video before closing
        const video = modal.querySelector('video');
        if (video) video.pause();
        Modal.close('videoDetailModal');
    }
}

async function toggleTrending(id) {
    const v = videos.find(v => v.id === id);
    if (!v) return;
    const newState = !v.is_trending;
    try {
        await API.videos.setTrending(id, newState);
    } catch (e) { /* demo mode */ }
    v.is_trending = newState;
    Toast.show(newState ? 'Video set as trending' : 'Removed from trending', 'success');
    applyFilters();
}

async function deleteVideo(id) {
    const v = videos.find(v => v.id === id);
    Modal.confirm({
        title: 'Delete Video Permanently',
        message: `Are you sure you want to delete "${v?.title || 'this video'}"?\n\nThis will also delete the video file from storage. This cannot be undone.`,
        confirmText: 'Delete Forever',
        type: 'danger',
        onConfirm: async () => {
            try {
                const response = await API.videos.delete(id);
                if (response && response.success) {
                    videos = videos.filter(v => v.id !== id);
                    applyFilters();
                    Toast.show('Video deleted permanently', 'success');
                } else {
                    Toast.show(response?.message || 'Failed to delete video', 'error');
                }
            } catch (error) {
                console.error('Failed to delete video:', error);
                Toast.show('Failed to delete video', 'error');
            }
        }
    });
}

// Demo data removed - using real API data only

// Make functions available globally
window.viewVideo = viewVideo;
window.closeVideoModal = closeVideoModal;
window.toggleTrending = toggleTrending;
window.deleteVideo = deleteVideo;
