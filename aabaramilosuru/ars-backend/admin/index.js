/* ========================================
   ARS Admin - Premium Login Page JS
   ======================================== */

document.addEventListener('DOMContentLoaded', function() {
    // Redirect if already authenticated
    if (Auth.isAuthenticated()) {
        window.location.href = 'pages/dashboard/dashboard.html';
        return;
    }

    initLogin();
});

function initLogin() {
    setupThemeToggle();
    setupPasswordToggle();
    setupPasswordStrength();
    setupCapsLock();
    setupFormValidation();
    setupFormSubmit();
    loadRememberedEmail();
    checkSessionExpired();
    animateStats();
}

// === Theme Toggle ===
function setupThemeToggle() {
    const btn = document.getElementById('themeToggle');
    const saved = localStorage.getItem(CONFIG.STORAGE_KEYS.THEME);
    if (saved) document.documentElement.setAttribute('data-theme', saved);

    btn?.addEventListener('click', () => {
        const current = document.documentElement.getAttribute('data-theme');
        const next = current === 'light' ? 'dark' : 'light';
        document.documentElement.setAttribute('data-theme', next);
        localStorage.setItem(CONFIG.STORAGE_KEYS.THEME, next);
    });
}

// === Password Toggle ===
function setupPasswordToggle() {
    const btn = document.getElementById('passwordToggle');
    const input = document.getElementById('password');

    btn?.addEventListener('click', () => {
        const isPassword = input.type === 'password';
        input.type = isPassword ? 'text' : 'password';
        btn.classList.toggle('active', isPassword);
    });
}

// === Password Strength ===
function setupPasswordStrength() {
    const input = document.getElementById('password');
    const container = document.getElementById('passwordStrength');
    const bar = document.getElementById('strengthFill');
    const label = document.getElementById('strengthText');

    input?.addEventListener('focus', () => container.classList.add('show'));

    input?.addEventListener('input', function() {
        const val = this.value;
        if (!val) {
            bar.className = 'strength-bar';
            label.textContent = '';
            return;
        }

        let score = 0;
        if (val.length >= 8) score++;
        if (/[a-z]/.test(val) && /[A-Z]/.test(val)) score++;
        if (/\d/.test(val)) score++;
        if (/[^a-zA-Z0-9]/.test(val)) score++;

        if (score <= 1) {
            bar.className = 'strength-bar weak';
            label.textContent = 'Weak';
        } else if (score <= 2) {
            bar.className = 'strength-bar medium';
            label.textContent = 'Medium';
        } else {
            bar.className = 'strength-bar strong';
            label.textContent = 'Strong';
        }
    });

    input?.addEventListener('blur', function() {
        if (!this.value) container.classList.remove('show');
    });
}

// === Caps Lock Detection ===
function setupCapsLock() {
    const input = document.getElementById('password');
    const warning = document.getElementById('capsLockWarning');

    const check = (e) => {
        if (e.getModifierState && e.getModifierState('CapsLock')) {
            warning.classList.add('show');
        } else {
            warning.classList.remove('show');
        }
    };

    input?.addEventListener('keyup', check);
    input?.addEventListener('keydown', check);
}

// === Form Validation ===
function setupFormValidation() {
    const email = document.getElementById('email');
    const password = document.getElementById('password');

    email?.addEventListener('blur', function() {
        validateField('email', this.value);
    });

    email?.addEventListener('input', function() {
        if (document.getElementById('emailGroup').classList.contains('has-error')) {
            validateField('email', this.value);
        }
    });

    password?.addEventListener('blur', function() {
        validateField('password', this.value);
    });

    password?.addEventListener('input', function() {
        if (document.getElementById('passwordGroup').classList.contains('has-error')) {
            validateField('password', this.value);
        }
    });
}

function validateField(field, value) {
    const group = document.getElementById(field + 'Group');
    const error = document.getElementById(field + 'Error');

    if (field === 'email') {
        if (!value) {
            setFieldError(group, error, 'Email is required');
            return false;
        }
        if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) {
            setFieldError(group, error, 'Enter a valid email');
            return false;
        }
    }

    if (field === 'password') {
        if (!value) {
            setFieldError(group, error, 'Password is required');
            return false;
        }
        if (value.length < 6) {
            setFieldError(group, error, 'Minimum 6 characters');
            return false;
        }
    }

    clearFieldError(group, error);
    return true;
}

function setFieldError(group, error, msg) {
    group.classList.add('has-error');
    error.textContent = msg;
    error.classList.add('show');
}

function clearFieldError(group, error) {
    group.classList.remove('has-error');
    error.textContent = '';
    error.classList.remove('show');
}

// === Form Submit ===
function setupFormSubmit() {
    const form = document.getElementById('loginForm');

    form?.addEventListener('submit', async function(e) {
        e.preventDefault();

        const email = document.getElementById('email').value.trim();
        const password = document.getElementById('password').value;
        const rememberMe = document.getElementById('rememberMe').checked;

        // Validate all fields
        const emailValid = validateField('email', email);
        const passValid = validateField('password', password);
        if (!emailValid || !passValid) return;

        // Start loading
        setLoading(true);
        hideError();

        try {
            const response = await Auth.login(email, password, rememberMe);

            if (rememberMe) {
                localStorage.setItem(CONFIG.STORAGE_KEYS.REMEMBERED_EMAIL, email);
            } else {
                localStorage.removeItem(CONFIG.STORAGE_KEYS.REMEMBERED_EMAIL);
            }

            // Show success
            showSuccess();

            setTimeout(() => {
                window.location.href = 'pages/dashboard/dashboard.html';
            }, 1200);

        } catch (error) {
            let msg = error.message || 'Login failed. Please try again.';

            if (msg.includes('Invalid email or password')) msg = 'Invalid email or password';
            else if (msg.includes('Account disabled')) msg = 'Your account has been disabled';
            else if (msg.includes('Admin access required')) msg = 'Admin access required';
            else if (msg.includes('Network error')) msg = 'Cannot connect to server';

            showError(msg);
            shakeCard();
            setLoading(false);
        }
    });
}

// === Loading State ===
function setLoading(loading) {
    const btn = document.getElementById('loginBtn');
    if (loading) {
        btn.classList.add('loading');
    } else {
        btn.classList.remove('loading');
    }
}

// === Error Display ===
function showError(message) {
    const alert = document.getElementById('errorAlert');
    const text = document.getElementById('errorText');
    text.textContent = message;
    alert.classList.add('show');
    alert.style.display = 'flex';
}

function hideError() {
    const alert = document.getElementById('errorAlert');
    alert.classList.remove('show');
    alert.style.display = 'none';
}

// === Success ===
function showSuccess() {
    const overlay = document.getElementById('successOverlay');
    overlay.classList.add('show');
}

// === Shake Card ===
function shakeCard() {
    const card = document.getElementById('loginCard');
    card.classList.add('shake');
    setTimeout(() => card.classList.remove('shake'), 500);
}

// === Remember Email ===
function loadRememberedEmail() {
    const saved = localStorage.getItem(CONFIG.STORAGE_KEYS.REMEMBERED_EMAIL);
    if (saved) {
        document.getElementById('email').value = saved;
        document.getElementById('rememberMe').checked = true;
    }
}

// === Session Expired Check ===
function checkSessionExpired() {
    const params = new URLSearchParams(window.location.search);
    if (params.get('expired') === 'true') {
        showError('Session expired. Please sign in again.');
        window.history.replaceState({}, document.title, window.location.pathname);
    }
}

// === Animate Stats (subtle counter effect) ===
function animateStats() {
    const statValues = document.querySelectorAll('.stat-value');
    statValues.forEach((el, i) => {
        el.style.opacity = '0';
        el.style.transform = 'translateY(10px)';
        setTimeout(() => {
            el.style.transition = 'all 0.5s ease';
            el.style.opacity = '1';
            el.style.transform = 'translateY(0)';
        }, 300 + i * 150);
    });
}
