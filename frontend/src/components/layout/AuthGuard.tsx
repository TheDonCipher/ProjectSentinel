import React, { useState } from 'react'
import { Helmet } from 'react-helmet-async'
import { Shield, Key, AlertCircle } from 'lucide-react'
import { useAuth } from '../../contexts/AuthContext'
import Button from '../ui/Button'
import Card, { CardHeader, CardTitle, CardDescription, CardContent } from '../ui/Card'
import LoadingSpinner from '../ui/LoadingSpinner'

interface AuthGuardProps {
  children: React.ReactNode
}

const AuthGuard: React.FC<AuthGuardProps> = ({ children }) => {
  const { isAuthenticated, login, isLoading } = useAuth()
  const [apiKey, setApiKey] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  if (isLoading) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <LoadingSpinner size="xl" text="Loading..." />
      </div>
    )
  }

  if (!isAuthenticated) {
    const handleSubmit = async (e: React.FormEvent) => {
      e.preventDefault()
      if (!apiKey.trim()) return
      
      setIsSubmitting(true)
      try {
        login(apiKey.trim())
      } finally {
        setIsSubmitting(false)
      }
    }

    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center px-4">
        <Helmet>
          <title>Login - Project Sentinel</title>
        </Helmet>
        
        <div className="w-full max-w-md">
          {/* Logo and branding */}
          <div className="text-center mb-8">
            <div className="inline-flex items-center justify-center w-16 h-16 rounded-full bg-sentinel-100 mb-4">
              <Shield className="h-8 w-8 text-sentinel-600" />
            </div>
            <h1 className="text-3xl font-bold text-gray-900 mb-2">
              Project Sentinel
            </h1>
            <p className="text-gray-600">
              Smart Contract Security Scanner
            </p>
          </div>

          {/* Login form */}
          <Card>
            <CardHeader>
              <CardTitle>Authentication Required</CardTitle>
              <CardDescription>
                Enter your API key to access the Sentinel dashboard
              </CardDescription>
            </CardHeader>
            
            <CardContent>
              <form onSubmit={handleSubmit} className="space-y-4">
                <div>
                  <label htmlFor="apiKey" className="block text-sm font-medium text-gray-700 mb-2">
                    API Key
                  </label>
                  <div className="relative">
                    <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
                      <Key className="h-4 w-4 text-gray-400" />
                    </div>
                    <input
                      id="apiKey"
                      type="password"
                      value={apiKey}
                      onChange={(e) => setApiKey(e.target.value)}
                      placeholder="Enter your API key"
                      className="input-field pl-10"
                      required
                      autoComplete="current-password"
                    />
                  </div>
                </div>
                
                <Button
                  type="submit"
                  className="w-full"
                  loading={isSubmitting}
                  disabled={!apiKey.trim()}
                >
                  Access Dashboard
                </Button>
              </form>

              {/* Help text */}
              <div className="mt-6 p-4 bg-blue-50 rounded-lg border border-blue-200">
                <div className="flex items-start space-x-2">
                  <AlertCircle className="h-5 w-5 text-blue-500 mt-0.5 flex-shrink-0" />
                  <div className="text-sm text-blue-700">
                    <p className="font-medium mb-1">Need an API key?</p>
                    <p>
                      Contact your administrator to obtain an API key for accessing 
                      the Project Sentinel dashboard.
                    </p>
                  </div>
                </div>
              </div>
            </CardContent>
          </Card>
          
          {/* Footer */}
          <div className="mt-8 text-center text-sm text-gray-500">
            <p>
              © 2024 Project Sentinel. Built for blockchain security.
            </p>
          </div>
        </div>
      </div>
    )
  }

  return <>{children}</>
}

export default AuthGuard