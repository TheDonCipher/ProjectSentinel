import React, { useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { Helmet } from 'react-helmet-async'
import { 
  ArrowLeft, 
  RefreshCw, 
  Download, 
  AlertTriangle, 
  CheckCircle,
  Clock,
  ExternalLink
} from 'lucide-react'
import { useScan, useScanFindings, useFindingsSummary } from '../hooks/useApi'
import Card, { CardHeader, CardTitle, CardDescription, CardContent } from '../components/ui/Card'
import Button from '../components/ui/Button'
import Badge from '../components/ui/Badge'
import LoadingSpinner from '../components/ui/LoadingSpinner'
import { 
  formatRelativeTime, 
  formatDuration, 
  formatAddress, 
  getChainName,
  getSeverityIcon 
} from '../lib/utils'

const ScanDetails: React.FC = () => {
  const { scanId } = useParams<{ scanId: string }>()
  const navigate = useNavigate()
  const [findingsPage, setFindingsPage] = useState(1)

  // Fetch scan details
  const { data: scan, isLoading: scanLoading, refetch: refetchScan } = useScan(scanId)
  
  // Fetch findings summary
  const { data: summary, isLoading: summaryLoading } = useFindingsSummary(scanId)
  
  // Fetch findings list
  const { data: findingsData, isLoading: findingsLoading } = useScanFindings(scanId, {
    page: findingsPage,
    page_size: 10,
  })

  const findings = findingsData?.items || []
  const findingsMeta = findingsData?.meta

  if (scanLoading || !scan) {
    return (
      <div className="flex items-center justify-center h-64">
        <LoadingSpinner size="lg" text="Loading scan details..." />
      </div>
    )
  }

  const handleDownloadReport = () => {
    // Generate and download scan report
    const reportData = {
      scan,
      summary,
      findings,
      generatedAt: new Date().toISOString(),
    }
    
    const blob = new Blob([JSON.stringify(reportData, null, 2)], { 
      type: 'application/json' 
    })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `sentinel-scan-${scan.id}.json`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)
  }

  return (
    <div className="space-y-6">
      <Helmet>
        <title>{`Scan ${scan.target_identifier} - Project Sentinel`}</title>
      </Helmet>

      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center space-x-4">
          <Button
            variant="ghost"
            icon={ArrowLeft}
            onClick={() => navigate('/scans')}
          >
            Back to Scans
          </Button>
          
          <div>
            <h1 className="text-3xl font-bold text-gray-900">
              Scan Details
            </h1>
            <p className="text-gray-600 mt-1">
              {scan.target_type === 'contract_address' ? 'Contract Analysis' : 'Block Range Analysis'}
            </p>
          </div>
        </div>
        
        <div className="flex space-x-3">
          <Button
            variant="outline"
            icon={RefreshCw}
            onClick={() => refetchScan()}
            loading={scanLoading}
          >
            Refresh
          </Button>
          
          {scan.status === 'completed' && (
            <Button
              variant="outline"
              icon={Download}
              onClick={handleDownloadReport}
            >
              Download Report
            </Button>
          )}
        </div>
      </div>

      {/* Scan overview */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <div>
              <CardTitle>Scan Overview</CardTitle>
              <CardDescription>
                Analysis details and current status
              </CardDescription>
            </div>
            <Badge status={scan.status} size="lg">
              {scan.status}
            </Badge>
          </div>
        </CardHeader>
        
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            <div>
              <p className="text-sm font-medium text-gray-500 mb-1">Target</p>
              <p className="font-mono text-sm text-gray-900">
                {scan.target_type === 'contract_address' 
                  ? formatAddress(scan.target_identifier, 20)
                  : scan.target_identifier
                }
              </p>
              <p className="text-xs text-gray-500 mt-1">
                {getChainName(scan.chain_id)}
              </p>
            </div>
            
            <div>
              <p className="text-sm font-medium text-gray-500 mb-1">Created</p>
              <p className="text-sm text-gray-900">
                {formatRelativeTime(scan.created_at)}
              </p>
            </div>
            
            <div>
              <p className="text-sm font-medium text-gray-500 mb-1">Duration</p>
              <p className="text-sm text-gray-900">
                {scan.started_at 
                  ? formatDuration(scan.started_at, scan.completed_at)
                  : 'Not started'
                }
              </p>
            </div>
            
            <div>
              <p className="text-sm font-medium text-gray-500 mb-1">Findings</p>
              <p className="text-sm text-gray-900">
                {summary?.total || 0} vulnerabilities
              </p>
            </div>
          </div>
          
          {scan.error_message && (
            <div className="mt-6 p-4 bg-red-50 border border-red-200 rounded-lg">
              <div className="flex items-start space-x-2">
                <AlertTriangle className="h-5 w-5 text-red-500 mt-0.5 flex-shrink-0" />
                <div>
                  <p className="font-medium text-red-800">Analysis Error</p>
                  <p className="text-sm text-red-700 mt-1">
                    {scan.error_message}
                  </p>
                </div>
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Findings summary */}
      {summary && (
        <Card>
          <CardHeader>
            <CardTitle>Findings Summary</CardTitle>
            <CardDescription>
              Vulnerability breakdown by severity
            </CardDescription>
          </CardHeader>
          
          <CardContent>
            <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
              <div className="text-center">
                <div className="text-3xl font-bold text-gray-900">
                  {summary.total}
                </div>
                <div className="text-sm text-gray-500">Total</div>
              </div>
              
              <div className="text-center">
                <div className="text-3xl font-bold text-red-600">
                  {summary.critical}
                </div>
                <div className="text-sm text-gray-500">Critical</div>
              </div>
              
              <div className="text-center">
                <div className="text-3xl font-bold text-orange-600">
                  {summary.high}
                </div>
                <div className="text-sm text-gray-500">High</div>
              </div>
              
              <div className="text-center">
                <div className="text-3xl font-bold text-yellow-600">
                  {summary.medium}
                </div>
                <div className="text-sm text-gray-500">Medium</div>
              </div>
              
              <div className="text-center">
                <div className="text-3xl font-bold text-green-600">
                  {summary.low}
                </div>
                <div className="text-sm text-gray-500">Low</div>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Findings list */}
      <Card>
        <CardHeader>
          <CardTitle>Detailed Findings</CardTitle>
          <CardDescription>
            Individual vulnerability reports
          </CardDescription>
        </CardHeader>
        
        <CardContent>
          {findingsLoading ? (
            <LoadingSpinner text="Loading findings..." />
          ) : findings.length > 0 ? (
            <div className="space-y-4">
              {findings.map((finding) => (
                <div 
                  key={finding.id}
                  className="border border-gray-200 rounded-lg p-4"
                >
                  <div className="flex items-start justify-between mb-3">
                    <div className="flex items-center space-x-3">
                      <span className="text-lg">
                        {getSeverityIcon(finding.severity)}
                      </span>
                      <div>
                        <h4 className="font-medium text-gray-900">
                          {finding.title}
                        </h4>
                        <div className="flex items-center space-x-2 mt-1">
                          <Badge severity={finding.severity} size="sm">
                            {finding.severity}
                          </Badge>
                          <span className="text-xs text-gray-500">
                            {finding.detector_name}
                          </span>
                        </div>
                      </div>
                    </div>
                    
                    <Button
                      variant="ghost"
                      size="sm"
                      icon={ExternalLink}
                      onClick={() => navigate(`/findings/${finding.id}`)}
                    >
                      View Details
                    </Button>
                  </div>
                  
                  <p className="text-sm text-gray-600 mb-3">
                    {finding.vulnerability_id.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase())}
                  </p>
                  
                  {finding.is_false_positive && (
                    <div className="flex items-center space-x-2 text-sm text-orange-600">
                      <CheckCircle className="h-4 w-4" />
                      <span>Marked as false positive</span>
                    </div>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <div className="text-center py-8">
              <CheckCircle className="h-12 w-12 text-green-400 mx-auto mb-4" />
              <h3 className="text-lg font-medium text-gray-900 mb-2">
                No Vulnerabilities Found
              </h3>
              <p className="text-gray-500">
                This contract appears to be secure based on our analysis.
              </p>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Pagination for findings */}
      {findingsMeta && findingsMeta.total_pages > 1 && (
        <Card>
          <CardContent padding="sm">
            <div className="flex items-center justify-between">
              <div className="text-sm text-gray-600">
                Showing {((findingsMeta.page - 1) * findingsMeta.page_size) + 1} to {Math.min(findingsMeta.page * findingsMeta.page_size, findingsMeta.total_items)} of {findingsMeta.total_items} findings
              </div>
              
              <div className="flex items-center space-x-2">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={!findingsMeta.has_previous}
                  onClick={() => setFindingsPage(findingsPage - 1)}
                >
                  Previous
                </Button>
                
                <span className="text-sm text-gray-600">
                  Page {findingsMeta.page} of {findingsMeta.total_pages}
                </span>
                
                <Button
                  variant="outline"
                  size="sm"
                  disabled={!findingsMeta.has_next}
                  onClick={() => setFindingsPage(findingsPage + 1)}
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

export default ScanDetails