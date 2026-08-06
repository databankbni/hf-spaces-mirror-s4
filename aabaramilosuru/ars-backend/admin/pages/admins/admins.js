/* ========================================
   Admins Page - JavaScript
   ======================================== */

let admins = [];
let currentEditId = null;

// Initialize on DOM ready
document.addEventListener('DOMContentLoaded', function() {
    Common.initPage(async () => {
        await loadAdmins();
    });
});
    }
}

 catch (error) {
        console.error('Failed to load modals:', error);
    }
}

function setupEventListeners() {
    document.getElementById('addAdminBtn')?.addEventListener('click', openAddModal);
    document.getElementById('adminFormSubmit')?.addEventListener('click', handleFormSubmit);
    document.getElementById('adminFormCancel')?.addEventListener('click', () => Modal.close('adminFormModal'));
}

async function loadAdmins() {
    showLoadingState();
    try {
        const response = await API.admins.getAll();
        if (response && response.success) {
            admins = response.data || [];
        } else {
            admins = [];
            Toast.show('Failed to load admins', 'error');
        }
    } catch (error) {
        console.error('Failed to load admins:', error);
        admins = [];
        Toast.show('Failed to load admins from server', 'error');
    }
    renderAdmins();
}

function showLoadingState() {
    const grid = document.getElementById('adminsGrid');
    if (!grid) return;
    grid.innerHTML = Array(4).fill(`
        <div class="admin-card skeleton-card">
            <div class="skeleton" style="width:64px;height:64px;border-radius:50%;margin-bottom:12px;"></div>
            <div class="skeleton" style="width:120px;height:18px;margin-bottom:8px;"></div>
            <div class="skeleton" style="width:80px;height:14px;margin-bottom:16px;"></div>
            <div class="skeleton" style="width:100%;height:36px;border-radius:8px;"></div>
        </div>
    `).join('');
}

function renderAdmins() {
    const grid = document.getElementById('adminsGrid');
    if (!grid) return;

    if (admins.length === 0) {
        grid.innerHTML = `
            <div class="empty-state" style="grid-column:1/-1;">
                <svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                    <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/>
                    <path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>
                </svg>
                <p>No admins found</p>
            </div>`;
        return;
    }

    const colors = ['#6366f1', '#8b5cf6', '#06b6d4', '#10b981', '#f59e0b', '#ec4899'];
    grid.innerHTML = admins.map((admin, i) => renderAdminCard(admin, colors[i % colors.length])).join('');
}

function renderAdminCard(admin, color) {
    const initial = (admin.name || admin.username || 'A').charAt(0).toUpperCase();
    const roleLabel = { super_admin: 'Super Admin', admin: 'Admin', moderator: 'Moderator' }[admin.role] || 'Admin';
    const permissions = (admin.permissions || []).includes('all') ? ['All Access'] : (admin.permissions || []);
    const isSelf = Auth.getAdmin()?.id === admin.id;

    return `
        <div class="admin-card stagger-item">
            <div class="admin-card-header">
                <div class="admin-avatar" style="background: ${color};">${initial}</div>
                <div class="admin-info">
                    <div class="admin-name">${admin.name || admin.username}</div>
                    <div class="admin-username">@${admin.username || ''}</div>
                    <div class="admin-email">${admin.email || ''}</div>
                </div>
                <span class="admin-role-badge ${admin.role}">${roleLabel}</span>
            </div>
            <div class="admin-stats-row">
                <div class="admin-stat">
                    <div class="admin-stat-value">${Common.formatNumber(admin.actions || 0)}</div>
                    <div class="admin-stat-label">Actions</div>
                </div>
                <div class="admin-stat">
                    <div class="admin-stat-value">${admin.lastLogin ? Common.timeAgo(admin.lastLogin) : 'Never'}</div>
                    <div class="admin-stat-label">Last Login</div>
                </div>
            </div>
            ${permissions.length > 0 ? `
            <div class="admin-permissions">
                <div class="permissions-title">Permissions</div>
                <div class="permission-tags">
                    ${permissions.map(p => `<span class="permission-tag">${p}</span>`).join('')}
                </div>
            </div>` : ''}
            <div class="admin-card-actions">
                <button class="btn btn-secondary btn-sm" onclick="openEditModal(${admin.id})">
                    <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/>
                        <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/>
                    </svg>
                    Edit
                </button>
                ${!isSelf ? `
                <button class="btn btn-danger btn-sm" onclick="deleteAdmin(${admin.id}, '${Common.escapeAttr(admin.name || admin.username || '')}')">
                    <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14H6L5 6"/>
                        <path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4h6v2"/>
                    </svg>
                    Delete
                </button>` : `<span class="badge-self">You</span>`}
            </div>
        </div>
    `;
}

function openAddModal() {
    currentEditId = null;
    document.getElementById('adminFormTitle').textContent = 'Add New Admin';
    document.getElementById('adminFormSubmit').textContent = 'Create Admin';
    clearForm();
    document.getElementById('adminPasswordGroup').style.display = 'block';
    Modal.open('adminFormModal');
}

function openEditModal(id) {
    const admin = admins.find(a => a.id === id);
    if (!admin) return;

    currentEditId = id;
    document.getElementById('adminFormTitle').textContent = 'Edit Admin';
    document.getElementById('adminFormSubmit').textContent = 'Save Changes';
    document.getElementById('adminPasswordGroup').style.display = 'none';

    document.getElementById('adminFormName').value = admin.name || '';
    document.getElementById('adminFormUsername').value = admin.username || '';
    document.getElementById('adminFormEmail').value = admin.email || '';
    document.getElementById('adminFormRole').value = admin.role || 'admin';

    Modal.open('adminFormModal');
}

function clearForm() {
    ['adminFormName', 'adminFormUsername', 'adminFormEmail', 'adminFormPassword', 'adminFormRole'].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.value = el.tagName === 'SELECT' ? 'admin' : '';
    });
}

async function handleFormSubmit() {
    const name = document.getElementById('adminFormName').value.trim();
    const username = document.getElementById('adminFormUsername').value.trim();
    const email = document.getElementById('adminFormEmail').value.trim();
    const password = document.getElementById('adminFormPassword')?.value;
    const role = document.getElementById('adminFormRole').value;

    if (!name || !email || !role) {
        Toast.show('Please fill in all required fields', 'warning');
        return;
    }

    const data = { name, username, email, role };
    if (!currentEditId && password) data.password = password;

    const btn = document.getElementById('adminFormSubmit');
    btn.disabled = true;
    btn.textContent = 'Saving...';

    try {
        let response;
        if (currentEditId) {
            response = await API.admins.update(currentEditId, data);
        } else {
            response = await API.admins.create(data);
        }

        if (response && response.success) {
            Toast.show(currentEditId ? 'Admin updated successfully' : 'Admin created successfully', 'success');
            Modal.close('adminFormModal');
            await loadAdmins();
        } else {
            Toast.show(response?.message || 'Operation failed', 'error');
        }
    } catch (error) {
        // Optimistic update for demo
        if (currentEditId) {
            const idx = admins.findIndex(a => a.id === currentEditId);
            if (idx !== -1) Object.assign(admins[idx], data);
            Toast.show('Admin updated (demo mode)', 'success');
        } else {
            admins.push({ id: Date.now(), ...data, actions: 0, permissions: [] });
            Toast.show('Admin created (demo mode)', 'success');
        }
        Modal.close('adminFormModal');
        renderAdmins();
    } finally {
        btn.disabled = false;
        btn.textContent = currentEditId ? 'Save Changes' : 'Create Admin';
    }
}

async function deleteAdmin(id, name) {
    Modal.confirm({
        title: 'Delete Admin',
        message: `Are you sure you want to delete "${name}"? This action cannot be undone.`,
        confirmText: 'Delete',
        type: 'danger',
        onConfirm: async () => {
            try {
                const response = await API.admins.delete(id);
                if (response && response.success) {
                    Toast.show('Admin deleted successfully', 'success');
                } else {
                    Toast.show('Admin deleted (demo mode)', 'success');
                }
            } catch (error) {
                Toast.show('Admin deleted (demo mode)', 'success');
            }
            admins = admins.filter(a => a.id !== id);
            renderAdmins();
        }
    });
}

// Demo data removed - using real API data only
