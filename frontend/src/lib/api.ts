// API client for communicating with the FastAPI backend

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api';

// Token management
const TOKEN_KEY = 'auth_token';

export const getToken = (): string | null => {
  return localStorage.getItem(TOKEN_KEY);
};

export const setToken = (token: string): void => {
  localStorage.setItem(TOKEN_KEY, token);
};

export const removeToken = (): void => {
  localStorage.removeItem(TOKEN_KEY);
};

// API error class
export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
    this.name = 'ApiError';
  }
}

// Base fetch wrapper with auth
async function fetchWithAuth(
  endpoint: string,
  options: RequestInit = {}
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
  token_type: string;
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
  async upload(file: File): Promise<UploadResponse> {
    const formData = new FormData();
    formData.append('file', file);

    const response = await fetchWithAuth('/upload', {
      method: 'POST',
      body: formData,
    });
    return response.json();
  },

  async list(): Promise<FilesResponse> {
    const response = await fetchWithAuth('/files', {
      method: 'GET',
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
export interface Project {
  id: number;
  name: string;
  description: string | null;
  created_at: string;
  updated_at?: string;
  file_count: number;
}

export interface ProjectFile {
  id: number;
  filename: string;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  error_message: string | null;
  uploaded_at: string;
  processed_at: string | null;
  chunk_count?: number;
}

export interface ProjectDetail extends Omit<Project, 'file_count'> {
  files: ProjectFile[];
}

export interface KeyFinding {
  id: number;
  content: string;
  chunk_type: string;
  section_heading: string | null;
  page: number | null;
  source: string | null;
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
  source?: string;
}

export interface StrategicHighlight {
  id: number;
  content: string;
  category?: string;
  importance?: string;
  actionable_insight?: string;
  source?: string;
}

export interface Risk {
  id: number;
  content: string;
  category?: string;
  severity?: string;
  evidence?: string;
  mitigation?: string;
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
  tags?: string[];
}

export interface AssetSection {
  category: string;
  description: string;
  items: AssetItem[];
  icon?: string;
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

  async uploadFile(projectId: number, file: File): Promise<{ id: number; filename: string; status: string; message: string }> {
    const formData = new FormData();
    formData.append('file', file);

    const response = await fetchWithAuth(`/projects/${projectId}/files`, {
      method: 'POST',
      body: formData,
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
};
