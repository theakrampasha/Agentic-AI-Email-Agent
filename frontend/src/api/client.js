import axios from 'axios';

const SESSION_TOKEN_KEY = 'email_agent_jwt';

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api',
  headers: {
    'Content-Type': 'application/json',
  },
});

// Attach JWT session token (stored in sessionStorage; never stores email passwords)
api.interceptors.request.use((config) => {
  const token = sessionStorage.getItem(SESSION_TOKEN_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export const sessionAuth = {
  getToken: () => sessionStorage.getItem(SESSION_TOKEN_KEY),
  setToken: (token) => sessionStorage.setItem(SESSION_TOKEN_KEY, token),
  clearToken: () => sessionStorage.removeItem(SESSION_TOKEN_KEY),
};

export const usersApi = {
  register: (payload) => api.post('/users/register', payload).then((r) => r.data),
  login: (payload) => api.post('/users/login', payload).then((r) => r.data),
  me: () => api.get('/users/me').then((r) => r.data),
  reauth: (password) => api.post('/users/reauth', { password }).then((r) => r.data),
};

export const accountsApi = {
  presets: () => api.get('/accounts/presets').then((r) => r.data),
  testNew: (payload) => api.post('/accounts/test', payload).then((r) => r.data),
  list: () => api.get('/accounts').then((r) => r.data),
  create: (payload) => api.post('/accounts', payload).then((r) => r.data),
  update: (id, payload) => api.patch(`/accounts/${id}`, payload).then((r) => r.data),
  testSaved: (id) => api.post(`/accounts/${id}/test`).then((r) => r.data),
  sync: (id) => api.post(`/accounts/${id}/sync`).then((r) => r.data),
  disconnect: (id) => api.post(`/accounts/${id}/disconnect`).then((r) => r.data),
  remove: (id, reauthPassword) =>
    api.delete(`/accounts/${id}`, { data: { reauth_password: reauthPassword } }).then((r) => r.data),
  getAgentConfig: (id) => api.get(`/accounts/${id}/agent-config`).then((r) => r.data),
  updateAgentConfig: (id, payload) =>
    api.patch(`/accounts/${id}/agent-config`, payload).then((r) => r.data),
  controlAgent: (id, action) =>
    api.post(`/accounts/${id}/agent/${action}`).then((r) => r.data),
  getSignature: (id) => api.get(`/accounts/${id}/signature`).then((r) => r.data),
  updateSignature: (id, payload) =>
    api.put(`/accounts/${id}/signature`, payload).then((r) => r.data),
  listAgents: (params = {}) =>
    api.get('/accounts/agents', { params }).then((r) => r.data),
};

export const failedApi = {
  list: (params = {}) => api.get('/failed-responses', { params }).then((r) => r.data),
  retry: (id) => api.post(`/failed-responses/${id}/retry`).then((r) => r.data),
  resolve: (id) => api.post(`/failed-responses/${id}/resolve`).then((r) => r.data),
};

export const rulesApi = {
  list: (accountId) =>
    api.get('/rules', { params: accountId ? { account_id: accountId } : {} }).then((r) => r.data),
  create: (payload) => api.post('/rules', payload).then((r) => r.data),
  update: (id, payload) => api.patch(`/rules/${id}`, payload).then((r) => r.data),
  enable: (id) => api.post(`/rules/${id}/enable`).then((r) => r.data),
  disable: (id) => api.post(`/rules/${id}/disable`).then((r) => r.data),
  remove: (id) => api.delete(`/rules/${id}`).then((r) => r.data),
};

export const safetyApi = {
  getGlobal: () => api.get('/safety/global').then((r) => r.data),
  emergencyStop: () => api.post('/safety/emergency-stop').then((r) => r.data),
  pauseAll: () => api.post('/safety/pause-all').then((r) => r.data),
  resumeAll: () => api.post('/safety/resume-all').then((r) => r.data),
  updateTheme: (theme) => api.patch('/safety/theme', { theme }).then((r) => r.data),
};

export const monitoringApi = {
  listActivity: (accountId, limit = 50) =>
    api.get('/activity', { params: { account_id: accountId, limit } }).then((r) => r.data),
  listSentEmails: (accountId) =>
    api.get('/sent-emails', { params: accountId ? { account_id: accountId } : {} }).then((r) => r.data),
  sentDetailed: (params = {}) =>
    api.get('/sent-emails/detailed', { params }).then((r) => r.data),
  listKB: (accountId) =>
    api.get('/knowledge-base', { params: accountId ? { account_id: accountId } : {} }).then((r) => r.data),
  createKB: (payload) => api.post('/knowledge-base', payload).then((r) => r.data),
  deleteKB: (id) => api.delete(`/knowledge-base/${id}`).then((r) => r.data),
  getTones: () => api.get('/agent/tones').then((r) => r.data),
};

export const dashboardApi = {
  getSummary: (accountId) =>
    api.get('/dashboard/summary', { params: accountId ? { account_id: accountId } : {} }).then((r) => r.data),
};

export const emailsApi = {
  list: (params = {}) => api.get('/emails', { params }).then((r) => r.data),
  query: (params = {}) => api.get('/emails/query', { params }).then((r) => r.data),
  analyzed: (params = {}) => api.get('/emails/analyzed', { params }).then((r) => r.data),
  get: (id) => api.get(`/emails/${id}`).then((r) => r.data),
  sync: (accountId) =>
    api.post('/emails/sync', null, { params: accountId ? { account_id: accountId } : {} }).then((r) => r.data),
  markRead: (id, is_read) =>
    api.patch(`/emails/${id}/read`, { is_read }).then((r) => r.data),
};

export const draftsApi = {
  list: (status, accountId) =>
    api.get('/drafts', { params: { ...(status ? { status } : {}), ...(accountId ? { account_id: accountId } : {}) } }).then((r) => r.data),
  detailed: (params = {}) => api.get('/drafts/detailed', { params }).then((r) => r.data),
  update: (id, data) => api.patch(`/drafts/${id}`, data).then((r) => r.data),
  regenerate: (id, data) => api.post(`/drafts/${id}/regenerate`, data).then((r) => r.data),
  approve: (id) => api.post(`/drafts/${id}/approve`).then((r) => r.data),
  reject: (id) => api.post(`/drafts/${id}/reject`).then((r) => r.data),
  send: (id, payload) => api.post(`/drafts/${id}/send`, payload).then((r) => r.data),
};

export const agentApi = {
  run: (payload) => api.post('/agent/run', payload).then((r) => r.data),
  listRuns: (limit = 20, accountId) =>
    api.get('/agent/runs', { params: { limit, ...(accountId ? { account_id: accountId } : {}) } }).then((r) => r.data),
  clearFailedRuns: () => api.delete('/agent/runs').then((r) => r.data),
};

export const authApi = {
  getStatus: () => api.get('/auth/status').then((r) => r.data),
  getGoogleLoginUrl: () => api.get('/auth/google/login').then((r) => r.data),
  disconnectGoogle: () => api.post('/auth/google/disconnect').then((r) => r.data),
};

export default api;
