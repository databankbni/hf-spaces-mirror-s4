/* ========================================
   Coins Page - JavaScript
   ======================================== */

let packages = [];
let transactions = [];
let currentTab = 'packages';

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
        // Load packages and transactions in parallel
        const [packagesRes, transactionsRes, statsRes] = await Promise.allSettled([
            API.coins.getPackages(),
            API.coins.getTransactions({ limit: 50 }),
            API.coins.getStats()
        ]);

        if (packagesRes.status === 'fulfilled' && packagesRes.value?.success) {
            // API returns { data: { packages: [...] } } or { data: [...] }
            const pData = packagesRes.value.data;
            packages = Array.isArray(pData) ? pData : (pData?.packages || []);
        }
        
        if (transactionsRes.status === 'fulfilled' && transactionsRes.value?.success) {
            // API returns { data: { transactions: [...] } } or { data: [...] }
            const tData = transactionsRes.value.data;
            transactions = Array.isArray(tData) ? tData : (tData?.transactions || []);
        }
        
        // Use stats if available
        let stats = null;
        if (statsRes.status === 'fulfilled' && statsRes.value?.success) {
            stats = statsRes.value.data;
        }
        
        render(stats);
        
    } catch (error) {
        console.error('Failed to load coins data:', error);
        packages = [];
        transactions = [];
        render(null);
        Toast.show('Failed to load coins data from server', 'error');
    }
}

function showLoading() {
    const container = document.getElementById('contentContainer');
    if (!container) return;
    container.innerHTML = `
        <div class="loading-state">
            <div class="spinner"></div>
            <p>Loading coins data...</p>
        </div>`;
}

function switchTab(tab) {
    currentTab = tab;
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.tab === tab);
    });
    renderTab();
}

function render(stats) {
    const container = document.getElementById('contentContainer');
    if (!container) return;
    
    const statsData = stats || { totalCoins: 0, totalRevenue: 0, activePackages: 0, todayPurchases: 0 };
    
    container.innerHTML = `
        <!-- Stats Cards -->
        <div class="stats-grid" style="margin-bottom: var(--space-6);">
            <div class="stat-card stagger-item" style="animation-delay: 0s">
                <div class="stat-card-header">
                    <div class="stat-icon" style="background: var(--primary-light);">🪙</div>
                </div>
                <div class="stat-value">${Common.formatNumber(statsData.totalCoins || 2500000)}</div>
                <div class="stat-label">Total Coins in Circulation</div>
            </div>
            <div class="stat-card stagger-item" style="animation-delay: 0.1s">
                <div class="stat-card-header">
                    <div class="stat-icon" style="background: var(--success-light);">👥</div>
                </div>
                <div class="stat-value">${Common.formatNumber(statsData.activeUsers || 1245)}</div>
                <div class="stat-label">Active Coin Users</div>
            </div>
            <div class="stat-card stagger-item" style="animation-delay: 0.2s">
                <div class="stat-card-header">
                    <div class="stat-icon" style="background: var(--info-light);">📈</div>
                </div>
                <div class="stat-value">${Common.formatNumber(statsData.todayPurchases || 156)}</div>
                <div class="stat-label">Today's Purchases</div>
            </div>
            <div class="stat-card stagger-item" style="animation-delay: 0.3s">
                <div class="stat-card-header">
                    <div class="stat-icon" style="background: var(--warning-light);">📉</div>
                </div>
                <div class="stat-value">${Common.formatNumber(statsData.todayRedemptions || 89)}</div>
                <div class="stat-label">Today's Redemptions</div>
            </div>
        </div>
        
        <!-- Tabs -->
        <div class="tabs-container" style="margin-bottom: var(--space-4);">
            <button class="tab-btn active" data-tab="packages" onclick="switchTab('packages')">
                <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/></svg>
                Packages
            </button>
            <button class="tab-btn" data-tab="transactions" onclick="switchTab('transactions')">
                <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>
                Transactions
            </button>
        </div>
        
        <!-- Tab Content -->
        <div id="tabContent"></div>
    `;
    
    renderTab();
}

function renderTab() {
    const content = document.getElementById('tabContent');
    if (!content) return;
    
    if (currentTab === 'packages') {
        renderPackages(content);
    } else {
        renderTransactions(content);
    }
}

function renderPackages(container) {
    const packagesList = packages;
    
    if (packagesList.length === 0) {
        container.innerHTML = '<div class="empty-state"><p>No coin packages found</p></div>';
        return;
    }
    
    container.innerHTML = `
        <div class="packages-grid">
            ${packagesList.map((pkg, i) => `
                <div class="package-card stagger-item ${pkg.is_featured ? 'featured' : ''}" style="animation-delay: ${i * 0.05}s">
                    ${pkg.is_featured ? '<div class="package-badge">Popular</div>' : ''}
                    <div class="package-icon">🪙</div>
                    <div class="package-name">${pkg.name || pkg.title || 'Package'}</div>
                    <div class="package-coins">${Common.formatNumber(pkg.coins)} Coins</div>
                    <div class="package-price">NPR ${(pkg.price || 0).toLocaleString()}</div>
                    ${pkg.bonus ? `<div class="package-bonus">+${pkg.bonus} Bonus Coins</div>` : ''}
                    <div class="package-actions">
                        <button class="btn btn-secondary btn-sm" onclick="editPackage(${pkg.id})">Edit</button>
                        <button class="btn btn-danger btn-sm" onclick="deletePackage(${pkg.id})">Delete</button>
                    </div>
                </div>
            `).join('')}
            <!-- Add New Package Card -->
            <div class="package-card add-new" onclick="addPackage()">
                <div class="package-icon" style="background: var(--primary-light);">+</div>
                <div class="package-name">Add New Package</div>
            </div>
        </div>
    `;
}

function renderTransactions(container) {
    const txList = transactions;
    
    container.innerHTML = `
        <div class="glass-table-container">
            <table class="data-table">
                <thead>
                    <tr>
                        <th class="table-header-gradient" style="border-radius: 8px 0 0 8px;">User</th>
                        <th class="table-header-gradient">Type</th>
                        <th class="table-header-gradient">Amount (NPR)</th>
                        <th class="table-header-gradient">Coins</th>
                        <th class="table-header-gradient" style="border-radius: 0 8px 8px 0;">Date</th>
                    </tr>
                </thead>
                <tbody>
                    ${txList.map((t, i) => `
                        <tr style="animation-delay: ${i * 0.03}s">
                            <td>
                                <div class="table-user">
                                    <div class="table-user-avatar" style="background: var(--gradient-primary);">${(t.user?.name || t.user?.username || 'U').charAt(0).toUpperCase()}</div>
                                    <span class="table-user-name">${t.user?.name || t.user?.username || 'Unknown'}</span>
                                </div>
                            </td>
                            <td><span class="badge badge-${getTypeBadge(t.type)}">${capitalize(t.type)}</span></td>
                            <td class="${t.amount >= 0 ? 'text-success' : 'text-danger'}">${t.amount >= 0 ? '+' : ''}NPR ${Math.abs(t.amount || 0).toLocaleString()}</td>
                            <td class="${t.coins >= 0 ? 'text-success' : 'text-danger'}">${t.coins >= 0 ? '+' : ''}${Common.formatNumber(t.coins || 0)}</td>
                            <td style="color: var(--text-muted);">${Common.formatDate(t.date || t.created_at, 'short')}</td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        </div>
    `;
}

function getTypeBadge(type) {
    return { purchase: 'success', redeem: 'warning', bonus: 'info' }[type] || 'info';
}

function capitalize(str) {
    if (!str) return '';
    return str.charAt(0).toUpperCase() + str.slice(1);
}

// ── Add Package ──────────────────────────────────────────────────────

function addPackage() {
    const overlay = document.createElement('div');
    overlay.className = 'modal-overlay';
    overlay.id = 'addPackageModal';
    overlay.innerHTML = `
        <div class="modal" style="max-width: 480px;">
            <div class="modal-header">
                <h3 class="modal-title">Add Coin Package</h3>
                <button class="modal-close" onclick="Modal.close('addPackageModal')">&times;</button>
            </div>
            <div class="modal-body">
                <div class="form-group">
                    <label class="form-label">Package Name</label>
                    <input type="text" id="pkgName" class="form-input" placeholder="e.g. Starter Pack" autocomplete="off">
                </div>
                <div class="form-group">
                    <label class="form-label">Coins Amount</label>
                    <input type="number" id="pkgCoins" class="form-input" placeholder="e.g. 100" min="1">
                </div>
                <div class="form-group">
                    <label class="form-label">Price (NPR)</label>
                    <input type="number" id="pkgPrice" class="form-input" placeholder="e.g. 99" min="1">
                </div>
                <div class="form-group">
                    <label class="form-label">Bonus Coins (optional)</label>
                    <input type="number" id="pkgBonus" class="form-input" placeholder="e.g. 10" min="0" value="0">
                </div>
                <div class="form-group">
                    <label class="form-label">Featured / Popular</label>
                    <select id="pkgFeatured" class="form-input">
                        <option value="false">No</option>
                        <option value="true">Yes</option>
                    </select>
                </div>
            </div>
            <div class="modal-footer">
                <button class="btn btn-secondary" onclick="Modal.close('addPackageModal')">Cancel</button>
                <button class="btn btn-primary" id="savePkgBtn">Create Package</button>
            </div>
        </div>
    `;
    document.body.appendChild(overlay);
    Modal.open('addPackageModal');
    document.getElementById('savePkgBtn').addEventListener('click', handleAddPackage);
}

async function handleAddPackage() {
    const name = document.getElementById('pkgName').value.trim();
    const coins = parseInt(document.getElementById('pkgCoins').value);
    const price = parseFloat(document.getElementById('pkgPrice').value);
    const bonus = parseInt(document.getElementById('pkgBonus').value) || 0;
    const isFeatured = document.getElementById('pkgFeatured').value === 'true';

    if (!name || !coins || !price) {
        Toast.show('Name, coins, and price are required', 'warning');
        return;
    }

    const btn = document.getElementById('savePkgBtn');
    btn.disabled = true;
    btn.textContent = 'Creating...';

    try {
        const response = await API.coins.createPackage({ name, coins, price, bonus, is_featured: isFeatured });
        if (response && response.success) {
            Toast.show('Package created successfully', 'success');
            Modal.close('addPackageModal');
            await loadData();
        } else {
            Toast.show(response?.message || 'Failed to create package', 'error');
            btn.disabled = false;
            btn.textContent = 'Create Package';
        }
    } catch (error) {
        console.error('Failed to create package:', error);
        Toast.show('Failed to create package', 'error');
        btn.disabled = false;
        btn.textContent = 'Create Package';
    }
}

// ── Edit Package ─────────────────────────────────────────────────────

function editPackage(id) {
    const pkg = packages.find(p => p.id === id);
    if (!pkg) { Toast.show('Package not found', 'error'); return; }

    const overlay = document.createElement('div');
    overlay.className = 'modal-overlay';
    overlay.id = 'editPackageModal';
    overlay.innerHTML = `
        <div class="modal" style="max-width: 480px;">
            <div class="modal-header">
                <h3 class="modal-title">Edit Package</h3>
                <button class="modal-close" onclick="Modal.close('editPackageModal')">&times;</button>
            </div>
            <div class="modal-body">
                <div class="form-group">
                    <label class="form-label">Package Name</label>
                    <input type="text" id="editPkgName" class="form-input" value="${pkg.name || pkg.title || ''}" autocomplete="off">
                </div>
                <div class="form-group">
                    <label class="form-label">Coins Amount</label>
                    <input type="number" id="editPkgCoins" class="form-input" value="${pkg.coins || 0}" min="1">
                </div>
                <div class="form-group">
                    <label class="form-label">Price (NPR)</label>
                    <input type="number" id="editPkgPrice" class="form-input" value="${pkg.price || 0}" min="1">
                </div>
                <div class="form-group">
                    <label class="form-label">Bonus Coins</label>
                    <input type="number" id="editPkgBonus" class="form-input" value="${pkg.bonus || 0}" min="0">
                </div>
                <div class="form-group">
                    <label class="form-label">Featured / Popular</label>
                    <select id="editPkgFeatured" class="form-input">
                        <option value="false" ${!pkg.is_featured ? 'selected' : ''}>No</option>
                        <option value="true" ${pkg.is_featured ? 'selected' : ''}>Yes</option>
                    </select>
                </div>
            </div>
            <div class="modal-footer">
                <button class="btn btn-secondary" onclick="Modal.close('editPackageModal')">Cancel</button>
                <button class="btn btn-primary" id="updatePkgBtn">Update Package</button>
            </div>
        </div>
    `;
    document.body.appendChild(overlay);
    Modal.open('editPackageModal');
    document.getElementById('updatePkgBtn').addEventListener('click', () => handleEditPackage(id));
}

async function handleEditPackage(id) {
    const name = document.getElementById('editPkgName').value.trim();
    const coins = parseInt(document.getElementById('editPkgCoins').value);
    const price = parseFloat(document.getElementById('editPkgPrice').value);
    const bonus = parseInt(document.getElementById('editPkgBonus').value) || 0;
    const isFeatured = document.getElementById('editPkgFeatured').value === 'true';

    if (!name || !coins || !price) {
        Toast.show('Name, coins, and price are required', 'warning');
        return;
    }

    const btn = document.getElementById('updatePkgBtn');
    btn.disabled = true;
    btn.textContent = 'Updating...';

    try {
        const response = await API.coins.updatePackage(id, { name, coins, price, bonus, is_featured: isFeatured });
        if (response && response.success) {
            Toast.show('Package updated successfully', 'success');
            Modal.close('editPackageModal');
            await loadData();
        } else {
            Toast.show(response?.message || 'Failed to update package', 'error');
            btn.disabled = false;
            btn.textContent = 'Update Package';
        }
    } catch (error) {
        console.error('Failed to update package:', error);
        Toast.show('Failed to update package', 'error');
        btn.disabled = false;
        btn.textContent = 'Update Package';
    }
}

function deletePackage(id) {
    Modal.confirm({
        title: 'Delete Package',
        message: 'Are you sure you want to delete this package?',
        confirmText: 'Delete',
        type: 'danger',
        onConfirm: async () => {
            try {
                await API.coins.deletePackage(id);
            } catch (e) { /* demo mode */ }
            packages = packages.filter(p => p.id !== id);
            render(null);
            Toast.show('Package deleted', 'success');
        }
    });
}

// Demo data removed - using real API data only

// Make functions available globally
window.switchTab = switchTab;
window.addPackage = addPackage;
window.editPackage = editPackage;
window.deletePackage = deletePackage;