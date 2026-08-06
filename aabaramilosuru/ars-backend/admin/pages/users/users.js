/* ========================================
   Users Page Logic
   ======================================== */

// State
let users = [];
let filteredUsers = [];
let currentPage = 1;
let pageSize = 10;
let currentUserToBan = null;

// Initialize on DOM ready
document.addEventListener('DOMContentLoaded', function() {
    Common.initPage(async () => {
        setupEventListeners();
        await loadUsers();
    });
});

// Setup event listeners
function setupEventListeners() {
    // Search
    const searchInput = document.getElementById('userSearch');
    searchInput?.addEventListener('input', Common.debounce(handleSearch, 300));
    
    // Filters
    const statusFilter = document.getElementById('statusFilter');
    const roleFilter = document.getElementById('roleFilter');
    
    statusFilter?.addEventListener('change', handleFilter);
    roleFilter?.addEventListener('change', handleFilter);
    
    // Add user button
    const addUserBtn = document.getElementById('addUserBtn');
    addUserBtn?.addEventListener('click', showAddUserModal);
    
    // Ban confirm button
    const confirmBanBtn = document.getElementById('confirmBanBtn');
    confirmBanBtn?.addEventListener('click', handleBanConfirm);

    // Edit user save button
    document.getElementById('saveEditUserBtn')?.addEventListener('click', handleEditUserSave);
}

// Load users
async function loadUsers() {
    try {
        const response = await API.users.getAll();
        
        if (response.success) {
            let allUsers = response.data?.users || response.data || [];
            users = allUsers.filter(u => u.role !== 'super_admin' && u.role !== 'admin');
        } else {
            users = [];
            Toast.show('Failed to load users', 'error');
        }
        
        filteredUsers = [...users];
        renderUsers();
        renderPagination();
        
    } catch (error) {
        console.error('Failed to load users:', error);
        users = [];
        filteredUsers = [...users];
        renderUsers();
        renderPagination();
        Toast.show('Failed to load users from server', 'error');
    }
}

// Handle search
function handleSearch(e) {
    const query = e.target.value.toLowerCase();
    
    filteredUsers = users.filter(user => 
        user.name.toLowerCase().includes(query) ||
        user.email.toLowerCase().includes(query)
    );
    
    currentPage = 1;
    renderUsers();
    renderPagination();
}

// Handle filter
function handleFilter() {
    const statusFilter = document.getElementById('statusFilter').value;
    const roleFilter = document.getElementById('roleFilter').value;
    
    filteredUsers = users.filter(user => {
        const statusMatch = statusFilter === 'all' || user.status === statusFilter;
        const roleMatch = roleFilter === 'all' || user.role === roleFilter;
        return statusMatch && roleMatch;
    });
    
    currentPage = 1;
    renderUsers();
    renderPagination();
}

// Render users table
function renderUsers() {
    const tbody = document.getElementById('usersTableBody');
    
    const start = (currentPage - 1) * pageSize;
    const end = start + pageSize;
    const pageUsers = filteredUsers.slice(start, end);
    
    if (pageUsers.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="8" class="table-empty">
                    <div class="empty-state">
                        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/>
                            <circle cx="9" cy="7" r="4"/>
                            <line x1="23" y1="11" x2="17" y2="11"/>
                        </svg>
                        <p>No users found</p>
                    </div>
                </td>
            </tr>
        `;
        return;
    }
    
    tbody.innerHTML = pageUsers.map((user, index) => `
        <tr style="animation-delay: ${index * 0.05}s">
            <td>
                <div class="user-cell">
                    <div class="user-avatar">
                        ${(user.avatar || user.avatar_small_url || user.avatar_medium_url || user.profile_pic) ? `<img src="${Common.escapeAttr(user.avatar || user.avatar_small_url || user.avatar_medium_url || user.profile_pic)}" alt="${Common.escapeAttr(user.name)}" style="width:100%;height:100%;object-fit:cover;border-radius:50%;">` : Common.escapeHtml(Common.getInitials(user.name))}
                        ${user.isOnline ? '<span class="online-dot"></span>' : ''}
                    </div>
                    <div class="user-info">
                        <span class="user-name">${Common.escapeHtml(user.name)}</span>
                        <span class="user-email">@${Common.escapeHtml(user.username)}</span>
                    </div>
                </div>
            </td>
            <td>${Common.escapeHtml(user.email)}</td>
            <td><span class="role-badge ${Common.escapeAttr(user.role)}">${Common.escapeHtml(user.role)}</span></td>
            <td>${Common.escapeHtml(Common.formatNumber(user.followers))}</td>
            <td>${Common.escapeHtml(Common.formatNumber(user.videos))}</td>
            <td>${Common.escapeHtml(Common.formatDate(user.joined, 'short'))}</td>
            <td><span class="status-badge ${Common.escapeAttr(user.status)}">${Common.escapeHtml(user.status)}</span></td>
            <td>
                <div class="action-buttons">
                    <button class="action-btn view" title="View" onclick="viewUser('${Common.escapeAttr(user.id)}')">
                        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/>
                            <circle cx="12" cy="12" r="3"/>
                        </svg>
                    </button>
                    <button class="action-btn edit" title="Edit" onclick="editUser('${Common.escapeAttr(user.id)}')">
                        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/>
                            <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/>
                        </svg>
                    </button>
                    <button class="action-btn delete" title="Delete permanently" onclick="deleteUser('${Common.escapeAttr(user.id)}')">
                        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14H6L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4h6v2"/>
                        </svg>
                    </button>
                    ${user.status === 'banned' ? `
                        <button class="action-btn unban" title="Unban" onclick="unbanUser('${Common.escapeAttr(user.id)}')">
                            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/>
                                <polyline points="22 4 12 14.01 9 11.01"/>
                            </svg>
                        </button>
                    ` : `
                        <button class="action-btn ban" title="Ban" onclick="banUser('${user.id}')">
                            <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                <circle cx="12" cy="12" r="10"/>
                                <line x1="4.93" y1="4.93" x2="19.07" y2="19.07"/>
                            </svg>
                        </button>
                    `}
                </div>
            </td>
        </tr>
    `).join('');
}

// Render pagination
function renderPagination() {
    const totalPages = Math.ceil(filteredUsers.length / pageSize);
    
    // Update info
    const infoEl = document.getElementById('paginationInfo');
    const start = (currentPage - 1) * pageSize + 1;
    const end = Math.min(currentPage * pageSize, filteredUsers.length);
    infoEl.innerHTML = `Showing <span>${start}</span> to <span>${end}</span> of <span>${filteredUsers.length}</span> entries`;
    
    // Update controls
    const controlsEl = document.getElementById('paginationControls');
    
    if (totalPages <= 1) {
        controlsEl.innerHTML = '';
        return;
    }
    
    let html = `
        <button class="pagination-btn" onclick="goToPage(${currentPage - 1})" ${currentPage === 1 ? 'disabled' : ''}>Previous</button>
        <div class="page-numbers">
    `;
    
    for (let i = 1; i <= totalPages; i++) {
        if (i === 1 || i === totalPages || (i >= currentPage - 2 && i <= currentPage + 2)) {
            html += `<button class="page-number ${i === currentPage ? 'active' : ''}" onclick="goToPage(${i})">${i}</button>`;
        } else if (i === currentPage - 3 || i === currentPage + 3) {
            html += `<span class="page-ellipsis">...</span>`;
        }
    }
    
    html += `
        </div>
        <button class="pagination-btn" onclick="goToPage(${currentPage + 1})" ${currentPage === totalPages ? 'disabled' : ''}>Next</button>
    `;
    
    controlsEl.innerHTML = html;
}

// Go to page
function goToPage(page) {
    currentPage = page;
    renderUsers();
    renderPagination();
}

// View user
function viewUser(id) {
    const user = users.find(u => u.id === id);
    if (!user) return;

    // Populate view modal
    document.getElementById('viewUserAvatar').textContent = Common.getInitials(user.name);
    document.getElementById('viewUserName').textContent = user.name;
    document.getElementById('viewUserUsername').textContent = '@' + user.username;
    document.getElementById('viewUserEmail').textContent = user.email;
    document.getElementById('viewUserRole').textContent = user.role;
    document.getElementById('viewUserStatus').textContent = user.status;
    document.getElementById('viewUserStatus').className = 'status-badge ' + user.status;
    document.getElementById('viewUserFollowers').textContent = Common.formatNumber(user.followers);
    document.getElementById('viewUserVideos').textContent = Common.formatNumber(user.videos);
    document.getElementById('viewUserJoined').textContent = Common.formatDate(user.joined, 'short');

    Modal.open('viewUserModal');
}

// Edit user
function editUser(id) {
    const user = users.find(u => u.id === id);
    if (!user) return;

    document.getElementById('editUserId').value = user.id;
    document.getElementById('editUserName').value = user.name || user.display_name || '';
    document.getElementById('editUserEmail').value = user.email || '';
    document.getElementById('editUserRole').value = user.role || 'user';
    document.getElementById('editUserStatus').value = user.status || 'active';

    // Add username field if it exists in the form
    const usernameField = document.getElementById('editUserUsername');
    if (usernameField) {
        usernameField.value = user.username || '';
    }

    Modal.open('editUserModal');
}

// Ban user
function banUser(id) {
    currentUserToBan = id;
    document.getElementById('banReason').value = '';
    Modal.open('banModal');
}

// Handle ban confirm
async function handleBanConfirm() {
    const reason = document.getElementById('banReason').value.trim();
    
    if (!reason) {
        Toast.show('Please enter a reason for ban', 'warning');
        return;
    }
    
    try {
        const response = await API.users.ban(currentUserToBan, reason);
        
        if (response.success) {
            Toast.show('User banned successfully', 'success');
            
            // Update local data
            const userIndex = users.findIndex(u => u.id === currentUserToBan);
            if (userIndex !== -1) {
                users[userIndex].status = 'banned';
            }
            
            handleFilter();
        } else {
            Toast.show(response.message || 'Failed to ban user', 'error');
        }
        
        Modal.close('banModal');
        
    } catch (error) {
        Toast.show('Failed to ban user', 'error');
    }
}

// Unban user
async function unbanUser(id) {
    try {
        const response = await API.users.unban(id);
        
        if (response.success) {
            Toast.show('User unbanned successfully', 'success');
            
            // Update local data
            const userIndex = users.findIndex(u => u.id === id);
            if (userIndex !== -1) {
                users[userIndex].status = 'active';
            }
            
            handleFilter();
        } else {
            Toast.show(response.message || 'Failed to unban user', 'error');
        }
        
    } catch (error) {
        Toast.show('Failed to unban user', 'error');
    }
}

// Handle edit user save
async function handleEditUserSave() {
    const id = document.getElementById('editUserId').value;
    const name = document.getElementById('editUserName').value.trim();
    const email = document.getElementById('editUserEmail').value.trim();
    const role = document.getElementById('editUserRole').value;
    const status = document.getElementById('editUserStatus').value;
    const usernameField = document.getElementById('editUserUsername');
    const username = usernameField ? usernameField.value.trim() : null;

    if (!name || !email) {
        Toast.show('Name and email are required', 'warning');
        return;
    }

    const btn = document.getElementById('saveEditUserBtn');
    btn.disabled = true;
    btn.textContent = 'Saving...';

    try {
        const updateData = { display_name: name, email, role, status };
        if (username) updateData.username = username;
        
        const response = await API.users.update(id, updateData);
        if (response && response.success) {
            Toast.show('User updated successfully', 'success');
            // Update local data
            const userIndex = users.findIndex(u => u.id === id);
            if (userIndex !== -1) {
                users[userIndex] = { ...users[userIndex], name, email, role, status };
                if (username) users[userIndex].username = username;
            }
        } else {
            Toast.show(response?.message || 'Failed to update user', 'error');
        }
    } catch (error) {
        console.error('Failed to update user:', error);
        Toast.show('Failed to update user', 'error');
    }

    Modal.close('editUserModal');
    handleFilter();
    btn.disabled = false;
    btn.textContent = 'Save Changes';
}

// Delete user permanently (including R2 storage files)
function deleteUser(id) {
    const user = users.find(u => u.id === id);
    if (!user) return;

    Modal.confirm({
        title: 'Delete User Permanently',
        message: `Are you sure you want to permanently delete "${user.name || user.username}"?\n\nThis will delete:\n• User account\n• All uploaded videos\n• All avatars and profile pictures\n• All files from R2 storage\n\nThis action CANNOT be undone.`,
        confirmText: 'Delete Forever',
        type: 'danger',
        onConfirm: async () => {
            try {
                const response = await API.users.delete(id);
                if (response && response.success) {
                    Toast.show('User and all data deleted permanently', 'success');
                    // Remove from local data
                    users = users.filter(u => u.id !== id);
                    filteredUsers = filteredUsers.filter(u => u.id !== id);
                    renderUsers();
                    renderPagination();
                } else {
                    Toast.show(response?.message || 'Failed to delete user', 'error');
                }
            } catch (error) {
                console.error('Failed to delete user:', error);
                Toast.show('Failed to delete user', 'error');
            }
        }
    });
}

// ── Add User Modal ───────────────────────────────────────────────────

function showAddUserModal() {
    // Create add user form modal
    const overlay = document.createElement('div');
    overlay.className = 'modal-overlay';
    overlay.id = 'addUserModal';
    overlay.innerHTML = `
        <div class="modal" style="max-width: 480px;">
            <div class="modal-header">
                <h3 class="modal-title">Add New User</h3>
                <button class="modal-close" onclick="Modal.close('addUserModal')">&times;</button>
            </div>
            <div class="modal-body">
                <div class="form-group">
                    <label class="form-label">Full Name</label>
                    <input type="text" id="newUserName" class="form-input" placeholder="Enter full name" autocomplete="off" data-validate="required">
                </div>
                <div class="form-group">
                    <label class="form-label">Username</label>
                    <input type="text" id="newUserUsername" class="form-input" placeholder="Enter username" autocomplete="off" data-validate="required">
                </div>
                <div class="form-group">
                    <label class="form-label">Email</label>
                    <input type="email" id="newUserEmail" class="form-input" placeholder="Enter email" autocomplete="off" data-validate="required|email">
                </div>
                <div class="form-group">
                    <label class="form-label">Password</label>
                    <input type="password" id="newUserPassword" class="form-input" placeholder="Enter password (min 8 characters)" autocomplete="new-password" data-validate="required|min:8">
                </div>
                <div class="form-group">
                    <label class="form-label">Role</label>
                    <select id="newUserRole" class="form-input">
                        <option value="user">User</option>
                        <option value="creator">Creator</option>
                        <option value="moderator">Moderator</option>
                        <option value="admin">Admin</option>
                    </select>
                </div>
            </div>
            <div class="modal-footer">
                <button class="btn btn-secondary" onclick="Modal.close('addUserModal')">Cancel</button>
                <button class="btn btn-primary" id="saveNewUserBtn">Create User</button>
            </div>
        </div>
    `;
    document.body.appendChild(overlay);
    Modal.open('addUserModal');

    document.getElementById('saveNewUserBtn').addEventListener('click', handleAddUser);
}

async function handleAddUser() {
    const name = document.getElementById('newUserName').value.trim();
    const username = document.getElementById('newUserUsername').value.trim();
    const email = document.getElementById('newUserEmail').value.trim();
    const password = document.getElementById('newUserPassword').value;
    const role = document.getElementById('newUserRole').value;

    if (!name || !username || !email || !password) {
        Toast.show('All fields are required', 'warning');
        return;
    }

    if (password.length < 8) {
        Toast.show('Password must be at least 8 characters', 'warning');
        return;
    }

    const btn = document.getElementById('saveNewUserBtn');
    btn.disabled = true;
    btn.textContent = 'Creating...';

    try {
        const response = await API.users.create({
            name,
            username,
            email,
            password,
            role
        });
        if (response && response.success) {
            Toast.show('User created successfully', 'success');
            Modal.close('addUserModal');
            await loadUsers();
        } else {
            Toast.show(response?.message || 'Failed to create user', 'error');
            btn.disabled = false;
            btn.textContent = 'Create User';
        }
    } catch (error) {
        console.error('Failed to create user:', error);
        Toast.show('Failed to create user. Check API connection.', 'error');
        btn.disabled = false;
        btn.textContent = 'Create User';
    }
}

// Demo data removed - using real API data only