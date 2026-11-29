import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { useNavigate } from 'react-router-dom'
import {
  FiBarChart2,
  FiBookOpen,
  FiCheckCircle,
  FiClock,
  FiCode,
  FiCpu,
  FiHash,
  FiLayers,
  FiPlay,
  FiShield,
  FiUsers,
} from 'react-icons/fi'
import * as testService from '../services/testService'
import * as platformService from '../services/platformService'
import Loader from '../components/Loader'
import { ErrorBanner, PageHeader, StatusBadge } from '../components/ui/DesignSystem'

const SECTION_ICONS = {
  quantitative: FiHash,
  logical: FiCpu,
  verbal: FiBookOpen,
  data_interpretation: FiBarChart2,
}

const LEVEL_BUTTONS = [
  { key: 'easy', label: 'Level 1 · Easy', variant: 'success' },
  { key: 'medium', label: 'Level 2 · Medium', variant: 'warning' },
  { key: 'hard', label: 'Level 3 · Hard', variant: 'danger' },
]

export default function TakeTest() {
  const navigate = useNavigate()
  const [bankData, setBankData] = useState(null)
  const [loading, setLoading] = useState(true)

  // Selection mode: single category/level or mixed builder
  const [mode, setMode] = useState('single') // 'single' | 'mixed'
  const [selectedSection, setSelectedSection] = useState('quantitative')
  const [selectedDifficulty, setSelectedDifficulty] = useState('easy')
  const [mixedSections, setMixedSections] = useState(['quantitative', 'logical', 'verbal', 'data_interpretation'])
  const [mixedDifficulties, setMixedDifficulties] = useState(['easy', 'medium', 'hard'])

  const [questionCount, setQuestionCount] = useState(10)
  const [durationMinutes, setDurationMinutes] = useState(15)
  const [negativeMarking, setNegativeMarking] = useState(true)
  const [starting, setStarting] = useState(false)
  const [error, setError] = useState('')
  const [companies, setCompanies] = useState([])
  const [roles, setRoles] = useState([])
  const [companyId, setCompanyId] = useState('')
  const [roleId, setRoleId] = useState('')

  const loadData = async () => {
    setLoading(true)
    setError('')
    const [bankRes, optRes] = await Promise.allSettled([
      testService.getAptitudeBankOverview(),
      platformService.getSetupOptions(),
    ])
    if (bankRes.status === 'fulfilled') {
      setBankData(bankRes.value.data)
    } else {
      setError('Could not load Aptitude question banks.')
    }
    if (optRes.status === 'fulfilled') {
      setCompanies(optRes.value.data?.companies || [])
      setRoles(optRes.value.data?.roles || [])
    }
    setLoading(false)
  }

  useEffect(() => {
    loadData()
  }, [])

  const sections = bankData?.sections || []

  // Calculate exact available question count for current selection
  const availableQuestions = (() => {
    if (!sections.length) return 0
    if (mode === 'single') {
      const sec = sections.find((s) => s.key === selectedSection)
      if (!sec) return 0
      if (selectedDifficulty === 'all') return sec.total_questions
      return sec.levels?.[selectedDifficulty]?.available_questions || 0
    }
    return sections
      .filter((s) => mixedSections.includes(s.key))
      .reduce((sum, s) => {
        const diffSum = mixedDifficulties.reduce(
          (ds, d) => ds + (s.levels?.[d]?.available_questions || 0),
          0
        )
        return sum + diffSum
      }, 0)
  })()

  useEffect(() => {
    if (availableQuestions > 0) {
      setQuestionCount((prev) => Math.max(1, Math.min(prev || 10, availableQuestions)))
    }
  }, [availableQuestions])

  const handleCardLevelSelect = (secKey, diffKey) => {
    setMode('single')
    setSelectedSection(secKey)
    setSelectedDifficulty(diffKey)
    const sec = sections.find((s) => s.key === secKey)
    const avail = sec?.levels?.[diffKey]?.available_questions || 10
    const recDur = sec?.levels?.[diffKey]?.recommended_duration_minutes || 15
    setQuestionCount(Math.min(12, Math.max(1, avail)))
    setDurationMinutes(recDur)
  }

  const toggleMixedSection = (key) => {
    setMixedSections((prev) =>
      prev.includes(key) ? (prev.length > 1 ? prev.filter((k) => k !== key) : prev) : [...prev, key]
    )
  }

  const toggleMixedDifficulty = (key) => {
    setMixedDifficulties((prev) =>
      prev.includes(key) ? (prev.length > 1 ? prev.filter((k) => k !== key) : prev) : [...prev, key]
    )
  }

  const startAptitude = async (e) => {
    e.preventDefault()
    if (availableQuestions <= 0) {
      setError('No questions available in the selected category/level combination.')
      return
    }
    setError('')
    setStarting(true)
    try {
      const payload =
        mode === 'single'
          ? {
              category: 'aptitude',
              section: selectedSection,
              difficulty: selectedDifficulty,
              question_count: Math.min(Number(questionCount), availableQuestions),
              duration_minutes: Number(durationMinutes),
              negative_marking: negativeMarking,
              negative_mark_value: 0.25,
              company_id: companyId || null,
              role_id: roleId || null,
            }
          : {
              category: 'aptitude',
              sections: mixedSections,
              difficulties: mixedDifficulties,
              question_count: Math.min(Number(questionCount), availableQuestions),
              duration_minutes: Number(durationMinutes),
              negative_marking: negativeMarking,
              negative_mark_value: 0.25,
              company_id: companyId || null,
              role_id: roleId || null,
            }

      const res = await testService.startTimedTest(payload)
      navigate(`/take-test/session/${res.data.attempt.id}`)
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not start timed aptitude test.')
    } finally {
      setStarting(false)
    }
  }

  const quickCategories = [
    { key: 'technical', label: 'Technical MCQ', icon: FiCpu, tone: 'bg-indigo-50 text-indigo-600 border-indigo-100', desc: 'Core CS, DBMS, OS & networking fundamentals.', to: '/take-test/technical' },
    { key: 'hr', label: 'HR Situational Quiz', icon: FiUsers, tone: 'bg-rose-50 text-rose-600 border-rose-100', desc: 'Workplace judgement & behavioural scenarios.', to: '/take-test/hr' },
    { key: 'coding_mcq', label: 'Coding Fundamentals', icon: FiHash, tone: 'bg-blue-50 text-blue-600 border-blue-100', desc: 'DSA complexity, recursion & output MCQs.', to: '/take-test/coding' },
    { key: 'coding_arena', label: 'Coding Arena (IDE)', icon: FiCode, tone: 'bg-emerald-50 text-emerald-600 border-emerald-100', desc: '78 DSA problems across Easy, Medium & Hard.', to: '/coding' },
  ]

  if (loading) return <Loader label="Loading Aptitude & Test Question Banks..." />

  const activeDiffDesc =
    mode === 'single'
      ? bankData?.difficulty_descriptions?.[selectedDifficulty] || 'Mixed difficulty questions.'
      : `Combined assessment across ${mixedSections.length} categories and ${mixedDifficulties.join(', ')} levels.`

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow="3-Level Structured Assessment Center"
        title="Aptitude & Objective Tests"
        subtitle="Select any Aptitude category and difficulty level (Easy, Medium, or Hard) or customize a mixed placement paper backed by live question-bank counts."
        actions={
          <StatusBadge variant="info">
            {bankData?.total_aptitude_questions || 0} Aptitude Questions Ready
          </StatusBadge>
        }
      />

      <ErrorBanner message={error} onRetry={loadData} />

      {/* 4 Category Cards with Independent 3-Level Selector */}
      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-bold text-slate-900">1. Choose Category & Difficulty Level</h2>
            <p className="text-xs text-slate-500">
              Each category maintains independent Easy, Medium, and Hard question banks. Click any level to configure your exam.
            </p>
          </div>
          <div className="inline-flex gap-1 p-1 bg-white border border-slate-200 rounded-xl">
            <button
              type="button"
              onClick={() => setMode('single')}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
                mode === 'single' ? 'bg-slate-900 text-white' : 'text-slate-600 hover:bg-slate-50'
              }`}
            >
              Single Category
            </button>
            <button
              type="button"
              onClick={() => setMode('mixed')}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition inline-flex items-center gap-1 ${
                mode === 'mixed' ? 'bg-slate-900 text-white' : 'text-slate-600 hover:bg-slate-50'
              }`}
            >
              <FiLayers className="w-3 h-3" /> Mixed-Category Paper
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {sections.map((sec) => {
            const Icon = SECTION_ICONS[sec.key] || FiBookOpen
            const isCardSelected =
              mode === 'single'
                ? selectedSection === sec.key
                : mixedSections.includes(sec.key)

            return (
              <div
                key={sec.key}
                className={`surface-card p-5 space-y-4 transition ${
                  isCardSelected ? 'border-primary-500 ring-2 ring-primary-100' : 'hover:border-slate-300'
                }`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-start gap-3">
                    <div className="w-10 h-10 rounded-xl bg-primary-50 text-primary-600 flex items-center justify-center shrink-0">
                      <Icon className="w-5 h-5" />
                    </div>
                    <div>
                      <h3 className="text-base font-bold text-slate-900">{sec.label}</h3>
                      <p className="text-xs text-slate-500 mt-0.5 leading-relaxed">{sec.description}</p>
                    </div>
                  </div>
                  <div className="text-right shrink-0">
                    <StatusBadge variant="info">{sec.total_questions} Qs</StatusBadge>
                    <p className="text-[11px] text-slate-500 mt-1">
                      {sec.attempts > 0 ? `Best ${sec.best_score}% (${sec.attempts} runs)` : 'Not attempted'}
                    </p>
                  </div>
                </div>

                <div className="grid grid-cols-3 gap-2.5">
                  {LEVEL_BUTTONS.map((lvl) => {
                    const info = sec.levels?.[lvl.key] || { available_questions: 0, best_score: 0, attempts: 0 }
                    const active = mode === 'single' && selectedSection === sec.key && selectedDifficulty === lvl.key
                    return (
                      <button
                        key={lvl.key}
                        type="button"
                        onClick={() => handleCardLevelSelect(sec.key, lvl.key)}
                        className={`p-3 rounded-xl border text-left transition ${
                          active
                            ? 'border-primary-600 bg-primary-50 ring-1 ring-primary-200'
                            : 'border-slate-200 bg-slate-50/70 hover:bg-white hover:border-slate-300'
                        }`}
                      >
                        <p className="text-xs font-bold text-slate-900">{lvl.label}</p>
                        <p className="text-[11px] text-slate-600 mt-0.5 font-medium">
                          {info.available_questions} Qs available
                        </p>
                        <p className="text-[10px] text-slate-400 mt-0.5">
                          {info.attempts > 0 ? `Best: ${info.best_score}%` : `~${info.recommended_duration_minutes}m`}
                        </p>
                      </button>
                    )
                  })}
                </div>
              </div>
            )
          })}
        </div>
      </section>

      {/* Assessment Configuration + Exam Instructions */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <form onSubmit={startAptitude} className="lg:col-span-8 surface-card p-6 space-y-5">
          <div>
            <h2 className="text-lg font-bold text-slate-900">2. Configure Timed Assessment</h2>
            <p className="text-xs text-slate-500 mt-0.5">{activeDiffDesc}</p>
          </div>

          {mode === 'mixed' && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 bg-slate-50 border border-slate-200/70 rounded-2xl p-4">
              <div className="space-y-2">
                <p className="text-xs font-bold text-slate-700">Included Categories</p>
                <div className="flex flex-wrap gap-2">
                  {sections.map((s) => (
                    <button
                      type="button"
                      key={s.key}
                      onClick={() => toggleMixedSection(s.key)}
                      className={`px-3 py-1.5 rounded-xl text-xs font-semibold border transition ${
                        mixedSections.includes(s.key)
                          ? 'bg-primary-600 text-white border-primary-600'
                          : 'bg-white text-slate-600 border-slate-200'
                      }`}
                    >
                      {s.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="space-y-2">
                <p className="text-xs font-bold text-slate-700">Included Difficulty Levels</p>
                <div className="flex flex-wrap gap-2">
                  {LEVEL_BUTTONS.map((d) => (
                    <button
                      type="button"
                      key={d.key}
                      onClick={() => toggleMixedDifficulty(d.key)}
                      className={`px-3 py-1.5 rounded-xl text-xs font-semibold border transition ${
                        mixedDifficulties.includes(d.key)
                          ? 'bg-slate-900 text-white border-slate-900'
                          : 'bg-white text-slate-600 border-slate-200'
                      }`}
                    >
                      {d.label}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
            <div>
              <label className="text-xs font-semibold text-slate-700">
                Question Count (Max {availableQuestions} available)
              </label>
              <input
                type="number"
                min={1}
                max={Math.max(1, availableQuestions)}
                value={questionCount}
                onChange={(e) => setQuestionCount(Math.min(availableQuestions || 1, Math.max(1, Number(e.target.value) || 1)))}
                className="mt-1 w-full px-3.5 py-2.5 border border-slate-200 rounded-xl bg-white"
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Duration (Minutes)</label>
              <input
                type="number"
                min={1}
                max={120}
                value={durationMinutes}
                onChange={(e) => setDurationMinutes(Number(e.target.value) || 10)}
                className="mt-1 w-full px-3.5 py-2.5 border border-slate-200 rounded-xl bg-white"
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Company Tag (Optional)</label>
              <select
                value={companyId}
                onChange={(e) => setCompanyId(e.target.value)}
                className="mt-1 w-full px-3.5 py-2.5 border border-slate-200 rounded-xl bg-white"
              >
                <option value="">General Placement</option>
                {companies.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-700">Role Tag (Optional)</label>
              <select
                value={roleId}
                onChange={(e) => setRoleId(e.target.value)}
                className="mt-1 w-full px-3.5 py-2.5 border border-slate-200 rounded-xl bg-white"
              >
                <option value="">General Role</option>
                {roles.map((r) => <option key={r.id} value={r.id}>{r.title}</option>)}
              </select>
            </div>
          </div>

          <label className="flex items-center gap-2.5 text-sm text-slate-700 cursor-pointer bg-slate-50 border border-slate-200/70 rounded-xl p-3.5">
            <input
              type="checkbox"
              checked={negativeMarking}
              onChange={(e) => setNegativeMarking(e.target.checked)}
              className="rounded text-primary-600"
            />
            <span>
              <strong className="text-slate-900">Enable Negative Marking (-0.25)</strong>
              <span className="block text-xs text-slate-500">
                Incorrect answers deduct 0.25 marks; unanswered questions carry 0 penalty.
              </span>
            </span>
          </label>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-xs text-slate-500">
              Bank pool size: <strong className="text-slate-800">{availableQuestions} matching questions</strong>
            </p>
            <button
              type="submit"
              disabled={starting || availableQuestions === 0}
              className="px-6 py-3 rounded-xl bg-primary-600 text-white font-semibold text-sm hover:bg-primary-700 disabled:opacity-60 inline-flex items-center gap-2 shadow-sm"
            >
              <FiPlay /> {starting ? 'Preparing Exam...' : 'Start Timed Assessment'}
            </button>
          </div>
        </form>

        {/* Instructions Panel */}
        <div className="lg:col-span-4 surface-card p-6 space-y-4">
          <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <FiShield className="text-primary-600" /> Exam Rules & Readiness
          </h3>
          <ul className="space-y-2.5 text-xs text-slate-600">
            <li className="flex items-start gap-2">
              <FiClock className="text-primary-600 mt-0.5 shrink-0" />
              <span><strong>Live Countdown & Auto-Submit:</strong> Timer runs continuously and submits automatically on expiry.</span>
            </li>
            <li className="flex items-start gap-2">
              <FiCheckCircle className="text-emerald-600 mt-0.5 shrink-0" />
              <span><strong>Server-Side Answers & Autosave:</strong> Correct answers and explanations stay hidden until submission; answers autosave automatically.</span>
            </li>
            <li className="flex items-start gap-2">
              <FiCheckCircle className="text-emerald-600 mt-0.5 shrink-0" />
              <span><strong>Section & Difficulty Analytics:</strong> Post-submit scorecard details both section-wise and difficulty-wise accuracy.</span>
            </li>
          </ul>
          <div className="bg-slate-50 rounded-xl p-4 text-xs text-slate-700 space-y-1.5 border border-slate-100">
            <p className="font-bold text-slate-900">Selected Paper Summary</p>
            <p>Questions: <strong>{questionCount}</strong> (of {availableQuestions} available)</p>
            <p>Duration: <strong>{durationMinutes} minutes</strong></p>
            <p className="capitalize">
              Track: <strong>{mode === 'single' ? `${selectedSection.replace('_', ' ')} (${selectedDifficulty})` : `Mixed (${mixedSections.length} sections)`}</strong>
            </p>
          </div>
        </div>
      </div>

      {/* Topic Practice & Coding Arena */}
      <div className="space-y-4">
        <h2 className="text-lg font-bold text-slate-900">Other Objective Assessments & Coding Arena</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
          {quickCategories.map((cat, i) => (
            <motion.div
              key={cat.key}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.04 }}
              whileHover={{ y: -3 }}
              onClick={() => navigate(cat.to)}
              className="cursor-pointer surface-card p-5 sm:p-6 hover:border-primary-300 transition flex flex-col justify-between gap-4 group"
            >
              <div className="space-y-3">
                <div className={`w-11 h-11 rounded-xl border flex items-center justify-center ${cat.tone}`}>
                  <cat.icon className="text-xl" />
                </div>
                <div>
                  <h3 className="text-base font-bold text-slate-900 group-hover:text-primary-700 transition">{cat.label}</h3>
                  <p className="text-xs sm:text-sm text-slate-500 mt-1 leading-relaxed">{cat.desc}</p>
                </div>
              </div>
              <span className="text-xs sm:text-sm font-semibold text-primary-600 group-hover:underline">
                Open Module →
              </span>
            </motion.div>
          ))}
        </div>
      </div>
    </div>
  )
}
