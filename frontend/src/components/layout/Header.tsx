import React from 'react'
import { Menu, Bell, User, LogOut, Settings } from 'lucide-react'
import { useAuth } from '../../contexts/AuthContext'
import { useHealth } from '../../hooks/useApi'
import Button from '../ui/Button'
import Badge from '../ui/Badge'

interface HeaderProps {
  onMenuClick: () => void
}

const Header: React.FC<HeaderProps> = ({ onMenuClick }) => {
  const { logout } = useAuth()
  const { data: health } = useHealth()

  return (
    <header className="bg-white border-b border-gray-200 px-4 py-3">
      <div className="flex items-center justify-between">
        {/* Left side - Menu button and title */}
        <div className="flex items-center space-x-4">
          <Button
            variant="ghost"
            size="sm"
            onClick={onMenuClick}
            className="lg:hidden"
            icon={Menu}
          />
          
          <div className="flex items-center space-x-3">
            <h1 className="text-xl font-semibold text-gray-900 hidden sm:block">
              Project Sentinel
            </h1>
            
            {/* System status indicator */}
            {health && (
              <Badge
                variant={health.status === 'healthy' ? 'success' : 'danger'}
                size="sm"
              >
                {health.status === 'healthy' ? 'Online' : 'Offline'}
              </Badge>
            )}
          </div>
        </div>

        {/* Right side - Actions and user menu */}
        <div className="flex items-center space-x-3">
          {/* Notifications (placeholder) */}
          <Button
            variant="ghost"
            size="sm"
            icon={Bell}
            className="relative"
          >
            {/* Notification badge */}
            <span className="absolute -top-1 -right-1 h-2 w-2 bg-red-500 rounded-full"></span>
          </Button>

          {/* User menu dropdown */}
          <div className="relative">
            <div className="flex items-center space-x-2">
              <Button
                variant="ghost"
                size="sm"
                icon={User}
              />
              
              <div className="hidden sm:block">
                <p className="text-sm font-medium text-gray-700">User</p>
                <p className="text-xs text-gray-500">Administrator</p>
              </div>
            </div>
          </div>

          {/* Settings */}
          <Button
            variant="ghost"
            size="sm"
            icon={Settings}
            onClick={() => {
              // Navigate to settings - would use router in real implementation
              window.location.href = '/settings'
            }}
          />

          {/* Logout */}
          <Button
            variant="outline"
            size="sm"
            icon={LogOut}
            onClick={logout}
          >
            <span className="hidden sm:inline">Logout</span>
          </Button>
        </div>
      </div>
    </header>
  )
}

export default Header