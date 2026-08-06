import axios from 'axios';
import {
  LOCAL_SETTINGS,
  LOCAL_POSTS,
  LOCAL_PROJECTS,
} from './localData';

// ─── Real API client ─────────────────────────────────────────
const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL
    ? `${import.meta.env.VITE_API_URL}/api`
    : '/api',
  withCredentials: true,
  timeout: 6000,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('bl_token');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem('bl_token');
      localStorage.removeItem('bl_user');
    }
    return Promise.reject(err);
  },
);

// ─── Local fallback responses matching API shape exactly ─────
const LOCAL_FALLBACKS = {
  '/site-settings': () => ({ data: { settings: LOCAL_SETTINGS } }),

  '/posts': (params = {}) => {
    let posts = [...LOCAL_POSTS];

    // filter by status
    if (params.status) posts = posts.filter((p) => p.status === params.status);
    // filter by category
    if (params.category) posts = posts.filter((p) => p.category === params.category);
    // search
    if (params.search) {
      const q = params.search.toLowerCase();
      posts = posts.filter(
        (p) =>
          p.title.toLowerCase().includes(q) ||
          (p.summary || '').toLowerCase().includes(q) ||
          (p.tags || []).some((t) => t.toLowerCase().includes(q)),
      );
    }

    const total = posts.length;
    const limit = parseInt(params.limit) || 9;
    const page  = parseInt(params.page)  || 1;
    const start = (page - 1) * limit;
    const paged = posts.slice(start, start + limit);

    return {
      data: {
        posts: paged,
        pagination: { total, page, pages: Math.max(1, Math.ceil(total / limit)), limit },
      },
    };
  },

  '/posts/slug/:slug': (_, slug) => {
    const post = LOCAL_POSTS.find((p) => p.slug === slug);
    if (!post) throw Object.assign(new Error('Not found'), { response: { status: 404 } });
    return { data: { post } };
  },

  '/projects': (params = {}) => {
    let projects = [...LOCAL_PROJECTS].sort((a, b) => a.order - b.order);
    if (params.featured === 'true') projects = projects.filter((p) => p.featured);
    return { data: { projects } };
  },
};

// ─── Wrapped api with fallback ────────────────────────────────
function matchFallback(method, url, params) {
  if (method !== 'get') return null;

  // Slug route
  const slugMatch = url.match(/^\/posts\/([^/?]+)$/);
  if (slugMatch) {
    const slug = slugMatch[1];
    const fn = LOCAL_FALLBACKS['/posts/slug/:slug'];
    return fn ? fn(params, slug) : null;
  }

  // Exact routes
  if (LOCAL_FALLBACKS[url]) return LOCAL_FALLBACKS[url](params);

  return null;
}

const wrappedApi = {
  get: async (url, config = {}) => {
    try {
      return await api.get(url, config);
    } catch (err) {
      // Network error or timeout → use local fallback
      const isNetworkError = !err.response || err.code === 'ECONNABORTED';
      if (isNetworkError) {
        const params = config.params || {};
        const fallback = matchFallback('get', url, params);
        if (fallback !== null) {
          console.info(`[api] No backend — using local data for GET ${url}`);
          return fallback;
        }
      }
      throw err;
    }
  },
  post:   (...args) => api.post(...args),
  put:    (...args) => api.put(...args),
  patch:  (...args) => api.patch(...args),
  delete: (...args) => api.delete(...args),
};

export default wrappedApi;
