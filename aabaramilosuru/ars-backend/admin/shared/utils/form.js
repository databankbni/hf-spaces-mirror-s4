/* ========================================
   Form - Form Helper Functions
   ======================================== */

const Form = {
    // Validate form
    validate: function(formId) {
        const form = document.getElementById(formId);
        if (!form) return false;
        
        const inputs = form.querySelectorAll('[data-validate]');
        let isValid = true;
        
        inputs.forEach(input => {
            const rules = input.dataset.validate.split('|');
            
            rules.forEach(rule => {
                if (!this.validateRule(input, rule)) {
                    isValid = false;
                }
            });
        });
        
        return isValid;
    },
    
    // Validate single rule
    validateRule: function(input, rule) {
        const value = input.value.trim();
        const rules = rule.split(':');
        const ruleName = rules[0];
        const ruleParam = rules[1];
        
        switch (ruleName) {
            case 'required':
                if (!value) {
                    this.showError(input, 'This field is required');
                    return false;
                }
                break;
                
            case 'email':
                if (value && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) {
                    this.showError(input, 'Please enter a valid email');
                    return false;
                }
                break;
                
            case 'min':
                if (value.length < parseInt(ruleParam)) {
                    this.showError(input, `Minimum ${ruleParam} characters required`);
                    return false;
                }
                break;
                
            case 'max':
                if (value.length > parseInt(ruleParam)) {
                    this.showError(input, `Maximum ${ruleParam} characters allowed`);
                    return false;
                }
                break;
                
            case 'number':
                if (value && isNaN(value)) {
                    this.showError(input, 'Please enter a valid number');
                    return false;
                }
                break;
                
            case 'minValue':
                if (value && parseFloat(value) < parseFloat(ruleParam)) {
                    this.showError(input, `Minimum value is ${ruleParam}`);
                    return false;
                }
                break;
                
            case 'maxValue':
                if (value && parseFloat(value) > parseFloat(ruleParam)) {
                    this.showError(input, `Maximum value is ${ruleParam}`);
                    return false;
                }
                break;
                
            case 'match':
                const matchInput = document.getElementById(ruleParam);
                if (value !== matchInput?.value) {
                    this.showError(input, 'Values do not match');
                    return false;
                }
                break;
                
            case 'url':
                if (value && !this.isValidUrl(value)) {
                    this.showError(input, 'Please enter a valid URL');
                    return false;
                }
                break;
        }
        
        this.clearError(input);
        return true;
    },
    
    // Show error
    showError: function(input, message) {
        input.classList.add('error');
        
        let errorEl = input.parentElement.querySelector('.field-error');
        if (!errorEl) {
            errorEl = document.createElement('div');
            errorEl.className = 'field-error';
            input.parentElement.appendChild(errorEl);
        }
        
        errorEl.textContent = message;
        errorEl.classList.add('show');
    },
    
    // Clear error
    clearError: function(input) {
        input.classList.remove('error');
        
        const errorEl = input.parentElement?.querySelector('.field-error');
        if (errorEl) {
            errorEl.textContent = '';
            errorEl.classList.remove('show');
        }
    },
    
    // Validate URL
    isValidUrl: function(string) {
        try {
            new URL(string);
            return true;
        } catch {
            return false;
        }
    },
    
    // Get form data
    getData: function(formId) {
        const form = document.getElementById(formId);
        if (!form) return {};
        
        const formData = new FormData(form);
        const data = {};
        
        for (const [key, value] of formData.entries()) {
            data[key] = value;
        }
        
        // Handle checkboxes
        form.querySelectorAll('input[type="checkbox"]').forEach(cb => {
            data[cb.name] = cb.checked;
        });
        
        return data;
    },
    
    // Set form data
    setData: function(formId, data) {
        const form = document.getElementById(formId);
        if (!form) return;
        
        Object.entries(data).forEach(([key, value]) => {
            const input = form.querySelector(`[name="${key}"]`);
            if (!input) return;
            
            if (input.type === 'checkbox') {
                input.checked = value;
            } else if (input.type === 'radio') {
                const radio = form.querySelector(`[name="${key}"][value="${value}"]`);
                if (radio) radio.checked = true;
            } else {
                input.value = value;
            }
        });
    },
    
    // Reset form
    reset: function(formId) {
        const form = document.getElementById(formId);
        if (!form) return;
        
        form.reset();
        
        // Clear all errors
        form.querySelectorAll('.error').forEach(el => {
            el.classList.remove('error');
        });
        
        form.querySelectorAll('.field-error').forEach(el => {
            el.textContent = '';
            el.classList.remove('show');
        });
    },
    
    // Create input
    createInput: function(options = {}) {
        const {
            type = 'text',
            name = '',
            placeholder = '',
            value = '',
            required = false,
            disabled = false,
            className = '',
            id = name
        } = options;
        
        const input = document.createElement('input');
        input.type = type;
        input.name = name;
        input.id = id;
        input.className = `form-input ${className}`;
        input.placeholder = placeholder;
        input.value = value;
        input.disabled = disabled;
        
        if (required) {
            input.dataset.validate = 'required';
        }
        
        return input;
    },
    
    // Create select
    createSelect: function(options = {}) {
        const {
            name = '',
            options: selectOptions = [],
            value = '',
            placeholder = 'Select...',
            required = false,
            disabled = false,
            className = '',
            id = name
        } = options;
        
        const select = document.createElement('select');
        select.name = name;
        select.id = id;
        select.className = `form-input form-select ${className}`;
        select.disabled = disabled;
        
        if (required) {
            select.dataset.validate = 'required';
        }
        
        // Default option
        const defaultOption = document.createElement('option');
        defaultOption.value = '';
        defaultOption.textContent = placeholder;
        select.appendChild(defaultOption);
        
        // Options
        selectOptions.forEach(opt => {
            const option = document.createElement('option');
            option.value = opt.value;
            option.textContent = opt.label;
            if (opt.value === value) {
                option.selected = true;
            }
            select.appendChild(option);
        });
        
        return select;
    },
    
    // Create textarea
    createTextarea: function(options = {}) {
        const {
            name = '',
            placeholder = '',
            value = '',
            rows = 4,
            required = false,
            disabled = false,
            className = '',
            id = name
        } = options;
        
        const textarea = document.createElement('textarea');
        textarea.name = name;
        textarea.id = id;
        textarea.className = `form-input form-textarea ${className}`;
        textarea.placeholder = placeholder;
        textarea.value = value;
        textarea.rows = rows;
        textarea.disabled = disabled;
        
        if (required) {
            textarea.dataset.validate = 'required';
        }
        
        return textarea;
    },
    
    // Create checkbox
    createCheckbox: function(options = {}) {
        const {
            name = '',
            label = '',
            checked = false,
            disabled = false,
            className = '',
            id = name
        } = options;
        
        const wrapper = document.createElement('div');
        wrapper.className = `checkbox-item ${className}`;
        
        const input = document.createElement('input');
        input.type = 'checkbox';
        input.name = name;
        input.id = id;
        input.className = 'checkbox-input';
        input.checked = checked;
        input.disabled = disabled;
        
        const labelEl = document.createElement('label');
        labelEl.htmlFor = id;
        labelEl.className = 'checkbox-label';
        labelEl.textContent = label;
        
        wrapper.appendChild(input);
        wrapper.appendChild(labelEl);
        
        return wrapper;
    },
    
    // Create toggle
    createToggle: function(options = {}) {
        const {
            name = '',
            label = '',
            description = '',
            checked = false,
            disabled = false,
            className = '',
            id = name
        } = options;
        
        const wrapper = document.createElement('div');
        wrapper.className = `toggle-group ${className}`;
        
        const labelWrapper = document.createElement('div');
        labelWrapper.className = 'toggle-label';
        
        const labelText = document.createElement('span');
        labelText.className = 'toggle-label-text';
        labelText.textContent = label;
        
        labelWrapper.appendChild(labelText);
        
        if (description) {
            const labelDesc = document.createElement('span');
            labelDesc.className = 'toggle-label-desc';
            labelDesc.textContent = description;
            labelWrapper.appendChild(labelDesc);
        }
        
        const toggle = document.createElement('label');
        toggle.className = 'toggle';
        
        const input = document.createElement('input');
        input.type = 'checkbox';
        input.name = name;
        input.id = id;
        input.className = 'toggle-input';
        input.checked = checked;
        input.disabled = disabled;
        
        const slider = document.createElement('span');
        slider.className = 'toggle-slider';
        
        toggle.appendChild(input);
        toggle.appendChild(slider);
        
        wrapper.appendChild(labelWrapper);
        wrapper.appendChild(toggle);
        
        return wrapper;
    },
    
    // Add real-time validation
    addValidationListeners: function(formId) {
        const form = document.getElementById(formId);
        if (!form) return;
        
        const inputs = form.querySelectorAll('[data-validate]');
        
        inputs.forEach(input => {
            // Blur validation
            input.addEventListener('blur', () => {
                const rules = input.dataset.validate.split('|');
                rules.forEach(rule => this.validateRule(input, rule));
            });
            
            // Clear error on input
            input.addEventListener('input', () => {
                this.clearError(input);
            });
        });
    },
    
    // Password strength checker
    checkPasswordStrength: function(password) {
        let strength = 0;
        const feedback = [];
        
        if (password.length >= 8) {
            strength += 1;
        } else {
            feedback.push('At least 8 characters');
        }
        
        if (/[a-z]/.test(password)) {
            strength += 1;
        } else {
            feedback.push('Add lowercase letters');
        }
        
        if (/[A-Z]/.test(password)) {
            strength += 1;
        } else {
            feedback.push('Add uppercase letters');
        }
        
        if (/[0-9]/.test(password)) {
            strength += 1;
        } else {
            feedback.push('Add numbers');
        }
        
        if (/[^a-zA-Z0-9]/.test(password)) {
            strength += 1;
        } else {
            feedback.push('Add special characters');
        }
        
        const levels = ['weak', 'weak', 'medium', 'medium', 'strong'];
        
        return {
            score: strength,
            level: levels[strength - 1] || 'weak',
            feedback: feedback
        };
    },
    
    // Show password strength
    showPasswordStrength: function(inputId, containerId) {
        const input = document.getElementById(inputId);
        const container = document.getElementById(containerId);
        
        if (!input || !container) return;
        
        input.addEventListener('input', () => {
            const result = this.checkPasswordStrength(input.value);
            
            container.innerHTML = `
                <div class="password-strength">
                    <div class="strength-bar">
                        <div class="strength-fill ${result.level}"></div>
                    </div>
                    <span class="strength-text">${result.level.charAt(0).toUpperCase() + result.level.slice(1)} password</span>
                </div>
            `;
        });
    }
};

// Export
window.Form = Form;