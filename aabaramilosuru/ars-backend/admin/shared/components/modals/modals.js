/* ========================================
   Modals Component Logic
   ======================================== */

const Modal = {
    // Track confirm modal handlers for cleanup
    _confirmHandler: null,
    _cancelHandler: null,

    // Open modal
    open: function(modalId) {
        const modal = document.getElementById(modalId);
        if (!modal) return;
        
        modal.classList.add('open');
        document.body.style.overflow = 'hidden';
    },
    
    // Close modal
    close: function(modalId) {
        const modal = document.getElementById(modalId);
        if (!modal) return;
        
        modal.classList.remove('open');
        document.body.style.overflow = '';
    },
    
    // Close all modals
    closeAll: function() {
        document.querySelectorAll('.modal-overlay.open').forEach(modal => {
            modal.classList.remove('open');
        });
        document.body.style.overflow = '';
    },
    
    // Show confirm dialog — no cloneNode hack, uses tracked handlers
    confirm: function(options = {}) {
        const {
            title = 'Confirm Action',
            message = 'Are you sure you want to proceed?',
            confirmText = 'Confirm',
            cancelText = 'Cancel',
            type = 'danger',
            onConfirm = () => {},
            onCancel = () => {}
        } = options;
        
        const modal = document.getElementById('confirmModal');
        const titleEl = document.getElementById('confirmTitle');
        const messageEl = document.getElementById('confirmMessage');
        const confirmBtn = document.getElementById('confirmBtn');
        const cancelBtn = modal?.querySelector('.btn-secondary');
        
        if (!modal || !confirmBtn || !cancelBtn) return;
        
        titleEl.textContent = title;
        messageEl.textContent = message;
        confirmBtn.textContent = confirmText;
        cancelBtn.textContent = cancelText;
        confirmBtn.className = `btn btn-${type}`;
        
        // Clean up previous handlers
        if (this._confirmHandler) {
            confirmBtn.removeEventListener('click', this._confirmHandler);
        }
        if (this._cancelHandler) {
            cancelBtn.removeEventListener('click', this._cancelHandler);
        }
        
        // Set new handlers
        this._confirmHandler = () => {
            onConfirm();
            this.close('confirmModal');
        };
        this._cancelHandler = () => {
            onCancel();
            this.close('confirmModal');
        };
        
        confirmBtn.addEventListener('click', this._confirmHandler);
        cancelBtn.addEventListener('click', this._cancelHandler);
        
        this.open('confirmModal');
    },
    
    // Show alert
    alert: function(options = {}) {
        const {
            title = 'Alert',
            message = '',
            type = 'info',
            buttonText = 'OK',
            onClose = () => {}
        } = options;
        
        // Create alert modal if not exists
        let alertModal = document.getElementById('alertModal');
        
        if (!alertModal) {
            alertModal = document.createElement('div');
            alertModal.id = 'alertModal';
            alertModal.className = 'modal-overlay';
            alertModal.innerHTML = `
                <div class="modal" style="max-width: 400px;">
                    <div class="modal-header">
                        <h3 class="modal-title" id="alertTitle">Alert</h3>
                        <button class="modal-close" onclick="Modal.close('alertModal')">
                            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
                            </svg>
                        </button>
                    </div>
                    <div class="modal-body">
                        <p id="alertMessage"></p>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-primary" id="alertBtn">OK</button>
                    </div>
                </div>
            `;
            document.body.appendChild(alertModal);
        }
        
        const titleEl = document.getElementById('alertTitle');
        const messageEl = document.getElementById('alertMessage');
        const btnEl = document.getElementById('alertBtn');
        
        titleEl.textContent = title;
        messageEl.textContent = message;
        btnEl.textContent = buttonText;
        
        btnEl.className = `btn btn-${type}`;
        
        btnEl.onclick = () => {
            onClose();
            this.close('alertModal');
        };
        
        this.open('alertModal');
    },
    
    // Show prompt
    prompt: function(options = {}) {
        const {
            title = 'Input',
            message = 'Please enter a value:',
            placeholder = '',
            defaultValue = '',
            confirmText = 'OK',
            cancelText = 'Cancel',
            onConfirm = () => {},
            onCancel = () => {}
        } = options;
        
        // Create prompt modal if not exists
        let promptModal = document.getElementById('promptModal');
        
        if (!promptModal) {
            promptModal = document.createElement('div');
            promptModal.id = 'promptModal';
            promptModal.className = 'modal-overlay';
            promptModal.innerHTML = `
                <div class="modal" style="max-width: 400px;">
                    <div class="modal-header">
                        <h3 class="modal-title" id="promptTitle">Input</h3>
                        <button class="modal-close" onclick="Modal.close('promptModal')">
                            <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                                <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
                            </svg>
                        </button>
                    </div>
                    <div class="modal-body">
                        <p id="promptMessage" style="margin-bottom: var(--space-4);"></p>
                        <input type="text" id="promptInput" class="form-input" placeholder="">
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" id="promptCancelBtn">Cancel</button>
                        <button class="btn btn-primary" id="promptConfirmBtn">OK</button>
                    </div>
                </div>
            `;
            document.body.appendChild(promptModal);
        }
        
        const titleEl = document.getElementById('promptTitle');
        const messageEl = document.getElementById('promptMessage');
        const inputEl = document.getElementById('promptInput');
        const confirmBtn = document.getElementById('promptConfirmBtn');
        const cancelBtn = document.getElementById('promptCancelBtn');
        
        titleEl.textContent = title;
        messageEl.textContent = message;
        inputEl.placeholder = placeholder;
        inputEl.value = defaultValue;
        confirmBtn.textContent = confirmText;
        cancelBtn.textContent = cancelText;
        
        confirmBtn.onclick = () => {
            onConfirm(inputEl.value);
            this.close('promptModal');
        };
        
        cancelBtn.onclick = () => {
            onCancel();
            this.close('promptModal');
        };
        
        inputEl.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') {
                onConfirm(inputEl.value);
                this.close('promptModal');
            }
        });
        
        this.open('promptModal');
        
        setTimeout(() => inputEl.focus(), 100);
    },
    
    // Show loading
    showLoading: function(message = 'Loading...') {
        let loadingModal = document.getElementById('loadingModal');
        
        if (!loadingModal) {
            loadingModal = document.createElement('div');
            loadingModal.id = 'loadingModal';
            loadingModal.className = 'modal-overlay';
            loadingModal.innerHTML = `
                <div style="text-align: center;">
                    <div class="spinner" style="width: 40px; height: 40px; border-width: 3px; margin: 0 auto var(--space-4);"></div>
                    <p id="loadingMessage" style="color: var(--text-secondary);">Loading...</p>
                </div>
            `;
            document.body.appendChild(loadingModal);
        }
        
        document.getElementById('loadingMessage').textContent = message;
        this.open('loadingModal');
    },
    
    // Hide loading
    hideLoading: function() {
        this.close('loadingModal');
    }
};

// Close modals on escape key
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
        Modal.closeAll();
    }
});

// Close modals on backdrop click
document.addEventListener('click', (e) => {
    if (e.target.classList.contains('modal-overlay')) {
        Modal.closeAll();
    }
});

// Export
window.Modal = Modal;