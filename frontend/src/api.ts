const BASE = '/api';

export const api = {
  async request(path: string, options: RequestInit = {}) {
    const token = localStorage.getItem('token');
    const headers: any = { 'Content-Type': 'application/json' };
    if (token) headers.Authorization = `Bearer ${token}`;
    Object.assign(headers, options.headers || {});
    
    const res = await fetch(`${BASE}${path}`, { ...options, headers });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'API Error');
    return data;
  },
  register: (body: any) => api.request('/auth/register', { method: 'POST', body: JSON.stringify(body) }),
  login: (body: any) => api.request('/auth/login', { method: 'POST', body: JSON.stringify(body) }),
  getJobs: () => api.request('/jobs'),
  createJob: (body: any) => api.request('/jobs', { method: 'POST', body: JSON.stringify(body) }),
  updateProfile: (body: any) => api.request('/candidates/me', { method: 'PUT', body: JSON.stringify(body) }),
  apply: (jobId: string) => api.request('/applications', { method: 'POST', body: JSON.stringify({ job_id: jobId }) }),
  getDashboard: () => api.request('/analytics/dashboard'),
};