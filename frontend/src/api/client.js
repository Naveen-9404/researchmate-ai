import axios from 'axios';

const rawBaseUrl = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1';
let normalizedBaseUrl = rawBaseUrl.trim().replace(/\/+$/, '');
// Ensure /api/v1 is appended if the host origin was provided without the API prefix
if (!normalizedBaseUrl.endsWith('/api/v1')) {
  normalizedBaseUrl = `${normalizedBaseUrl}/api/v1`;
}
const API_BASE_URL = normalizedBaseUrl;

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request interceptor: attach bearer token
apiClient.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Response interceptor: handle 401
apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response && error.response.status === 401) {
      localStorage.removeItem('token');
      localStorage.removeItem('user');
      if (window.location.pathname !== '/login') {
        window.dispatchEvent(new Event('auth:unauthorized'));
      }
    }
    return Promise.reject(error);
  }
);

// ----------------- Auth Helpers -----------------
export const registerUser = async (email, password, full_name) => {
  const res = await apiClient.post('/auth/register', { email, password, full_name });
  return res.data;
};

export const loginUser = async (email, password) => {
  const res = await apiClient.post('/auth/login', { email, password });
  return res.data;
};

export const fetchCurrentUser = async () => {
  const res = await apiClient.get('/auth/me');
  return res.data;
};

// ----------------- Workspace Helpers -----------------
export const listWorkspaces = async () => {
  const res = await apiClient.get('/workspaces/');
  return res.data;
};

export const createWorkspace = async ({ name, domain, description }) => {
  const res = await apiClient.post('/workspaces/', { name, domain, description });
  return res.data;
};

export const getWorkspace = async (workspaceId) => {
  const res = await apiClient.get(`/workspaces/${workspaceId}`);
  return res.data;
};

export const deleteWorkspace = async (workspaceId) => {
  const res = await apiClient.delete(`/workspaces/${workspaceId}`);
  return res.data;
};

// ----------------- Papers Helpers -----------------
export const listPapers = async (workspaceId) => {
  const res = await apiClient.get(`/workspaces/${workspaceId}/papers/`);
  return res.data;
};

export const uploadPaper = async (workspaceId, formData) => {
  const res = await apiClient.post(`/workspaces/${workspaceId}/papers/upload`, formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return res.data;
};

export const getPaperDetail = async (workspaceId, paperId) => {
  const res = await apiClient.get(`/workspaces/${workspaceId}/papers/${paperId}`);
  return res.data;
};

export const deletePaper = async (workspaceId, paperId) => {
  const res = await apiClient.delete(`/workspaces/${workspaceId}/papers/${paperId}`);
  return res.data;
};

export const semanticSearchPapers = async (workspaceId, query, top_k = 5, paper_ids = null) => {
  const payload = { query, top_k };
  if (paper_ids && paper_ids.length > 0) payload.paper_ids = paper_ids;
  const res = await apiClient.post(`/workspaces/${workspaceId}/papers/search`, payload);
  return res.data;
};

// ----------------- Analysis & RAG Helpers -----------------
export const askWorkspaceQuestion = async (workspaceId, question, top_k = 5, paper_ids = null) => {
  const payload = { question, top_k };
  if (paper_ids && paper_ids.length > 0) payload.paper_ids = paper_ids;
  const res = await apiClient.post(`/workspaces/${workspaceId}/ask`, payload);
  return res.data;
};

export const extractPaperSummary = async (workspaceId, paperId) => {
  const res = await apiClient.post(`/workspaces/${workspaceId}/papers/${paperId}/extract-summary`);
  const data = res.data;
  if (data) {
    const summaryObj = data.structured_summary || {
      executive_summary: data.executive_summary || '',
      objectives: data.objectives || [],
      methodology: data.methodology || '',
      datasets: data.datasets || [],
      results: data.results || [],
      limitations: data.limitations || [],
      future_work_mentioned: data.future_work_mentioned || [],
    };
    return {
      ...data,
      structured_summary: summaryObj,
    };
  }
  return data;
};

export const comparePapers = async (workspaceId, paper_ids) => {
  const res = await apiClient.post(`/workspaces/${workspaceId}/compare-papers`, { paper_ids });
  return res.data;
};

// ----------------- Discovery & Gaps Helpers -----------------
export const discoverPapers = async (workspaceId, query = null, limit = 8) => {
  const payload = { limit };
  if (query) payload.query = query;
  const res = await apiClient.post(`/workspaces/${workspaceId}/discovery/search`, payload);
  return res.data;
};

export const importDiscoveredPaper = async (workspaceId, paperData) => {
  const res = await apiClient.post(`/workspaces/${workspaceId}/discovery/import`, paperData);
  return res.data;
};

export const analyzeResearchGaps = async (workspaceId, paper_ids = null) => {
  const payload = {};
  if (paper_ids && paper_ids.length > 0) payload.paper_ids = paper_ids;
  const res = await apiClient.post(`/workspaces/${workspaceId}/discovery/gaps`, payload);
  return res.data;
};

// ----------------- Evaluation Helpers -----------------
export const runEvaluationBenchmark = async (workspaceId, evalData) => {
  const res = await apiClient.post(`/workspaces/${workspaceId}/evaluation/run`, evalData);
  return res.data;
};

export const listEvaluationRuns = async (workspaceId) => {
  const res = await apiClient.get(`/workspaces/${workspaceId}/evaluation/runs`);
  return res.data;
};

export const getEvaluationRun = async (workspaceId, runId) => {
  const res = await apiClient.get(`/workspaces/${workspaceId}/evaluation/runs/${runId}`);
  return res.data;
};

export default apiClient;
