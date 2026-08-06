/* ========================================
   Moderation Page - JavaScript
   ======================================== */

let reports = [];
let currentTab = 'all';
let currentReportId = null;

document.addEventListener('DOMContentLoaded', function() {
    Common.initPage(async () => {
        await loadReports();
    });
});
    }
}

 catch (error) {
        console.error('Failed to load modals:', error);
    }
}

function setupEventListeners() {
    document.getElementById('resolveConfirmBtn')?.addEventListener('click', handleResolveConfirm);
}

async function loadReports() {
    showSkeleton();
    try {
        const response = await API.reports.getAll({ limit: 100 });
        if (response && response.success) {
            // API returns { data: { reports: [...], total, page } }
            reports = response.data?.reports || response.data || [];
        } else {
            reports = [];
            Toast.show('Failed to load reports', 'error');
        }
    } catch (error) {
        console.error('Failed to load reports:', error);
        reports = [];
        Toast.show('Failed to load reports from server', 'error');
    }
    renderPage();
}

function showSkeleton() {
    const list = document.getElementById('reportList');
    if (!list) return;
    list.innerHTML = Array(3).fill(`
        <div class="report-card" style="padding:var(--space-5);">
            <div class="skeleton" style="height:20px;width:200px;margin-bottom:12px;"></div>
            <div class="skeleton" style="height:14px;width:100%;margin-bottom:8px;"></div>
            <div class="skeleton" style="height:14px;width:70%;"></div>
        </div>
    `).join('');
}

function switchTab(tab) {
    currentTab = tab;
    renderPage();
}

function renderPage() {
    const pending  = reports.filter(r => r.status === 'pending').length;
    const reviewed = reports.filter(r => r.status === 'reviewed').length;
    const resolved = reports.filter(r => r.status === 'resolved').length;

    // Update stat cards
    const el = id => document.getElementById(id);
    if (el('statPending'))  el('statPending').textContent  = pending;
    if (el('statReviewed')) el('statReviewed').textContent = reviewed;
    if (el('statResolved')) el('statResolved').textContent = resolved;
    if (el('statTotal'))    el('statTotal').textContent    = reports.length;

    // Update tab badges
    document.querySelectorAll('.moderation-tab').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.tab === currentTab);
    });
    const badges = { all: reports.length, pending, reviewed, resolved };
    document.querySelectorAll('.moderation-tab').forEach(btn => {
        const badge = btn.querySelector('.tab-badge');
        if (badge) badge.textContent = badges[btn.dataset.tab] ?? '';
    });

    // Render list
    const filtered = currentTab === 'all' ? reports : reports.filter(r => r.status === currentTab);
    const list = document.getElementById('reportList');
    if (!list) return;

    if (filtered.length === 0) {
        list.innerHTML = `
            <div class="empty-state">
                <svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
                    <polyline points="14 2 14 8 20 8"/>
                </svg>
                <p>No reports found</p>
            </div>`;
        return;
    }

    list.innerHTML = filtered.map((r, i) => renderReportCard(r, i)).join('');
}

function renderReportCard(report, index) {
    const typeIcons = {
        video:   '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="23 7 16 12 23 17 23 7"/><rect x="1" y="5" width="15" height="14" rx="2" ry="2"/></svg>',
        user:    '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>',
        comment: '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>'
    };
    const statusBadge = {
        pending:  'badge-warning',
        reviewed: 'badge-info',
        resolved: 'badge-success'
    }[report.status] || 'badge-warning';

    const typeColor = { video: 'var(--error)', user: 'var(--secondary)', comment: 'var(--info)' }[report.type] || 'var(--primary)';

    return `
        <div class="report-card stagger-item" style="animation-delay:${index * 0.05}s">
            <div class="report-card-header">
                <div class="report-type-info">
                    <div class="report-type-icon" style="background:${typeColor}20;color:${typeColor};">
                        ${typeIcons[report.type] || typeIcons.video}
                    </div>
                    <div>
                        <div class="report-type-label">${capitalize(report.type)} Report <span style="color:var(--text-muted);font-weight:400;">#${report.id}</span></div>
                        <div class="report-reason">${report.reason}</div>
                    </div>
                </div>
                <span class="badge ${statusBadge}">${capitalize(report.status)}</span>
            </div>

            <div class="report-card-body">
                <p class="report-description">${report.description || ''}</p>
                <div class="report-meta">
                    <span>
                        <svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>
                        Reporter: <strong>${report.reporter || 'Anonymous'}</strong>
                    </span>
                    <span>Reported: <strong>${report.reportedUser || report.content || '—'}</strong></span>
                    <span>
                        <svg xmlns="http://www.w3.org/2000/svg" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
                        ${Common.timeAgo(report.date || report.created_at)}
                    </span>
                </div>
            </div>

            <div class="report-card-actions">
                ${report.status === 'pending' ? `
                    <button class="btn btn-success btn-sm" onclick="resolveReport(${report.id}, 'approve')">
                        <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="20 6 9 17 4 12"/></svg>
                        Approve
                    </button>
                    <button class="btn btn-danger btn-sm" onclick="resolveReport(${report.id}, 'reject')">
                        <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
                        Reject
                    </button>
                ` : ''}
                <button class="btn btn-secondary btn-sm" onclick="viewReportDetails(${report.id})">
                    <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>
                    Details
                </button>
            </div>
        </div>
    `;
}

function resolveReport(id, action) {
    currentReportId = id;
    const el = document.getElementById('resolveNote');
    if (el) el.value = '';
    document.getElementById('resolveAction').value = action;
    document.getElementById('resolveModalTitle').textContent = action === 'approve' ? 'Approve Report' : 'Reject Report';
    document.getElementById('resolveConfirmBtn').className = `btn ${action === 'approve' ? 'btn-success' : 'btn-danger'}`;
    document.getElementById('resolveConfirmBtn').textContent = action === 'approve' ? 'Approve' : 'Reject';
    Modal.open('resolveModal');
}

async function handleResolveConfirm() {
    const note   = document.getElementById('resolveNote')?.value.trim() || '';
    const action = document.getElementById('resolveAction')?.value || 'approve';

    const btn = document.getElementById('resolveConfirmBtn');
    btn.disabled = true;
    btn.textContent = 'Saving...';

    try {
        const response = await API.reports.resolve(currentReportId, action, note);
        if (response && response.success) {
            Toast.show(`Report ${action === 'approve' ? 'approved' : 'rejected'} successfully`, 'success');
        } else {
            Toast.show(`Report ${action === 'approve' ? 'approved' : 'rejected'} (demo mode)`, 'success');
        }
    } catch (error) {
        Toast.show(`Report ${action === 'approve' ? 'approved' : 'rejected'} (demo mode)`, 'success');
    }

    const report = reports.find(r => r.id === currentReportId);
    if (report) report.status = 'resolved';
    Modal.close('resolveModal');
    renderPage();

    btn.disabled = false;
    btn.textContent = action === 'approve' ? 'Approve' : 'Reject';
}

function viewReportDetails(id) {
    const report = reports.find(r => r.id === id);
    if (!report) return;
    Modal.alert({
        title: `Report #${id} — ${capitalize(report.type)}`,
        message: `Reason: ${report.reason}\n\nDescription: ${report.description || '—'}\n\nReporter: ${report.reporter || 'Anonymous'}\nReported: ${report.reportedUser || report.content || '—'}\nStatus: ${capitalize(report.status)}\nDate: ${report.date || report.created_at || '—'}`,
        type: 'info'
    });
}

function capitalize(str) {
    if (!str) return '';
    return str.charAt(0).toUpperCase() + str.slice(1);
}

// Demo data removed - using real API data only
