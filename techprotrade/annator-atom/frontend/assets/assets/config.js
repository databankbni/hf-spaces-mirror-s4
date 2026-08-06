/**
 * AI Money Flow — API config (D: local stack)
 * Default backend: http://127.0.0.1:4490
 * Dev proxy: /atom-api → 4490 (vite.config.js)
 */
(function (global) {
  var STORAGE_KEY = 'aimoneyflow.apiBase';
  var DEFAULT_DIRECT = 'http://127.0.0.1:4490';

  function getApiBase() {
    try {
      var saved = (localStorage.getItem(STORAGE_KEY) || '').trim();
      if (saved) return saved.replace(/\/$/, '');
    } catch (e) {}
    // Vite / localhost: use proxy path to avoid CORS
    if (typeof location !== 'undefined') {
      var h = location.hostname;
      if (h === 'localhost' || h === '127.0.0.1') {
        return '/atom-api';
      }
    }
    return DEFAULT_DIRECT;
  }

  function setApiBase(url) {
    try {
      localStorage.setItem(STORAGE_KEY, String(url || '').trim().replace(/\/$/, ''));
    } catch (e) {}
  }

  function isDemoMode() {
    try {
      return localStorage.getItem('aimoneyflow.demoMode') !== '0';
    } catch (e) {
      return true;
    }
  }

  global.AIMONEYFLOW_CONFIG = {
    DEFAULT_DIRECT: DEFAULT_DIRECT,
    getApiBase: getApiBase,
    setApiBase: setApiBase,
    isDemoMode: isDemoMode,
  };
})(typeof window !== 'undefined' ? window : globalThis);
