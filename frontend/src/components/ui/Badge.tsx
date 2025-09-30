import React from 'react'
import { cn, getSeverityColor, getStatusColor } from '../../lib/utils'
import type { SeverityLevel, ScanStatus } from '../../types/api'

interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: 'default' | 'secondary' | 'success' | 'warning' | 'danger'
  severity?: SeverityLevel
  status?: ScanStatus
  size?: 'sm' | 'md' | 'lg'
  children: React.ReactNode
}

const Badge: React.FC<BadgeProps> = ({ 
  className,
  variant = 'default',
  severity,
  status,
  size = 'md',
  children,
  ...props 
}) => {
  const baseClasses = 'inline-flex items-center font-medium rounded-full border'
  
  const sizes = {
    sm: 'px-2 py-0.5 text-xs',
    md: 'px-2.5 py-1 text-xs',
    lg: 'px-3 py-1.5 text-sm',
  }
  
  const variants = {
    default: 'bg-gray-100 text-gray-700 border-gray-200',
    secondary: 'bg-gray-50 text-gray-600 border-gray-200',
    success: 'bg-green-100 text-green-700 border-green-200',
    warning: 'bg-yellow-100 text-yellow-700 border-yellow-200',
    danger: 'bg-red-100 text-red-700 border-red-200',
  }
  
  // Determine color class based on severity or status
  let colorClass = variants[variant]
  
  if (severity) {
    colorClass = getSeverityColor(severity)
  } else if (status) {
    colorClass = getStatusColor(status)
  }
  
  return (
    <span
      className={cn(
        baseClasses,
        sizes[size],
        colorClass,
        className
      )}
      {...props}
    >
      {children}
    </span>
  )
}

export default Badge