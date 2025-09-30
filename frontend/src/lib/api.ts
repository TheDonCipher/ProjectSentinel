// API client for Project Sentinel backend

import axios, { AxiosInstance, AxiosError } from 'axios'
import { toast } from 'react-hot-toast'
import type { 
  ApiResponse, 
  PaginatedResponse,
  Scan, 
  ScanCreate, 
  ScanCreateResponse,
  ScanList,
  Finding,
  FindingUpdate,
  FindingsList,
  FindingsSummary,
  Contract,
  ContractList,
  ContractReport,
  ContractUpdate,
  VulnerabilityDefinition,
  VulnerabilityList,
  VulnerabilityStats,
  HealthCheck
} from '../types/api'

// API base URL from environment or default
const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1'

// Create axios instance
const apiClient: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Token management
export const setAuthToken = (token: string | null) => {
  if (token) {
    apiClient.defaults.headers.common['Authorization'] = `Bearer ${token}`
    localStorage.setItem('sentinel_api_key', token)
  } else {
    delete apiClient.defaults.headers.common['Authorization']
    localStorage.removeItem('sentinel_api_key')
  }
}

// Initialize token from localStorage
const storedToken = localStorage.getItem('sentinel_api_key')
if (storedToken) {
  setAuthToken(storedToken)
}

// Request interceptor
apiClient.interceptors.request.use(
  (config) => {
    // Add request timestamp for debugging
    config.metadata = { startTime: new Date() }
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// Response interceptor for error handling
apiClient.interceptors.response.use(
  (response) => {
    // Log request timing in development
    if (import.meta.env.DEV && response.config.metadata) {
      const duration = new Date().getTime() - response.config.metadata.startTime.getTime()
      console.log(`API ${response.config.method?.toUpperCase()} ${response.config.url}: ${duration}ms`)
    }
    return response
  },
  (error: AxiosError) => {
    if (error.response) {
      // Server responded with error status
      const { status, data } = error.response
      
      switch (status) {
        case 401:
          toast.error('Authentication failed. Please check your API key.')
          setAuthToken(null) // Clear invalid token
          break
        case 403:
          toast.error('Access forbidden. You don\'t have permission for this action.')
          break
        case 404:
          toast.error('Resource not found.')
          break
        case 422:
          // Validation errors
          if (data && typeof data === 'object' && 'detail' in data) {
            toast.error(`Validation error: ${data.detail}`)
          } else {
            toast.error('Invalid request data.')
          }
          break
        case 429:
          toast.error('Too many requests. Please try again later.')
          break
        case 500:
          toast.error('Server error. Please try again later.')
          break
        default:
          if (data && typeof data === 'object' && 'error' in data) {
            toast.error(data.error.message || 'An error occurred')
          } else {
            toast.error('An unexpected error occurred')
          }
      }
    } else if (error.request) {
      // Network error
      toast.error('Network error. Please check your connection.')
    } else {
      // Other error
      toast.error('An unexpected error occurred')
    }
    
    return Promise.reject(error)
  }
)

// API endpoints

// Health check (no auth required)
export const healthApi = {
  check: (): Promise<HealthCheck> =>
    apiClient.get('/health').then(res => res.data),
  
  detailed: (): Promise<HealthCheck> =>
    apiClient.get('/health/detailed').then(res => res.data),
}

// Scans API
export const scansApi = {
  create: (data: ScanCreate): Promise<ScanCreateResponse> =>
    apiClient.post('/scans', data).then(res => res.data),
  
  get: (scanId: string): Promise<Scan> =>
    apiClient.get(`/scans/${scanId}`).then(res => res.data),
  
  list: (params?: {
    page?: number
    page_size?: number
    status?: string
    target_type?: string
  }): Promise<PaginatedResponse<ScanList>> =>
    apiClient.get('/scans', { params }).then(res => res.data),
  
  updateStatus: (scanId: string, data: { status: string; error_message?: string }): Promise<Scan> =>
    apiClient.patch(`/scans/${scanId}/status`, data).then(res => res.data),
}

// Findings API
export const findingsApi = {
  listByScan: (scanId: string, params?: {
    page?: number
    page_size?: number
    severity?: string
    vulnerability_type?: string
    include_false_positives?: boolean
  }): Promise<PaginatedResponse<FindingsList>> =>
    apiClient.get(`/findings/scan/${scanId}`, { params }).then(res => res.data),
  
  get: (findingId: string): Promise<Finding> =>
    apiClient.get(`/findings/${findingId}`).then(res => res.data),
  
  update: (findingId: string, data: FindingUpdate): Promise<Finding> =>
    apiClient.patch(`/findings/${findingId}`, data).then(res => res.data),
  
  getSummary: (scanId: string): Promise<FindingsSummary> =>
    apiClient.get(`/findings/scan/${scanId}/summary`).then(res => res.data),
}

// Contracts API
export const contractsApi = {
  list: (params?: {
    page?: number
    page_size?: number
    chain_id?: number
    verified_only?: boolean
    has_findings?: boolean
  }): Promise<PaginatedResponse<ContractList>> =>
    apiClient.get('/contracts', { params }).then(res => res.data),
  
  get: (chainId: number, address: string): Promise<Contract> =>
    apiClient.get(`/contracts/${chainId}/${address}`).then(res => res.data),
  
  getReport: (chainId: number, address: string): Promise<ContractReport> =>
    apiClient.get(`/contracts/${chainId}/${address}/report`).then(res => res.data),
  
  update: (chainId: number, address: string, data: ContractUpdate): Promise<Contract> =>
    apiClient.patch(`/contracts/${chainId}/${address}`, data).then(res => res.data),
}

// Vulnerabilities API
export const vulnerabilitiesApi = {
  list: (params?: {
    page?: number
    page_size?: number
    severity?: string
    swc_id?: string
  }): Promise<PaginatedResponse<VulnerabilityList>> =>
    apiClient.get('/vulnerabilities', { params }).then(res => res.data),
  
  get: (vulnerabilityId: string): Promise<VulnerabilityDefinition> =>
    apiClient.get(`/vulnerabilities/${vulnerabilityId}`).then(res => res.data),
  
  getStats: (): Promise<VulnerabilityStats[]> =>
    apiClient.get('/vulnerabilities/stats/summary').then(res => res.data),
  
  getBySWC: (swcId: string): Promise<VulnerabilityDefinition[]> =>
    apiClient.get(`/vulnerabilities/swc/${swcId}`).then(res => res.data),
}

// Export default client for custom requests
export default apiClient