import React, { useState } from 'react'
import { Helmet } from 'react-helmet-async'
import { Save, Key, Bell, Shield, User } from 'lucide-react'
import { useAuth } from '../contexts/AuthContext'
import Card, { CardHeader, CardTitle, CardDescription, CardContent } from '../components/ui/Card'
import Button from '../components/ui/Button'
import Badge from '../components/ui/Badge'
import { storage } from '../lib/utils'

const Settings: React.FC = () => {
  const { logout } = useAuth()
  
  // Settings state
  const [notifications, setNotifications] = useState({
    scanComplete: storage.get('notifications.scanComplete', true),
    newFindings: storage.get('notifications.newFindings', true),
    systemAlerts: storage.get('notifications.systemAlerts', true),
  })
  
  const [theme, setTheme] = useState(storage.get('theme', 'light'))
  const [autoRefresh, setAutoRefresh] = useState(storage.get('autoRefresh', true))

  const handleSaveSettings = () => {
    // Save to localStorage
    storage.set('notifications.scanComplete', notifications.scanComplete)
    storage.set('notifications.newFindings', notifications.newFindings)
    storage.set('notifications.systemAlerts', notifications.systemAlerts)
    storage.set('theme', theme)
    storage.set('autoRefresh', autoRefresh)
    
    // Show success toast (would use toast in real implementation)
    alert('Settings saved successfully!')
  }

  return (
    <div className="space-y-6 max-w-4xl">
      <Helmet>
        <title>Settings - Project Sentinel</title>
      </Helmet>

      {/* Page header */}
      <div>
        <h1 className="text-3xl font-bold text-gray-900">Settings</h1>
        <p className="text-gray-600 mt-1">
          Manage your account preferences and application settings
        </p>
      </div>

      {/* Account settings */}
      <Card>
        <CardHeader>
          <div className="flex items-center space-x-2">
            <User className="h-5 w-5 text-gray-500" />
            <CardTitle>Account Information</CardTitle>
          </div>
          <CardDescription>
            Your account details and authentication settings
          </CardDescription>
        </CardHeader>
        
        <CardContent>
          <div className="space-y-4">
            <div className="flex items-center justify-between p-4 bg-gray-50 rounded-lg">
              <div>
                <p className="font-medium text-gray-900">API Key Authentication</p>
                <p className="text-sm text-gray-600">
                  You are currently authenticated with an API key
                </p>
              </div>
              <Badge variant="success">Active</Badge>
            </div>
            
            <div className="flex items-center space-x-3">
              <Button variant="outline" icon={Key}>
                Regenerate API Key
              </Button>
              <Button variant="danger" onClick={logout}>
                Logout
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Notification settings */}
      <Card>
        <CardHeader>
          <div className="flex items-center space-x-2">
            <Bell className="h-5 w-5 text-gray-500" />
            <CardTitle>Notifications</CardTitle>
          </div>
          <CardDescription>
            Configure when and how you receive notifications
          </CardDescription>
        </CardHeader>
        
        <CardContent>
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <p className="font-medium text-gray-900">Scan Completion</p>
                <p className="text-sm text-gray-600">
                  Notify when vulnerability scans complete
                </p>
              </div>
              <label className="relative inline-flex items-center cursor-pointer">
                <input
                  type="checkbox"
                  checked={notifications.scanComplete}
                  onChange={(e) => setNotifications(prev => ({
                    ...prev,
                    scanComplete: e.target.checked
                  }))}
                  className="sr-only peer"
                />
                <div className="w-11 h-6 bg-gray-200 peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-sentinel-300 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-sentinel-600"></div>
              </label>
            </div>
            
            <div className="flex items-center justify-between">
              <div>
                <p className="font-medium text-gray-900">New Findings</p>
                <p className="text-sm text-gray-600">
                  Notify when high-severity vulnerabilities are found
                </p>
              </div>
              <label className="relative inline-flex items-center cursor-pointer">
                <input
                  type="checkbox"
                  checked={notifications.newFindings}
                  onChange={(e) => setNotifications(prev => ({
                    ...prev,
                    newFindings: e.target.checked
                  }))}
                  className="sr-only peer"
                />
                <div className="w-11 h-6 bg-gray-200 peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-sentinel-300 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-sentinel-600"></div>
              </label>
            </div>
            
            <div className="flex items-center justify-between">
              <div>
                <p className="font-medium text-gray-900">System Alerts</p>
                <p className="text-sm text-gray-600">
                  Notify about system maintenance and updates
                </p>
              </div>
              <label className="relative inline-flex items-center cursor-pointer">
                <input
                  type="checkbox"
                  checked={notifications.systemAlerts}
                  onChange={(e) => setNotifications(prev => ({
                    ...prev,
                    systemAlerts: e.target.checked
                  }))}
                  className="sr-only peer"
                />
                <div className="w-11 h-6 bg-gray-200 peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-sentinel-300 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-sentinel-600"></div>
              </label>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Application settings */}
      <Card>
        <CardHeader>
          <div className="flex items-center space-x-2">
            <Shield className="h-5 w-5 text-gray-500" />
            <CardTitle>Application Preferences</CardTitle>
          </div>
          <CardDescription>
            Customize your dashboard experience
          </CardDescription>
        </CardHeader>
        
        <CardContent>
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <p className="font-medium text-gray-900">Auto-refresh Data</p>
                <p className="text-sm text-gray-600">
                  Automatically refresh scan status and findings
                </p>
              </div>
              <label className="relative inline-flex items-center cursor-pointer">
                <input
                  type="checkbox"
                  checked={autoRefresh}
                  onChange={(e) => setAutoRefresh(e.target.checked)}
                  className="sr-only peer"
                />
                <div className="w-11 h-6 bg-gray-200 peer-focus:outline-none peer-focus:ring-4 peer-focus:ring-sentinel-300 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-sentinel-600"></div>
              </label>
            </div>
            
            <div className="flex items-center justify-between">
              <div>
                <p className="font-medium text-gray-900">Theme</p>
                <p className="text-sm text-gray-600">
                  Choose your preferred interface theme
                </p>
              </div>
              <select
                value={theme}
                onChange={(e) => setTheme(e.target.value)}
                className="input-field w-32"
              >
                <option value="light">Light</option>
                <option value="dark">Dark</option>
                <option value="system">System</option>
              </select>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Save button */}
      <div className="flex justify-end">
        <Button icon={Save} onClick={handleSaveSettings}>
          Save Settings
        </Button>
      </div>
    </div>
  )
}

export default Settings