/**
 * ARS Nepal Admin Panel - Authentication Module (admin web)
 *
 * Backend auth endpoints (custom admin tokens):
 * - POST /api/admin/auth/login
 * - POST /api/admin/auth/logout
 * - GET  /api/admin/auth/verify
 *
 * Token is stored as `access_token` and sent as `Authorization: Bearer <token>`.
 */

const Auth = {
  isAuthenticated: function () {
    const token = localStorage.getItem('access_token');
    if (!token) return false;

    const tokenExpiry = localStorage.getItem('token_expiry');
    if (tokenExpiry && new Date(tokenExpiry) < new Date()) {
      this.clearSession();
      return false;
    }

    return true;
  },

  getAdmin: function () {
    const adminStr = localStorage.getItem('admin');
    if (!adminStr) return null;
    try {
      return JSON.parse(adminStr);
    } catch {
      return null;
    }
  },

  clearSession: function () {
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
    localStorage.removeItem('admin');
    localStorage.removeItem('token_expiry');
  },

  getAdminName: function () {
    const admin = this.getAdmin();
    return admin ? (admin.name || admin.email || 'Admin') : 'Admin';
  },

  getAdminRole: function () {
    const admin = this.getAdmin();
    if (!admin) return 'Admin';
    return admin.role === 'super_admin' ? 'Super Admin' : 'Admin';
  },

  logout: async function () {
    try {
      await API.auth.logout();
    } catch (_) {
      // ignore
    } finally {
      this.clearSession();
      window.location.href = 'index.html';
    }
  },

  /**
   * Validate current token against backend.
   * If invalid, logout.
   */
  validateSession: async function () {
    if (!this.isAuthenticated()) return false;
    try {
      await API.auth.verify();
      return true;
    } catch (_) {
      await this.logout();
      return false;
    }
  },

  requireAuth: function () {
    if (!this.isAuthenticated()) {
      window.location.href = 'index.html?expired=true';
      return false;
    }
    return true;
  },
};

window.Auth = Auth;