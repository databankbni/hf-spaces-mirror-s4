/* ========================================
   Sounds Page - JavaScript
   Enhanced management with audio preview,
   inline editing, stats, and pagination
   ======================================== */

let sounds = [];
let stats = {};
let currentPage = 1;
let totalPages = 1;
let totalSounds = 0;
const perPage = 20;
let currentFilter = 'all';
let searchQuery = '';
let currentlyPlaying = null;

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

async function loadStats() {
    try {
        const response = await API.sounds.getStats();
        if (response.success) {
            stats = response.data || {};
        }
    } catch (error) {
        console.error('Failed to load stats:', error);
        stats = {};
    }
    renderStats();
}

function renderStats() {
    const container = document.getElementById('statsContainer');
    if (!container) return;

    const blocked = stats.blocked || 0;
    const mostUsed = stats.most_used;

    container.innerHTML = `
        <div class="stats-panel">
            <div class="stat-card">
                <div class="stat-icon">🎵</div>
                <div class="stat-value">${Common.formatNumber(stats.total || 0)}</div>
                <div class="stat-label">Total Sounds</div>
            </div>
            <div class="stat-card">
                <div class="stat-icon">🔥</div>
                <div class="stat-value">${Common.formatNumber(stats.trending || 0)}</div>
                <div class="stat-label">Trending</div>
            </div>
            <div class="stat-card">
                <div class="stat-icon">🚫</div>
                <div class="stat-value">${Common.formatNumber(blocked)}</div>
                <div class="stat-label">Blocked</div>
            </div>
            <div class="stat-card">
                <div class="stat-icon">👑</div>
                <div class="stat-value">${mostUsed ? Common.truncate(mostUsed.name || 'N/A', 18) : 'N/A'}</div>
                <div class="stat-label">Most Used${mostUsed ? ` (${Common.formatNumber(mostUsed.usage_count || 0)} uses)` : ''}</div>
            </div>
        </div>
    `;
}

async function loadData() {
    showLoading();
    try {
        const params = {
            page: currentPage,
            per_page: perPage
        };
        if (searchQuery) params.search = searchQuery;
        if (currentFilter !== 'all') params.filter = currentFilter;

        const response = await API.sounds.getAll(params);
        if (response.success) {
            const data = response.data;
            sounds = data?.sounds || (Array.isArray(data) ? data : []);
            totalSounds = data?.total || sounds.length;
            totalPages = Math.ceil(totalSounds / perPage) || 1;
        } else {
            sounds = [];
            Toast.show('Failed to load sounds', 'error');
        }
    } catch (error) {
        console.error('Failed to load sounds:', error);
        sounds = [];
        Toast.show('Failed to load sounds from server', 'error');
    }
    render();
}

function showLoading() {
    const container = document.getElementById('soundsContainer');
    if (!container) return;
    container.innerHTML = `
        <div class="loading-state">
            <div class="spinner"></div>
            <p>Loading sounds...</p>
        </div>`;
}

function render() {
    const container = document.getElementById('soundsContainer');
    if (!container) return;

    const toolbar = renderToolbar();
    const table = sounds.length === 0 ? renderEmpty() : renderTable();
    const pagination = renderPagination();

    container.innerHTML = toolbar + table + pagination;
}

function renderToolbar() {
    return `
        <div class="sounds-toolbar">
            <div class="toolbar-left">
                <div class="search-box">
                    <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
                    </svg>
                    <input type="text" id="soundSearch" class="search-input" placeholder="Search sounds..." value="${searchQuery}" onkeyup="handleSearch(event)">
                </div>
                <div class="filter-group">
                    <button class="filter-btn ${currentFilter === 'all' ? 'active' : ''}" onclick="setFilter('all')">All</button>
                    <button class="filter-btn ${currentFilter === 'trending' ? 'active' : ''}" onclick="setFilter('trending')">Trending</button>
                    <button class="filter-btn ${currentFilter === 'blocked' ? 'active' : ''}" onclick="setFilter('blocked')">Blocked</button>
                    <button class="filter-btn ${currentFilter === 'original' ? 'active' : ''}" onclick="setFilter('original')">Original</button>
                </div>
            </div>
            <div class="toolbar-right">
                <span class="result-count">${totalSounds} sound${totalSounds !== 1 ? 's' : ''}</span>
            </div>
        </div>
    `;
}

function renderEmpty() {
    return `
        <div class="empty-state">
            <svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                <path d="M9 18V5l12-2v13"/>
                <circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>
            </svg>
            <p>No sounds found</p>
        </div>
    `;
}

function renderTable() {
    return `
        <div class="sounds-table-wrapper">
            <table class="sounds-table">
                <thead>
                    <tr>
                        <th class="col-play"></th>
                        <th class="col-title">Title</th>
                        <th class="col-artist">Creator / Artist</th>
                        <th class="col-duration">Duration</th>
                        <th class="col-category">Category</th>
                        <th class="col-used">Used</th>
                        <th class="col-date">Created</th>
                        <th class="col-actions">Actions</th>
                    </tr>
                </thead>
                <tbody>
                    ${sounds.map(s => renderRow(s)).join('')}
                </tbody>
            </table>
        </div>
    `;
}

function renderRow(sound) {
    const id = sound.id;
    const title = sound.name || sound.title || 'Untitled';
    const artist = sound.artist || sound.creator_name || 'Unknown';
    const duration = formatDuration(sound.duration || 0);
    const category = sound.category || 'uncategorized';
    const usedCount = sound.usage_count || sound.used_count || 0;
    const createdAt = sound.created_at ? Common.formatDate(sound.created_at) : '—';
    const isTrending = sound.is_trending;
    const isBlocked = sound.is_blocked;
    const isPlaying = currentlyPlaying === id;

    return `
        <tr class="${isBlocked ? 'row-blocked' : ''}" data-sound-id="${id}">
            <td class="col-play">
                <button class="play-btn ${isPlaying ? 'playing' : ''}" onclick="togglePreview('${id}')" title="${isPlaying ? 'Stop' : 'Play'} preview" aria-label="${isPlaying ? 'Stop' : 'Play'} audio preview">
                    ${isPlaying
                        ? '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="4" width="4" height="16"/><rect x="14" y="4" width="4" height="16"/></svg>'
                        : '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><polygon points="5 3 19 12 5 21 5 3"/></svg>'
                    }
                </button>
            </td>
            <td class="col-title">
                <span class="sound-title-text" id="title-${id}">${escapeHtml(title)}</span>
                ${isTrending ? '<span class="badge badge-trending">🔥</span>' : ''}
                ${isBlocked ? '<span class="badge badge-blocked">blocked</span>' : ''}
            </td>
            <td class="col-artist">${escapeHtml(artist)}</td>
            <td class="col-duration">${duration}</td>
            <td class="col-category">
                <select class="category-select" onchange="updateCategory('${id}', this.value)" aria-label="Change category">
                    ${getCategoryOptions(category)}
                </select>
            </td>
            <td class="col-used">${Common.formatNumber(usedCount)}</td>
            <td class="col-date">${createdAt}</td>
            <td class="col-actions">
                <div class="action-group">
                    <button class="action-btn" onclick="renameSound('${id}')" title="Rename">
                        <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/>
                            <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/>
                        </svg>
                    </button>
                    <button class="action-btn ${isTrending ? 'active-trending' : ''}" onclick="toggleTrending('${id}')" title="${isTrending ? 'Remove from trending' : 'Set trending'}">
                        <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/>
                        </svg>
                    </button>
                    <button class="action-btn ${isBlocked ? 'active-blocked' : ''}" onclick="toggleBlock('${id}')" title="${isBlocked ? 'Unblock' : 'Block'}">
                        <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <circle cx="12" cy="12" r="10"/><line x1="4.93" y1="4.93" x2="19.07" y2="19.07"/>
                        </svg>
                    </button>
                    <button class="action-btn action-delete" onclick="deleteSound('${id}')" title="Delete">
                        <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>
                        </svg>
                    </button>
                </div>
            </td>
        </tr>
    `;
}

function renderPagination() {
    if (totalPages <= 1) return '';

    let pages = '';
    const maxVisible = 5;
    let start = Math.max(1, currentPage - Math.floor(maxVisible / 2));
    let end = Math.min(totalPages, start + maxVisible - 1);
    if (end - start < maxVisible - 1) {
        start = Math.max(1, end - maxVisible + 1);
    }

    pages += `<button class="page-btn" ${currentPage === 1 ? 'disabled' : ''} onclick="goToPage(${currentPage - 1})">‹</button>`;

    if (start > 1) {
        pages += `<button class="page-btn" onclick="goToPage(1)">1</button>`;
        if (start > 2) pages += `<span class="page-ellipsis">…</span>`;
    }

    for (let i = start; i <= end; i++) {
        pages += `<button class="page-btn ${i === currentPage ? 'active' : ''}" onclick="goToPage(${i})">${i}</button>`;
    }

    if (end < totalPages) {
        if (end < totalPages - 1) pages += `<span class="page-ellipsis">…</span>`;
        pages += `<button class="page-btn" onclick="goToPage(${totalPages})">${totalPages}</button>`;
    }

    pages += `<button class="page-btn" ${currentPage === totalPages ? 'disabled' : ''} onclick="goToPage(${currentPage + 1})">›</button>`;

    return `<div class="pagination">${pages}</div>`;
}

// --- Actions ---

function togglePreview(id) {
    const audio = document.getElementById('audioPreview');
    if (!audio) return;

    if (currentlyPlaying === id) {
        audio.pause();
        audio.currentTime = 0;
        currentlyPlaying = null;
        render();
        return;
    }

    const sound = sounds.find(s => s.id === id);
    if (!sound || !sound.audio_url) {
        Toast.show('No audio URL available', 'warning');
        return;
    }

    audio.src = sound.audio_url;
    audio.play().then(() => {
        currentlyPlaying = id;
        render();
    }).catch(() => {
        Toast.show('Failed to play audio', 'error');
    });

    audio.onended = () => {
        currentlyPlaying = null;
        render();
    };
}

function renameSound(id) {
    const sound = sounds.find(s => s.id === id);
    if (!sound) return;

    const currentName = sound.name || sound.title || '';
    const newName = prompt('Enter new title:', currentName);
    if (newName === null || newName.trim() === '' || newName.trim() === currentName) return;

    API.sounds.update(id, { name: newName.trim() }).then(response => {
        if (response.success) {
            sound.name = newName.trim();
            sound.title = newName.trim();
            render();
            Toast.show('Sound renamed', 'success');
        } else {
            Toast.show('Failed to rename sound', 'error');
        }
    }).catch(() => {
        Toast.show('Failed to rename sound', 'error');
    });
}

async function toggleTrending(id) {
    const sound = sounds.find(s => s.id === id);
    if (!sound) return;

    const newTrending = !sound.is_trending;
    try {
        const response = await API.sounds.toggleTrending(id, newTrending);
        if (response.success) {
            sound.is_trending = newTrending;
            render();
            loadStats();
            Toast.show(newTrending ? 'Sound set as trending' : 'Sound removed from trending', 'success');
        } else {
            Toast.show('Failed to update trending status', 'error');
        }
    } catch (error) {
        Toast.show('Failed to update trending status', 'error');
    }
}

async function toggleBlock(id) {
    const sound = sounds.find(s => s.id === id);
    if (!sound) return;

    const newBlocked = !sound.is_blocked;
    const action = newBlocked ? 'block' : 'unblock';

    Modal.confirm({
        title: `${newBlocked ? 'Block' : 'Unblock'} Sound`,
        message: `Are you sure you want to ${action} "${sound.name || sound.title || 'this sound'}"?`,
        confirmText: newBlocked ? 'Block' : 'Unblock',
        type: newBlocked ? 'danger' : 'default',
        onConfirm: async () => {
            try {
                const response = await API.sounds.toggleBlock(id, newBlocked);
                if (response.success) {
                    sound.is_blocked = newBlocked;
                    render();
                    loadStats();
                    Toast.show(`Sound ${newBlocked ? 'blocked' : 'unblocked'}`, 'success');
                } else {
                    Toast.show(`Failed to ${action} sound`, 'error');
                }
            } catch (error) {
                Toast.show(`Failed to ${action} sound`, 'error');
            }
        }
    });
}

async function updateCategory(id, newCategory) {
    const sound = sounds.find(s => s.id === id);
    if (!sound) return;

    try {
        const response = await API.sounds.update(id, { category: newCategory });
        if (response.success) {
            sound.category = newCategory;
            Toast.show('Category updated', 'success');
        } else {
            Toast.show('Failed to update category', 'error');
            render();
        }
    } catch (error) {
        Toast.show('Failed to update category', 'error');
        render();
    }
}

function deleteSound(id) {
    const sound = sounds.find(s => s.id === id);
    if (!sound) return;

    Modal.confirm({
        title: 'Delete Sound',
        message: `Are you sure you want to delete "${sound.name || sound.title || 'this sound'}"? This action cannot be undone.`,
        confirmText: 'Delete',
        type: 'danger',
        onConfirm: async () => {
            try {
                const response = await API.sounds.delete(id);
                if (response.success) {
                    sounds = sounds.filter(s => s.id !== id);
                    totalSounds--;
                    render();
                    loadStats();
                    Toast.show('Sound deleted', 'success');
                } else {
                    Toast.show('Failed to delete sound', 'error');
                }
            } catch (error) {
                Toast.show('Failed to delete sound', 'error');
            }
        }
    });
}

// --- Filters & Pagination ---

const handleSearch = Common.debounce(function(event) {
    searchQuery = event.target.value.trim();
    currentPage = 1;
    loadData();
}, 400);

function setFilter(filter) {
    currentFilter = filter;
    currentPage = 1;
    loadData();
}

function goToPage(page) {
    if (page < 1 || page > totalPages) return;
    currentPage = page;
    loadData();
}

// --- Helpers ---

function formatDuration(seconds) {
    if (!seconds || seconds <= 0) return '0:00';
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins}:${secs.toString().padStart(2, '0')}`;
}

function getCategoryOptions(selected) {
    const categories = ['music', 'effect', 'voiceover', 'ambient', 'remix', 'podcast', 'uncategorized'];
    return categories.map(cat =>
        `<option value="${cat}" ${cat === selected ? 'selected' : ''}>${cat.charAt(0).toUpperCase() + cat.slice(1)}</option>`
    ).join('');
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Make functions available globally
window.togglePreview = togglePreview;
window.renameSound = renameSound;
window.toggleTrending = toggleTrending;
window.toggleBlock = toggleBlock;
window.updateCategory = updateCategory;
window.deleteSound = deleteSound;
window.handleSearch = handleSearch;
window.setFilter = setFilter;
window.goToPage = goToPage;
