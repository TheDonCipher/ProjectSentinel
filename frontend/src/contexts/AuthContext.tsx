import React, { createContext, useContext, useState, useEffect, ReactNode } from 'react'
import { toast } from 'react-hot-toast'
import { setAuthToken } from '../lib/api'

interface AuthContextType {
  isAuthenticated: boolean
  apiKey: string | null
  login: (apiKey: string) => void
  logout: () => void
  isLoading: boolean
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

export const useAuth = () => {
  const context = useContext(AuthContext)
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}

interface AuthProviderProps {
  children: ReactNode
}

export const AuthProvider: React.FC<AuthProviderProps> = ({ children }) => {
  const [isAuthenticated, setIsAuthenticated] = useState(false)
  const [apiKey, setApiKeyState] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(true)

  // Check for existing token on mount
  useEffect(() => {
    const storedToken = localStorage.getItem('sentinel_api_key')
    if (storedToken) {
      setApiKeyState(storedToken)
      setIsAuthenticated(true)
      setAuthToken(storedToken)
    }
    setIsLoading(false)
  }, [])

  const login = (newApiKey: string) => {
    try {
      // Validate API key format (basic check)
      if (!newApiKey || newApiKey.length < 10) {
        toast.error('Invalid API key format')
        return
      }

      setApiKeyState(newApiKey)
      setIsAuthenticated(true)
      setAuthToken(newApiKey)
      toast.success('Successfully authenticated')
    } catch (error) {
      toast.error('Authentication failed')
    }
  }

  const logout = () => {
    setApiKeyState(null)
    setIsAuthenticated(false)
    setAuthToken(null)
    toast.success('Logged out successfully')
  }

  const value: AuthContextType = {
    isAuthenticated,
    apiKey,
    login,
    logout,
    isLoading,
  }

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  )
}