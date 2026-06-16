import axios from 'axios';

const api = axios.create({
  baseURL: '/api',
  timeout: 30000,
});

// Inject JWT token on every request
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('el_token');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// Handle 401 globally
api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem('el_token');
      window.location.href = '/login';
    }
    return Promise.reject(err);
  }
);

// ─── Auth ──────────────────────────────────────────────────────────────────────
export const authApi = {
  login: (username, password) => api.post('/auth/login', { username, password }),
  environments: () => api.get('/auth/environments'),
  refreshEnvToken: (env) => api.post(`/auth/token/${env}`),
};

// ─── Executions ────────────────────────────────────────────────────────────────
export const executionsApi = {
  list: (params) => api.get('/executions', { params }),
  stats: () => api.get('/executions/stats'),
  get: (id) => api.get(`/executions/${id}`),
  create: (payload) => api.post('/executions', payload),
  preflight: (payload) => api.post('/executions/preflight', payload),
  retry: (id, payload = {}) => api.post(`/executions/${id}/retry`, payload),
  abort: (id) => api.post(`/executions/${id}/abort`),
  skipWait: (id) => api.post(`/executions/${id}/skip-wait`),
  logs: (id, params) => api.get(`/executions/${id}/logs`, { params }),
  stepStats: (id) => api.get(`/executions/${id}/step-stats`),
};

// ─── Customers ─────────────────────────────────────────────────────────────────
export const customersApi = {
  list: (params) => api.get('/customers', { params }),
  stats: () => api.get('/customers/stats'),
  get: (id) => api.get(`/customers/${id}`),
  upload: (env, file) => {
    const fd = new FormData();
    fd.append('file', file);
    return api.post(`/customers/upload?environment=${env}`, fd);
  },
};

// ─── Workflows ─────────────────────────────────────────────────────────────────
export const workflowsApi = {
  list: () => api.get('/workflows'),
  get: (id) => api.get(`/workflows/${id}`),
  save: (payload) => api.post('/workflows', payload),
  delete: (id) => api.delete(`/workflows/${id}`),
  operations: () => api.get('/workflows/operations/registry'),
};

// ─── Reports ───────────────────────────────────────────────────────────────────
export const reportsApi = {
  preview: (executionId) => api.get(`/reports/${executionId}/preview`),
  export: (executionId, format) =>
    api.get(`/reports/${executionId}/export`, {
      params: { format },
      responseType: 'blob',
    }),
};

// ─── AI Command ────────────────────────────────────────────────────────────────
export const aiApi = {
  parseCommand: (text, useGemini = false) =>
    api.post('/ai/parse-command', { text, use_gemini: useGemini }),
};

// ─── Data Explorer ─────────────────────────────────────────────────────────────
export const dataExplorerApi = {
  tables: (env) => api.get(`/data-explorer/tables?environment=${env}`),
  columns: (table) => api.get(`/data-explorer/columns?table=${table}`),
  search: (payload, env) => api.post(`/data-explorer/search?environment=${env}`, payload),
  chainSearch: (payload, env) => api.post(`/data-explorer/chain-search?environment=${env}`, payload),
};

// ─── Operations Registry ───────────────────────────────────────────────────────
export const operationsApi = {
  getRegistry: () => api.get('/operations'),
};

export default api;
