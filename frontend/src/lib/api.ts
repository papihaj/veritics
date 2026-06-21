// API client for communicating with the FastAPI backend

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api';

// Token management
const TOKEN_KEY = 'auth_token';
const REFRESH_TOKEN_KEY = 'refresh_token';

export const getToken = (): string | null => {
  return localStorage.getItem(TOKEN_KEY);
};

export const setToken = (token: string): void => {
  localStorage.setItem(TOKEN_KEY, token);
};

export const getRefreshToken = (): string | null => {
  return localStorage.getItem(REFRESH_TOKEN_KEY);
};

export const setRefreshToken = (token: string): void => {
  localStorage.setItem(REFRESH_TOKEN_KEY, token);
};

export const removeToken = (): void => {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(REFRESH_TOKEN_KEY);
};

// API error class
export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
    this.name = 'ApiError';
  }
}

// Track if we're currently refreshing to prevent multiple refresh calls
let isRefreshing = false;
let refreshPromise: Promise<boolean> | null = null;

// Attempt to refresh the access token
async function tryRefreshToken(): Promise<boolean> {
  const refreshToken = getRefreshToken();
  if (!refreshToken) {
    return false;
  }

  try {
    const response = await fetch(`${API_BASE_URL}/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });

    if (!response.ok) {
      removeToken();
      return false;
    }

    const data = await response.json();
    setToken(data.access_token);
    if (data.refresh_token) {
      setRefreshToken(data.refresh_token);
    }
    return true;
  } catch {
    removeToken();
    return false;
  }
}

// Coordinate refresh attempts to prevent race conditions
async function refreshTokenIfNeeded(): Promise<boolean> {
  if (isRefreshing && refreshPromise) {
    return refreshPromise;
  }

  isRefreshing = true;
  refreshPromise = tryRefreshToken().finally(() => {
    isRefreshing = false;
    refreshPromise = null;
  });

  return refreshPromise;
}

// Base fetch wrapper with auth and automatic token refresh
async function fetchWithAuth(
  endpoint: string,
  options: RequestInit = {},
  isRetry = false
): Promise<Response> {
  const token = getToken();

  const headers: HeadersInit = {
    ...options.headers,
  };

  // Don't set Content-Type for FormData (browser will set it with boundary)
  if (!(options.body instanceof FormData)) {
    (headers as Record<string, string>)['Content-Type'] = 'application/json';
  }

  if (token) {
    (headers as Record<string, string>)['Authorization'] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...options,
    headers,
  });

  // If 401 and not already retrying, attempt token refresh
  if (response.status === 401 && !isRetry) {
    const refreshed = await refreshTokenIfNeeded();
    if (refreshed) {
      // Retry the original request with the new token
      return fetchWithAuth(endpoint, options, true);
    }
    // Refresh failed, throw the error
    throw new ApiError(401, 'Session expired. Please log in again.');
  }

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({ detail: 'An error occurred' }));
    throw new ApiError(response.status, errorData.detail || 'An error occurred');
  }

  return response;
}

// Auth types
export interface LoginRequest {
  email: string;
  password: string;
}

export interface LoginResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface SignupRequest {
  email: string;
  password: string;
}

export interface SignupResponse {
  message: string;
  user_id: string;
}

// File types
export interface FileInfo {
  user_id: string;
  filename: string;
  s3_key: string;
}

export interface FilesResponse {
  files: FileInfo[];
}

export interface UploadResponse {
  filename: string;
  status: string;
  s3_key: string;
}

export interface DeleteResponse {
  status: string;
  s3_key: string;
}

export interface SearchResult {
  chunk_id: string;
  content: string;
  metadata: {
    project_id?: string;
    document_id?: string;
    chunk_type?: string;
    section_heading?: string;
    source?: string;
    start_page?: string;
    [key: string]: string | undefined;
  };
  similarity_distance: number;
}

// Auth API
export const authApi = {
  async login(data: LoginRequest): Promise<LoginResponse> {
    const response = await fetchWithAuth('/login', {
      method: 'POST',
      body: JSON.stringify(data),
    });
    const result = await response.json();
    if (result.access_token) {
      setToken(result.access_token);
    }
    if (result.refresh_token) {
      setRefreshToken(result.refresh_token);
    }
    return result;
  },

  async signup(data: SignupRequest): Promise<SignupResponse> {
    const response = await fetchWithAuth('/signup', {
      method: 'POST',
      body: JSON.stringify(data),
    });
    return response.json();
  },

  logout(): void {
    removeToken();
  },
};

// Files API
export const filesApi = {
  async upload(
    file: File,
    options: { signal?: AbortSignal } = {}
  ): Promise<UploadResponse> {
    const formData = new FormData();
    formData.append('file', file);

    const response = await fetchWithAuth('/upload', {
      method: 'POST',
      body: formData,
      signal: options.signal,
    });
    return response.json();
  },

  async list(): Promise<FilesResponse> {
    const response = await fetchWithAuth('/files', {
      method: 'GET',
    });
    return response.json();
  },

  async delete(s3Key: string): Promise<DeleteResponse> {
    const response = await fetchWithAuth(`/files/${encodeURIComponent(s3Key)}`, {
      method: 'DELETE',
    });
    return response.json();
  },

  async searchVectors(
    query: string,
    options?: { nResults?: number; projectId?: number }
  ): Promise<{ query: string; results_count: number; results: SearchResult[] }> {
    const body: Record<string, unknown> = { query, n_results: options?.nResults ?? 6 };
    if (options?.projectId) body.project_id = String(options.projectId);
    const response = await fetchWithAuth('/search/vectors', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    return response.json();
  },
};

// Health check
export const healthApi = {
  async check(): Promise<{ status: string }> {
    const response = await fetch(`${API_BASE_URL}/health`);
    return response.json();
  },
};

// Project types
export interface TeamMember {
  name: string;
  initials: string;
  email?: string;
}

export interface Project {
  id: number;
  name: string;
  description: string | null;
  status: 'active' | 'review' | 'completed';
  team_members: TeamMember[];
  phase: string | null;
  created_at: string;
  updated_at?: string;
  file_count: number;
}

export type DocumentCategory = 'Clinical' | 'Regulatory' | 'Manufacturing' | 'IP' | 'Commercial' | 'Other';

export interface ProjectFile {
  id: number;
  filename: string;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  error_message: string | null;
  uploaded_at: string;
  processed_at: string | null;
  chunk_count?: number;
  categories?: DocumentCategory[];
  document_date?: string | null;
}

export interface ProjectDetail extends Omit<Project, 'file_count'> {
  files: ProjectFile[];
}

export interface UpdateProjectRequest {
  name?: string;
  description?: string;
  status?: 'active' | 'review' | 'completed';
  team_members?: TeamMember[];
}

export interface KeyFinding {
  id: number;
  content: string;
  chunk_type: string;
  section_heading: string | null;
  page: number | null;
  source: string | null;
  category?: string;
}

export interface MoleculeData {
  name?: string;
  mechanism?: string;
  target?: string;
  indication?: string;
  phase?: string;
  chemical_class?: string;
  route_of_administration?: string;
  key_findings?: string[];
  chunks?: Array<{
    content: string;
    section?: string;
    page?: number;
    source?: string;
  }>;
}

export interface ClinicalHighlight {
  id: number;
  content: string;
  title?: string;
  trial_phase?: string;
  endpoint?: string;
  result?: string;
  statistical_significance?: string;
  patient_population?: string;
  regulatory_implication?: string;
  source?: string;
  page?: number;
}

export interface StrategicHighlight {
  id: number;
  content: string;
  category?: string;
  importance?: string;
  actionable_insight?: string;
  regulatory_implication?: string;
  source?: string;
  page?: number;
}

export interface Risk {
  id: number;
  content: string;
  category?: string;
  severity?: string;
  evidence?: string;
  mitigation?: string;
  regulatory_implication?: string;
  source?: string;
  page?: number;
}

export interface CreateProjectRequest {
  name: string;
  description?: string;
}

export interface AssetItem {
  id: number;
  title: string;
  content: string;
  source?: string;
  page?: number;
  importance?: 'high' | 'medium' | 'low';
  regulatory_implication?: string;
  tags?: string[];
}

export interface AssetSection {
  category: string;
  description: string;
  items: AssetItem[];
  icon?: string;
}

export interface ChatCitation {
  source: string | null;
  page: number | null;
}

export interface AskQuestionRequest {
  question: string;
  section?: string;
}

// Comment types
export interface Comment {
  id: number;
  project_id: number;
  category: string;
  file_id: number | null;
  parent_id: number | null;
  user_id: string;
  user_email: string;
  content: string;
  created_at: string;
  updated_at: string | null;
  replies: Comment[];
}

export interface CreateCommentRequest {
  content: string;
  category: string;
  file_id?: number;
  parent_id?: number;
}

// Benchmark types
export interface PubMedArticle {
  pmid: string;
  title: string;
  authors: string[];
  journal: string;
  year: string;
  abstract: string;
  mesh_terms: string[];
  doi: string;
}

export interface ClinicalTrialEntry {
  nct_id: string;
  title: string;
  phase: string;
  status: string;
  enrollment: number | null;
  primary_outcome: string;
  sponsor: string;
}

export interface BenchmarkData {
  status: string;
  pubmed_articles: PubMedArticle[];
  clinical_trials: ClinicalTrialEntry[];
  molecule_context: {
    name?: string;
    indication?: string;
    mechanism?: string;
    phase?: string;
    target?: string;
  } | null;
}

export interface RiskByArea {
  area: string;
  score: number;
}

export interface DecisionMetrics {
  status: string;
  risk_score: number | null;
  regulatory_readiness: number | null;
  data_completeness: number | null;
  risk_by_area: RiskByArea[];
}

// Decision Support types
export interface POSDriver {
  description: string;
  lr: number;
  source_insight_id?: number | null;
}

export interface POSData {
  overall_pos: number;
  phase_pos: Record<string, number>;
  base_rate: number;
  positive_drivers: POSDriver[];
  negative_drivers: POSDriver[];
}

export interface RiskDimensionScore {
  dimension: string;
  score: number;
  confidence: number;
  top_drivers: Array<{ description: string; strength: number; source_insight_id: number }>;
}

export interface PhaseComparison {
  phase: string;
  project_rate: number;
  industry_benchmark: number;
}

export interface DecisionSummary {
  headline: string;
  recommendation: string;
  top_positive: string[];
  top_negative: string[];
}

export interface DecisionSupportOverrides {
  efficacy_confidence?: number;
  safety_confidence?: number;
  regulatory_confidence?: number;
  commercial_confidence?: number;
}

export interface DecisionSupportData {
  status: string;
  probability_of_success: POSData | null;
  risk_scores: RiskDimensionScore[] | null;
  overall_risk_score: number | null;
  regulatory_readiness: number | null;
  regulatory_milestones: Record<string, boolean> | null;
  data_completeness: number | null;
  decision_summary: DecisionSummary | null;
  phase_comparison: PhaseComparison[] | null;
}

// Projects API
export const projectsApi = {
  async create(data: CreateProjectRequest): Promise<Project> {
    const response = await fetchWithAuth('/projects', {
      method: 'POST',
      body: JSON.stringify(data),
    });
    return response.json();
  },

  async list(): Promise<{ projects: Project[] }> {
    const response = await fetchWithAuth('/projects', {
      method: 'GET',
    });
    return response.json();
  },

  async get(projectId: number): Promise<{ project: ProjectDetail }> {
    const response = await fetchWithAuth(`/projects/${projectId}`, {
      method: 'GET',
    });
    return response.json();
  },

  async update(projectId: number, data: UpdateProjectRequest): Promise<Project> {
    const response = await fetchWithAuth(`/projects/${projectId}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    });
    return response.json();
  },

  async delete(projectId: number): Promise<{ message: string; project_id: number }> {
    const response = await fetchWithAuth(`/projects/${projectId}`, {
      method: 'DELETE',
    });
    return response.json();
  },

  async uploadFile(
    projectId: number,
    file: File,
    options: { signal?: AbortSignal } = {}
  ): Promise<{ id: number; filename: string; status: string; message: string }> {
    const formData = new FormData();
    formData.append('file', file);

    const response = await fetchWithAuth(`/projects/${projectId}/files`, {
      method: 'POST',
      body: formData,
      signal: options.signal,
    });
    return response.json();
  },

  async getFileStatus(projectId: number, fileId: number): Promise<ProjectFile> {
    const response = await fetchWithAuth(`/projects/${projectId}/files/${fileId}/status`, {
      method: 'GET',
    });
    return response.json();
  },

  async deleteFile(projectId: number, fileId: number): Promise<{ message: string; file_id: number }> {
    const response = await fetchWithAuth(`/projects/${projectId}/files/${fileId}`, {
      method: 'DELETE',
    });
    return response.json();
  },

  async updateFileCategories(
    projectId: number,
    fileId: number,
    categories: DocumentCategory[]
  ): Promise<{ file_id: number; categories: DocumentCategory[]; status: string; message: string }> {
    const response = await fetchWithAuth(`/projects/${projectId}/files/${fileId}/categories`, {
      method: 'PATCH',
      body: JSON.stringify(categories),
    });
    return response.json();
  },

  async reprocessFile(
    projectId: number,
    fileId: number
  ): Promise<{ message: string; file_id: number; status: string }> {
    const response = await fetchWithAuth(`/projects/${projectId}/files/${fileId}/reprocess`, {
      method: 'POST',
    });
    return response.json();
  },

  async updateDocumentDate(
    projectId: number,
    fileId: number,
    documentDate: string
  ): Promise<{ file_id: number; document_date: string; message: string }> {
    const response = await fetchWithAuth(`/projects/${projectId}/files/${fileId}/document-date`, {
      method: 'PATCH',
      body: JSON.stringify({ document_date: documentDate }),
    });
    return response.json();
  },

  async getKeyFindings(projectId: number): Promise<{ key_findings: KeyFinding[] }> {
    const response = await fetchWithAuth(`/projects/${projectId}/key_findings`, {
      method: 'GET',
    });
    return response.json();
  },

  async getMoleculeData(projectId: number): Promise<{ molecule: MoleculeData | null }> {
    const response = await fetchWithAuth(`/projects/${projectId}/molecule`, {
      method: 'GET',
    });
    return response.json();
  },

  async getClinicalHighlights(projectId: number): Promise<{ clinical_highlights: ClinicalHighlight[] }> {
    const response = await fetchWithAuth(`/projects/${projectId}/clinical_highlights`, {
      method: 'GET',
    });
    return response.json();
  },

  async getStrategicHighlights(projectId: number): Promise<{ strategic_highlights: StrategicHighlight[] }> {
    const response = await fetchWithAuth(`/projects/${projectId}/strategic_highlights`, {
      method: 'GET',
    });
    return response.json();
  },

  async getRisks(projectId: number): Promise<{ risks: Risk[] }> {
    const response = await fetchWithAuth(`/projects/${projectId}/risks`, {
      method: 'GET',
    });
    return response.json();
  },

  async getAssets(projectId: number): Promise<{ assets: AssetSection[] }> {
    const response = await fetchWithAuth(`/projects/${projectId}/assets`, {
      method: 'GET',
    });
    return response.json();
  },

  async getFileSignedUrl(projectId: number, fileId: number): Promise<{ url: string; filename: string; expires_in: number }> {
    const response = await fetchWithAuth(`/projects/${projectId}/files/${fileId}/signed-url`, {
      method: 'GET',
    });
    return response.json();
  },

  async getSourceUrl(projectId: number, filename: string): Promise<{ url: string; filename: string; file_id: number; expires_in: number }> {
    const response = await fetchWithAuth(`/projects/${projectId}/source-url?filename=${encodeURIComponent(filename)}`, {
      method: 'GET',
    });
    return response.json();
  },

  async askQuestion(projectId: number, data: AskQuestionRequest): Promise<Response> {
    return fetchWithAuth(`/projects/${projectId}/ask`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  async getComments(projectId: number, category?: string, fileId?: number): Promise<{ comments: Comment[] }> {
    const params = new URLSearchParams();
    if (category) params.set('category', category);
    if (fileId !== undefined) params.set('file_id', String(fileId));
    const qs = params.toString();
    const response = await fetchWithAuth(`/projects/${projectId}/comments${qs ? `?${qs}` : ''}`, {
      method: 'GET',
    });
    return response.json();
  },

  async createComment(projectId: number, data: CreateCommentRequest): Promise<Comment> {
    const response = await fetchWithAuth(`/projects/${projectId}/comments`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
    return response.json();
  },

  async deleteComment(projectId: number, commentId: number): Promise<{ message: string; comment_id: number }> {
    const response = await fetchWithAuth(`/projects/${projectId}/comments/${commentId}`, {
      method: 'DELETE',
    });
    return response.json();
  },

  async getCommentCounts(projectId: number): Promise<{ counts: Record<string, number> }> {
    const response = await fetchWithAuth(`/projects/${projectId}/comments/counts`, {
      method: 'GET',
    });
    return response.json();
  },

  async getBenchmarks(projectId: number): Promise<BenchmarkData> {
    const response = await fetchWithAuth(`/projects/${projectId}/benchmarks`, {
      method: 'GET',
    });
    return response.json();
  },

  async getDecisionMetrics(projectId: number): Promise<DecisionMetrics> {
    const response = await fetchWithAuth(`/projects/${projectId}/decision_metrics`, {
      method: 'GET',
    });
    return response.json();
  },

  async getDecisionSupport(projectId: number, overrides?: DecisionSupportOverrides): Promise<DecisionSupportData> {
    const params = new URLSearchParams();
    if (overrides) {
      params.set('overrides', JSON.stringify(overrides));
    }
    const qs = params.toString();
    const response = await fetchWithAuth(`/projects/${projectId}/decision_support${qs ? `?${qs}` : ''}`, {
      method: 'GET',
    });
    return response.json();
  },
};
