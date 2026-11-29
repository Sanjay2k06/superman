import { Link, Navigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { useAuth } from '../context/AuthContext'
import { FiArrowRight, FiVideo, FiCode, FiBarChart2, FiFileText, FiCheckCircle } from 'react-icons/fi'

const features = [
  { icon: FiVideo, title: 'Live Camera Interviews', desc: 'Practice with real camera & mic sessions that feel like the real thing.' },
  { icon: FiCode, title: 'Aptitude, Technical & Coding Tests', desc: 'Timed MCQs and coding questions pulled from a growing question bank.' },
  { icon: FiBarChart2, title: 'Score Analytics', desc: 'Track communication, technical & confidence trends across every attempt.' },
  { icon: FiFileText, title: 'Resume Scoring', desc: 'Upload your resume and get instant parsing, scoring & suggestions.' },
]

const stats = [
  { value: '4', label: 'Test Categories' },
  { value: '100+', label: 'Practice Questions' },
  { value: '24/7', label: 'Available Anytime' },
]

export default function Landing() {
  const { user, loading } = useAuth()
  if (!loading && user) return <Navigate to="/dashboard" replace />

  return (
    <div className="min-h-screen bg-gradient-to-br from-primary-800 via-primary-700 to-slate-900">
      {/* Nav */}
      <nav className="flex items-center justify-between px-6 md:px-12 py-6 max-w-7xl mx-auto">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-white/15 border border-white/20 text-white font-extrabold flex items-center justify-center text-sm shadow-sm">
            PF
          </div>
          <div>
            <span className="text-white font-bold text-lg tracking-tight block leading-tight">PrepForge AI</span>
            <span className="text-primary-200 text-[11px] font-medium block leading-none">Interview Readiness Suite</span>
          </div>
        </div>
        <div className="flex gap-3">
          <Link to="/login" className="text-white/90 text-sm font-semibold px-4 py-2 rounded-xl hover:bg-white/10 transition">
            Login
          </Link>
          <Link to="/signup" className="bg-white text-primary-700 text-sm font-semibold px-4 py-2 rounded-xl hover:bg-primary-50 transition shadow-sm">
            Sign Up
          </Link>
        </div>
      </nav>

      {/* Hero */}
      <div className="flex items-center justify-center px-6 pt-10 pb-16">
        <motion.div
          initial={{ opacity: 0, y: 30 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6 }}
          className="text-center max-w-3xl"
        >
          <span className="inline-block bg-white/10 text-white text-sm px-4 py-1 rounded-full mb-6">
            AI-Powered Mock Interview Platform
          </span>
          <h1 className="text-4xl md:text-6xl font-extrabold text-white mb-6 leading-tight">
            Ace Your Next Interview.<br />
            <span className="bg-gradient-to-r from-amber-300 to-orange-300 bg-clip-text text-transparent">
              Practice Like It's Real.
            </span>
          </h1>
          <p className="text-primary-100 text-lg mb-8 max-w-2xl mx-auto">
            Take aptitude, technical, HR & coding tests, simulate live interviews with camera &
            microphone, and track your growth with detailed analytics — all in one platform built
            for job-ready students.
          </p>
          <div className="flex gap-4 justify-center flex-wrap">
            <Link
              to="/signup"
              className="bg-white text-primary-700 font-semibold px-6 py-3 rounded-xl flex items-center gap-2 hover:bg-primary-50 transition shadow-lg shadow-black/10"
            >
              Get Started Free <FiArrowRight />
            </Link>
            <Link
              to="/login"
              className="border border-white/40 text-white font-semibold px-6 py-3 rounded-xl hover:bg-white/10 transition"
            >
              Login
            </Link>
          </div>

          {/* Stats */}
          <div className="flex justify-center gap-10 mt-14 flex-wrap">
            {stats.map((s) => (
              <div key={s.label} className="text-center">
                <div className="text-3xl font-bold text-white">{s.value}</div>
                <div className="text-primary-200 text-sm">{s.label}</div>
              </div>
            ))}
          </div>
        </motion.div>
      </div>

      {/* Features */}
      <div className="bg-white/5 backdrop-blur-sm py-16 px-6">
        <div className="max-w-6xl mx-auto">
          <h2 className="text-2xl md:text-3xl font-bold text-white text-center mb-10">
            Everything you need to prep with confidence
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {features.map((f, i) => (
              <motion.div
                key={f.title}
                initial={{ opacity: 0, y: 20 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ delay: i * 0.08 }}
                className="bg-white/10 rounded-2xl p-6 text-left hover:bg-white/15 transition"
              >
                <f.icon className="text-3xl text-amber-300 mb-3" />
                <h3 className="text-white font-semibold mb-2">{f.title}</h3>
                <p className="text-primary-100 text-sm">{f.desc}</p>
              </motion.div>
            ))}
          </div>
        </div>
      </div>

      {/* CTA footer */}
      <div className="py-12 px-6 text-center">
        <div className="flex items-center justify-center gap-2 text-primary-100 mb-4">
          <FiCheckCircle /> Free to use &nbsp;·&nbsp; No credit card required
        </div>
        <Link
          to="/signup"
          className="bg-white text-primary-700 font-semibold px-6 py-3 rounded-xl inline-flex items-center gap-2 hover:bg-primary-50 transition"
        >
          Start Practicing Now <FiArrowRight />
        </Link>
      </div>
    </div>
  )
}
