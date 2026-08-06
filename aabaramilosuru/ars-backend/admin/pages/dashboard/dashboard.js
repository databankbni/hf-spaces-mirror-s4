/* ========================================
   Dashboard Page Logic
   ======================================== */

// Initialize on DOM ready
document.addEventListener('DOMContentLoaded', function() {
    Common.initPage(async () => {
        setupPeriodSelector();
        await loadDashboardData('daily');
    });
});

// Setup period selector
function setupPeriodSelector() {
    const periodBtns = document.querySelectorAll('.period-btn');
    
    periodBtns.forEach(btn => {
        btn.addEventListener('click', function() {
            const period = this.dataset.period;
            const selector = document.querySelector('.period-selector');
            
            // Update active state
            periodBtns.forEach(b => b.classList.remove('active'));
            this.classList.add('active');
            
            // Update data attribute for CSS
            selector.setAttribute('data-active', period);
            
            // Reload data
            loadDashboardData(period);
        });
    });
}

// Load dashboard data
async function loadDashboardData(period = 'daily') {
    try {
        // Always show fresh data — no cache on dashboard
        document.getElementById('statsGrid').innerHTML = getLoadingStats();

        // Destroy existing charts before re-rendering
        destroyCharts();

        // Fetch data from dashboard endpoint with period parameter
        let response = null;
        let rawData = null;
        
        try {
            response = await API.dashboard.get(period);
            if (response && response.success && response.data) {
                rawData = response.data;
            }
        } catch (e) {
                // Dashboard API failed, trying analytics fallback
            try {
                response = await API.analytics.get(period);
                if (response && response.success && response.data) {
                    rawData = response.data;
                }
            } catch (e2) {
                    // Analytics API also failed
            }
        }

        if (rawData) {
            // Render fresh data
            destroyCharts();
            renderFromRawData(rawData);
        } else {
            renderStats([]);
            renderCharts({ userGrowth: { labels: [], data: [] }, videoUploads: { labels: [], data: [] } });
            renderRecentUsers([]);
            renderTopVideos([]);
            renderPendingReports([]);
            Toast.show('Failed to load dashboard data', 'error');
        }

    } catch (error) {
        console.error('Failed to load dashboard data:', error);
        destroyCharts();
        renderStats([]);
        renderCharts({ userGrowth: { labels: [], data: [] }, videoUploads: { labels: [], data: [] } });
        renderRecentUsers([]);
        renderTopVideos([]);
        renderPendingReports([]);
        Toast.show('Failed to load dashboard data', 'error');
    }
}

// Render dashboard from raw API data
function renderFromRawData(rawData) {
    const stats = transformStats(rawData.stats || {});
    const charts = transformCharts(rawData.chart_data || rawData.charts || {});
    const recentUsers = transformRecentUsers(rawData.recent_users || rawData.recentUsers || []);
    const topVideos = transformTopVideos(rawData.top_videos || rawData.topVideos || []);
    const pendingReports = rawData.pending_reports_list || rawData.pending_reports || rawData.pendingReports || [];

    renderStats(stats);
    renderCharts(charts);
    renderRecentUsers(recentUsers);
    renderTopVideos(topVideos);
    renderPendingReports(pendingReports);
}

// Transform raw stats object to stat card array
function transformStats(stats) {
    if (Array.isArray(stats)) return stats;
    
    const statCards = [];
    
    if (stats.total_users !== undefined) {
        statCards.push({
            icon: 'users',
            iconSvg: '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
            value: stats.total_users,
            label: 'Total Users',
            trend: stats.new_today ? { direction: 'up', value: `+${stats.new_today} today` } : null
        });
    }
    
    if (stats.total_videos !== undefined) {
        statCards.push({
            icon: 'videos',
            iconSvg: '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="23 7 16 12 23 17 23 7"/><rect x="1" y="5" width="15" height="14" rx="2" ry="2"/></svg>',
            value: stats.total_videos,
            label: 'Total Videos'
        });
    }
    
    if (stats.active_today !== undefined) {
        statCards.push({
            icon: 'active',
            iconSvg: '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>',
            value: stats.active_today,
            label: 'Active Today'
        });
    }
    
    if (stats.new_today !== undefined) {
        statCards.push({
            icon: 'new',
            iconSvg: '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="8.5" cy="7" r="4"/><line x1="20" y1="8" x2="20" y2="14"/><line x1="23" y1="11" x2="17" y2="11"/></svg>',
            value: stats.new_today,
            label: 'New Today'
        });
    }
    
    if (stats.pending_reports !== undefined) {
        statCards.push({
            icon: 'reports',
            iconSvg: '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>',
            value: stats.pending_reports,
            label: 'Pending Reports'
        });
    }
    
    return statCards;
}

// Transform chart data from API format to frontend format
function transformCharts(chartData) {
    const result = {
        userGrowth: { labels: [], data: [] },
        videoUploads: { labels: [], data: [] }
    };
    
    if (chartData.user_growth || chartData.userGrowth) {
        const ug = chartData.user_growth || chartData.userGrowth;
        result.userGrowth.labels = (ug.labels || []).map(l => {
            // Format date labels to shorter format
            try {
                const d = new Date(l);
                return d.toLocaleDateString('en', { month: 'short', day: 'numeric' });
            } catch (e) { return l; }
        });
        result.userGrowth.data = ug.data || [];
    }
    
    if (chartData.video_uploads || chartData.videoUploads) {
        const vu = chartData.video_uploads || chartData.videoUploads;
        result.videoUploads.labels = (vu.labels || []).map(l => {
            try {
                const d = new Date(l);
                return d.toLocaleDateString('en', { month: 'short', day: 'numeric' });
            } catch (e) { return l; }
        });
        result.videoUploads.data = vu.data || [];
    }
    
    return result;
}

// Transform recent users from API format
function transformRecentUsers(users) {
    return users.map(user => ({
        name: user.display_name || user.username || user.name || 'Unknown',
        joined: user.created_at || user.joined || '',
        status: user.is_banned ? 'banned' : (user.is_verified ? 'active' : 'inactive')
    }));
}

// Transform top videos from API format
function transformTopVideos(videos) {
    return videos.map(video => ({
        title: video.title || video.description || 'Untitled',
        views: video.views_count || video.views || 0,
        likes: video.likes_count || video.likes || 0,
        thumbnail: video.thumbnail_url || video.thumbnail || ''
    }));
}

// Track chart instances to destroy before re-render
const chartInstances = {};

function destroyCharts() {
    Object.values(chartInstances).forEach(chart => {
        try { chart.destroy(); } catch (e) {}
    });
    Object.keys(chartInstances).forEach(k => delete chartInstances[k]);
}

// Render stats
function renderStats(stats) {
    const container = document.getElementById('statsGrid');
    
    const statsHTML = stats.map((stat, index) => `
        <div class="stat-card stagger-item" style="animation-delay: ${index * 0.1}s">
            <div class="stat-card-header">
                <div class="stat-icon ${stat.icon}">
                    ${stat.iconSvg}
                </div>
                ${stat.trend ? `
                    <div class="stat-trend ${stat.trend.direction}">
                        <span>${stat.trend.direction === 'up' ? '▲' : '▼'}</span>
                        ${stat.trend.value}
                    </div>
                ` : ''}
            </div>
            <div class="stat-value">${Common.formatNumber(stat.value)}</div>
            <div class="stat-label">${stat.label}</div>
        </div>
    `).join('');
    
    container.innerHTML = statsHTML;
}

// Render charts
function renderCharts(charts) {
    // User Growth Chart
    const userGrowthCtx = document.getElementById('userGrowthChart').getContext('2d');
    chartInstances['userGrowth'] = new Chart(userGrowthCtx, {
        type: 'line',
        data: {
            labels: charts.userGrowth.labels,
            datasets: [{
                label: 'Users',
                data: charts.userGrowth.data,
                borderColor: '#6366f1',
                backgroundColor: 'rgba(99, 102, 241, 0.1)',
                fill: true,
                tension: 0.4,
                pointRadius: 4,
                pointHoverRadius: 6
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false }
            },
            scales: {
                x: {
                    grid: { color: 'rgba(148, 163, 184, 0.05)' },
                    ticks: { color: '#64748b' }
                },
                y: {
                    grid: { color: 'rgba(148, 163, 184, 0.05)' },
                    ticks: { color: '#64748b' }
                }
            }
        }
    });
    
    // Video Uploads Chart
    const videoUploadsCtx = document.getElementById('videoUploadsChart').getContext('2d');
    chartInstances['videoUploads'] = new Chart(videoUploadsCtx, {
        type: 'bar',
        data: {
            labels: charts.videoUploads.labels,
            datasets: [{
                label: 'Videos',
                data: charts.videoUploads.data,
                backgroundColor: '#8b5cf6',
                borderRadius: 8
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false }
            },
            scales: {
                x: {
                    grid: { display: false },
                    ticks: { color: '#64748b' }
                },
                y: {
                    grid: { color: 'rgba(148, 163, 184, 0.05)' },
                    ticks: { color: '#64748b' }
                }
            }
        }
    });
}

// Render recent users
function renderRecentUsers(users) {
    const tbody = document.getElementById('recentUsersTable');
    
    const html = users.map(user => `
        <tr>
            <td>
                <div class="table-user">
                    <div class="table-user-avatar">${Common.escapeHtml(Common.getInitials(user.name))}</div>
                    <span class="table-user-name">${Common.escapeHtml(user.name)}</span>
                </div>
            </td>
            <td>${Common.escapeHtml(Common.formatDate(user.joined, 'short'))}</td>
            <td>
                <span class="status-badge ${Common.escapeAttr(user.status)}">${Common.escapeHtml(user.status)}</span>
            </td>
        </tr>
    `).join('');
    
    tbody.innerHTML = html || '<tr><td colspan="3" class="table-empty">No recent users</td></tr>';
}

// Render top videos
function renderTopVideos(videos) {
    const tbody = document.getElementById('topVideosTable');
    
    const html = videos.map(video => `
        <tr>
            <td>
                <div class="table-user">
                    <div class="table-user-avatar" style="border-radius: 6px; overflow: hidden; ${video.thumbnail ? 'padding: 0; background: #000;' : 'background: var(--gradient-secondary);'}">
                        ${video.thumbnail ? `<img src="${Common.escapeAttr(video.thumbnail)}" alt="" style="width:100%;height:100%;object-fit:cover;">` : '🎬'}
                    </div>
                    <span class="table-user-name">${Common.escapeHtml(Common.truncate(video.title, 30))}</span>
                </div>
            </td>
            <td>${Common.escapeHtml(Common.formatNumber(video.views))}</td>
            <td>${Common.escapeHtml(Common.formatNumber(video.likes))}</td>
        </tr>
    `).join('');
    
    tbody.innerHTML = html || '<tr><td colspan="3" class="table-empty">No videos</td></tr>';
}

// Render pending reports
function renderPendingReports(reports) {
    const tbody = document.getElementById('pendingReportsTable');
    
    const html = reports.map(report => `
        <tr>
            <td>${Common.escapeHtml(report.type)}</td>
            <td>${Common.escapeHtml(Common.truncate(report.reason, 25))}</td>
            <td>${Common.escapeHtml(Common.timeAgo(report.date))}</td>
        </tr>
    `).join('');
    
    tbody.innerHTML = html || '<tr><td colspan="3" class="table-empty">No pending reports</td></tr>';
}

// Loading state
function getLoadingStats() {
    return Array(6).fill(`
        <div class="stat-card">
            <div class="stat-card-header">
                <div class="skeleton" style="width: 48px; height: 48px; border-radius: 12px;"></div>
            </div>
            <div class="skeleton" style="width: 60px; height: 36px; margin-bottom: 8px;"></div>
            <div class="skeleton" style="width: 100px; height: 16px;"></div>
        </div>
    `).join('');
}

// Demo data functions removed - using real API data only