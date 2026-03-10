import axios from "axios";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const api = axios.create({
  baseURL: `${API_URL}/api/v1`,
  headers: { "Content-Type": "application/json" },
});

// Attach auth token to every request
api.interceptors.request.use((config) => {
  if (typeof window !== "undefined") {
    const token = localStorage.getItem("access_token");
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
  }
  return config;
});

// Redirect to login on 401 (expired/invalid token) — skip for auth endpoints
api.interceptors.response.use(
  (response) => response,
  (error) => {
    const url = error.config?.url || "";
    const isAuthRoute = url.includes("/auth/");
    if (error.response?.status === 401 && !isAuthRoute && typeof window !== "undefined") {
      localStorage.removeItem("access_token");
      localStorage.removeItem("user");
      window.location.href = "/signin";
    }
    return Promise.reject(error);
  }
);

// Auth
export const authApi = {
  signUp: (email: string, password: string, full_name: string) =>
    api.post("/auth/signup", { email, password, full_name }),
  signIn: (email: string, password: string) =>
    api.post("/auth/signin", { email, password }),
  signOut: () => api.post("/auth/signout"),
};

// Workspaces
export const workspacesApi = {
  list: () => api.get("/workspaces/"),
  create: (name: string, description?: string) =>
    api.post("/workspaces/", { name, description }),
  get: (id: string) => api.get(`/workspaces/${id}`),
  delete: (id: string) => api.delete(`/workspaces/${id}`),
};

// Datasets
export const datasetsApi = {
  upload: (workspaceId: string, file: File) => {
    const formData = new FormData();
    formData.append("workspace_id", workspaceId);
    formData.append("file", file);
    return api.post("/datasets/upload", formData, {
      headers: { "Content-Type": undefined },
    });
  },
  list: (workspaceId: string) => api.get(`/datasets/workspace/${workspaceId}`),
  get: (id: string) => api.get(`/datasets/${id}`),
  delete: (id: string) => api.delete(`/datasets/${id}`),
  preview: (id: string, rows?: number) =>
    api.get(`/datasets/${id}/preview`, { params: { rows } }),
  clean: (id: string) => api.post(`/datasets/${id}/clean`),
  analyze: (id: string) => api.get(`/datasets/${id}/analyze`),
  stats: (id: string, col1: string, col2?: string) =>
    api.get(`/datasets/${id}/stats`, { params: { col1, col2 } }),
  dashboard: (id: string) => api.get(`/datasets/${id}/dashboard`),
  biDashboard: (id: string, selectedAxes: { question: string; type: string; description: string }[]) =>
    api.post(`/datasets/${id}/bi-dashboard`, { selected_axes: selectedAxes }),
  fullReport: (id: string, analysisResult?: Record<string, unknown> | null, biDashboard?: Record<string, unknown> | null) =>
    api.post(`/datasets/${id}/full-report`, { analysis_result: analysisResult || null, bi_dashboard: biDashboard || null }),
  reportPdf: (id: string, report: Record<string, unknown>) =>
    api.post(`/datasets/${id}/report-pdf`, { report }, { responseType: "blob" }),
  saveState: (id: string, aiAnalysis?: Record<string, unknown> | null, biDashboardData?: Record<string, unknown> | null) =>
    api.post(`/datasets/${id}/save-state`, { ai_analysis: aiAnalysis, bi_dashboard_data: biDashboardData }),
  mlSuggestions: (id: string, analysisResult?: Record<string, unknown> | null) =>
    api.post(`/datasets/${id}/ml-suggestions`, { analysis_result: analysisResult }),
  featureAnalysis: (id: string) => api.get(`/datasets/${id}/feature-analysis`),
  exportCsv: (id: string) => api.get(`/datasets/${id}/export-csv`, { responseType: "blob" }),
  merge: (datasetIds: string[], workspaceId: string) =>
    api.post("/datasets/merge", { dataset_ids: datasetIds, workspace_id: workspaceId }),
};

// Chat
export const chatApi = {
  send: (workspaceId: string, message: string, sessionId?: string, datasetIds?: string[], confirmAction?: boolean) =>
    api.post("/chat/send", {
      workspace_id: workspaceId,
      message,
      session_id: sessionId,
      dataset_ids: datasetIds,
      confirm_action: confirmAction || false,
    }),
  listSessions: (workspaceId: string) => api.get(`/chat/sessions/${workspaceId}`),
  getMessages: (sessionId: string) => api.get(`/chat/sessions/${sessionId}/messages`),
};

// ML
export const mlApi = {
  run: (params: {
    dataset_id: string;
    workspace_id: string;
    task: string;
    target_column?: string;
    selected_features?: string[];
  }) => api.post("/ml/run", params),
};

// Reports
export const reportsApi = {
  generate: (workspaceId: string, title: string, analysisId?: string, format?: string) =>
    api.post("/reports/generate", {
      workspace_id: workspaceId,
      title,
      analysis_id: analysisId,
      format: format || "pdf",
    }),
  get: (id: string) => api.get(`/reports/${id}`),
  download: (id: string) => api.get(`/reports/${id}/download`, { responseType: "blob" }),
};

export default api;
