import React, { useState } from 'react'
import { Helmet } from 'react-helmet-async'
import { Search, Filter, ExternalLink, Eye, AlertTriangle } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { useContracts } from '../hooks/useApi'
import Card, { CardHeader, CardTitle, CardDescription, CardContent } from '../components/ui/Card'
import Button from '../components/ui/Button'
import Badge from '../components/ui/Badge'
import LoadingSpinner from '../components/ui/LoadingSpinner'
import { 
  formatRelativeTime, 
  formatAddress, 
  getChainName,
  getExplorerUrl 
} from '../lib/utils'

const Contracts: React.FC = () => {
  const navigate = useNavigate()
  const [page, setPage] = useState(1)
  const [chainFilter, setChainFilter] = useState<number | undefined>()
  const [verifiedOnly, setVerifiedOnly] = useState(false)
  const [hasFindingsFilter, setHasFindingsFilter] = useState<boolean | undefined>()

  // Fetch contracts
  const { data: contractsData, isLoading } = useContracts({
    page,
    page_size: 12,
    chain_id: chainFilter,
    verified_only: verifiedOnly,
    has_findings: hasFindingsFilter,
  })

  const contracts = contractsData?.items || []
  const meta = contractsData?.meta

  const handleViewContract = (chainId: number, address: string) => {
    navigate(`/contracts/${chainId}/${address}`)
  }

  const handleOpenExplorer = (chainId: number, address: string) => {
    const explorerUrl = getExplorerUrl(chainId, address)
    window.open(explorerUrl, '_blank')
  }

  if (isLoading && contracts.length === 0) {
    return (
      <div className="flex items-center justify-center h-64">
        <LoadingSpinner size="lg" text="Loading contracts..." />
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <Helmet>
        <title>Contracts - Project Sentinel</title>
      </Helmet>

      {/* Page header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-gray-900">Smart Contracts</h1>
          <p className="text-gray-600 mt-1">
            Browse and manage analyzed smart contracts
          </p>
        </div>
      </div>

      {/* Filters */}
      <Card>
        <CardContent padding="sm">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between space-y-3 sm:space-y-0">
            <div className="flex items-center space-x-3">
              <div className="relative">
                <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-gray-400" />
                <input
                  type="text"
                  placeholder="Search contracts..."
                  className="input-field pl-10 w-64"
                />
              </div>
              
              <select
                value={chainFilter || ''}
                onChange={(e) => setChainFilter(e.target.value ? Number(e.target.value) : undefined)}
                className="input-field w-40"
              >
                <option value="">All Chains</option>
                <option value={1}>Ethereum</option>
                <option value={137}>Polygon</option>
                <option value={11155111}>Sepolia</option>
              </select>
              
              <select
                value={hasFindingsFilter === undefined ? '' : hasFindingsFilter.toString()}
                onChange={(e) => {
                  const value = e.target.value
                  setHasFindingsFilter(value === '' ? undefined : value === 'true')
                }}
                className="input-field w-36"
              >
                <option value="">All Contracts</option>
                <option value="true">With Findings</option>
                <option value="false">Secure</option>
              </select>
              
              <label className="flex items-center space-x-2">
                <input
                  type="checkbox"
                  checked={verifiedOnly}
                  onChange={(e) => setVerifiedOnly(e.target.checked)}
                  className="rounded border-gray-300 text-sentinel-600 focus:ring-sentinel-500"
                />
                <span className="text-sm text-gray-700">Verified only</span>
              </label>
            </div>
            
            <div className="flex items-center space-x-2">
              <Filter className="h-4 w-4 text-gray-400" />
              <span className="text-sm text-gray-600">
                {meta?.total_items || 0} total contracts
              </span>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Contracts grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {contracts.map((contract) => (
          <Card key={`${contract.chain_id}-${contract.address}`} hover>
            <CardHeader>
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  <div className="flex items-center space-x-2 mb-2">
                    <Badge variant="secondary" size="sm">
                      {getChainName(contract.chain_id)}
                    </Badge>
                    {contract.is_verified && (
                      <Badge variant="success" size="sm">
                        Verified
                      </Badge>
                    )}
                  </div>
                  
                  <CardTitle level={4}>
                    {contract.name || 'Unnamed Contract'}
                  </CardTitle>
                  
                  <p className="font-mono text-sm text-gray-600 mt-1">
                    {formatAddress(contract.address)}
                  </p>
                </div>
                
                <Button
                  variant="ghost"
                  size="sm"
                  icon={ExternalLink}
                  onClick={() => handleOpenExplorer(contract.chain_id, contract.address)}
                />
              </div>
            </CardHeader>
            
            <CardContent>
              <div className="space-y-3">
                {/* Stats */}
                <div className="flex items-center justify-between text-sm">
                  <span className="text-gray-500">Scans</span>
                  <span className="font-medium">{contract.scan_count}</span>
                </div>
                
                <div className="flex items-center justify-between text-sm">
                  <span className="text-gray-500">Findings</span>
                  <div className="flex items-center space-x-2">
                    <span className="font-medium">{contract.total_findings}</span>
                    {contract.total_findings > 0 && (
                      <AlertTriangle className="h-4 w-4 text-orange-500" />
                    )}
                  </div>
                </div>
                
                <div className="flex items-center justify-between text-sm">
                  <span className="text-gray-500">Last Scan</span>
                  <span className="font-medium">
                    {contract.last_scanned 
                      ? formatRelativeTime(contract.last_scanned)
                      : 'Never'
                    }
                  </span>
                </div>
                
                {/* Action button */}
                <Button
                  variant="outline"
                  size="sm"
                  icon={Eye}
                  className="w-full mt-4"
                  onClick={() => handleViewContract(contract.chain_id, contract.address)}
                >
                  View Details
                </Button>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Empty state */}
      {contracts.length === 0 && !isLoading && (
        <Card>
          <CardContent>
            <div className="text-center py-12">
              <Search className="h-12 w-12 text-gray-400 mx-auto mb-4" />
              <h3 className="text-lg font-medium text-gray-900 mb-2">
                No contracts found
              </h3>
              <p className="text-gray-500 mb-6">
                Try adjusting your filters or scan some contracts first
              </p>
              <Button onClick={() => navigate('/scans')}>
                Start New Scan
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Pagination */}
      {meta && meta.total_pages > 1 && (
        <Card>
          <CardContent padding="sm">
            <div className="flex items-center justify-between">
              <div className="text-sm text-gray-600">
                Showing {((meta.page - 1) * meta.page_size) + 1} to {Math.min(meta.page * meta.page_size, meta.total_items)} of {meta.total_items} contracts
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
    </div>
  )
}

export default Contracts