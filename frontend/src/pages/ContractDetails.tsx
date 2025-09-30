import React from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { Helmet } from 'react-helmet-async'
import { ArrowLeft, ExternalLink, Download, AlertTriangle } from 'lucide-react'
import { useContract, useContractReport } from '../hooks/useApi'
import Card, { CardHeader, CardTitle, CardDescription, CardContent } from '../components/ui/Card'
import Button from '../components/ui/Button'
import Badge from '../components/ui/Badge'
import LoadingSpinner from '../components/ui/LoadingSpinner'
import { 
  formatRelativeTime, 
  formatAddress, 
  getChainName,
  getExplorerUrl,
  getSeverityIcon 
} from '../lib/utils'

const ContractDetails: React.FC = () => {
  const { chainId, address } = useParams<{ chainId: string; address: string }>()
  const navigate = useNavigate()
  
  const chainIdNum = chainId ? parseInt(chainId) : undefined
  
  // Fetch contract details
  const { data: contract, isLoading: contractLoading } = useContract(chainIdNum, address)
  
  // Fetch security report
  const { data: report, isLoading: reportLoading } = useContractReport(chainIdNum, address)

  if (contractLoading || !contract) {
    return (
      <div className="flex items-center justify-center h-64">
        <LoadingSpinner size="lg" text="Loading contract details..." />
      </div>
    )
  }

  const handleDownloadReport = () => {
    if (!report) return
    
    const blob = new Blob([JSON.stringify(report, null, 2)], { 
      type: 'application/json' 
    })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `contract-report-${address}.json`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)
  }

  return (
    <div className="space-y-6">
      <Helmet>
        <title>{`Contract ${formatAddress(address || '')} - Project Sentinel`}</title>
      </Helmet>

      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center space-x-4">
          <Button
            variant="ghost"
            icon={ArrowLeft}
            onClick={() => navigate('/contracts')}
          >
            Back to Contracts
          </Button>
          
          <div>
            <h1 className="text-3xl font-bold text-gray-900">
              {contract.name || 'Smart Contract'}
            </h1>
            <p className="text-gray-600 mt-1 font-mono">
              {formatAddress(contract.address, 20)}
            </p>
          </div>
        </div>
        
        <div className="flex space-x-3">
          <Button
            variant="outline"
            icon={ExternalLink}
            onClick={() => window.open(getExplorerUrl(contract.chain_id, contract.address), '_blank')}
          >
            View on Explorer
          </Button>
          
          {report && (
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

      {/* Contract overview */}
      <Card>
        <CardHeader>
          <CardTitle>Contract Overview</CardTitle>
          <CardDescription>
            Basic information and security status
          </CardDescription>
        </CardHeader>
        
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            <div>
              <p className="text-sm font-medium text-gray-500 mb-1">Blockchain</p>
              <p className="text-sm text-gray-900">{getChainName(contract.chain_id)}</p>
            </div>
            
            <div>
              <p className="text-sm font-medium text-gray-500 mb-1">Status</p>
              <div className="flex items-center space-x-2">
                {contract.is_verified && (
                  <Badge variant="success" size="sm">Verified</Badge>
                )}
                {contract.source_available && (
                  <Badge variant="secondary" size="sm">Source Available</Badge>
                )}
              </div>
            </div>
            
            <div>
              <p className="text-sm font-medium text-gray-500 mb-1">Last Scanned</p>
              <p className="text-sm text-gray-900">
                {contract.last_scanned 
                  ? formatRelativeTime(contract.last_scanned)
                  : 'Never'
                }
              </p>
            </div>
            
            <div>
              <p className="text-sm font-medium text-gray-500 mb-1">Total Findings</p>
              <div className="flex items-center space-x-2">
                <span className="text-sm text-gray-900">{contract.total_findings}</span>
                {contract.total_findings > 0 && (
                  <AlertTriangle className="h-4 w-4 text-orange-500" />
                )}
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Security report */}
      {reportLoading ? (
        <Card>
          <CardContent>
            <LoadingSpinner text="Loading security report..." />
          </CardContent>
        </Card>
      ) : report ? (
        <>
          {/* Findings summary */}
          <Card>
            <CardHeader>
              <CardTitle>Security Analysis</CardTitle>
              <CardDescription>
                Latest vulnerability scan results
              </CardDescription>
            </CardHeader>
            
            <CardContent>
              <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mb-6">
                <div className="text-center">
                  <div className="text-3xl font-bold text-gray-900">
                    {report.scan_summary.total_findings}
                  </div>
                  <div className="text-sm text-gray-500">Total</div>
                </div>
                
                <div className="text-center">
                  <div className="text-3xl font-bold text-red-600">
                    {report.scan_summary.severity_counts.critical || 0}
                  </div>
                  <div className="text-sm text-gray-500">Critical</div>
                </div>
                
                <div className="text-center">
                  <div className="text-3xl font-bold text-orange-600">
                    {report.scan_summary.severity_counts.high || 0}
                  </div>
                  <div className="text-sm text-gray-500">High</div>
                </div>
                
                <div className="text-center">
                  <div className="text-3xl font-bold text-yellow-600">
                    {report.scan_summary.severity_counts.medium || 0}
                  </div>
                  <div className="text-sm text-gray-500">Medium</div>
                </div>
                
                <div className="text-center">
                  <div className="text-3xl font-bold text-green-600">
                    {report.scan_summary.severity_counts.low || 0}
                  </div>
                  <div className="text-sm text-gray-500">Low</div>
                </div>
              </div>
              
              <div className="text-sm text-gray-600">
                <p>Last analyzed: {formatRelativeTime(report.last_analysis)}</p>
                <p>Analysis engine: {report.analysis_engine_version}</p>
                <p>Analyzers used: {report.analyzers_used.join(', ')}</p>
              </div>
            </CardContent>
          </Card>

          {/* Detailed findings */}
          <Card>
            <CardHeader>
              <CardTitle>Vulnerability Details</CardTitle>
              <CardDescription>
                Individual security issues found
              </CardDescription>
            </CardHeader>
            
            <CardContent>
              {report.findings.length > 0 ? (
                <div className="space-y-4">
                  {report.findings.map((finding, index) => (
                    <div 
                      key={index}
                      className="border border-gray-200 rounded-lg p-4"
                    >
                      <div className="flex items-start space-x-3 mb-3">
                        <span className="text-lg">
                          {getSeverityIcon(finding.vulnerability.severity)}
                        </span>
                        <div className="flex-1">
                          <div className="flex items-center space-x-2 mb-2">
                            <Badge severity={finding.vulnerability.severity} size="sm">
                              {finding.vulnerability.severity}
                            </Badge>
                            <span className="text-sm text-gray-500">
                              {finding.vulnerability.swc_id}
                            </span>
                          </div>
                          
                          <h4 className="font-medium text-gray-900 mb-2">
                            {finding.vulnerability.type}
                          </h4>
                          
                          <p className="text-sm text-gray-600 mb-3">
                            {finding.vulnerability.description}
                          </p>
                          
                          {finding.vulnerability.location && (
                            <div className="text-xs text-gray-500">
                              Location: {finding.vulnerability.location.function || 'Unknown function'}
                              {finding.vulnerability.location.line_number && 
                                ` (line ${finding.vulnerability.location.line_number})`
                              }
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="text-center py-8">
                  <AlertTriangle className="h-12 w-12 text-green-400 mx-auto mb-4" />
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
        </>
      ) : (
        <Card>
          <CardContent>
            <div className="text-center py-8">
              <AlertTriangle className="h-12 w-12 text-gray-400 mx-auto mb-4" />
              <h3 className="text-lg font-medium text-gray-900 mb-2">
                No Analysis Report Available
              </h3>
              <p className="text-gray-500 mb-6">
                This contract hasn't been analyzed yet or the analysis failed.
              </p>
              <Button onClick={() => navigate('/scans')}>
                Start New Scan
              </Button>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  )
}

export default ContractDetails