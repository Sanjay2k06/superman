import { Navigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import Loader from './Loader'
import Navbar from './Navbar'
import Sidebar from './Sidebar'
import { motion } from 'framer-motion'

export default function ProtectedRoute({ children }) {
  const { user, loading } = useAuth()

  if (loading) return <Loader label="Checking session..." />
  if (!user) return <Navigate to="/login" replace />

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <Navbar />
      <div className="flex flex-1 min-w-0">
        <Sidebar />
        <motion.main
          initial={{ opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.2 }}
          className="flex-1 min-w-0 px-4 sm:px-6 lg:px-10 py-6 sm:py-8 min-h-[calc(100vh-64px)] overflow-x-hidden"
        >
          <div className="w-full max-w-[1600px] mx-auto">{children}</div>
        </motion.main>
      </div>
    </div>
  )
}
