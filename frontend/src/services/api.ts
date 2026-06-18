import axios from 'axios';

// Get backend URL from environment or fallback to standard API path
const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Automatically inject JWT token from localStorage if available
apiClient.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('access_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

export interface UserProfile {
  id: string;
  email: string;
  is_active: boolean;
}

export interface UploadHistoryItem {
  upload_id: string;
  filename: string;
  file_size_mb: number;
  upload_timestamp: string;
  file_path: string;
  status: string;
  analysis?: {
    analysis_id: string;
    status: 'pending' | 'running' | 'completed' | 'failed';
    progress: number;
    step_description?: string;
    completed_at?: string;
  } | null;
}

export interface UploadResponse {
  upload_id: string;
  filename: string;
  sheets: string[];
}

export interface AnalysisResponse {
  analysis_id: string;
  status: string;
  progress: number;
}

export interface SheetProfile {
  name: string;
  quality_score: number;
  shape: {
    rows: number;
    columns: number;
    total_cells?: number;
  };
  overview: {
    shape: {
      rows: number;
      cols: number;
      columns: number;
    };
    duplicate_rows: number;
    memory_usage_kb: number;
  };
  dtypes: Record<string, string>;
  columns: string[];
  duplicate_rows: number;
  null_percentages: Record<string, number>;
  sample_rows: Record<string, any>[];
  anomalies: {
    outliers: Record<string, { count: number; sample_outliers: any[] }>;
    explanations: Record<string, string>;
  };
}

export interface BusinessRisk {
  category: string;
  target: string;
  detail: string;
  impact: 'High' | 'Medium' | 'Low';
  explanation: string;
  recommendation: string;
}

export interface AnalysisResultData {
  analysis_id: string;
  file_name: string;
  file_size_kb: number;
  total_sheets: number;
  relationships: {
    from_sheet: string;
    from_column: string;
    to_sheet: string;
    to_column: string;
    overlap_percentage: number;
    relationship_type: string;
  }[];
  sheets: SheetProfile[] | Record<string, SheetProfile>;
  business_risks?: BusinessRisk[];
}

export interface AnalysisStatusResponse {
  analysis_id: string;
  status: 'pending' | 'running' | 'completed' | 'failed';
  progress: number;
  step_description?: string;
  error?: string;
  results?: AnalysisResultData;
  result?: AnalysisResultData; // Fallback key
}

export interface ChatMessageResponse {
  response: string;
  session_id: string;
  code?: string;
  stdout?: string;
  charts?: any[];
  error?: string;
}

export const apiService = {
  /**
   * Upload an Excel file (.xlsx, .xls) to the server
   */
  async uploadFile(file: File): Promise<UploadResponse> {
    const formData = new FormData();
    formData.append('file', file);
    const response = await apiClient.post<UploadResponse>('/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },

  /**
   * Initialize a full workbook analysis pipeline with custom metadata
   */
  async startAnalysis(
    uploadId: string,
    companyName: string,
    reportingPeriod: string
  ): Promise<AnalysisResponse> {
    const response = await apiClient.post<AnalysisResponse>('/analyze', {
      upload_id: uploadId,
      company_name: companyName,
      reporting_period: reportingPeriod,
    });
    return response.data;
  },

  /**
   * Check workbook analysis progress or retrieve results
   */
  async checkAnalysisStatus(analysisId: string): Promise<AnalysisStatusResponse> {
    const response = await apiClient.get<AnalysisStatusResponse>(`/analyze/${analysisId}`);
    return response.data;
  },

  /**
   * Send a natural language query to chat agent with safe sandbox execution
   */
  async sendChatMessage(
    uploadId: string,
    sessionId: string | null,
    message: string
  ): Promise<ChatMessageResponse> {
    const response = await apiClient.post<ChatMessageResponse>('/chat', {
      upload_id: uploadId,
      session_id: sessionId,
      message: message,
    });
    return response.data;
  },

  /**
   * Run custom Python code in the sandbox environment
   */
  async runSandboxCode(code: string): Promise<{ stdout: string; error?: string }> {
    const response = await apiClient.post('/chat/sandbox/run', { code });
    return response.data;
  },

  /**
   * Download a professional report in PDF, DOCX, or XLSX formats
   */
  async downloadReport(analysisId: string, format: 'pdf' | 'docx' | 'xlsx'): Promise<Blob> {
    const response = await apiClient.get(`/report/${analysisId}/download`, {
      params: { format },
      responseType: 'blob',
    });
    return response.data;
  },

  /**
   * Register a new user
   */
  async register(email: string, password: string): Promise<any> {
    const response = await apiClient.post('/auth/register', { email, password });
    return response.data;
  },

  /**
   * Login user to get JWT token
   */
  async login(email: string, password: string): Promise<{ access_token: string; token_type: string }> {
    const response = await apiClient.post<{ access_token: string; token_type: string }>('/auth/login', { email, password });
    return response.data;
  },

  /**
   * Fetch profile metadata for the current user
   */
  async getProfile(): Promise<UserProfile> {
    const response = await apiClient.get<UserProfile>('/auth/me');
    return response.data;
  },

  /**
   * Fetch recent file uploads and their analysis status
   */
  async listUploads(limit = 10): Promise<{ uploads: UploadHistoryItem[]; total: number }> {
    const response = await apiClient.get<{ uploads: UploadHistoryItem[]; total: number }>('/uploads', {
      params: { limit }
    });
    return response.data;
  },

  /**
   * Delete an uploaded workbook and its associated analyses/sessions
   */
  async deleteUpload(uploadId: string): Promise<{ status: string; message: string }> {
    const response = await apiClient.delete<{ status: string; message: string }>(`/upload/${uploadId}`);
    return response.data;
  },
};
