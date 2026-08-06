/* ========================================
   Ads Page - JavaScript
   ======================================== */

let ads = [];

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
        const response = await API.ads.getAll();
        if (response.success) {
            // API returns { data: { ads: [...], total, page } }
            ads = response.data?.ads || response.data || [];
        }
        render();
    } catch (error) {
        console.error('Failed to load ads data:', error);
        ads = [];
        render();
        Toast.show('Failed to load ads data from server', 'error');
    }
}

function showLoading() {
    const container = document.getElementById('contentContainer');
    if (!container) return;
    container.innerHTML = `
        <div class="loading-state">
            <div class="spinner"></div>
            <p>Loading ads...</p>
        </div>`;
}

function render() {
    const container = document.getElementById('contentContainer');
    if (!container) return;

    if (ads.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <p>No ad campaigns found</p>
            </div>`;
        return;
    }

    const activeAds = ads.filter(a => a.status === 'active').length;
    const totalImpressions = ads.reduce((sum, a) => sum + (a.impressions || 0), 0);
    const totalClicks = ads.reduce((sum, a) => sum + (a.clicks || 0), 0);
    const totalSpent = ads.reduce((sum, a) => sum + (a.spent || 0), 0);

    container.innerHTML = `
        <div class="ad-stats">
            <div class="stat-card">
                <div class="stat-value">${activeAds}</div>
                <div class="stat-label">Active Campaigns</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">${formatNumber(totalImpressions)}</div>
                <div class="stat-label">Total Impressions</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">${formatNumber(totalClicks)}</div>
                <div class="stat-label">Total Clicks</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">NPR ${formatNumber(totalSpent)}</div>
                <div class="stat-label">Total Spent</div>
            </div>
        </div>
        
        <div style="margin-bottom: 24px;">
            <button class="ad-action-btn primary" onclick="createAd()">
                <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="margin-right: 8px;">
                    <line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>
                </svg>
                Create New Campaign
            </button>
        </div>
        
        <div class="ad-grid">
            ${ads.map(ad => renderAdCard(ad)).join('')}
        </div>
    `;
}

function renderAdCard(ad) {
    return `
        <div class="ad-card">
            <div class="ad-preview">
                📢
                <span class="ad-status ${ad.status || 'inactive'}">${(ad.status || 'inactive').charAt(0).toUpperCase() + (ad.status || 'inactive').slice(1)}</span>
            </div>
            <div class="ad-info">
                <h3 class="ad-title">${ad.title || 'Untitled Campaign'}</h3>
                <p class="ad-description">${ad.description || ''}</p>
                <div class="ad-metrics">
                    <div class="ad-metric">
                        <div class="ad-metric-value">${formatNumber(ad.impressions || 0)}</div>
                        <div class="ad-metric-label">Impressions</div>
                    </div>
                    <div class="ad-metric">
                        <div class="ad-metric-value">${formatNumber(ad.clicks || 0)}</div>
                        <div class="ad-metric-label">Clicks</div>
                    </div>
                    <div class="ad-metric">
                        <div class="ad-metric-value">${ad.ctr || 0}%</div>
                        <div class="ad-metric-label">CTR</div>
                    </div>
                </div>
                <div class="ad-footer">
                    <div>
                        <div class="ad-budget">NPR ${formatNumber(ad.spent || 0)} / ${formatNumber(ad.budget || 0)}</div>
                        <div class="ad-dates">${ad.startDate || ad.start_date || ''} - ${ad.endDate || ad.end_date || ''}</div>
                    </div>
                    <div class="ad-actions">
                        <button class="ad-action-btn secondary" onclick="editAd(${ad.id})">Edit</button>
                        <button class="ad-action-btn ${ad.status === 'active' ? 'secondary' : 'primary'}" onclick="toggleAd(${ad.id})">
                            ${ad.status === 'active' ? 'Pause' : 'Activate'}
                        </button>
                    </div>
                </div>
            </div>
        </div>
    `;
}

function createAd() {
    Toast.show('Opening ad creation wizard...', 'info');
}

function editAd(id) {
    Toast.show(`Editing ad #${id}`, 'info');
}

async function toggleAd(id) {
    const ad = ads.find(a => a.id === id);
    if (!ad) return;

    const newStatus = ad.status === 'active' ? 'paused' : 'active';
    try {
        const response = await API.ads.update(id, { status: newStatus });
        if (response.success) {
            ad.status = newStatus;
            render();
            Toast.show(`Ad ${newStatus}`, 'success');
        }
    } catch (error) {
        console.error('Failed to update ad status:', error);
        Toast.show('Failed to update ad status', 'error');
    }
}

function formatNumber(num) {
    if (num >= 1000000) return (num / 1000000).toFixed(1) + 'M';
    if (num >= 1000) return (num / 1000).toFixed(1) + 'K';
    return num.toString();
}

// Make functions available globally
window.createAd = createAd;
window.editAd = editAd;
window.toggleAd = toggleAd;
