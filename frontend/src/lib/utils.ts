// Utility functions for Project Sentinel frontend

import { type ClassValue, clsx } from 'clsx'
import { twMerge } from 'tailwind-merge'
import { format, formatDistanceToNow, isValid } from 'date-fns'
import type { SeverityLevel, ScanStatus } from '../types/api'

// Tailwind CSS class merging utility
export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

// Date formatting utilities
export const formatDate = (dateString: string | Date | undefined): string => {
  if (!dateString) return 'N/A'
  
  const date = typeof dateString === 'string' ? new Date(dateString) : dateString
  if (!isValid(date)) return 'Invalid date'
  
  return format(date, 'MMM dd, yyyy HH:mm')
}

export const formatRelativeTime = (dateString: string | Date | undefined): string => {
  if (!dateString) return 'N/A'
  
  const date = typeof dateString === 'string' ? new Date(dateString) : dateString
  if (!isValid(date)) return 'Invalid date'
  
  return formatDistanceToNow(date, { addSuffix: true })
}

export const formatDuration = (startDate: string | Date, endDate?: string | Date): string => {
  if (!startDate) return 'N/A'
  
  const start = typeof startDate === 'string' ? new Date(startDate) : startDate
  const end = endDate ? (typeof endDate === 'string' ? new Date(endDate) : endDate) : new Date()
  
  if (!isValid(start) || !isValid(end)) return 'Invalid duration'
  
  const durationMs = end.getTime() - start.getTime()
  const seconds = Math.floor(durationMs / 1000)
  const minutes = Math.floor(seconds / 60)
  const hours = Math.floor(minutes / 60)
  
  if (hours > 0) {
    return `${hours}h ${minutes % 60}m`
  } else if (minutes > 0) {
    return `${minutes}m ${seconds % 60}s`
  } else {
    return `${seconds}s`
  }
}

// Address formatting utilities
export const formatAddress = (address: string | undefined, length = 8): string => {
  if (!address) return 'N/A'
  
  if (address.length <= length + 2) return address
  
  const start = address.slice(0, length / 2 + 2) // Include '0x'
  const end = address.slice(-length / 2)
  return `${start}...${end}`
}

export const isValidEthereumAddress = (address: string): boolean => {
  return /^0x[a-fA-F0-9]{40}$/.test(address)
}

// Severity utilities
export const getSeverityColor = (severity: SeverityLevel): string => {
  const colors = {
    critical: 'text-red-700 bg-red-50 border-red-200',
    high: 'text-orange-700 bg-orange-50 border-orange-200',
    medium: 'text-yellow-700 bg-yellow-50 border-yellow-200',
    low: 'text-green-700 bg-green-50 border-green-200',
    info: 'text-gray-700 bg-gray-50 border-gray-200',
  }
  return colors[severity] || colors.info
}

export const getSeverityWeight = (severity: SeverityLevel): number => {
  const weights = { critical: 4, high: 3, medium: 2, low: 1, info: 0 }
  return weights[severity] || 0
}

export const getSeverityIcon = (severity: SeverityLevel): string => {
  const icons = {
    critical: '🔴',
    high: '🟠',
    medium: '🟡',
    low: '🟢',
    info: '🔵',
  }
  return icons[severity] || icons.info
}

// Status utilities
export const getStatusColor = (status: ScanStatus): string => {
  const colors = {
    pending: 'text-yellow-700 bg-yellow-50 border-yellow-200',
    running: 'text-blue-700 bg-blue-50 border-blue-200',
    completed: 'text-green-700 bg-green-50 border-green-200',
    failed: 'text-red-700 bg-red-50 border-red-200',
    timeout: 'text-orange-700 bg-orange-50 border-orange-200',
  }
  return colors[status] || colors.pending
}

export const getStatusIcon = (status: ScanStatus): string => {
  const icons = {
    pending: '⏳',
    running: '🔄',
    completed: '✅',
    failed: '❌',
    timeout: '⏰',
  }
  return icons[status] || icons.pending
}

// Number formatting utilities
export const formatNumber = (num: number | undefined): string => {
  if (num === undefined || num === null) return '0'
  
  if (num >= 1_000_000) {
    return `${(num / 1_000_000).toFixed(1)}M`
  } else if (num >= 1_000) {
    return `${(num / 1_000).toFixed(1)}K`
  } else {
    return num.toString()
  }
}

export const formatPercentage = (value: number, total: number): string => {
  if (total === 0) return '0%'
  return `${Math.round((value / total) * 100)}%`
}

// URL utilities
export const getExplorerUrl = (chainId: number, address: string, type: 'address' | 'tx' = 'address'): string => {
  const explorers: Record<number, string> = {
    1: 'https://etherscan.io',
    11155111: 'https://sepolia.etherscan.io',
    137: 'https://polygonscan.com',
    80001: 'https://mumbai.polygonscan.com',
  }
  
  const baseUrl = explorers[chainId] || explorers[1]
  return `${baseUrl}/${type}/${address}`
}

export const getChainName = (chainId: number): string => {
  const names: Record<number, string> = {
    1: 'Ethereum Mainnet',
    11155111: 'Ethereum Sepolia',
    137: 'Polygon Mainnet',
    80001: 'Polygon Mumbai',
  }
  return names[chainId] || `Chain ${chainId}`
}

// Local storage utilities
export const storage = {
  get: <T>(key: string, defaultValue: T): T => {
    try {
      const item = localStorage.getItem(key)
      return item ? JSON.parse(item) : defaultValue
    } catch {
      return defaultValue
    }
  },
  
  set: <T>(key: string, value: T): void => {
    try {
      localStorage.setItem(key, JSON.stringify(value))
    } catch {
      // Silently fail
    }
  },
  
  remove: (key: string): void => {
    try {
      localStorage.removeItem(key)
    } catch {
      // Silently fail
    }
  },
}

// Debounce utility
export function debounce<T extends (...args: any[]) => any>(
  func: T,
  delay: number
): (...args: Parameters<T>) => void {
  let timeoutId: NodeJS.Timeout
  
  return (...args: Parameters<T>) => {
    clearTimeout(timeoutId)
    timeoutId = setTimeout(() => func(...args), delay)
  }
}

// Copy to clipboard utility
export const copyToClipboard = async (text: string): Promise<boolean> => {
  try {
    await navigator.clipboard.writeText(text)
    return true
  } catch {
    // Fallback for older browsers
    const textArea = document.createElement('textarea')
    textArea.value = text
    textArea.style.position = 'fixed'
    textArea.style.left = '-999999px'
    textArea.style.top = '-999999px'
    document.body.appendChild(textArea)
    textArea.focus()
    textArea.select()
    
    try {
      document.execCommand('copy')
      document.body.removeChild(textArea)
      return true
    } catch {
      document.body.removeChild(textArea)
      return false
    }
  }
}

// File download utility
export const downloadAsFile = (content: string, filename: string, type = 'text/plain'): void => {
  const blob = new Blob([content], { type })
  const url = URL.createObjectURL(blob)
  
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
}

// Search/filter utilities
export const fuzzySearch = (query: string, text: string): boolean => {
  const queryLower = query.toLowerCase()
  const textLower = text.toLowerCase()
  
  let queryIndex = 0
  for (let i = 0; i < textLower.length && queryIndex < queryLower.length; i++) {
    if (textLower[i] === queryLower[queryIndex]) {
      queryIndex++
    }
  }
  
  return queryIndex === queryLower.length
}

// Error handling utilities
export const getErrorMessage = (error: unknown): string => {
  if (error instanceof Error) {
    return error.message
  }
  
  if (typeof error === 'string') {
    return error
  }
  
  if (error && typeof error === 'object' && 'message' in error) {
    return String(error.message)
  }
  
  return 'An unknown error occurred'
}