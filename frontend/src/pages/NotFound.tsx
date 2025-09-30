import React from 'react'
import { Helmet } from 'react-helmet-async'
import { Link } from 'react-router-dom'
import { Home, ArrowLeft } from 'lucide-react'
import Button from '../components/ui/Button'

const NotFound: React.FC = () => {
  return (
    <div className="min-h-screen bg-gray-50 flex items-center justify-center px-4">
      <Helmet>
        <title>Page Not Found - Project Sentinel</title>
      </Helmet>
      
      <div className="text-center">
        <div className="mb-8">
          <h1 className="text-9xl font-bold text-gray-300">404</h1>
          <h2 className="text-3xl font-bold text-gray-900 mb-2">
            Page Not Found
          </h2>
          <p className="text-gray-600 text-lg">
            The page you're looking for doesn't exist or has been moved.
          </p>
        </div>
        
        <div className="flex flex-col sm:flex-row gap-4 justify-center">
          <Button
            as={Link}
            to="/"
            icon={Home}
            size="lg"
          >
            Back to Dashboard
          </Button>
          
          <Button
            variant="outline"
            onClick={() => window.history.back()}
            icon={ArrowLeft}
            size="lg"
          >
            Go Back
          </Button>
        </div>
      </div>
    </div>
  )
}

export default NotFound