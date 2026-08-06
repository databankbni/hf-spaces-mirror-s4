/* ========================================
   Hashtags Page - JavaScript
   ======================================== */

let hashtags = [];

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
        const response = await API.hashtags.getAll();
        if (response.success) {
            // API returns { data: { hashtags: [...], total, page } }
            hashtags = response.data?.hashtags || response.data || [];
        }
        render();
    } catch (error) {
        console.error('Failed to load hashtags:', error);
        hashtags = [];
        render();
        Toast.show('Failed to load hashtags from server', 'error');
    }
}

function showLoading() {
    const container = document.getElementById('contentContainer');
    if (!container) return;
    container.innerHTML = `
        <div class="loading-state">
            <div class="spinner"></div>
            <p>Loading hashtags...</p>
        </div>`;
}

function render() {
    const container = document.getElementById('contentContainer');
    if (!container) return;

    if (hashtags.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <p>No hashtags found</p>
            </div>`;
        return;
    }

    const trending = hashtags.filter(h => h.is_trending || h.trend === 'up').slice(0, 8);

    container.innerHTML = `
        <div class="trending-section">
            <h3 class="section-title">
                <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/>
                </svg>
                Trending Now
            </h3>
            <div class="trending-list">
                ${trending.map((t, i) => `
                    <div class="trending-tag">
                        <span class="trending-rank">${i + 1}</span>
                        <span>${t.tag || t.name || ''}</span>
                        <span style="color: var(--text-muted); font-size: 12px;">${formatNumber(t.posts || 0)} posts</span>
                    </div>
                `).join('')}
            </div>
        </div>
        
        <h3 class="section-title" style="margin-top: 32px;">
            <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M4 9h16M4 15h16M10 3L8 21M16 3l-2 18"/>
            </svg>
            All Hashtags
        </h3>
        <div class="hashtag-grid">
            ${hashtags.map(h => renderHashtagCard(h)).join('')}
        </div>
    `;
}

function renderHashtagCard(hashtag) {
    const maxPosts = Math.max(...hashtags.map(h => h.posts || 0), 1);
    const percentage = ((hashtag.posts || 0) / maxPosts) * 100;
    const trend = hashtag.trend || (hashtag.is_trending ? 'up' : 'stable');
    const trendValue = hashtag.trendValue || hashtag.trend_value || 0;

    return `
        <div class="hashtag-card">
            <div class="hashtag-header">
                <span class="hashtag-name">${hashtag.tag || hashtag.name || ''}</span>
                <span class="hashtag-trend ${trend}">
                    ${trend === 'up' ? '↑' : trend === 'down' ? '↓' : '→'}
                    ${Math.abs(trendValue)}%
                </span>
            </div>
            <div class="hashtag-stats">
                <div class="hashtag-stat">
                    <div class="hashtag-stat-value">${formatNumber(hashtag.posts || 0)}</div>
                    <div class="hashtag-stat-label">Posts</div>
                </div>
                <div class="hashtag-stat">
                    <div class="hashtag-stat-value">${formatNumber(hashtag.views || 0)}</div>
                    <div class="hashtag-stat-label">Views</div>
                </div>
                <div class="hashtag-stat">
                    <div class="hashtag-stat-value">${hashtag.engagement || 0}%</div>
                    <div class="hashtag-stat-label">Engagement</div>
                </div>
            </div>
            <div class="hashtag-bar">
                <div class="hashtag-bar-fill" style="width: ${percentage}%"></div>
            </div>
            <div class="hashtag-actions">
                <button class="hashtag-action-btn primary" onclick="toggleTrending(${hashtag.id})">${hashtag.is_trending ? 'Remove Trending' : 'Set Trending'}</button>
                <button class="hashtag-action-btn secondary" onclick="deleteHashtag(${hashtag.id})">Delete</button>
            </div>
        </div>
    `;
}

async function toggleTrending(id) {
    const hashtag = hashtags.find(h => h.id === id);
    if (!hashtag) return;

    const newTrending = !hashtag.is_trending;
    try {
        const response = await API.hashtags.updateTrending(id, { is_trending: newTrending });
        if (response.success) {
            hashtag.is_trending = newTrending;
            render();
            Toast.show(`Hashtag ${newTrending ? 'set as trending' : 'removed from trending'}`, 'success');
        }
    } catch (error) {
        console.error('Failed to update trending status:', error);
        Toast.show('Failed to update trending status', 'error');
    }
}

function deleteHashtag(id) {
    const hashtag = hashtags.find(h => h.id === id);
    if (!hashtag) return;
    Toast.show(`Deleted ${hashtag.tag || hashtag.name}`, 'success');
}

function formatNumber(num) {
    if (num >= 1000000) return (num / 1000000).toFixed(1) + 'M';
    if (num >= 1000) return (num / 1000).toFixed(1) + 'K';
    return num.toString();
}

// Make functions available globally
window.toggleTrending = toggleTrending;
window.deleteHashtag = deleteHashtag;
