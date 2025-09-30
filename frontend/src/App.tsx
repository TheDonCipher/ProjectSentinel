import { Routes, Route, Navigate } from 'react-router-dom'
import { Helmet } from 'react-helmet-async'

// Layout components
import Layout from './components/layout/Layout'

// Page components
import Dashboard from './pages/Dashboard'
import Scans from './pages/Scans'
import ScanDetails from './pages/ScanDetails'
import Contracts from './pages/Contracts'
import ContractDetails from './pages/ContractDetails'
import Vulnerabilities from './pages/Vulnerabilities'
import VulnerabilityDetails from './pages/VulnerabilityDetails'
import Settings from './pages/Settings'
import NotFound from './pages/NotFound'

// Providers
import { AuthProvider } from './contexts/AuthContext'

function App() {
  return (
    <AuthProvider>
      <Helmet>
        <title>Project Sentinel - Smart Contract Security Scanner</title>
        <meta 
          name="description" 
          content="Comprehensive blockchain-wide smart contract vulnerability scanner. Detect reentrancy, overflow, and security issues automatically." 
        />
      </Helmet>
      
      <div className="min-h-screen bg-gray-50">
        <Routes>
          <Route path="/" element={<Layout />}>
            {/* Dashboard */}
            <Route index element={<Dashboard />} />
            
            {/* Scans */}
            <Route path="scans" element={<Scans />} />
            <Route path="scans/:scanId" element={<ScanDetails />} />
            
            {/* Contracts */}
            <Route path="contracts" element={<Contracts />} />
            <Route path="contracts/:chainId/:address" element={<ContractDetails />} />
            
            {/* Vulnerabilities */}
            <Route path="vulnerabilities" element={<Vulnerabilities />} />
            <Route path="vulnerabilities/:vulnerabilityId" element={<VulnerabilityDetails />} />
            
            {/* Settings */}
            <Route path="settings" element={<Settings />} />
            
            {/* Redirects */}
            <Route path="dashboard" element={<Navigate to="/" replace />} />
            
            {/* 404 */}
            <Route path="*" element={<NotFound />} />
          </Route>
        </Routes>
      </div>
    </AuthProvider>
  )
}

export default App