import { useEffect, useState, useCallback } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import {
  FiCpu, FiUsers, FiPlay, FiTrash2, FiFileText, FiArrowRight, FiArrowLeft,
  FiCheckCircle, FiClock, FiLayers, FiSliders, FiShield, FiVideo, FiMessageSquare,
} from 'react-icons/fi'
import * as interviewService from '../services/interviewService'
import * as platformService from '../services/platformService'
import * as resumeService from '../services/resumeService'
import Loader from '../components/Loader'
import { PageHeader, StatusBadge, ErrorBanner, EmptyState, ConfirmModal } from '../components/ui/DesignSystem'

const TRACKS = [
  {
    key: 'technical',
    title: 'Technical Discussion Interview',
    badge: 'RAG + Groq Adaptive',
    icon: FiCpu,
    accent: 'from-blue-600 to-indigo-700',
    description:
      'Deep-dive technical round grounded in your actual resume projects, architecture decisions, core CS fundamentals, and company-specific engineering scenarios.',
    stages: ['Introduction', 'Resume & Projects', 'Skills & CS Fundamentals', 'Role Architecture', 'Production Scenario'],
    defaultQuestions: 5,
    defaultDuration: 25,
    instructions: [
      'Explain trade-offs, system boundaries, and real failure modes in your projects.',
      'Dynamic follow-up questions probe depth whenever answers are high-level.',
      'Ideal answers remain hidden until the final rubric evaluation.',
    ],
  },
  {
    key: 'hr',
    title: 'HR & Behavioural Interview',
    badge: 'STAR Rubric Evaluated',
    icon: FiUsers,
    accent: 'from-indigo-600 to-violet-700',
    description:
      'Structured behavioural interview evaluating communication, leadership, teamwork, conflict resolution, failure recovery, and company/role alignment using STAR.',
    stages: ['Self-Introduction', 'Strengths & Growth', 'STAR Experience', 'Teamwork & Conflict', 'Company & Role Fit'],
    defaultQuestions: 5,
    defaultDuration: 20,
    instructions: [
      'Structure stories using Situation, Task, Action (your personal contribution), and Result.',
      'Be ready for follow-ups on hackathon leadership, deadlines, and disagreements.',
      'Evaluated deterministically across 6 fixed HR behavioural dimensions.',
    ],
  },
]

const EXPERIENCE_LEVELS = [
  { key: 'fresher', label: 'Fresher / Graduate' },
  { key: 'junior', label: 'Junior (1–2 yrs)' },
  { key: 'mid', label: 'Mid-Level (3–5 yrs)' },
  { key: 'senior', label: 'Senior (5+ yrs)' },
]

const DIFFICULTIES = [
  { key: 'easy', label: 'Foundational' },
  { key: 'medium', label: 'Standard' },
  { key: 'hard', label: 'Challenging' },
]

function extractErrorMessage(err, fallback) {
  const data = err?.response?.data
  if (!data) return err?.message || fallback
  if (typeof data === 'string') return data
  if (data.detail) return data.detail
  if (data.message) return data.message
  const firstKey = Object.keys(data)[0]
  if (firstKey) {
    const val = data[firstKey]
    return `${firstKey}: ${Array.isArray(val) ? val[0] : String(val)}`
  }
  return fallback
}

export default function Interviews() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()

  const [step, setStep] = useState(1) // 1: Overview, 2: Configure, 3: Briefing
  const [companies, setCompanies] = useState([])
  const [roles, setRoles] = useState([])
  const [resumes, setResumes] = useState([])
  const [history, setHistory] = useState([])
  const [loading, setLoading] = useState(true)
  const [starting, setStarting] = useState(false)
  const [setupError, setSetupError] = useState('')
  const [startError, setStartError] = useState('')
  const [deleteTarget, setDeleteTarget] = useState(null)
  const [deleting, setDeleting] = useState(false)

  const [useCustomCompany, setUseCustomCompany] = useState(false)
  const [useCustomRole, setUseCustomRole] = useState(false)
  const [responseMode, setResponseMode] = useState('text') // 'text' | 'camera_text'

  const [config, setConfig] = useState({
    interview_type: searchParams.get('round') === 'hr' ? 'hr' : 'technical',
    company_id: '',
    custom_company: '',
    role_id: '',
    custom_role: '',
    resume_id: '',
    experience_level: 'fresher',
    difficulty: 'medium',
    question_count: 5,
    duration_minutes: 20,
  })

  const loadAll = useCallback(async () => {
    setLoading(true)
    setSetupError('')
    const [setupRes, resRes, histRes] = await Promise.allSettled([
      platformService.getSetupOptions(),
      resumeService.getMyResumes(),
      interviewService.getMyInterviews(),
    ])

    let loadedResumes = []
    if (resRes.status === 'fulfilled') {
      loadedResumes = resRes.value.data || []
      setResumes(loadedResumes)
    }
    if (histRes.status === 'fulfilled') {
      setHistory(histRes.value.data || [])
    }

    if (setupRes.status === 'fulfilled') {
      const opts = setupRes.value.data || {}
      setCompanies(opts.companies || [])
      setRoles(opts.roles || [])
      const pref = opts.preferences || {}
      const roundFromUrl = searchParams.get('round')
      const resumeFromUrl = searchParams.get('resume_id')
      const matchingResume = resumeFromUrl
        ? loadedResumes.find((r) => String(r.id) === String(resumeFromUrl))
        : null
      const resolvedRound =
        roundFromUrl === 'hr' || roundFromUrl === 'technical'
          ? roundFromUrl
          : (pref.round_type === 'hr' || pref.round_type === 'behavioral' ? 'hr' : 'technical')

      const hasCustomComp = Boolean(!pref.company && pref.custom_company)
      const hasCustomRole = Boolean(!pref.role && pref.custom_role)
      setUseCustomCompany(hasCustomComp)
      setUseCustomRole(hasCustomRole)

      setConfig({
        interview_type: resolvedRound,
        company_id: pref.company ? String(pref.company) : '',
        custom_company: pref.company ? '' : (pref.custom_company || ''),
        role_id: pref.role ? String(pref.role) : '',
        custom_role: pref.role ? '' : (pref.custom_role || ''),
        resume_id: matchingResume
          ? String(matchingResume.id)
          : loadedResumes[0]?.id
          ? String(loadedResumes[0].id)
          : '',
        experience_level: pref.experience_level || 'fresher',
        difficulty: pref.difficulty || 'medium',
        question_count: pref.question_count || opts.defaults?.max_questions || 5,
        duration_minutes: pref.duration_minutes || opts.defaults?.session_duration_minutes || 20,
      })
    } else {
      setSetupError(extractErrorMessage(setupRes.reason, 'Could not load interview setup options from the server.'))
    }
    setLoading(false)
  }, [searchParams])

  useEffect(() => { loadAll() }, [loadAll])

  const selectedTrack = TRACKS.find((t) => t.key === config.interview_type) || TRACKS[0]
  const selectedCompanyName = useCustomCompany
    ? (config.custom_company.trim() || 'Custom Company')
    : (companies.find((c) => String(c.id) === config.company_id)?.name || 'General')
  const selectedRoleTitle = useCustomRole
    ? (config.custom_role.trim() || 'Custom Role')
    : (roles.find((r) => String(r.id) === config.role_id)?.title || 'Software Engineer')
  const selectedResume = resumes.find((r) => String(r.id) === config.resume_id) || null

  const selectTrack = (trackKey) => {
    const tr = TRACKS.find((t) => t.key === trackKey) || TRACKS[0]
    setConfig((prev) => ({
      ...prev,
      interview_type: trackKey,
      question_count: prev.question_count || tr.defaultQuestions,
      duration_minutes: prev.duration_minutes || tr.defaultDuration,
    }))
    setStep(2)
  }

  const handleStartSession = async () => {
    setStartError('')
    setStarting(true)
    try {
      sessionStorage.setItem('interview_response_mode', responseMode)
      const payload = {
        interview_type: config.interview_type,
        company_id: !useCustomCompany && config.company_id ? Number(config.company_id) : null,
        custom_company: useCustomCompany ? config.custom_company.trim() : '',
        role_id: !useCustomRole && config.role_id ? Number(config.role_id) : null,
        custom_role: useCustomRole ? config.custom_role.trim() : '',
        resume_id: config.resume_id ? Number(config.resume_id) : null,
        experience_level: config.experience_level,
        difficulty: config.difficulty,
        question_count: Number(config.question_count) || 5,
        duration_minutes: Number(config.duration_minutes) || 20,
        interactive: true,
      }
      const res = await interviewService.startInterview(payload)
      navigate(`/interviews/session/${res.data.id}`)
    } catch (err) {
      setStartError(extractErrorMessage(err, 'Failed to start interview session. Please check your configuration and try again.'))
    } finally {
      setStarting(false)
    }
  }

  const confirmDeleteInterview = async () => {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      await interviewService.deleteInterview(deleteTarget.id)
      setHistory((prev) => prev.filter((item) => item.id !== deleteTarget.id))
      setDeleteTarget(null)
    } finally {
      setDeleting(false)
    }
  }

  if (loading) return <Loader label="Loading interview tracks and company profiles..." />

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow="Mock Interview Studio"
        title="Company-Specific AI Interviews"
        subtitle="Experience a realistic, RAG-personalized technical or HR interview tailored to your target company, role, and uploaded resume."
        actions={
          <div className="flex items-center gap-2 text-xs font-semibold">
            {[
              [1, '1. Select Track'],
              [2, '2. Configure'],
              [3, '3. Briefing'],
            ].map(([idx, label]) => (
              <button
                key={idx}
                type="button"
                onClick={() => idx <= step && setStep(idx)}
                className={`px-3 py-1.5 rounded-full border transition ${
                  step === idx
                    ? 'bg-primary-600 text-white border-primary-600'
                    : step > idx
                    ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                    : 'bg-white text-slate-400 border-slate-200 cursor-default'
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        }
      />

      <ErrorBanner message={setupError} onRetry={loadAll} />
      <ErrorBanner message={startError} />

      <AnimatePresence mode="wait">
        {/* STEP 1: INTERVIEW TRACK OVERVIEW */}
        {step === 1 && (
          <motion.div
            key="step1"
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            className="space-y-8"
          >
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {TRACKS.map((track) => {
                const isSelected = config.interview_type === track.key
                return (
                  <div
                    key={track.key}
                    className={`surface-card overflow-hidden flex flex-col justify-between transition ${
                      isSelected ? 'ring-2 ring-primary-500 border-primary-300' : 'hover:border-slate-300'
                    }`}
                  >
                    <div>
                      <div className={`bg-gradient-to-r ${track.accent} text-white p-6`}>
                        <div className="flex items-center justify-between gap-2 mb-3">
                          <div className="w-11 h-11 rounded-xl bg-white/15 flex items-center justify-center">
                            <track.icon className="text-2xl" />
                          </div>
                          <span className="px-3 py-1 rounded-full bg-white/15 text-xs font-semibold">
                            {track.badge}
                          </span>
                        </div>
                        <h2 className="text-xl font-bold">{track.title}</h2>
                        <p className="text-sm text-white/85 mt-1.5 leading-relaxed">{track.description}</p>
                      </div>

                      <div className="p-6 space-y-4">
                        <div className="flex flex-wrap gap-4 text-xs text-slate-600">
                          <span className="inline-flex items-center gap-1.5 font-medium">
                            <FiClock className="text-primary-600" /> ~{track.defaultDuration} mins
                          </span>
                          <span className="inline-flex items-center gap-1.5 font-medium">
                            <FiLayers className="text-primary-600" /> {track.defaultQuestions} adaptive questions
                          </span>
                          <span className="inline-flex items-center gap-1.5 font-medium">
                            <FiSliders className="text-primary-600" /> Configurable difficulty
                          </span>
                        </div>

                        <div>
                          <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
                            Interview Progression
                          </p>
                          <div className="flex flex-wrap gap-1.5">
                            {track.stages.map((st, idx) => (
                              <span key={st} className="px-2.5 py-1 rounded-lg bg-slate-100 text-slate-700 text-xs font-medium">
                                {idx + 1}. {st}
                              </span>
                            ))}
                          </div>
                        </div>

                        <ul className="space-y-1.5 text-xs text-slate-600 pt-1">
                          {track.instructions.map((ins) => (
                            <li key={ins} className="flex items-start gap-2">
                              <FiCheckCircle className="text-emerald-600 mt-0.5 shrink-0" />
                              <span>{ins}</span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    </div>

                    <div className="px-6 pb-6">
                      <button
                        type="button"
                        onClick={() => selectTrack(track.key)}
                        className="w-full py-3 rounded-xl bg-primary-600 text-white font-semibold text-sm hover:bg-primary-700 transition inline-flex items-center justify-center gap-2"
                      >
                        Configure {track.key === 'hr' ? 'HR / Behavioural' : 'Technical'} Round <FiArrowRight />
                      </button>
                    </div>
                  </div>
                )
              })}
            </div>

            {/* Recent Interview Sessions */}
            <div className="surface-card p-6 space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-lg font-bold text-slate-900">Your Recent Interview Sessions</h2>
                  <p className="text-xs text-slate-500">Resume interrupted sessions within 24 hours or inspect completed rubric reports.</p>
                </div>
              </div>

              {history.length === 0 ? (
                <EmptyState
                  icon={FiVideo}
                  title="No interview sessions yet"
                  description="Choose Technical or HR above to configure your first company-specific interview."
                />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead className="bg-slate-50 text-slate-500 text-left text-xs uppercase tracking-wider">
                      <tr>
                        <th className="p-3.5">Track</th>
                        <th className="p-3.5">Company & Role</th>
                        <th className="p-3.5">Status</th>
                        <th className="p-3.5">Score</th>
                        <th className="p-3.5">Date</th>
                        <th className="p-3.5 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {history.map((h) => (
                        <tr key={h.id} className="hover:bg-slate-50/70">
                          <td className="p-3.5 font-semibold capitalize text-slate-800">{h.interview_type}</td>
                          <td className="p-3.5 text-xs text-slate-600">{h.company_name} · {h.role_title}</td>
                          <td className="p-3.5">
                            <StatusBadge
                              variant={h.status === 'completed' ? 'success' : h.status === 'partial' ? 'warning' : 'info'}
                              dot
                            >
                              {h.status.replace('_', ' ')}
                            </StatusBadge>
                          </td>
                          <td className="p-3.5 font-bold text-primary-600">
                            {h.status !== 'in_progress' ? `${h.overall_score}%` : '—'}
                          </td>
                          <td className="p-3.5 text-xs text-slate-500">{new Date(h.started_at).toLocaleString()}</td>
                          <td className="p-3.5 text-right space-x-3">
                            <button
                              type="button"
                              onClick={() => navigate(h.status === 'in_progress' ? `/interviews/session/${h.id}` : `/interviews/summary/${h.id}`)}
                              className="text-primary-600 hover:underline text-xs font-semibold"
                            >
                              {h.status === 'in_progress' ? 'Resume' : 'View Report'}
                            </button>
                            <button
                              type="button"
                              onClick={() => setDeleteTarget(h)}
                              className="text-slate-400 hover:text-rose-600 text-xs"
                              title="Delete session"
                            >
                              <FiTrash2 className="inline" />
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </motion.div>
        )}

        {/* STEP 2: GUIDED CONFIGURATION */}
        {step === 2 && (
          <motion.div
            key="step2"
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            className="grid grid-cols-1 lg:grid-cols-12 gap-6"
          >
            <div className="lg:col-span-8 surface-card p-6 space-y-6">
              <div className="flex items-center justify-between border-b border-slate-100 pb-4">
                <div>
                  <StatusBadge variant="info" className="mb-1">{selectedTrack.title}</StatusBadge>
                  <h2 className="text-xl font-bold text-slate-900">Tailor Your Interview Context</h2>
                </div>
                <button
                  type="button"
                  onClick={() => setStep(1)}
                  className="text-xs font-semibold text-slate-500 hover:text-slate-800 inline-flex items-center gap-1"
                >
                  <FiArrowLeft /> Change Track
                </button>
              </div>

              {/* Company */}
              <div className="space-y-2.5">
                <div className="flex items-center justify-between">
                  <label className="text-sm font-semibold text-slate-800">Target Company</label>
                  <button
                    type="button"
                    onClick={() => setUseCustomCompany((v) => !v)}
                    className="text-xs font-semibold text-primary-600 hover:underline"
                  >
                    {useCustomCompany ? 'Choose from company list' : '+ Enter custom company'}
                  </button>
                </div>
                {useCustomCompany ? (
                  <input
                    value={config.custom_company}
                    onChange={(e) => setConfig({ ...config, company_id: '', custom_company: e.target.value })}
                    placeholder="e.g. Razorpay, Zerodha, Atlassian"
                    className="w-full px-4 py-2.5 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
                  />
                ) : (
                  <div className="space-y-2">
                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        onClick={() => setConfig({ ...config, company_id: '', custom_company: '' })}
                        className={`px-3 py-1.5 rounded-xl text-xs font-semibold border transition ${
                          !config.company_id ? 'bg-primary-600 text-white border-primary-600' : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
                        }`}
                      >
                        General / Any
                      </button>
                      {companies.map((c) => (
                        <button
                          key={c.id}
                          type="button"
                          onClick={() => setConfig({ ...config, company_id: String(c.id), custom_company: '' })}
                          className={`px-3 py-1.5 rounded-xl text-xs font-semibold border transition ${
                            config.company_id === String(c.id)
                              ? 'bg-primary-600 text-white border-primary-600'
                              : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
                          }`}
                        >
                          {c.name}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              {/* Job Role */}
              <div className="space-y-2.5">
                <div className="flex items-center justify-between">
                  <label className="text-sm font-semibold text-slate-800">Target Job Role</label>
                  <button
                    type="button"
                    onClick={() => setUseCustomRole((v) => !v)}
                    className="text-xs font-semibold text-primary-600 hover:underline"
                  >
                    {useCustomRole ? 'Choose from role list' : '+ Enter custom role'}
                  </button>
                </div>
                {useCustomRole ? (
                  <input
                    value={config.custom_role}
                    onChange={(e) => setConfig({ ...config, role_id: '', custom_role: e.target.value })}
                    placeholder="e.g. Backend Engineering Intern"
                    className="w-full px-4 py-2.5 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
                  />
                ) : (
                  <select
                    value={config.role_id}
                    onChange={(e) => setConfig({ ...config, role_id: e.target.value, custom_role: '' })}
                    className="w-full px-4 py-2.5 border border-slate-200 rounded-xl text-sm bg-white focus:outline-none focus:ring-2 focus:ring-primary-500"
                  >
                    <option value="">General Software Engineer</option>
                    {roles.map((r) => (
                      <option key={r.id} value={r.id}>{r.title}</option>
                    ))}
                  </select>
                )}
              </div>

              {/* Experience & Difficulty */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                <div className="space-y-2">
                  <label className="text-sm font-semibold text-slate-800">Experience Level</label>
                  <div className="grid grid-cols-2 gap-2">
                    {EXPERIENCE_LEVELS.map((lvl) => (
                      <button
                        key={lvl.key}
                        type="button"
                        onClick={() => setConfig({ ...config, experience_level: lvl.key })}
                        className={`px-3 py-2 rounded-xl text-xs font-semibold border transition ${
                          config.experience_level === lvl.key
                            ? 'bg-primary-50 text-primary-700 border-primary-400'
                            : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
                        }`}
                      >
                        {lvl.label}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="space-y-2">
                  <label className="text-sm font-semibold text-slate-800">Difficulty</label>
                  <div className="grid grid-cols-3 gap-2">
                    {DIFFICULTIES.map((d) => (
                      <button
                        key={d.key}
                        type="button"
                        onClick={() => setConfig({ ...config, difficulty: d.key })}
                        className={`px-3 py-2 rounded-xl text-xs font-semibold border transition ${
                          config.difficulty === d.key
                            ? 'bg-primary-50 text-primary-700 border-primary-400'
                            : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
                        }`}
                      >
                        {d.label}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              {/* Question Count & Duration */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
                <div>
                  <label className="text-sm font-semibold text-slate-800 block mb-2">
                    Number of Questions ({config.question_count})
                  </label>
                  <div className="flex gap-2">
                    {[3, 5, 7, 10].map((cnt) => (
                      <button
                        key={cnt}
                        type="button"
                        onClick={() => setConfig({ ...config, question_count: cnt })}
                        className={`flex-1 py-2 rounded-xl text-xs font-semibold border ${
                          Number(config.question_count) === cnt
                            ? 'bg-primary-600 text-white border-primary-600'
                            : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
                        }`}
                      >
                        {cnt} Qs
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <label className="text-sm font-semibold text-slate-800 block mb-2">
                    Session Duration ({config.duration_minutes} mins)
                  </label>
                  <div className="flex gap-2">
                    {[15, 20, 30, 45].map((mins) => (
                      <button
                        key={mins}
                        type="button"
                        onClick={() => setConfig({ ...config, duration_minutes: mins })}
                        className={`flex-1 py-2 rounded-xl text-xs font-semibold border ${
                          Number(config.duration_minutes) === mins
                            ? 'bg-primary-600 text-white border-primary-600'
                            : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
                        }`}
                      >
                        {mins}m
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              {/* Resume RAG Selection */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <label className="text-sm font-semibold text-slate-800">Resume Context (RAG Personalisation)</label>
                  <button type="button" onClick={() => navigate('/resume')} className="text-xs font-semibold text-primary-600 hover:underline">
                    Manage Resumes
                  </button>
                </div>
                <select
                  value={config.resume_id}
                  onChange={(e) => setConfig({ ...config, resume_id: e.target.value })}
                  className="w-full px-4 py-2.5 border border-slate-200 rounded-xl text-sm bg-white focus:outline-none focus:ring-2 focus:ring-primary-500"
                >
                  <option value="">No resume (use company & role knowledge only)</option>
                  {resumes.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.original_filename || `Resume #${r.id}`} — ATS {r.resume_score}/100 ({r.rag_indexing?.retrieval_ready || r.rag_indexing?.verified_in_chroma ? `${r.rag_indexing.vector_count} RAG vectors` : 'not indexed'})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {/* Readiness Summary Sidebar */}
            <div className="lg:col-span-4 space-y-4">
              <div className="surface-card p-6 space-y-5 sticky top-24">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-primary-600">Readiness Summary</p>
                  <h3 className="text-lg font-bold text-slate-900 mt-0.5">{selectedTrack.title}</h3>
                </div>

                <div className="space-y-3 text-sm border-y border-slate-100 py-4">
                  <div className="flex justify-between gap-2"><span className="text-slate-500">Company</span><strong className="text-slate-800 text-right">{selectedCompanyName}</strong></div>
                  <div className="flex justify-between gap-2"><span className="text-slate-500">Role</span><strong className="text-slate-800 text-right">{selectedRoleTitle}</strong></div>
                  <div className="flex justify-between gap-2"><span className="text-slate-500">Level</span><strong className="text-slate-800 capitalize">{config.experience_level}</strong></div>
                  <div className="flex justify-between gap-2"><span className="text-slate-500">Difficulty</span><strong className="text-slate-800 capitalize">{config.difficulty}</strong></div>
                  <div className="flex justify-between gap-2"><span className="text-slate-500">Format</span><strong className="text-slate-800">{config.question_count} Qs · {config.duration_minutes}m</strong></div>
                </div>

                <div className="bg-slate-50 rounded-xl p-3.5 space-y-1.5 text-xs">
                  <p className="font-semibold text-slate-700 flex items-center gap-1.5">
                    <FiFileText className="text-primary-600" />
                    {selectedResume ? (selectedResume.original_filename || `Resume #${selectedResume.id}`) : 'No resume attached'}
                  </p>
                  {selectedResume && (
                    <StatusBadge variant={selectedResume.rag_indexing?.verified_in_chroma ? 'success' : 'warning'} dot>
                      {selectedResume.rag_indexing?.verified_in_chroma
                        ? `RAG Ready (${selectedResume.rag_indexing.vector_count} chunks)`
                        : 'RAG not indexed yet'}
                    </StatusBadge>
                  )}
                </div>

                <button
                  type="button"
                  onClick={() => setStep(3)}
                  className="w-full py-3 rounded-xl bg-primary-600 text-white font-semibold text-sm hover:bg-primary-700 transition inline-flex items-center justify-center gap-2"
                >
                  Continue to Briefing <FiArrowRight />
                </button>
              </div>
            </div>
          </motion.div>
        )}

        {/* STEP 3: PRE-INTERVIEW BRIEFING */}
        {step === 3 && (
          <motion.div
            key="step3"
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            className="max-w-3xl mx-auto surface-card overflow-hidden"
          >
            <div className={`bg-gradient-to-r ${selectedTrack.accent} text-white p-6 md:p-8`}>
              <p className="text-xs uppercase tracking-wider font-semibold text-white/80">Pre-Interview Briefing</p>
              <h2 className="text-2xl font-bold mt-1">{selectedCompanyName} — {selectedRoleTitle}</h2>
              <p className="text-sm text-white/85 mt-1">{selectedTrack.title} · {config.question_count} Questions · {config.duration_minutes} Minutes</p>
            </div>

            <div className="p-6 md:p-8 space-y-6">
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
                <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/70">
                  <p className="text-slate-500">Experience & Difficulty</p>
                  <p className="font-bold text-slate-800 capitalize mt-1">{config.experience_level} · {config.difficulty}</p>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/70">
                  <p className="text-slate-500">Resume Grounding</p>
                  <p className="font-bold text-slate-800 mt-1 truncate">
                    {selectedResume ? (selectedResume.original_filename || `Resume #${selectedResume.id}`) : 'General KB Only'}
                  </p>
                </div>
                <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/70">
                  <p className="text-slate-500">Evaluation Rubric</p>
                  <p className="font-bold text-slate-800 mt-1">
                    {config.interview_type === 'hr' ? '6 Fixed HR Dimensions' : '5 Fixed Technical Dimensions'}
                  </p>
                </div>
              </div>

              {/* Response Mode */}
              <div className="space-y-2.5">
                <p className="text-sm font-semibold text-slate-800">Select Interview Room Mode</p>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <button
                    type="button"
                    onClick={() => setResponseMode('text')}
                    className={`p-4 rounded-xl border text-left transition flex items-start gap-3 ${
                      responseMode === 'text' ? 'border-primary-500 bg-primary-50/70' : 'border-slate-200 hover:bg-slate-50'
                    }`}
                  >
                    <FiMessageSquare className="text-xl text-primary-600 mt-0.5 shrink-0" />
                    <div>
                      <p className="text-sm font-semibold text-slate-900">Focused Text Room</p>
                      <p className="text-xs text-slate-500 mt-0.5">Clean distraction-free conversational interview without webcam.</p>
                    </div>
                  </button>
                  <button
                    type="button"
                    onClick={() => setResponseMode('camera_text')}
                    className={`p-4 rounded-xl border text-left transition flex items-start gap-3 ${
                      responseMode === 'camera_text' ? 'border-primary-500 bg-primary-50/70' : 'border-slate-200 hover:bg-slate-50'
                    }`}
                  >
                    <FiVideo className="text-xl text-primary-600 mt-0.5 shrink-0" />
                    <div>
                      <p className="text-sm font-semibold text-slate-900">Camera Preview + Text</p>
                      <p className="text-xs text-slate-500 mt-0.5">Enable self-view webcam alongside typed responses for realistic presence.</p>
                    </div>
                  </button>
                </div>
              </div>

              <div className="bg-blue-50/70 border border-blue-100 rounded-xl p-4 text-xs text-blue-900 space-y-1.5">
                <p className="font-semibold flex items-center gap-1.5"><FiShield /> Interview Guidelines</p>
                <p>1. One question is presented at a time; your responses are saved immediately before generating the next turn.</p>
                <p>2. Follow-up questions adapt to your actual answers and retrieved resume/project details.</p>
                <p>3. You may end the interview early at any point to receive a partial rubric report.</p>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setStep(2)}
                  disabled={starting}
                  className="px-5 py-2.5 rounded-xl border border-slate-200 text-sm font-semibold text-slate-700 hover:bg-slate-50 inline-flex items-center gap-2"
                >
                  <FiArrowLeft /> Edit Configuration
                </button>
                <button
                  type="button"
                  onClick={handleStartSession}
                  disabled={starting}
                  className="px-7 py-3 rounded-xl bg-primary-600 text-white text-sm font-semibold hover:bg-primary-700 disabled:opacity-60 inline-flex items-center gap-2 shadow-sm shadow-primary-600/20"
                >
                  <FiPlay /> {starting ? 'Preparing Interview Room...' : 'Confirm & Start Interview'}
                </button>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      <ConfirmModal
        open={Boolean(deleteTarget)}
        title="Delete Interview Session?"
        description="This permanently removes the interview session, its conversation transcript, and its evaluation report."
        confirmLabel="Delete Session"
        tone="danger"
        busy={deleting}
        onConfirm={confirmDeleteInterview}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  )
}
