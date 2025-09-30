import React, { useState } from 'react'
import { Helmet } from 'react-helmet-async'
import { Plus, Search, Filter, RefreshCw, Eye } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { useScans, useCreateScan } from '../hooks/useApi'
import Card, { CardHeader, CardTitle, CardDescription, CardContent } from '../components/ui/Card'
import Button from '../components/ui/Button'
import Badge from '../components/ui/Badge'
import LoadingSpinner from '../components/ui/LoadingSpinner'
import { formatRelativeTime, formatAddress, getChainName } from '../lib/utils'
import type { ScanCreate, TargetType } from '../types/api'

const Scans: React.FC = () => {
  const navigate = useNavigate()
  const [page, setPage] = useState(1)
  const [statusFilter, setStatusFilter] = useState<string>('')
  const [showCreateForm, setShowCreateForm] = useState(false)

  // Fetch scans
  const { data: scansData, isLoading, refetch } = useScans({
    page,
    page_size: 10,
    status: statusFilter || undefined,
  })

  // Create scan mutation
  const createScanMutation = useCreateScan()

  const scans = scansData?.items || []
  const meta = scansData?.meta

  const handleCreateScan = (scanData: ScanCreate) => {
    createScanMutation.mutate(scanData, {
      onSuccess: () => {
        setShowCreateForm(false)
        refetch()
      },
    })
  }

  const handleViewScan = (scanId: string) => {
    navigate(`/scans/${scanId}`)
  }

  if (isLoading && scans.length === 0) {
    return (
      <div className="flex items-center justify-center h-64">
        <LoadingSpinner size="lg" text="Loading scans..." />
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <Helmet>
        <title>Scans - Project Sentinel</title>
      </Helmet>

      {/* Page header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-gray-900">Vulnerability Scans</h1>
          <p className="text-gray-600 mt-1">
            Manage and monitor your smart contract security analyses
          </p>
        </div>
        
        <div className="flex space-x-3">
          <Button 
            variant="outline" 
            icon={RefreshCw} 
            onClick={() => refetch()}
            loading={isLoading}
          >
            Refresh
          </Button>
          <Button 
            icon={Plus}
            onClick={() => setShowCreateForm(true)}
          >
            New Scan
          </Button>
        </div>
      </div>

      {/* Filters and search */}
      <Card>
        <CardContent padding="sm">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between space-y-3 sm:space-y-0">
            <div className="flex items-center space-x-3">
              <div className="relative">
                <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-gray-400" />
                <input
                  type="text"
                  placeholder="Search scans..."
                  className="input-field pl-10 w-64"
                />
              </div>
              
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="input-field w-32"
              >
                <option value="">All Status</option>
                <option value="pending">Pending</option>
                <option value="running">Running</option>
                <option value="completed">Completed</option>
                <option value="failed">Failed</option>
                <option value="timeout">Timeout</option>
              </select>
            </div>
            
            <div className="flex items-center space-x-2">
              <Filter className="h-4 w-4 text-gray-400" />
              <span className="text-sm text-gray-600">
                {meta?.total_items || 0} total scans
              </span>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Scans list */}
      <Card>
        <CardHeader>
          <CardTitle>Recent Scans</CardTitle>
          <CardDescription>
            Your vulnerability scan history and results
          </CardDescription>
        </CardHeader>
        
        <CardContent>
          {scans.length > 0 ? (
            <div className="space-y-4">
              {scans.map((scan) => (
                <div 
                  key={scan.id}
                  className="border border-gray-200 rounded-lg p-4 hover:bg-gray-50 transition-colors"
                >
                  <div className="flex items-center justify-between">
                    <div className="flex-1">
                      <div className="flex items-center space-x-3 mb-2">
                        <Badge status={scan.status} size="sm">
                          {scan.status}
                        </Badge>
                        
                        <span className="text-sm text-gray-500">
                          {getChainName(scan.chain_id)}
                        </span>
                        
                        <span className="text-sm text-gray-500">
                          {scan.target_type === 'contract_address' ? 'Contract' : 'Block Range'}
                        </span>
                      </div>
                      
                      <div className="mb-2">
                        <p className="font-mono text-sm text-gray-900">
                          {scan.target_type === 'contract_address' 
                            ? formatAddress(scan.target_identifier, 16)
                            : scan.target_identifier
                          }
                        </p>
                      </div>
                      
                      <div className="flex items-center space-x-4 text-xs text-gray-500">
                        <span>Created {formatRelativeTime(scan.created_at)}</span>
                        {scan.completed_at && (
                          <span>Completed {formatRelativeTime(scan.completed_at)}</span>
                        )}
                        {scan.total_findings > 0 && (
                          <span className="font-medium text-red-600">
                            {scan.total_findings} findings
                          </span>
                        )}
                      </div>
                    </div>
                    
                    <div className="flex items-center space-x-2">
                      <Button
                        variant="outline"
                        size="sm"
                        icon={Eye}
                        onClick={() => handleViewScan(scan.id)}
                      >
                        View Details
                      </Button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-center py-12">
              <Search className="h-12 w-12 text-gray-400 mx-auto mb-4" />
              <h3 className="text-lg font-medium text-gray-900 mb-2">
                No scans found
              </h3>
              <p className="text-gray-500 mb-6">
                {statusFilter 
                  ? `No scans with status "${statusFilter}"` 
                  : 'Get started by creating your first vulnerability scan'
                }
              </p>
              <Button onClick={() => setShowCreateForm(true)}>
                Create First Scan
              </Button>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Pagination */}
      {meta && meta.total_pages > 1 && (
        <Card>
          <CardContent padding="sm">
            <div className="flex items-center justify-between">
              <div className="text-sm text-gray-600">
                Showing {((meta.page - 1) * meta.page_size) + 1} to {Math.min(meta.page * meta.page_size, meta.total_items)} of {meta.total_items} scans
              </div>
              
              <div className="flex items-center space-x-2">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={!meta.has_previous}
                  onClick={() => setPage(page - 1)}
                >
                  Previous
                </Button>
                
                <span className="text-sm text-gray-600">
                  Page {meta.page} of {meta.total_pages}
                </span>
                
                <Button
                  variant="outline"
                  size="sm"
                  disabled={!meta.has_next}
                  onClick={() => setPage(page + 1)}
                >
                  Next
                </Button>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Create scan modal */}
      {showCreateForm && (
        <CreateScanModal
          onClose={() => setShowCreateForm(false)}
          onSubmit={handleCreateScan}
          loading={createScanMutation.isPending}
        />
      )}
    </div>
  )
}

// Create Scan Modal Component
interface CreateScanModalProps {
  onClose: () => void
  onSubmit: (data: ScanCreate) => void
  loading: boolean
}

const CreateScanModal: React.FC<CreateScanModalProps> = ({ onClose, onSubmit, loading }) => {
  const [targetType, setTargetType] = useState<TargetType>('contract_address')
  const [chainId, setChainId] = useState(1)
  const [targetIdentifier, setTargetIdentifier] = useState('')

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!targetIdentifier.trim()) return

    onSubmit({
      target_type: targetType,
      chain_id: chainId,
      target_identifier: targetIdentifier.trim(),
    })
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black bg-opacity-50">
      <Card className="w-full max-w-md mx-4">
        <CardHeader>
          <CardTitle>Create New Scan</CardTitle>
          <CardDescription>
            Start a new vulnerability analysis
          </CardDescription>
        </CardHeader>
        
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Target Type
              </label>
              <select
                value={targetType}
                onChange={(e) => setTargetType(e.target.value as TargetType)}
                className="input-field"
              >
                <option value="contract_address">Contract Address</option>
                <option value="block_range">Block Range</option>
              </select>
            </div>
            
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Blockchain Network
              </label>
              <select
                value={chainId}
                onChange={(e) => setChainId(Number(e.target.value))}
                className="input-field"
              >
                <option value={1}>Ethereum Mainnet</option>
                <option value={11155111}>Ethereum Sepolia</option>
                <option value={137}>Polygon Mainnet</option>
              </select>
            </div>
            
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                {targetType === 'contract_address' ? 'Contract Address' : 'Block Range'}
              </label>
              <input
                type="text"
                value={targetIdentifier}
                onChange={(e) => setTargetIdentifier(e.target.value)}
                placeholder={
                  targetType === 'contract_address' 
                    ? '0x...' 
                    : '18000000-18001000'
                }
                className="input-field"
                required
              />
              <p className="text-xs text-gray-500 mt-1">
                {targetType === 'contract_address' 
                  ? 'Enter the Ethereum contract address to analyze'
                  : 'Enter block range in format: start-end (max 10,000 blocks)'
                }
              </p>
            </div>
            
            <div className="flex space-x-3 pt-4">
              <Button
                type="button"
                variant="outline"
                onClick={onClose}
                className="flex-1"
              >
                Cancel
              </Button>
              <Button
                type="submit"
                loading={loading}
                className="flex-1"
              >
                Start Scan
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  )
}

export default Scans