/**
 * ARS Nepal Admin Panel - Settings Module
 * Complete platform configuration with toggles, sliders, banned words, and app version
 * Fully connected to backend API and database
 */

const Settings = {
    currentSettings: {},
    bannedWords: [],
    hasUnsavedChanges: false,
    
    init: async function() {
        this.showSettingsSkeleton();
        await this.loadSettings();
        this.initSliders();
        this.initBannedWords();
        this.initMaintenanceToggle();
        this.initSaveButton();
        this.initAppVersion();
    },
    
    /**
     * Show skeleton loaders
     */
    showSettingsSkeleton: function() {
        const toggles = document.querySelectorAll('.toggle-switch');
        toggles.forEach(t => t.classList.add('skeleton'));
    },
    
    /**
     * Load settings from API
     */
    loadSettings: async function() {
        try {
            const response = await API.settings.getSettings();
            this.currentSettings = response.data.settings || {};
            this.bannedWords = response.data.banned_words || [];
            
            this.applySettingsToUI(this.currentSettings);
            this.renderBannedWords();
            
        } catch (error) {
            console.error('Error loading settings:', error);
            Toast.show('Failed to load settings', 'error');
        }
    },
    
    /**
     * Apply settings to UI
     */
    applySettingsToUI: function(settings) {
        // Feature toggles
        this.setToggle('registrationOpen', settings.registrationOpen);
        this.setToggle('videoUpload', settings.videoUploadEnabled);
        this.setToggle('commentsEnabled', settings.commentsEnabled);
        this.setToggle('liveStreaming', settings.liveStreamingEnabled);
        this.setToggle('autoApproval', settings.autoApproval);
        this.setToggle('emailVerification', settings.emailVerificationRequired);
        this.setToggle('maintenanceMode', settings.maintenanceMode);
        
        // Video sliders
        this.setSlider('maxVideoLength', settings.maxVideoLength || 180, 's');
        this.setSlider('maxFileSize', settings.maxFileSize || 100, 'MB');
        this.setSlider('minAge', settings.minAge || 13, ' years');
        
        // Show maintenance banner if enabled
        if (settings.maintenanceMode) {
            this.showMaintenanceBanner();
        }
    },
    
    /**
     * Set toggle state
     */
    setToggle: function(id, value) {
        const toggle = document.getElementById(id);
        if (toggle) {
            toggle.checked = value === true || value === 'true' || value === 1;
            toggle.classList.remove('skeleton');
        }
    },
    
    /**
     * Set slider value and display
     */
    setSlider: function(id, value, unit = '') {
        const slider = document.getElementById(id);
        const display = document.getElementById(id + 'Display');
        
        if (slider && value) {
            slider.value = value;
            slider.classList.remove('skeleton');
        }
        
        if (display) {
            display.textContent = (value || 0) + unit;
        }
    },
    
    /**
     * Initialize sliders
     */
    initSliders: function() {
        ['maxVideoLength', 'maxFileSize', 'minAge'].forEach(id => {
            const slider = document.getElementById(id);
            const display = document.getElementById(id + 'Display');
            
            if (slider && display) {
                slider.addEventListener('input', () => {
                    let unit = '';
                    if (id === 'maxVideoLength') unit = 's';
                    else if (id === 'maxFileSize') unit = 'MB';
                    else if (id === 'minAge') unit = ' years';
                    
                    display.textContent = slider.value + unit;
                    this.hasUnsavedChanges = true;
                });
            }
        });
        
        // Toggle change detection
        document.querySelectorAll('.toggle-switch').forEach(toggle => {
            toggle.addEventListener('change', () => {
                this.hasUnsavedChanges = true;
            });
        });
    },
    
    /**
     * Initialize banned words
     */
    initBannedWords: function() {
        const input = document.getElementById('bannedWordInput');
        const addBtn = document.getElementById('addWordBtn');
        
        if (addBtn) {
            addBtn.addEventListener('click', () => this.addBannedWord());
        }
        
        if (input) {
            input.addEventListener('keypress', (e) => {
                if (e.key === 'Enter') this.addBannedWord();
            });
        }
    },
    
    /**
     * Add banned word
     */
    addBannedWord: async function() {
        const input = document.getElementById('bannedWordInput');
        const word = input.value.trim().toLowerCase();
        
        if (!word) return;
        
        if (this.bannedWords.some(w => (w.word || w) === word)) {
            Toast.show('Word already exists', 'warning');
            return;
        }
        
        try {
            await API.settings.addBannedWord(word);
            this.bannedWords.push({ word });
            this.renderBannedWords();
            input.value = '';
            this.hasUnsavedChanges = true;
            Toast.show('Banned word added', 'success');
        } catch (error) {
            Toast.show(error.message || 'Failed to add word', 'error');
        }
    },
    
    /**
     * Remove banned word
     */
    removeBannedWord: async function(word) {
        if (!confirm(`Remove "${word}" from banned words?`)) return;
        
        try {
            // Find the word in the list
            const wordObj = this.bannedWords.find(w => (w.word || w) === word);
            if (wordObj && wordObj.id) {
                await API.settings.deleteBannedWord(wordObj.id);
            }
            
            this.bannedWords = this.bannedWords.filter(w => (w.word || w) !== word);
            this.renderBannedWords();
            this.hasUnsavedChanges = true;
            Toast.show('Banned word removed', 'success');
        } catch (error) {
            Toast.show(error.message || 'Failed to remove word', 'error');
        }
    },
    
    /**
     * Render banned words as chips
     */
    renderBannedWords: function() {
        const container = document.getElementById('bannedWordsContainer');
        if (!container) return;
        
        if (!this.bannedWords || this.bannedWords.length === 0) {
            container.innerHTML = '<p class="text-muted text-center py-4">No banned words added yet</p>';
            return;
        }
        
        container.innerHTML = this.bannedWords.map(w => {
            const word = w.word || w;
            return `
                <span class="chip">
                    ${word}
                    <button onclick="Settings.removeBannedWord('${word.replace(/'/g, "\\'")}')" class="chip-remove-btn">
                        <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
                        </svg>
                    </button>
                </span>
            `;
        }).join('');
    },
    
    /**
     * Initialize maintenance mode toggle
     */
    initMaintenanceToggle: function() {
        const toggle = document.getElementById('maintenanceMode');
        
        if (toggle) {
            toggle.addEventListener('change', async () => {
                if (toggle.checked) {
                    const confirmed = prompt(
                        '⚠️ MAINTENANCE MODE\n\nThis will show maintenance page to ALL users.\nType CONFIRM to proceed:'
                    );
                    
                    if (confirmed !== 'CONFIRM') {
                        toggle.checked = false;
                        Toast.show('Maintenance mode not enabled', 'warning');
                        return;
                    }
                    
                    this.showMaintenanceBanner();
                    this.hasUnsavedChanges = true;
                } else {
                    this.hideMaintenanceBanner();
                    this.hasUnsavedChanges = true;
                }
            });
        }
    },
    
    /**
     * Show maintenance banner
     */
    showMaintenanceBanner: function() {
        let banner = document.getElementById('maintenanceBanner');
        if (!banner) {
            banner = document.createElement('div');
            banner.id = 'maintenanceBanner';
            banner.className = 'maintenance-banner';
            banner.innerHTML = `
                <div class="maintenance-banner-content">
                    <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>
                        <line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>
                    </svg>
                    <span>MAINTENANCE MODE ACTIVE - Platform is currently in read-only mode</span>
                </div>
            `;
            document.body.insertBefore(banner, document.body.firstChild);
        }
        banner.style.display = 'flex';
    },
    
    /**
     * Hide maintenance banner
     */
    hideMaintenanceBanner: function() {
        const banner = document.getElementById('maintenanceBanner');
        if (banner) banner.style.display = 'none';
    },
    
    /**
     * Initialize save button
     */
    initSaveButton: function() {
        const saveBtn = document.getElementById('saveSettingsBtn');
        
        if (saveBtn) {
            saveBtn.addEventListener('click', () => this.saveSettings());
        }
    },
    
    /**
     * Save all settings
     */
    saveSettings: async function() {
        const saveBtn = document.getElementById('saveSettingsBtn');
        if (saveBtn) saveBtn.disabled = true;
        
        const settings = {
            // Feature toggles
            registrationOpen: document.getElementById('registrationOpen')?.checked,
            videoUploadEnabled: document.getElementById('videoUpload')?.checked,
            commentsEnabled: document.getElementById('commentsEnabled')?.checked,
            liveStreamingEnabled: document.getElementById('liveStreaming')?.checked,
            autoApproval: document.getElementById('autoApproval')?.checked,
            emailVerificationRequired: document.getElementById('emailVerification')?.checked,
            maintenanceMode: document.getElementById('maintenanceMode')?.checked,
            
            // Video settings
            maxVideoLength: parseInt(document.getElementById('maxVideoLength')?.value || 180),
            maxFileSize: parseInt(document.getElementById('maxFileSize')?.value || 100),
            minAge: parseInt(document.getElementById('minAge')?.value || 13),
        };
        
        try {
            await API.settings.updateSettings(settings);
            this.currentSettings = settings;
            this.hasUnsavedChanges = false;
            Toast.show('Settings saved successfully', 'success');
        } catch (error) {
            Toast.show(error.message || 'Failed to save settings', 'error');
        } finally {
            if (saveBtn) saveBtn.disabled = false;
        }
    },
    
    /**
     * Initialize app version section
     */
    initAppVersion: async function() {
        await this.loadAppVersion();
        
        const saveBtn = document.getElementById('saveVersionBtn');
        if (saveBtn) {
            saveBtn.addEventListener('click', () => this.saveAppVersion());
        }
    },
    
    /**
     * Load app version
     */
    loadAppVersion: async function() {
        try {
            const response = await API.settings.getAppVersion();
            const version = response.data;
            
            if (version) {
                const androidVer = document.getElementById('androidVersion');
                const iosVer = document.getElementById('iosVersion');
                const androidMin = document.getElementById('androidMinVersion');
                const iosMin = document.getElementById('iosMinVersion');
                const forceUpdate = document.getElementById('forceUpdate');
                const updateMsg = document.getElementById('updateMessage');
                
                if (androidVer) androidVer.textContent = version.android_version || '1.0.0';
                if (iosVer) iosVer.textContent = version.ios_version || '1.0.0';
                if (androidMin) androidMin.value = version.android_min_version || '1.0.0';
                if (iosMin) iosMin.value = version.ios_min_version || '1.0.0';
                if (forceUpdate) forceUpdate.checked = version.force_update || false;
                if (updateMsg) updateMsg.value = version.update_message || '';
            }
        } catch (error) {
            console.error('Error loading app version:', error);
        }
    },
    
    /**
     * Save app version
     */
    saveAppVersion: async function() {
        const saveBtn = document.getElementById('saveVersionBtn');
        if (saveBtn) saveBtn.disabled = true;
        
        const versionData = {
            android_version: document.getElementById('androidVersion')?.textContent || '1.0.0',
            ios_version: document.getElementById('iosVersion')?.textContent || '1.0.0',
            android_min_version: document.getElementById('androidMinVersion')?.value || '1.0.0',
            ios_min_version: document.getElementById('iosMinVersion')?.value || '1.0.0',
            force_update: document.getElementById('forceUpdate')?.checked || false,
            update_message: document.getElementById('updateMessage')?.value || ''
        };
        
        try {
            await API.settings.updateAppVersion(versionData);
            Toast.show('App version updated successfully', 'success');
        } catch (error) {
            Toast.show(error.message || 'Failed to update app version', 'error');
        } finally {
            if (saveBtn) saveBtn.disabled = false;
        }
    }
};

// Initialize when DOM is ready
document.addEventListener('DOMContentLoaded', function() {
    Common.initPage(async () => {
        Settings.init();
    });
});

// Export
window.Settings = Settings;
