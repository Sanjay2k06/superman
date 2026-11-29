import { useState } from 'react'
import { Link, useNavigate, Navigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { useAuth } from '../context/AuthContext'

export default function Signup() {
  const { signup, user, loading } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({
    username: '', email: '', password: '', first_name: '', last_name: '', phone: '',
  })
  const [errors, setErrors] = useState({})
  const [submitting, setSubmitting] = useState(false)

  if (!loading && user) return <Navigate to="/dashboard" replace />

  const handleChange = (e) => setForm({ ...form, [e.target.name]: e.target.value })

  const getFieldError = (field) => {
    const err = errors[field]
    if (!err) return null
    return Array.isArray(err) ? err[0] : String(err)
  }

  const knownFields = new Set(['first_name', 'last_name', 'username', 'email', 'phone', 'password'])
  const generalError =
    getFieldError('detail') ||
    getFieldError('non_field_errors') ||
    Object.entries(errors)
      .filter(([key]) => !knownFields.has(key))
      .map(([, val]) => (Array.isArray(val) ? val[0] : String(val)))[0]

  const handleSubmit = async (e) => {
    e.preventDefault()
    setErrors({})
    setSubmitting(true)
    try {
      await signup(form)
      navigate('/dashboard')
    } catch (err) {
      setErrors(err.response?.data || { detail: 'Something went wrong. Please try again.' })
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 px-4 py-10">
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="surface-card p-8 w-full max-w-lg shadow-xl"
      >
        <div className="flex items-center gap-2.5 mb-5">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-primary-600 to-indigo-700 text-white font-extrabold flex items-center justify-center text-sm shadow-sm">
            PF
          </div>
          <div>
            <p className="text-sm font-extrabold text-slate-900 leading-tight">PrepForge AI</p>
            <p className="text-[11px] text-slate-500 leading-none">Interview Readiness Suite</p>
          </div>
        </div>

        <h2 className="text-2xl font-bold text-slate-900 mb-1">Create your account</h2>
        <p className="text-sm text-slate-500 mb-6">Start practicing for your next interview today.</p>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="text-xs font-semibold text-slate-700">First Name</label>
              <input name="first_name" value={form.first_name} onChange={handleChange} maxLength={150}
                className="mt-1 w-full px-4 py-2.5 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-primary-500/20 focus:border-primary-500" />
              {getFieldError('first_name') && <p className="text-rose-600 text-xs mt-1">{getFieldError('first_name')}</p>}
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Last Name</label>
              <input name="last_name" value={form.last_name} onChange={handleChange} maxLength={150}
                className="mt-1 w-full px-4 py-2.5 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-primary-500/20 focus:border-primary-500" />
              {getFieldError('last_name') && <p className="text-rose-600 text-xs mt-1">{getFieldError('last_name')}</p>}
            </div>
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-700">Username</label>
            <input name="username" value={form.username} onChange={handleChange} required maxLength={150}
              className="mt-1 w-full px-4 py-2.5 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-primary-500/20 focus:border-primary-500" />
            {getFieldError('username') && <p className="text-rose-600 text-xs mt-1">{getFieldError('username')}</p>}
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-700">Email</label>
            <input type="email" name="email" value={form.email} onChange={handleChange} required
              className="mt-1 w-full px-4 py-2.5 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-primary-500/20 focus:border-primary-500" />
            {getFieldError('email') && <p className="text-rose-600 text-xs mt-1">{getFieldError('email')}</p>}
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-700">Phone</label>
            <input name="phone" value={form.phone} onChange={handleChange} maxLength={20}
              className="mt-1 w-full px-4 py-2.5 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-primary-500/20 focus:border-primary-500" />
            {getFieldError('phone') && <p className="text-rose-600 text-xs mt-1">{getFieldError('phone')}</p>}
          </div>
          <div>
            <label className="text-xs font-semibold text-slate-700">Password</label>
            <input type="password" name="password" value={form.password} onChange={handleChange} required minLength={6}
              className="mt-1 w-full px-4 py-2.5 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-primary-500/20 focus:border-primary-500" />
            {getFieldError('password') && <p className="text-rose-600 text-xs mt-1">{getFieldError('password')}</p>}
          </div>

          {generalError && <div className="bg-rose-50 border border-rose-200 text-rose-700 text-sm p-3 rounded-xl">{generalError}</div>}

          <motion.button
            whileTap={{ scale: 0.97 }}
            type="submit" disabled={submitting}
            className="w-full bg-primary-600 text-white text-sm font-semibold py-2.5 rounded-xl hover:bg-primary-700 transition disabled:opacity-60 shadow-sm"
          >
            {submitting ? 'Creating account...' : 'Sign Up'}
          </motion.button>
        </form>

        <p className="text-center text-sm text-slate-500 mt-6">
          Already have an account? <Link to="/login" className="text-primary-600 font-semibold hover:underline">Login</Link>
        </p>
      </motion.div>
    </div>
  )
}
