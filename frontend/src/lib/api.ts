// API client for communicating with the FastAPI backend

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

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
