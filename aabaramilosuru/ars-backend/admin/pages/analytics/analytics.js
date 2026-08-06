/* ========================================
   Analytics Page - JavaScript
   ======================================== */

// Store chart instances
let analyticsCharts = {};

const Analytics = {
    currentPeriod: 'daily',
    data: null,
    
    init: async function() {
        await this.loadData();
    },
    
    loadData: async function() {
        try {
            const response = await API.analytics.get(this.currentPeriod);
            if (response && response.success) {
                this.data = response.data;
            } else {
                this.data = { metrics: {}, charts: {} };
                Toast.show('Failed to load analytics', 'error');
            }
        } catch (error) {
            console.error('Failed to load analytics:', error);
            this.data = { metrics: {}, charts: {} };
            Toast.show('Failed to load analytics from server', 'error');
        }
        this.render();
    },
    
    render: function() {
        const container = document.getElementById('contentContainer');
        if (!container) return;
        
        const d = this.data || { metrics: {}, charts: {} };
        
        container.innerHTML = `
            <div class="period-selector" style="margin-bottom: var(--space-6);">
                <button class="period-btn ${this.currentPeriod === 'daily' ? 'active' : ''}" onclick="Analytics.setPeriod('daily')">Daily</button>
                <button class="period-btn ${this.currentPeriod === 'weekly' ? 'active' : ''}" onclick="Analytics.setPeriod('weekly')">Weekly</button>
                <button class="period-btn ${this.currentPeriod === 'monthly' ? 'active' : ''}" onclick="Analytics.setPeriod('monthly')">Monthly</button>
                <button class="period-btn ${this.currentPeriod === 'yearly' ? 'active' : ''}" onclick="Analytics.setPeriod('yearly')">Yearly</button>
            </div>
            
            <div class="stats-grid">
                <div class="stat-card stagger-item" style="animation-delay: 0s">
                    <div class="stat-card-header">
                        <div class="stat-icon" style="background: var(--primary-light);">
                            <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>
                        </div>
                        <span class="stat-trend ${d.metrics.users.trend > 0 ? 'up' : 'down'}">${d.metrics.users.trend > 0 ? '↑' : '↓'} ${Math.abs(d.metrics.users.trend)}%</span>
                    </div>
                    <div class="stat-value">${Common.formatNumber(d.metrics.users.value)}</div>
                    <div class="stat-label">Total Users</div>
                </div>
                
                <div class="stat-card stagger-item" style="animation-delay: 0.1s">
                    <div class="stat-card-header">
                        <div class="stat-icon" style="background: var(--success-light);">
                            <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="12" y1="1" x2="12" y2="23"/><path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/></svg>
                        </div>
                        <span class="stat-trend ${d.metrics.revenue.trend > 0 ? 'up' : 'down'}">${d.metrics.revenue.trend > 0 ? '↑' : '↓'} ${Math.abs(d.metrics.revenue.trend)}%</span>
                    </div>
                    <div class="stat-value">NPR ${Common.formatNumber(d.metrics.revenue.value)}</div>
                    <div class="stat-label">Total Revenue</div>
                </div>
                
                <div class="stat-card stagger-item" style="animation-delay: 0.2s">
                    <div class="stat-card-header">
                        <div class="stat-icon" style="background: var(--info-light);">
                            <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>
                        </div>
                        <span class="stat-trend ${d.metrics.views.trend > 0 ? 'up' : 'down'}">${d.metrics.views.trend > 0 ? '↑' : '↓'} ${Math.abs(d.metrics.views.trend)}%</span>
                    </div>
                    <div class="stat-value">${Common.formatNumber(d.metrics.views.value)}</div>
                    <div class="stat-label">Total Views</div>
                </div>
                
                <div class="stat-card stagger-item" style="animation-delay: 0.3s">
                    <div class="stat-card-header">
                        <div class="stat-icon" style="background: var(--warning-light);">
                            <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"/></svg>
                        </div>
                        <span class="stat-trend ${d.metrics.engagement.trend > 0 ? 'up' : 'down'}">${d.metrics.engagement.trend > 0 ? '↑' : '↓'} ${Math.abs(d.metrics.engagement.trend)}%</span>
                    </div>
                    <div class="stat-value">${d.metrics.engagement.value}%</div>
                    <div class="stat-label">Engagement Rate</div>
                </div>
            </div>
            
            <div class="charts-grid">
                <div class="chart-card">
                    <div class="chart-header">
                        <h3 class="chart-title">User Growth</h3>
                    </div>
                    <div class="chart-container">
                        <canvas id="userGrowthChart"></canvas>
                    </div>
                </div>
                
                <div class="chart-card">
                    <div class="chart-header">
                        <h3 class="chart-title">Top Creators</h3>
                    </div>
                    <div class="top-list">
                        ${d.topCreators.map((c, i) => `
                            <div class="top-item">
                                <div class="top-rank ${i === 0 ? 'gold' : i === 1 ? 'silver' : i === 2 ? 'bronze' : ''}">${i + 1}</div>
                                <div class="top-info">
                                    <div class="top-name">${c.name}</div>
                                    <div class="top-value">${Common.formatNumber(c.followers)} followers</div>
                                </div>
                            </div>
                        `).join('')}
                    </div>
                </div>
            </div>
            
            <div class="charts-grid">
                <div class="chart-card">
                    <div class="chart-header">
                        <h3 class="chart-title">Revenue Breakdown</h3>
                    </div>
                    <div class="chart-container">
                        <canvas id="revenueChart"></canvas>
                    </div>
                </div>
                
                <div class="chart-card">
                    <div class="chart-header">
                        <h3 class="chart-title">Content Performance</h3>
                    </div>
                    <div class="top-list">
                        ${d.topContent.map((c, i) => `
                            <div class="top-item">
                                <div class="top-rank ${i === 0 ? 'gold' : i === 1 ? 'silver' : i === 2 ? 'bronze' : ''}">${i + 1}</div>
                                <div class="top-info">
                                    <div class="top-name">${c.title}</div>
                                    <div class="top-value">${Common.formatNumber(c.views)} views</div>
                                </div>
                            </div>
                        `).join('')}
                    </div>
                </div>
            </div>
        `;
        
        // Initialize charts after render
        setTimeout(() => this.initCharts(d.charts), 100);
    },
    
    initCharts: function(chartData) {
        // Destroy existing charts
        Object.values(analyticsCharts).forEach(c => { try { c.destroy(); } catch(e) {} });
        analyticsCharts = {};
        
        chartData = chartData || { userGrowth: { labels: [], data: [] }, videoUploads: { labels: [], data: [] } };
        
        // User Growth Chart
        const userCtx = document.getElementById('userGrowthChart');
        if (userCtx && typeof Chart !== 'undefined') {
            analyticsCharts.userGrowth = new Chart(userCtx, {
                type: 'line',
                data: {
                    labels: chartData.userGrowth.labels,
                    datasets: chartData.userGrowth.datasets
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { display: false } },
                    scales: {
                        x: { grid: { color: 'rgba(148, 163, 184, 0.05)' }, ticks: { color: '#64748b' } },
                        y: { grid: { color: 'rgba(148, 163, 184, 0.05)' }, ticks: { color: '#64748b' } }
                    }
                }
            });
        }
        
        // Revenue Chart
        const revenueCtx = document.getElementById('revenueChart');
        if (revenueCtx && typeof Chart !== 'undefined') {
            analyticsCharts.revenue = new Chart(revenueCtx, {
                type: 'doughnut',
                data: {
                    labels: chartData.revenue.labels,
                    datasets: chartData.revenue.datasets
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    cutout: '65%',
                    plugins: {
                        legend: { position: 'right', labels: { color: '#94a3b8', padding: 15 } }
                    }
                }
            });
        }
    },
    
    setPeriod: function(period) {
        this.currentPeriod = period;
        this.loadData();
    }
    // Demo data removed - using real API data only
};

document.addEventListener('DOMContentLoaded', function() {
    Common.initPage(async () => {
        await Analytics.init();
    });
});

// Make Analytics globally accessible
window.Analytics = Analytics;