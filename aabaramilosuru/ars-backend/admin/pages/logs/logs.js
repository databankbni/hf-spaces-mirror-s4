/* ========================================
   Logs Page - JavaScript
   ======================================== */

let logs = [];
let currentPage = 1;
let totalPages = 1;
let logsPerPage = 10;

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
        const response = await API.logs.getAll({
            page: currentPage,
            limit: logsPerPage
        });
        if (response.success) {
            // API returns { data: { logs: [...], total, page, total_pages } }
            const respData = response.data;
            logs = respData?.logs || (Array.isArray(respData) ? respData : []);
            totalPages = respData?.total_pages || response.pagination?.totalPages || Math.ceil((respData?.total || logs.length) / logsPerPage) || 1;
        }
        render();
    } catch (error) {
        console.error('Failed to load logs:', error);
        logs = [];
        render();
        Toast.show('Failed to load logs from server', 'error');
    }
}

function showLoading() {
    const container = document.getElementById('contentContainer');
    if (!container) return;
    container.innerHTML = `
        <div class="loading-state">
            <div class="spinner"></div>
            <p>Loading logs...</p>
        </div>`;
}

function render() {
    const container = document.getElementById('contentContainer');
    if (!container) return;

    if (logs.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <p>No logs found</p>
            </div>`;
        return;
    }

    container.innerHTML = `
        <div class="log-filters">
            <input type="text" class="search-input" placeholder="Search logs...">
            <select class="filter-select">
                <option value="all">All Actions</option>
                <option value="create">Create</option>
                <option value="update">Update</option>
                <option value="delete">Delete</option>
                <option value="login">Login</option>
                <option value="logout">Logout</option>
            </select>
            <select class="filter-select">
                <option value="all">All Status</option>
                <option value="success">Success</option>
                <option value="warning">Warning</option>
                <option value="error">Error</option>
            </select>
            <select class="filter-select">
                <option value="all">All Users</option>
                <option value="super_admin">Super Admin</option>
                <option value="admin">Admin</option>
                <option value="moderator">Moderator</option>
            </select>
        </div>
        
        <div class="log-list">
            ${logs.map(log => renderLogItem(log)).join('')}
        </div>
        
        <div class="log-pagination">
            <div class="pagination-info">Page ${currentPage} of ${totalPages}</div>
            <div class="pagination-btns">
                <button class="pagination-btn" onclick="changePage(${currentPage - 1})" ${currentPage === 1 ? 'disabled' : ''}>Previous</button>
                ${renderPaginationButtons()}
                <button class="pagination-btn" onclick="changePage(${currentPage + 1})" ${currentPage === totalPages ? 'disabled' : ''}>Next</button>
            </div>
        </div>
    `;
}

function renderLogItem(log) {
    return `
        <div class="log-item">
            <div class="log-icon ${log.type || 'update'}">
                ${getIcon(log.type || 'update')}
            </div>
            <div class="log-content">
                <div class="log-action">${log.action || ''}</div>
                <div class="log-details">${log.details || ''}</div>
                <div class="log-meta">
                    <span class="log-user">
                        <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>
                        </svg>
                        ${log.user || 'Unknown'}
                    </span>
                    <span class="log-ip">
                        <svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <rect x="2" y="2" width="20" height="8" rx="2" ry="2"/><rect x="2" y="14" width="20" height="8" rx="2" ry="2"/><line x1="6" y1="6" x2="6.01" y2="6"/><line x1="6" y1="18" x2="6.01" y2="18"/>
                        </svg>
                        ${log.ip || ''}
                    </span>
                    <span>${log.timestamp || log.created_at || ''}</span>
                </div>
            </div>
            <span class="log-status ${log.status || 'success'}">${log.status || 'success'}</span>
        </div>
    `;
}

function renderPaginationButtons() {
    let buttons = '';
    for (let i = 1; i <= totalPages; i++) {
        buttons += `<button class="pagination-btn ${i === currentPage ? 'active' : ''}" onclick="changePage(${i})">${i}</button>`;
    }
    return buttons;
}

function getIcon(type) {
    const icons = {
        create: '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>',
        update: '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>',
        delete: '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>',
        login: '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4"/><polyline points="10 17 15 12 10 7"/><line x1="15" y1="12" x2="3" y2="12"/></svg>',
        logout: '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>'
    };
    return icons[type] || icons.update;
}

function changePage(page) {
    if (page >= 1 && page <= totalPages) {
        currentPage = page;
        loadData();
    }
}

// Make functions available globally
window.changePage = changePage;
