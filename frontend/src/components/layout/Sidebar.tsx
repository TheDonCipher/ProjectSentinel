import React from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import {
  Shield,
  BarChart3,
  Search,
  FileText,
  AlertTriangle,
  Settings,
  X,
  Home,
  Database,
} from 'lucide-react'
import { cn } from '../../lib/utils'

interface SidebarProps {
  open: boolean
  onClose: () => void
}

const navigation = [
  {
    name: 'Dashboard',
    href: '/',
    icon: Home,
    description: 'Overview and recent activity',
  },
  {
    name: 'Scans',
    href: '/scans',
    icon: Search,
    description: 'Manage vulnerability scans',
  },
  {
    name: 'Contracts',
    href: '/contracts',
    icon: Database,
    description: 'Smart contract analysis',
  },
  {
    name: 'Vulnerabilities',
    href: '/vulnerabilities',
    icon: AlertTriangle,
    description: 'Security knowledge base',
  },
  {
    name: 'Reports',
    href: '/reports',
    icon: FileText,
    description: 'Analysis reports and exports',
  },
  {
    name: 'Analytics',
    href: '/analytics',
    icon: BarChart3,
    description: 'Security metrics and trends',
  },
]

const Sidebar: React.FC<SidebarProps> = ({ open, onClose }) => {
  const location = useLocation()

  const NavItem: React.FC<{
    item: typeof navigation[0]
    mobile?: boolean
  }> = ({ item, mobile = false }) => {
    const isActive = location.pathname === item.href

    return (
      <NavLink
        to={item.href}
        onClick={mobile ? onClose : undefined}
        className={({ isActive: routerIsActive }) =>
          cn(
            'group flex items-center px-3 py-2 text-sm font-medium rounded-lg transition-colors duration-200',
            (isActive || routerIsActive)
              ? 'bg-sentinel-100 text-sentinel-700 border-r-2 border-sentinel-600'
              : 'text-gray-600 hover:text-gray-900 hover:bg-gray-50'
          )
        }
      >
        <item.icon
          className={cn(
            'mr-3 h-5 w-5 flex-shrink-0',
            isActive ? 'text-sentinel-600' : 'text-gray-400 group-hover:text-gray-500'
          )}
        />
        <div className="flex-1">
          <div className="flex items-center justify-between">
            <span>{item.name}</span>
          </div>
          {item.description && (
            <p className="text-xs text-gray-500 mt-0.5">
              {item.description}
            </p>
          )}
        </div>
      </NavLink>
    )
  }

  return (
    <>
      {/* Desktop sidebar */}
      <div className="hidden lg:flex lg:flex-col lg:w-64 lg:fixed lg:inset-y-0">
        <div className="flex-1 flex flex-col min-h-0 bg-white border-r border-gray-200">
          {/* Logo */}
          <div className="flex items-center h-16 flex-shrink-0 px-4 border-b border-gray-200">
            <div className="flex items-center space-x-3">
              <div className="flex-shrink-0">
                <Shield className="h-8 w-8 text-sentinel-600" />
              </div>
              <div>
                <h1 className="text-lg font-semibold text-gray-900">
                  Sentinel
                </h1>
                <p className="text-xs text-gray-500">
                  Security Scanner
                </p>
              </div>
            </div>
          </div>

          {/* Navigation */}
          <nav className="flex-1 px-4 py-6 space-y-2 overflow-y-auto">
            {navigation.map((item) => (
              <NavItem key={item.name} item={item} />
            ))}
          </nav>

          {/* Footer */}
          <div className="flex-shrink-0 p-4 border-t border-gray-200">
            <NavLink
              to="/settings"
              className={({ isActive }) =>
                cn(
                  'group flex items-center px-3 py-2 text-sm font-medium rounded-lg transition-colors duration-200',
                  isActive
                    ? 'bg-sentinel-100 text-sentinel-700'
                    : 'text-gray-600 hover:text-gray-900 hover:bg-gray-50'
                )
              }
            >
              <Settings className="mr-3 h-5 w-5 text-gray-400 group-hover:text-gray-500" />
              Settings
            </NavLink>
          </div>
        </div>
      </div>

      {/* Mobile sidebar */}
      <div
        className={cn(
          'lg:hidden fixed inset-y-0 left-0 z-50 w-64 bg-white border-r border-gray-200 transform transition-transform duration-300 ease-in-out',
          open ? 'translate-x-0' : '-translate-x-full'
        )}
      >
        <div className="flex flex-col h-full">
          {/* Header with close button */}
          <div className="flex items-center justify-between h-16 px-4 border-b border-gray-200">
            <div className="flex items-center space-x-3">
              <Shield className="h-8 w-8 text-sentinel-600" />
              <div>
                <h1 className="text-lg font-semibold text-gray-900">
                  Sentinel
                </h1>
                <p className="text-xs text-gray-500">
                  Security Scanner
                </p>
              </div>
            </div>
            <button
              onClick={onClose}
              className="p-2 rounded-lg text-gray-400 hover:text-gray-600 hover:bg-gray-100"
            >
              <X className="h-5 w-5" />
            </button>
          </div>

          {/* Navigation */}
          <nav className="flex-1 px-4 py-6 space-y-2 overflow-y-auto">
            {navigation.map((item) => (
              <NavItem key={item.name} item={item} mobile />
            ))}
          </nav>

          {/* Footer */}
          <div className="flex-shrink-0 p-4 border-t border-gray-200">
            <NavLink
              to="/settings"
              onClick={onClose}
              className={({ isActive }) =>
                cn(
                  'group flex items-center px-3 py-2 text-sm font-medium rounded-lg transition-colors duration-200',
                  isActive
                    ? 'bg-sentinel-100 text-sentinel-700'
                    : 'text-gray-600 hover:text-gray-900 hover:bg-gray-50'
                )
              }
            >
              <Settings className="mr-3 h-5 w-5 text-gray-400 group-hover:text-gray-500" />
              Settings
            </NavLink>
          </div>
        </div>
      </div>
    </>
  )
}

export default Sidebar