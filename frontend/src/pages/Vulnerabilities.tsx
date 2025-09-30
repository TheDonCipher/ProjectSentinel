import React, { useState } from 'react'
import { Helmet } from 'react-helmet-async'
import { Search, Filter, Book, ExternalLink } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { useVulnerabilities } from '../hooks/useApi'
import Card, { CardHeader, CardTitle, CardDescription, CardContent } from '../components/ui/Card'
import Button from '../components/ui/Button'
import Badge from '../components/ui/Badge'
import LoadingSpinner from '../components/ui/LoadingSpinner'
import { getSeverityIcon } from '../lib/utils'

const Vulnerabilities: React.FC = () => {
  const navigate = useNavigate()
  const [page, setPage] = useState(1)
  const [severityFilter, setSeverityFilter] = useState<string>('')
  const [searchQuery, setSearchQuery] = useState('')

  // Fetch vulnerabilities
  const { data: vulnerabilitiesData, isLoading } = useVulnerabilities({
    page,
    page_size: 12,
    severity: severityFilter || undefined,
  })

  const vulnerabilities = vulnerabilitiesData?.items || []
  const meta = vulnerabilitiesData?.meta

  // Filter by search query locally
  const filteredVulnerabilities = vulnerabilities.filter(vuln =>
    vuln.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
    vuln.description.toLowerCase().includes(searchQuery.toLowerCase()) ||
    vuln.swc_id.toLowerCase().includes(searchQuery.toLowerCase())
  )

  const handleViewVulnerability = (vulnerabilityId: string) => {
    navigate(`/vulnerabilities/${vulnerabilityId}`)
  }

  if (isLoading && vulnerabilities.length === 0) {
    return (
      <div className="flex items-center justify-center h-64">
        <LoadingSpinner size="lg" text="Loading vulnerabilities..." />
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <Helmet>
        <title>Vulnerabilities - Project Sentinel</title>
      </Helmet>

      {/* Page header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-gray-900">Vulnerability Knowledge Base</h1>
          <p className="text-gray-600 mt-1">
            Learn about smart contract security vulnerabilities and how to prevent them
          </p>
        </div>
        
        <Button
          variant="outline"
          icon={Book}
          onClick={() => window.open('https://swcregistry.io/', '_blank')}
        >
          SWC Registry
        </Button>
      </div>

      {/* Search and filters */}
      <Card>
        <CardContent padding="sm">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between space-y-3 sm:space-y-0">
            <div className="flex items-center space-x-3">
              <div className="relative">
                <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-gray-400" />
                <input
                  type="text"
                  placeholder="Search vulnerabilities..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="input-field pl-10 w-64"
                />
              </div>
              
              <select
                value={severityFilter}
                onChange={(e) => setSeverityFilter(e.target.value)}
                className="input-field w-32"
              >
                <option value="">All Severity</option>
                <option value="critical">Critical</option>
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
                <option value="info">Info</option>
              </select>
            </div>
            
            <div className="flex items-center space-x-2">
              <Filter className="h-4 w-4 text-gray-400" />
              <span className="text-sm text-gray-600">
                {filteredVulnerabilities.length} vulnerabilities
              </span>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Vulnerabilities grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {filteredVulnerabilities.map((vulnerability) => (
          <Card key={vulnerability.id} hover>
            <CardHeader>
              <div className="flex items-start justify-between">
                <div className="flex items-center space-x-3">
                  <span className="text-2xl">
                    {getSeverityIcon(vulnerability.severity)}
                  </span>
                  <div>
                    <CardTitle level={4}>
                      {vulnerability.name}
                    </CardTitle>
                    <div className="flex items-center space-x-2 mt-1">
                      <Badge severity={vulnerability.severity} size="sm">
                        {vulnerability.severity}
                      </Badge>
                      <Badge variant="secondary" size="sm">
                        {vulnerability.swc_id}
                      </Badge>
                    </div>
                  </div>
                </div>
                
                <Button
                  variant="ghost"
                  size="sm"
                  icon={ExternalLink}
                  onClick={() => window.open(`https://swcregistry.io/docs/${vulnerability.swc_id}`, '_blank')}
                />
              </div>
            </CardHeader>
            
            <CardContent>
              <p className="text-sm text-gray-600 mb-4 line-clamp-3">
                {vulnerability.description}
              </p>
              
              <Button
                variant="outline"
                size="sm"
                className="w-full"
                onClick={() => handleViewVulnerability(vulnerability.id)}
              >
                Learn More
              </Button>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Empty state */}
      {filteredVulnerabilities.length === 0 && !isLoading && (
        <Card>
          <CardContent>
            <div className="text-center py-12">
              <Search className="h-12 w-12 text-gray-400 mx-auto mb-4" />
              <h3 className="text-lg font-medium text-gray-900 mb-2">
                No vulnerabilities found
              </h3>
              <p className="text-gray-500 mb-6">
                Try adjusting your search terms or filters
              </p>
              <Button onClick={() => {
                setSearchQuery('')
                setSeverityFilter('')
              }}>
                Clear Filters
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
                Showing {((meta.page - 1) * meta.page_size) + 1} to {Math.min(meta.page * meta.page_size, meta.total_items)} of {meta.total_items} vulnerabilities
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

export default Vulnerabilities