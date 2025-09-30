import React from 'react'
import { Helmet } from 'react-helmet-async'
import { 
  TrendingUp, 
  Shield, 
  AlertTriangle, 
  Clock,
  Search,
  Database,
  BarChart3,
  Plus
} from 'lucide-react'
import { useScans, useVulnerabilityStats } from '../hooks/useApi'
import Card, { CardHeader, CardTitle, CardDescription, CardContent } from '../components/ui/Card'
import Button from '../components/ui/Button'
import Badge from '../components/ui/Badge'
import LoadingSpinner from '../components/ui/LoadingSpinner'
import { formatNumber, formatRelativeTime } from '../lib/utils'

const Dashboard: React.FC = () => {
  // Fetch recent scans
  const { data: scansData, isLoading: scansLoading } = useScans({ 
    page: 1, 
    page_size: 5 
  })
  
  // Fetch vulnerability statistics
  const { data: vulnStats, isLoading: statsLoading } = useVulnerabilityStats()

  // Calculate dashboard metrics
  const recentScans = scansData?.items || []
  const totalScans = scansData?.meta.total_items || 0
  
  const runningScans = recentScans.filter(scan => scan.status === 'running').length
  const completedScans = recentScans.filter(scan => scan.status === 'completed').length
  const totalFindings = recentScans.reduce((sum, scan) => sum + scan.total_findings, 0)

  // Top vulnerabilities from stats
  const topVulnerabilities = vulnStats?.slice(0, 5) || []

  const statsCards = [
    {
      title: 'Total Scans',
      value: formatNumber(totalScans),
      description: 'All-time scans performed',
      icon: Search,
      color: 'text-blue-600',
      bgColor: 'bg-blue-50',
    },
    {
      title: 'Active Scans',
      value: runningScans.toString(),
      description: 'Currently running',
      icon: Clock,
      color: 'text-yellow-600',
      bgColor: 'bg-yellow-50',
    },
    {
      title: 'Total Findings',
      value: formatNumber(totalFindings),
      description: 'Vulnerabilities discovered',
      icon: AlertTriangle,
      color: 'text-red-600',
      bgColor: 'bg-red-50',
    },
    {
      title: 'Contracts Analyzed',
      value: formatNumber(vulnStats?.reduce((sum, stat) => sum + stat.affected_contracts, 0) || 0),
      description: 'Unique contracts scanned',
      icon: Database,
      color: 'text-green-600',
      bgColor: 'bg-green-50',
    },
  ]

  return (
    <div className="space-y-6">
      <Helmet>
        <title>Dashboard - Project Sentinel</title>
      </Helmet>

      {/* Page header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-gray-900">Dashboard</h1>
          <p className="text-gray-600 mt-1">
            Monitor your smart contract security analysis
          </p>
        </div>
        
        <div className="flex space-x-3">
          <Button variant="outline" icon={BarChart3}>
            View Analytics
          </Button>
          <Button icon={Plus}>
            New Scan
          </Button>
        </div>
      </div>

      {/* Stats cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {statsCards.map((stat) => (
          <Card key={stat.title} hover>
            <CardContent>
              <div className="flex items-center">
                <div className={`p-2 rounded-lg ${stat.bgColor}`}>
                  <stat.icon className={`h-6 w-6 ${stat.color}`} />
                </div>
                <div className="ml-4">
                  <p className="text-2xl font-bold text-gray-900">
                    {stat.value}
                  </p>
                  <p className="text-sm text-gray-600">
                    {stat.title}
                  </p>
                  <p className="text-xs text-gray-500 mt-1">
                    {stat.description}
                  </p>
                </div>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Recent scans */}
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <div>
                <CardTitle>Recent Scans</CardTitle>
                <CardDescription>
                  Latest vulnerability analysis activity
                </CardDescription>
              </div>
              <Button variant="ghost" size="sm">
                View All
              </Button>
            </div>
          </CardHeader>
          
          <CardContent>
            {scansLoading ? (
              <LoadingSpinner />
            ) : recentScans.length > 0 ? (
              <div className="space-y-4">
                {recentScans.map((scan) => (
                  <div 
                    key={scan.id}
                    className="flex items-center justify-between p-3 bg-gray-50 rounded-lg"
                  >
                    <div className="flex-1">
                      <div className="flex items-center space-x-2">
                        <Badge status={scan.status} size="sm">
                          {scan.status}
                        </Badge>
                        <span className="text-sm font-medium text-gray-900">
                          {scan.target_identifier.length > 20 
                            ? `${scan.target_identifier.slice(0, 20)}...` 
                            : scan.target_identifier
                          }
                        </span>
                      </div>
                      <p className="text-xs text-gray-500 mt-1">
                        {formatRelativeTime(scan.created_at)}
                        {scan.total_findings > 0 && (
                          <span className="ml-2">
                            • {scan.total_findings} findings
                          </span>
                        )}
                      </p>
                    </div>
                    
                    <Button variant="ghost" size="sm">
                      View
                    </Button>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-center py-8">
                <Search className="h-12 w-12 text-gray-400 mx-auto mb-4" />
                <p className="text-gray-500">No scans yet</p>
                <Button className="mt-4" size="sm">
                  Start First Scan
                </Button>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Top vulnerabilities */}
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <div>
                <CardTitle>Top Vulnerabilities</CardTitle>
                <CardDescription>
                  Most frequently detected security issues
                </CardDescription>
              </div>
              <Button variant="ghost" size="sm">
                View All
              </Button>
            </div>
          </CardHeader>
          
          <CardContent>
            {statsLoading ? (
              <LoadingSpinner />
            ) : topVulnerabilities.length > 0 ? (
              <div className="space-y-4">
                {topVulnerabilities.map((vuln, index) => (
                  <div 
                    key={vuln.vulnerability_id}
                    className="flex items-center justify-between"
                  >
                    <div className="flex items-center space-x-3">
                      <div className="flex-shrink-0">
                        <div className="w-8 h-8 bg-gray-100 rounded-full flex items-center justify-center">
                          <span className="text-sm font-medium text-gray-600">
                            {index + 1}
                          </span>
                        </div>
                      </div>
                      <div>
                        <p className="text-sm font-medium text-gray-900">
                          {vuln.name}
                        </p>
                        <p className="text-xs text-gray-500">
                          {vuln.affected_contracts} contracts affected
                        </p>
                      </div>
                    </div>
                    
                    <div className="text-right">
                      <p className="text-sm font-bold text-gray-900">
                        {formatNumber(vuln.total_findings)}
                      </p>
                      <p className="text-xs text-gray-500">
                        findings
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-center py-8">
                <Shield className="h-12 w-12 text-gray-400 mx-auto mb-4" />
                <p className="text-gray-500">No vulnerability data</p>
                <p className="text-xs text-gray-400 mt-1">
                  Run some scans to see statistics
                </p>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Quick actions */}
      <Card>
        <CardHeader>
          <CardTitle>Quick Actions</CardTitle>
          <CardDescription>
            Common tasks and shortcuts
          </CardDescription>
        </CardHeader>
        
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <Button variant="outline" className="h-auto p-6 flex-col">
              <Search className="h-8 w-8 mb-2" />
              <span className="font-medium">Start New Scan</span>
              <span className="text-xs text-gray-500 mt-1">
                Analyze smart contract vulnerabilities
              </span>
            </Button>
            
            <Button variant="outline" className="h-auto p-6 flex-col">
              <Database className="h-8 w-8 mb-2" />
              <span className="font-medium">Browse Contracts</span>
              <span className="text-xs text-gray-500 mt-1">
                View analyzed contracts
              </span>
            </Button>
            
            <Button variant="outline" className="h-auto p-6 flex-col">
              <AlertTriangle className="h-8 w-8 mb-2" />
              <span className="font-medium">Security Guide</span>
              <span className="text-xs text-gray-500 mt-1">
                Learn about vulnerabilities
              </span>
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

export default Dashboard