/* ========================================
   Chart - Chart Helper Functions
   Uses Chart.js library loaded globally
   ======================================== */

// Use global Chart.js - don't redefine it
const ChartHelper = {
    // Default chart options
    defaultOptions: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
            legend: {
                display: true,
                position: 'top',
                labels: {
                    color: '#94a3b8',
                    font: {
                        family: 'Inter',
                        size: 12
                    },
                    padding: 20,
                    usePointStyle: true
                }
            },
            tooltip: {
                backgroundColor: 'rgba(30, 41, 59, 0.9)',
                titleColor: '#f8fafc',
                bodyColor: '#cbd5e1',
                borderColor: 'rgba(148, 163, 184, 0.1)',
                borderWidth: 1,
                padding: 12,
                cornerRadius: 8,
                titleFont: {
                    family: 'Inter',
                    size: 14,
                    weight: 'bold'
                },
                bodyFont: {
                    family: 'Inter',
                    size: 13
                }
            }
        },
        scales: {
            x: {
                grid: {
                    color: 'rgba(148, 163, 184, 0.05)',
                    drawBorder: false
                },
                ticks: {
                    color: '#64748b',
                    font: {
                        family: 'Inter',
                        size: 11
                    }
                }
            },
            y: {
                grid: {
                    color: 'rgba(148, 163, 184, 0.05)',
                    drawBorder: false
                },
                ticks: {
                    color: '#64748b',
                    font: {
                        family: 'Inter',
                        size: 11
                    }
                }
            }
        }
    },
    
    // Chart instances storage
    instances: {},
    
    // Create line chart
    createLineChart: function(canvasId, data, options = {}) {
        const canvas = document.getElementById(canvasId);
        if (!canvas) return null;
        
        // Destroy existing chart
        if (this.instances[canvasId]) {
            this.instances[canvasId].destroy();
        }
        
        const ctx = canvas.getContext('2d');
        
        const config = {
            type: 'line',
            data: {
                labels: data.labels || [],
                datasets: data.datasets || []
            },
            options: {
                ...this.defaultOptions,
                ...options,
                plugins: {
                    ...this.defaultOptions.plugins,
                    ...options.plugins
                }
            }
        };
        
        this.instances[canvasId] = new Chart(ctx, config);
        return this.instances[canvasId];
    },
    
    // Create bar chart
    createBarChart: function(canvasId, data, options = {}) {
        const canvas = document.getElementById(canvasId);
        if (!canvas) return null;
        
        if (this.instances[canvasId]) {
            this.instances[canvasId].destroy();
        }
        
        const ctx = canvas.getContext('2d');
        
        const config = {
            type: 'bar',
            data: {
                labels: data.labels || [],
                datasets: data.datasets || []
            },
            options: {
                ...this.defaultOptions,
                ...options,
                plugins: {
                    ...this.defaultOptions.plugins,
                    ...options.plugins
                },
                scales: {
                    ...this.defaultOptions.scales,
                    ...options.scales
                }
            }
        };
        
        this.instances[canvasId] = new Chart(ctx, config);
        return this.instances[canvasId];
    },
    
    // Create doughnut chart
    createDoughnutChart: function(canvasId, data, options = {}) {
        const canvas = document.getElementById(canvasId);
        if (!canvas) return null;
        
        if (this.instances[canvasId]) {
            this.instances[canvasId].destroy();
        }
        
        const ctx = canvas.getContext('2d');
        
        const config = {
            type: 'doughnut',
            data: {
                labels: data.labels || [],
                datasets: data.datasets || []
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: '70%',
                plugins: {
                    ...this.defaultOptions.plugins,
                    ...options.plugins
                }
            }
        };
        
        this.instances[canvasId] = new Chart(ctx, config);
        return this.instances[canvasId];
    },
    
    // Create pie chart
    createPieChart: function(canvasId, data, options = {}) {
        const canvas = document.getElementById(canvasId);
        if (!canvas) return null;
        
        if (this.instances[canvasId]) {
            this.instances[canvasId].destroy();
        }
        
        const ctx = canvas.getContext('2d');
        
        const config = {
            type: 'pie',
            data: {
                labels: data.labels || [],
                datasets: data.datasets || []
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    ...this.defaultOptions.plugins,
                    ...options.plugins
                }
            }
        };
        
        this.instances[canvasId] = new Chart(ctx, config);
        return this.instances[canvasId];
    },
    
    // Create area chart (line with fill)
    createAreaChart: function(canvasId, data, options = {}) {
        const datasets = (data.datasets || []).map(ds => ({
            ...ds,
            fill: true,
            tension: 0.4
        }));
        
        return this.createLineChart(canvasId, { ...data, datasets }, options);
    },
    
    // Create stacked bar chart
    createStackedBarChart: function(canvasId, data, options = {}) {
        const canvas = document.getElementById(canvasId);
        if (!canvas) return null;
        
        if (this.instances[canvasId]) {
            this.instances[canvasId].destroy();
        }
        
        const ctx = canvas.getContext('2d');
        
        const config = {
            type: 'bar',
            data: {
                labels: data.labels || [],
                datasets: data.datasets || []
            },
            options: {
                ...this.defaultOptions,
                ...options,
                scales: {
                    x: {
                        stacked: true,
                        grid: { display: false },
                        ticks: { color: '#64748b' }
                    },
                    y: {
                        stacked: true,
                        grid: { color: 'rgba(148, 163, 184, 0.05)' },
                        ticks: { color: '#64748b' }
                    }
                }
            }
        };
        
        this.instances[canvasId] = new Chart(ctx, config);
        return this.instances[canvasId];
    },
    
    // Predefined color palettes
    colorPalettes: {
        primary: ['#6366f1', '#818cf8', '#a5b4fc', '#c7d2fe'],
        success: ['#10b981', '#34d399', '#6ee7b7', '#a7f3d0'],
        warning: ['#f59e0b', '#fbbf24', '#fcd34d', '#fef3c7'],
        error: ['#ef4444', '#f87171', '#fca5a5', '#fecaca'],
        rainbow: ['#6366f1', '#8b5cf6', '#ec4899', '#f43f5e', '#f59e0b', '#10b981', '#06b6d4', '#3b82f6']
    },
    
    // Get gradient colors
    getGradient: function(ctx, color1, color2) {
        const gradient = ctx.createLinearGradient(0, 0, 0, 400);
        gradient.addColorStop(0, color1);
        gradient.addColorStop(1, color2);
        return gradient;
    },
    
    // Update chart data
    updateData: function(canvasId, newData) {
        const chart = this.instances[canvasId];
        if (!chart) return;
        
        chart.data.labels = newData.labels;
        chart.data.datasets = newData.datasets;
        chart.update();
    },
    
    // Destroy chart
    destroy: function(canvasId) {
        if (this.instances[canvasId]) {
            this.instances[canvasId].destroy();
            delete this.instances[canvasId];
        }
    },
    
    // Destroy all charts
    destroyAll: function() {
        Object.keys(this.instances).forEach(id => this.destroy(id));
    },
    
    // Format number for display
    formatNumber: function(num) {
        if (num >= 1000000) return (num / 1000000).toFixed(1) + 'M';
        if (num >= 1000) return (num / 1000).toFixed(1) + 'K';
        return num.toString();
    },
    
    // Generate sample data for demo
    generateSampleData: function(type = 'line') {
        const labels = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul'];
        
        const datasets = {
            line: [{
                label: 'Users',
                data: [65, 78, 90, 115, 145, 160, 180],
                borderColor: '#6366f1',
                backgroundColor: 'rgba(99, 102, 241, 0.1)',
                fill: true,
                tension: 0.4
            }],
            bar: [{
                label: 'Videos',
                data: [12, 19, 15, 25, 22, 30, 28],
                backgroundColor: '#6366f1',
                borderRadius: 8
            }],
            doughnut: [{
                data: [30, 25, 20, 15, 10],
                backgroundColor: this.colorPalettes.rainbow,
                borderWidth: 0
            }]
        };
        
        return {
            labels,
            datasets: datasets[type] || datasets.line
        };
    }
};

// Export
window.ChartHelper = ChartHelper;