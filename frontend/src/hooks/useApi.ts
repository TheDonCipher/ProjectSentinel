// Custom hooks for API interactions using React Query

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { toast } from 'react-hot-toast'
import {
  scansApi,
  findingsApi,
  contractsApi,
  vulnerabilitiesApi,
  healthApi,
} from '../lib/api'
import type {
  ScanCreate,
  FindingUpdate,
  ContractUpdate,
} from '../types/api'

// Query keys
export const queryKeys = {
  health: ['health'],
  scans: ['scans'],
  scan: (id: string) => ['scans', id],
  scanFindings: (id: string) => ['scans', id, 'findings'],
  scanFindingsSummary: (id: string) => ['scans', id, 'findings', 'summary'],
  findings: ['findings'],
  finding: (id: string) => ['findings', id],
  contracts: ['contracts'],
  contract: (chainId: number, address: string) => ['contracts', chainId, address],
  contractReport: (chainId: number, address: string) => ['contracts', chainId, address, 'report'],
  vulnerabilities: ['vulnerabilities'],
  vulnerability: (id: string) => ['vulnerabilities', id],
  vulnerabilityStats: ['vulnerabilities', 'stats'],
}

// Health hooks
export const useHealth = () => {
  return useQuery({
    queryKey: queryKeys.health,
    queryFn: healthApi.check,
    refetchInterval: 30000, // Refetch every 30 seconds
  })
}

// Scan hooks
export const useScans = (params?: {
  page?: number
  page_size?: number
  status?: string
  target_type?: string
}) => {
  return useQuery({
    queryKey: [...queryKeys.scans, params],
    queryFn: () => scansApi.list(params),
  })
}

export const useScan = (scanId: string | undefined) => {
  return useQuery({
    queryKey: queryKeys.scan(scanId!),
    queryFn: () => scansApi.get(scanId!),
    enabled: !!scanId,
    refetchInterval: (data) => {
      // Auto-refresh running scans every 5 seconds
      return data?.status === 'running' || data?.status === 'pending' ? 5000 : false
    },
  })
}

export const useCreateScan = () => {
  const queryClient = useQueryClient()
  
  return useMutation({
    mutationFn: (data: ScanCreate) => scansApi.create(data),
    onSuccess: (data) => {
      toast.success('Scan created successfully')
      queryClient.invalidateQueries({ queryKey: queryKeys.scans })
    },
    onError: () => {
      toast.error('Failed to create scan')
    },
  })
}

// Finding hooks
export const useScanFindings = (scanId: string | undefined, params?: {
  page?: number
  page_size?: number
  severity?: string
  vulnerability_type?: string
  include_false_positives?: boolean
}) => {
  return useQuery({
    queryKey: [...queryKeys.scanFindings(scanId!), params],
    queryFn: () => findingsApi.listByScan(scanId!, params),
    enabled: !!scanId,
  })
}

export const useFinding = (findingId: string | undefined) => {
  return useQuery({
    queryKey: queryKeys.finding(findingId!),
    queryFn: () => findingsApi.get(findingId!),
    enabled: !!findingId,
  })
}

export const useFindingsSummary = (scanId: string | undefined) => {
  return useQuery({
    queryKey: queryKeys.scanFindingsSummary(scanId!),
    queryFn: () => findingsApi.getSummary(scanId!),
    enabled: !!scanId,
  })
}

export const useUpdateFinding = () => {
  const queryClient = useQueryClient()
  
  return useMutation({
    mutationFn: ({ findingId, data }: { findingId: string; data: FindingUpdate }) =>
      findingsApi.update(findingId, data),
    onSuccess: (data) => {
      toast.success('Finding updated successfully')
      queryClient.invalidateQueries({ queryKey: queryKeys.finding(data.id) })
      queryClient.invalidateQueries({ queryKey: queryKeys.scanFindings(data.scan_id) })
      queryClient.invalidateQueries({ queryKey: queryKeys.scanFindingsSummary(data.scan_id) })
    },
    onError: () => {
      toast.error('Failed to update finding')
    },
  })
}

// Contract hooks
export const useContracts = (params?: {
  page?: number
  page_size?: number
  chain_id?: number
  verified_only?: boolean
  has_findings?: boolean
}) => {
  return useQuery({
    queryKey: [...queryKeys.contracts, params],
    queryFn: () => contractsApi.list(params),
  })
}

export const useContract = (chainId: number | undefined, address: string | undefined) => {
  return useQuery({
    queryKey: queryKeys.contract(chainId!, address!),
    queryFn: () => contractsApi.get(chainId!, address!),
    enabled: !!chainId && !!address,
  })
}

export const useContractReport = (chainId: number | undefined, address: string | undefined) => {
  return useQuery({
    queryKey: queryKeys.contractReport(chainId!, address!),
    queryFn: () => contractsApi.getReport(chainId!, address!),
    enabled: !!chainId && !!address,
  })
}

export const useUpdateContract = () => {
  const queryClient = useQueryClient()
  
  return useMutation({
    mutationFn: ({ chainId, address, data }: { 
      chainId: number
      address: string
      data: ContractUpdate 
    }) => contractsApi.update(chainId, address, data),
    onSuccess: (data) => {
      toast.success('Contract updated successfully')
      queryClient.invalidateQueries({ 
        queryKey: queryKeys.contract(data.chain_id, data.address) 
      })
      queryClient.invalidateQueries({ queryKey: queryKeys.contracts })
    },
    onError: () => {
      toast.error('Failed to update contract')
    },
  })
}

// Vulnerability hooks
export const useVulnerabilities = (params?: {
  page?: number
  page_size?: number
  severity?: string
  swc_id?: string
}) => {
  return useQuery({
    queryKey: [...queryKeys.vulnerabilities, params],
    queryFn: () => vulnerabilitiesApi.list(params),
  })
}

export const useVulnerability = (vulnerabilityId: string | undefined) => {
  return useQuery({
    queryKey: queryKeys.vulnerability(vulnerabilityId!),
    queryFn: () => vulnerabilitiesApi.get(vulnerabilityId!),
    enabled: !!vulnerabilityId,
  })
}

export const useVulnerabilityStats = () => {
  return useQuery({
    queryKey: queryKeys.vulnerabilityStats,
    queryFn: vulnerabilitiesApi.getStats,
  })
}