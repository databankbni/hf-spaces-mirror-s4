/* ========================================
   Security Page - JavaScript
   ======================================== */

let failedLogins = [];
let blockedIPs = [];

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
        const [failedRes, blockedRes] = await Promise.allSettled([
            API.security.getFailedLogins(),
            API.security.getBlockedIPs()
        ]);

        if (failedRes.status === 'fulfilled' && failedRes.value?.success) {
            // API returns { data: { logins: [...], total, page } }
            const fData = failedRes.value.data;
            failedLogins = fData?.logins || (Array.isArray(fData) ? fData : []);
        }
        if (blockedRes.status === 'fulfilled' && blockedRes.value?.success) {
            // API returns { data: { ips: [...] } } or { data: [...] }
            const bData = blockedRes.value.data;
            blockedIPs = bData?.ips || bData?.blocked_ips || (Array.isArray(bData) ? bData : []);
        }
        render();
    } catch (error) {
        console.error('Failed to load security data:', error);
        failedLogins = [];
        blockedIPs = [];
        render();
        Toast.show('Failed to load security data from server', 'error');
    }
}

function showLoading() {
    const container = document.getElementById('contentContainer');
    if (!container) return;
    container.innerHTML = `
        <div class="loading-state">
            <div class="spinner"></div>
            <p>Loading security data...</p>
        </div>`;
}

function render() {
    const container = document.getElementById('contentContainer');
    if (!container) return;

    container.innerHTML = `
        <div class="security-grid">
            <div class="security-card">
                <div class="card-header">
                    <h3 class="card-title">Failed Login Attempts</h3>
                    <div class="card-icon alert">
                        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>
                        </svg>
                    </div>
                </div>
                <div class="threat-list">
                    ${failedLogins.length > 0 
                        ? failedLogins.map(t => renderThreat(t)).join('')
                        : '<p style="color: var(--text-muted); padding: 16px;">No failed login attempts</p>'
                    }
                </div>
            </div>
            
            <div class="security-card">
                <div class="card-header">
                    <h3 class="card-title">Blocked IPs</h3>
                    <div class="card-icon shield">
                        <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
                        </svg>
                    </div>
                </div>
                <div class="session-list">
                    ${blockedIPs.length > 0 
                        ? blockedIPs.map(ip => renderBlockedIP(ip)).join('')
                        : '<p style="color: var(--text-muted); padding: 16px;">No blocked IPs</p>'
                    }
                </div>
                <div style="margin-top: 16px; padding: 0 16px 16px;">
                    <button class="admin-action-btn primary" style="width: 100%;" onclick="blockNewIP()">
                        Block IP Address
                    </button>
                </div>
            </div>
        </div>
    `;
}

function renderThreat(threat) {
    return `
        <div class="threat-item ${threat.severity === 'warning' ? 'warning' : ''}">
            <div class="threat-icon">
                <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/>
                </svg>
            </div>
            <div class="threat-info">
                <div class="threat-title">${threat.title || threat.email || 'Failed login'}</div>
                <div class="threat-time">${threat.ip || ''} • ${threat.time || threat.created_at || ''}</div>
            </div>
            <button class="threat-action" onclick="blockIP('${threat.ip || ''}')">Block</button>
        </div>
    `;
}

function renderBlockedIP(item) {
    const ip = typeof item === 'string' ? item : (item.ip || '');
    const blockedAt = typeof item === 'object' ? (item.blocked_at || item.created_at || '') : '';
    return `
        <div class="session-item">
            <div class="session-icon">
                <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <circle cx="12" cy="12" r="10"/><line x1="4.93" y1="4.93" x2="19.07" y2="19.07"/>
                </svg>
            </div>
            <div class="session-info">
                <div class="session-device">${ip}</div>
                <div class="session-details">${blockedAt ? 'Blocked: ' + blockedAt : ''}</div>
            </div>
            <button class="threat-action" onclick="unblockIP('${ip}')">Unblock</button>
        </div>
    `;
}

async function blockIP(ip) {
    if (!ip) return;
    try {
        const response = await API.security.blockIP(ip);
        if (response.success) {
            Toast.show(`IP ${ip} blocked`, 'success');
            await loadData();
        }
    } catch (error) {
        console.error('Failed to block IP:', error);
        Toast.show('Failed to block IP', 'error');
    }
}

async function unblockIP(ip) {
    if (!ip) return;
    try {
        const response = await API.security.unblockIP(ip);
        if (response.success) {
            Toast.show(`IP ${ip} unblocked`, 'success');
            await loadData();
        }
    } catch (error) {
        console.error('Failed to unblock IP:', error);
        Toast.show('Failed to unblock IP', 'error');
    }
}

function blockNewIP() {
    const ip = prompt('Enter IP address to block:');
    if (ip && ip.trim()) {
        blockIP(ip.trim());
    }
}

// Make functions available globally
window.blockIP = blockIP;
window.unblockIP = unblockIP;
window.blockNewIP = blockNewIP;
