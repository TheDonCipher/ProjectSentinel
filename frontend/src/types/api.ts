// API response types for Project Sentinel

export type SeverityLevel = 'critical' | 'high' | 'medium' | 'low' | 'info'
export type ConfidenceLevel = 'high' | 'medium' | 'low'
export type ScanStatus = 'pending' | 'running' | 'completed' | 'failed' | 'timeout'
export type TargetType = 'contract_address' | 'block_range'

// Base API response structure
export interface ApiResponse<T> {
  data?: T
  error?: {
    code: number
    message: string
    details?: string
  }
}

// Pagination
export interface PaginationMeta {
  page: number
  page_size: number
  total_items: number
  total_pages: number
  has_next: boolean
  has_previous: boolean
}

export interface PaginatedResponse<T> {
  items: T[]
  meta: PaginationMeta
}

// Scan types
export interface ScanCreate {
  target_type: TargetType
  chain_id: number
  target_identifier: string
}

export interface ScanSummary {
  total_findings: number
  by_severity: Record<SeverityLevel, number>
}

export interface Scan {
  id: string
  user_id: number
  chain_id: number
  contract_id?: string
  target_type: TargetType
  target_identifier: string
  status: ScanStatus
  created_at: string
  updated_at?: string
  started_at?: string
  completed_at?: string
  summary?: ScanSummary
  error_message?: string
  retry_count: number
}

export interface ScanCreateResponse {
  scan_id: string
  status: ScanStatus
  message: string
}

export interface ScanList {
  id: string
  target_type: TargetType
  target_identifier: string
  status: ScanStatus
  created_at: string
  completed_at?: string
  total_findings: number
}

// Finding types
export interface FindingLocation {
  function?: string
  line_number?: number
  pc?: number
  source_map?: string
}

export interface FindingEvidence {
  snippet?: string
  call_trace?: string[]
  transaction_sequence?: string[]
  symbolic_execution_trace?: Record<string, any>
}

export interface FindingRemediation {
  recommendation: string
  resource_url?: string
}

export interface Finding {
  id: string
  scan_id: string
  contract_address: string
  vulnerability_id: string
  detector_name: string
  title: string
  description: string
  severity: SeverityLevel
  confidence: ConfidenceLevel
  location?: FindingLocation
  evidence?: FindingEvidence
  remediation?: FindingRemediation
  severity_override?: SeverityLevel
  is_false_positive: boolean
  notes?: string
  created_at: string
  updated_at?: string
}

export interface FindingUpdate {
  severity_override?: SeverityLevel
  is_false_positive?: boolean
  notes?: string
}

export interface FindingsList {
  id: string
  vulnerability_id: string
  title: string
  severity: SeverityLevel
  confidence: ConfidenceLevel
  detector_name: string
  is_false_positive: boolean
  created_at: string
}

export interface FindingsSummary {
  total: number
  critical: number
  high: number
  medium: number
  low: number
  info: number
  false_positives: number
}

// Contract types
export interface Contract {
  id: string
  address: string
  chain_id: number
  deployment_block?: number
  deployment_transaction?: string
  first_seen: string
  last_scanned?: string
  scan_count: number
  name?: string
  source_available: boolean
  is_verified: boolean
  total_findings: number
  latest_findings_summary?: FindingsSummary
  created_at: string
  updated_at?: string
}

export interface ContractList {
  id: string
  address: string
  chain_id: number
  name?: string
  last_scanned?: string
  scan_count: number
  total_findings: number
  is_verified: boolean
}

export interface ContractReport {
  contract_address: string
  chain_id: number
  scan_summary: {
    status: string
    total_findings: number
    severity_counts: Record<SeverityLevel, number>
  }
  findings: Array<{
    vulnerability: {
      type: string
      swc_id: string
      severity: SeverityLevel
      description: string
      location?: FindingLocation
      evidence?: FindingEvidence
    }
    analysis_metadata: {
      engine_version: string
      detector_id?: string
      analysis_timestamp?: string
    }
  }>
  last_analysis: string
  analysis_engine_version: string
  analyzers_used: string[]
}

export interface ContractUpdate {
  name?: string
  source_available?: boolean
  is_verified?: boolean
}

// Vulnerability types
export interface VulnerabilityDefinition {
  id: string
  name: string
  swc_id: string
  severity: SeverityLevel
  description: string
  description_md?: string
  exploitation_md?: string
  remediation_md?: string
  references?: string[]
  created_at: string
  updated_at?: string
}

export interface VulnerabilityList {
  id: string
  name: string
  swc_id: string
  severity: SeverityLevel
  description: string
}

export interface VulnerabilityStats {
  vulnerability_id: string
  name: string
  total_findings: number
  affected_contracts: number
  severity_distribution: Record<SeverityLevel, number>
}

// Chain types
export interface Chain {
  id: number
  name: string
  chain_id: number
  rpc_url?: string
  explorer_url?: string
  is_active: boolean
}

// User types
export interface User {
  id: number
  email: string
  is_active: boolean
  created_at: string
  updated_at?: string
}

// Health check
export interface HealthCheck {
  status: string
  timestamp: string
  version: string
  service: string
  environment?: string
  components?: Record<string, {
    status: string
    url?: string
    error?: string
  }>
}