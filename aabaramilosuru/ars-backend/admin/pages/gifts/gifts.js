/* ========================================
   Gifts Page - JavaScript
   ======================================== */

let gifts = [];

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
        const response = await API.gifts.getAll();
        if (response.success) {
            // API returns { data: { gifts: [...], total, page } } or { data: [...] }
            const gData = response.data;
            gifts = gData?.gifts || (Array.isArray(gData) ? gData : []);
        } else {
            gifts = [];
            Toast.show('Failed to load gifts', 'error');
        }
        render();
    } catch (error) {
        console.error('Failed to load gifts data:', error);
        gifts = [];
        render();
        Toast.show('Failed to load gifts data from server', 'error');
    }
}

function showLoading() {
    const container = document.getElementById('contentContainer');
    if (!container) return;
    container.innerHTML = `
        <div class="loading-state">
            <div class="spinner"></div>
            <p>Loading gifts...</p>
        </div>`;
}

function render() {
    const container = document.getElementById('contentContainer');
    if (!container) return;

    if (gifts.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
                    <polyline points="20 12 20 22 4 22 4 12"/>
                    <rect x="2" y="7" width="20" height="5"/>
                    <line x1="12" y1="22" x2="12" y2="7"/>
                    <path d="M12 7H7.5a2.5 2.5 0 0 1 0-5C11 2 12 7 12 7z"/>
                    <path d="M12 7h4.5a2.5 2.5 0 0 0 0-5C13 2 12 7 12 7z"/>
                </svg>
                <p>No gifts found</p>
                <button class="btn btn-primary" onclick="createGift()">Add First Gift</button>
            </div>`;
        return;
    }

    const totalGifts = gifts.reduce((sum, g) => sum + (g.sent || 0), 0);
    const totalValue = gifts.reduce((sum, g) => sum + ((g.sent || 0) * (g.price || 0)), 0);

    container.innerHTML = `
        <div class="gift-stats">
            <div class="stat-card">
                <div class="stat-value">${gifts.length}</div>
                <div class="stat-label">Total Gift Types</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">${formatNumber(totalGifts)}</div>
                <div class="stat-label">Total Gifts Sent</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">NPR ${formatNumber(totalValue)}</div>
                <div class="stat-label">Total Gift Value</div>
            </div>
        </div>
        
        <div class="section-header" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: var(--space-4);">
            <h3 class="section-title" style="margin-bottom: 0;">Available Gifts</h3>
            <button class="btn btn-primary btn-sm" onclick="createGift()">+ Add Gift</button>
        </div>
        <div class="gift-grid">
            ${gifts.map(g => renderGiftCard(g)).join('')}
        </div>
    `;
}

function renderGiftCard(gift) {
    return `
        <div class="gift-card">
            <div class="gift-icon">${gift.icon || '🎁'}</div>
            <div class="gift-name">${gift.name || 'Gift'}</div>
            <div class="gift-price">${gift.price || 0} Coins</div>
            <div class="gift-sent">${formatNumber(gift.sent || 0)} sent</div>
            <div class="gift-actions">
                <button class="gift-action-btn primary" onclick="event.stopPropagation(); editGift(${gift.id})">Edit</button>
                <button class="gift-action-btn secondary" onclick="event.stopPropagation(); deleteGift(${gift.id})">Delete</button>
            </div>
        </div>
    `;
}

function createGift() {
    showGiftFormModal(null);
}

function editGift(id) {
    const gift = gifts.find(g => g.id === id);
    if (!gift) return;
    showGiftFormModal(gift);
}

function showGiftFormModal(gift) {
    const isEdit = !!gift;
    const title = isEdit ? 'Edit Gift' : 'Add New Gift';

    // Create a custom form modal
    let formModal = document.getElementById('giftFormModal');
    if (formModal) {
        formModal.remove();
    }

    formModal = document.createElement('div');
    formModal.id = 'giftFormModal';
    formModal.className = 'modal-overlay';
    formModal.innerHTML = `
        <div class="modal" style="max-width: 450px;">
            <div class="modal-header">
                <h3 class="modal-title">${title}</h3>
                <button class="modal-close" onclick="Modal.close('giftFormModal')">
                    <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
                    </svg>
                </button>
            </div>
            <div class="modal-body">
                <div class="form-group" style="margin-bottom: var(--space-4);">
                    <label class="form-label">Gift Name</label>
                    <input type="text" id="giftFormName" class="form-input" placeholder="e.g. Rose, Heart, Diamond" value="${isEdit ? (gift.name || '') : ''}">
                </div>
                <div class="form-group" style="margin-bottom: var(--space-4);">
                    <label class="form-label">Icon (emoji)</label>
                    <input type="text" id="giftFormIcon" class="form-input" placeholder="e.g. 🌹, ❤️, 💎" value="${isEdit ? (gift.icon || '') : ''}">
                </div>
                <div class="form-group" style="margin-bottom: var(--space-4);">
                    <label class="form-label">Price (Coins)</label>
                    <input type="number" id="giftFormPrice" class="form-input" placeholder="e.g. 100" min="0" value="${isEdit ? (gift.price || 0) : ''}">
                </div>
            </div>
            <div class="modal-footer">
                <button class="btn btn-secondary" onclick="Modal.close('giftFormModal')">Cancel</button>
                <button class="btn btn-primary" id="giftFormSaveBtn">${isEdit ? 'Save Changes' : 'Create Gift'}</button>
            </div>
        </div>
    `;
    document.body.appendChild(formModal);

    Modal.open('giftFormModal');

    // Focus name input
    setTimeout(() => document.getElementById('giftFormName')?.focus(), 100);

    // Save handler
    document.getElementById('giftFormSaveBtn').addEventListener('click', async () => {
        const name = document.getElementById('giftFormName').value.trim();
        const icon = document.getElementById('giftFormIcon').value.trim();
        const price = parseInt(document.getElementById('giftFormPrice').value) || 0;

        if (!name) {
            Toast.show('Gift name is required', 'warning');
            return;
        }

        if (price <= 0) {
            Toast.show('Price must be greater than 0', 'warning');
            return;
        }

        const saveBtn = document.getElementById('giftFormSaveBtn');
        saveBtn.disabled = true;
        saveBtn.textContent = isEdit ? 'Saving...' : 'Creating...';

        try {
            const data = { name, icon: icon || '🎁', price };

            if (isEdit) {
                const response = await API.gifts.update(gift.id, data);
                if (response.success) {
                    // Update local data
                    const index = gifts.findIndex(g => g.id === gift.id);
                    if (index !== -1) {
                        gifts[index] = { ...gifts[index], ...data };
                    }
                    Toast.show('Gift updated successfully', 'success');
                } else {
                    Toast.show(response.message || 'Failed to update gift', 'error');
                }
            } else {
                const response = await API.gifts.create(data);
                if (response.success) {
                    // Add to local data
                    const newGift = response.data || { id: Date.now(), ...data, sent: 0 };
                    gifts.push(newGift);
                    Toast.show('Gift created successfully', 'success');
                } else {
                    Toast.show(response.message || 'Failed to create gift', 'error');
                }
            }

            Modal.close('giftFormModal');
            render();
        } catch (error) {
            console.error(`Failed to ${isEdit ? 'update' : 'create'} gift:`, error);
            Toast.show(`Failed to ${isEdit ? 'update' : 'create'} gift`, 'error');
            saveBtn.disabled = false;
            saveBtn.textContent = isEdit ? 'Save Changes' : 'Create Gift';
        }
    });
}

function deleteGift(id) {
    const gift = gifts.find(g => g.id === id);
    if (!gift) return;

    Modal.confirm({
        title: 'Delete Gift',
        message: `Are you sure you want to delete "${gift.name}"?`,
        confirmText: 'Delete',
        type: 'danger',
        onConfirm: async () => {
            try {
                const response = await API.gifts.delete(id);
                if (response.success) {
                    gifts = gifts.filter(g => g.id !== id);
                    render();
                    Toast.show('Gift deleted successfully', 'success');
                } else {
                    Toast.show(response.message || 'Failed to delete gift', 'error');
                }
            } catch (error) {
                console.error('Failed to delete gift:', error);
                Toast.show('Failed to delete gift', 'error');
            }
        }
    });
}

function formatNumber(num) {
    if (num >= 1000000) return (num / 1000000).toFixed(1) + 'M';
    if (num >= 1000) return (num / 1000).toFixed(1) + 'K';
    return num.toString();
}

// Make functions available globally
window.editGift = editGift;
window.deleteGift = deleteGift;
window.createGift = createGift;
