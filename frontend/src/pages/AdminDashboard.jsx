import { useEffect, useState } from 'react'
import {
  FiActivity as Activity,
  FiAlertCircle as AlertCircle,
  FiBookOpen as BookOpen,
  FiBriefcase as Building2,
  FiCheckCircle as CheckCircle2,
  FiCpu as Cpu,
  FiDatabase as Database,
  FiDollarSign as DollarSign,
  FiFlag as Flag,
  FiShield as ShieldCheck,
  FiTrash2 as Trash2,
  FiUpload as Upload,
  FiZap as Sparkles,
} from 'react-icons/fi'
import * as platformService from '../services/platformService'
import { useAuth } from '../context/AuthContext'
import Loader from '../components/Loader'
import AdminUsersDirectory from '../components/admin/AdminUsersDirectory'
import {
  ConfirmModal,
  ErrorBanner,
  PageHeader,
  StatCard,
  StatusBadge,
} from '../components/ui/DesignSystem'

const TABS = [
  { key: 'analytics', label: 'Analytics & Usage' },
  { key: 'users', label: 'Users, Docs & Tests' },
  { key: 'ai', label: 'Groq & AI Config' },
  { key: 'companies', label: 'Companies & Roles' },
  { key: 'questions', label: 'Questions & Coding' },
  { key: 'rag', label: 'RAG Monitoring' },
  { key: 'governance', label: 'Quotas & Reviews' },
]

export default function AdminDashboard() {
  const { user } = useAuth()
  const isAdmin = Boolean(user?.is_admin || user?.is_staff)
  const [tab, setTab] = useState('analytics')
  const [loading, setLoading] = useState(true)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')

  const [analytics, setAnalytics] = useState(null)
  const [aiConfig, setAiConfig] = useState(null)
  const [groqStatus, setGroqStatus] = useState(null)
  const [testingGroq, setTestingGroq] = useState(false)

  const [companies, setCompanies] = useState([])
  const [roles, setRoles] = useState([])
  const [newCompany, setNewCompany] = useState({ name: '', industry: '', description: '', interview_style: '' })
  const [newRole, setNewRole] = useState({ title: '', key_skills: '', description: '' })

  const [questions, setQuestions] = useState([])
  const [bankSummary, setBankSummary] = useState(null)
  const [qFilterSection, setQFilterSection] = useState('all')
  const [qFilterDiff, setQFilterDiff] = useState('all')
  const [editingQuestion, setEditingQuestion] = useState(null)
  const [newQuestion, setNewQuestion] = useState({
    category: 'aptitude',
    section: 'quantitative',
    topic: '',
    text: '',
    option_a: '',
    option_b: '',
    option_c: '',
    option_d: '',
    correct_option: 'a',
    difficulty: 'medium',
    explanation: '',
  })
  const [codingProblems, setCodingProblems] = useState([])
  const [cFilterDiff, setCFilterDiff] = useState('all')
  const [cSearch, setCSearch] = useState('')
  const [editingProblem, setEditingProblem] = useState(null)
  const [newProblem, setNewProblem] = useState({
    title: '',
    difficulty: 'medium',
    topic: 'Algorithms',
    statement: '',
    sample_input: '',
    sample_output: '',
    hidden_input: '',
    hidden_output: '',
    hint_1: '',
    hint_2: '',
    hint_3: '',
    reference_solution_python: '',
  })

  const [ragData, setRagData] = useState(null)
  const [newRagDoc, setNewRagDoc] = useState({
    title: '',
    document_type: 'platform_resource',
    topic: '',
    content: '',
  })

  const [subscriptions, setSubscriptions] = useState([])
  const [interviews, setInterviews] = useState([])

  const [confirmDelete, setConfirmDelete] = useState(null)
  const [deleting, setDeleting] = useState(false)

  const loadTabData = async () => {
    if (!isAdmin) return
    setLoading(true)
    setError('')
    try {
      const [an, cfg, comps, rls, qs, cp, summary, rag, subs, ivs] = await Promise.all([
        platformService.getAdminAnalytics(),
        platformService.getAIConfig(),
        platformService.getCompanies(),
        platformService.getRoles(),
        platformService.getAdminQuestions(),
        platformService.getAdminCodingProblems(),
        platformService.getQuestionBankSummary(),
        platformService.getRagMonitoring(),
        platformService.getSubscriptions(),
        platformService.getFlaggedInterviews(true),
      ])
      setAnalytics(an.data)
      setAiConfig(cfg.data)
      setCompanies(comps.data || [])
      setRoles(rls.data || [])
      setQuestions(qs.data || [])
      setCodingProblems(cp.data || [])
      setBankSummary(summary.data)
      setRagData(rag.data)
      setSubscriptions(subs.data || [])
      setInterviews(ivs.data || [])
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load admin console data.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadTabData()
  }, [isAdmin])

  if (!isAdmin) {
    return (
      <div className="surface-card p-8 max-w-xl mx-auto text-center space-y-2 border border-rose-200 bg-rose-50/40">
        <AlertCircle className="w-8 h-8 text-rose-600 mx-auto" />
        <h2 className="text-base font-bold text-slate-900">Restricted Access</h2>
        <p className="text-sm text-slate-600">Administrator privileges are required to view this console.</p>
      </div>
    )
  }

  if (loading) return <Loader text="Loading admin console..." />

  const handleTestGroq = async () => {
    setTestingGroq(true)
    setGroqStatus(null)
    try {
      const res = await platformService.testGroqConnection(aiConfig?.model)
      setGroqStatus(res.data)
    } catch (err) {
      setGroqStatus(err.response?.data || { ok: false, message: 'Groq test failed.' })
    } finally {
      setTestingGroq(false)
    }
  }

  const saveAiConfig = async (e) => {
    e.preventDefault()
    setError('')
    setNotice('')
    try {
      const res = await platformService.updateAIConfig(aiConfig)
      setAiConfig(res.data)
      setNotice('AI configuration updated.')
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to save AI configuration.')
    }
  }

  const addCompany = async (e) => {
    e.preventDefault()
    setError('')
    setNotice('')
    try {
      const res = await platformService.createCompany(newCompany)
      setCompanies((p) => [...p, res.data])
      setNewCompany({ name: '', industry: '', description: '', interview_style: '' })
      setNotice('Company added & indexed in RAG.')
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not create company.')
    }
  }

  const addRole = async (e) => {
    e.preventDefault()
    setError('')
    setNotice('')
    try {
      const res = await platformService.createRole(newRole)
      setRoles((p) => [...p, res.data])
      setNewRole({ title: '', key_skills: '', description: '' })
      setNotice('Role added & indexed in RAG.')
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not create job role.')
    }
  }

  const addQuestion = async (e) => {
    e.preventDefault()
    setError('')
    setNotice('')
    try {
      await platformService.createAdminQuestion(newQuestion)
      setNewQuestion({ ...newQuestion, text: '', option_a: '', option_b: '', option_c: '', option_d: '', explanation: '' })
      setNotice('Question added.')
      await loadTabData()
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not add question.')
    }
  }

  const saveEditQuestion = async (e) => {
    e.preventDefault()
    if (!editingQuestion) return
    setError('')
    setNotice('')
    try {
      await platformService.updateAdminQuestion(editingQuestion.id, editingQuestion)
      setEditingQuestion(null)
      setNotice('Question updated.')
      await loadTabData()
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not update question.')
    }
  }

  const handleBulkUpload = async (e) => {
    const file = e.target.files[0]
    e.target.value = ''
    if (!file) return
    setError('')
    setNotice('')
    try {
      const res = await platformService.bulkUploadQuestions(file)
      setNotice(`Bulk uploaded ${res.data.created} questions.`)
      loadTabData()
    } catch (err) {
      setError(err.response?.data?.detail || 'Bulk upload failed.')
    }
  }

  const addCodingProblem = async (e) => {
    e.preventDefault()
    setError('')
    setNotice('')
    try {
      await platformService.createAdminCodingProblem({
        title: newProblem.title,
        difficulty: newProblem.difficulty,
        topic: newProblem.topic,
        statement: newProblem.statement,
        sample_input: newProblem.sample_input,
        sample_output: newProblem.sample_output,
        hint_1: newProblem.hint_1,
        hint_2: newProblem.hint_2,
        hint_3: newProblem.hint_3,
        reference_solution: newProblem.reference_solution_python
          ? { python: newProblem.reference_solution_python }
          : {},
        test_cases: [
          { input_data: newProblem.sample_input, expected_output: newProblem.sample_output, is_sample: true, points: 25 },
          {
            input_data: newProblem.hidden_input || newProblem.sample_input,
            expected_output: newProblem.hidden_output || newProblem.sample_output,
            is_sample: false,
            points: 75,
          },
        ],
      })
      setNewProblem({
        title: '',
        difficulty: 'medium',
        topic: 'Algorithms',
        statement: '',
        sample_input: '',
        sample_output: '',
        hidden_input: '',
        hidden_output: '',
        hint_1: '',
        hint_2: '',
        hint_3: '',
        reference_solution_python: '',
      })
      setNotice('Coding problem created with hints, solution, and sample/hidden cases.')
      await loadTabData()
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to create coding problem.')
    }
  }

  const saveEditProblem = async (e) => {
    e.preventDefault()
    if (!editingProblem) return
    setError('')
    setNotice('')
    try {
      await platformService.updateAdminCodingProblem(editingProblem.id, {
        title: editingProblem.title,
        difficulty: editingProblem.difficulty,
        topic: editingProblem.topic,
        statement: editingProblem.statement,
        constraints: editingProblem.constraints,
        hint_1: editingProblem.hint_1,
        hint_2: editingProblem.hint_2,
        hint_3: editingProblem.hint_3,
        reference_solution: editingProblem.reference_solution,
        sample_input: editingProblem.sample_input,
        sample_output: editingProblem.sample_output,
        test_cases: editingProblem.test_cases,
        is_active: editingProblem.is_active,
      })
      setEditingProblem(null)
      setNotice('Coding problem updated.')
      await loadTabData()
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to update coding problem.')
    }
  }

  const addRagDoc = async (e) => {
    e.preventDefault()
    setError('')
    setNotice('')
    try {
      await platformService.uploadRagDocument(newRagDoc)
      setNewRagDoc({ title: '', document_type: 'platform_resource', topic: '', content: '' })
      setNotice('Knowledge document chunked, embedded & indexed in ChromaDB.')
      const rag = await platformService.getRagMonitoring()
      setRagData(rag.data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to index RAG knowledge document.')
    }
  }

  const executeConfirmedDelete = async () => {
    if (!confirmDelete) return
    setDeleting(true)
    setError('')
    try {
      if (confirmDelete.kind === 'company') await platformService.deleteCompany(confirmDelete.id)
      if (confirmDelete.kind === 'role') await platformService.deleteRole(confirmDelete.id)
      if (confirmDelete.kind === 'question') await platformService.deleteAdminQuestion(confirmDelete.id)
      if (confirmDelete.kind === 'coding') await platformService.deleteAdminCodingProblem(confirmDelete.id)
      if (confirmDelete.kind === 'rag') await platformService.deleteRagDocument(confirmDelete.id)
      setNotice(`${confirmDelete.label} deleted.`)
      setConfirmDelete(null)
      await loadTabData()
    } catch {
      setError(`Failed to delete ${confirmDelete.label}.`)
    } finally {
      setDeleting(false)
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Platform Operations"
        title="Admin Console"
        subtitle="Manage Groq LLM configuration, RAG knowledge indexing, question banks, company profiles, and usage quotas."
      />

      {/* Tab Navigation */}
      <div className="inline-flex flex-wrap gap-1.5 p-1 bg-white border border-slate-200 rounded-xl shadow-xs">
        {TABS.map((t) => (
          <button
            key={t.key}
            type="button"
            onClick={() => setTab(t.key)}
            className={`px-3.5 py-2 rounded-lg text-xs font-semibold transition ${
              tab === t.key
                ? 'bg-slate-900 text-white shadow-xs'
                : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {notice && (
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
          <span className="font-medium">{notice}</span>
        </div>
      )}
      {error && <ErrorBanner message={error} onRetry={loadTabData} />}

      {tab === 'analytics' && analytics && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <StatCard
              icon={Cpu}
              label="AI Requests (OK / Fail)"
              value={`${analytics.ai_usage.successful_requests} / ${analytics.ai_usage.failed_requests}`}
              tone="indigo"
            />
            <StatCard
              icon={Sparkles}
              label="Total AI Tokens"
              value={analytics.ai_usage.total_tokens.toLocaleString()}
              tone="blue"
            />
            <StatCard
              icon={DollarSign}
              label="Est. AI Cost (USD)"
              value={`$${analytics.ai_usage.estimated_cost_usd}`}
              tone="emerald"
            />
            <StatCard
              icon={Activity}
              label="Completion Rate"
              value={`${analytics.completion_rate_pct}%`}
              tone="amber"
            />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <div className="surface-card p-5 space-y-3">
              <h3 className="text-sm font-bold text-slate-900">Sessions Per Round</h3>
              <div className="divide-y divide-slate-100 text-sm">
                {Object.entries(analytics.sessions_per_round).map(([k, v]) => (
                  <div key={k} className="py-2.5 flex justify-between items-center capitalize">
                    <span className="text-slate-600">{k}</span>
                    <StatusBadge variant="info">{v}</StatusBadge>
                  </div>
                ))}
              </div>
            </div>
            <div className="surface-card p-5 space-y-3">
              <h3 className="text-sm font-bold text-slate-900">Drop-Off Stages</h3>
              {analytics.drop_off_points.length === 0 ? (
                <p className="text-xs text-slate-500 py-4">No early drop-offs recorded.</p>
              ) : (
                <div className="divide-y divide-slate-100 text-sm">
                  {analytics.drop_off_points.map((d) => (
                    <div key={d.current_stage} className="py-2.5 flex justify-between items-center">
                      <span className="text-slate-600">{d.current_stage}</span>
                      <StatusBadge variant="warning">{d.count}</StatusBadge>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {tab === 'users' && <AdminUsersDirectory />}

      {tab === 'ai' && aiConfig && (
        <div className="space-y-5">
          <div className="surface-card p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-sm font-bold text-slate-900">GroqCloud Connection Status (Admin-Only)</h2>
                <p className="text-xs text-slate-500 mt-0.5">
                  Verifies configured server GROQ_API_KEY and active model without exposing secrets.
                </p>
              </div>
              <button
                type="button"
                onClick={handleTestGroq}
                disabled={testingGroq}
                className="px-4 py-2 rounded-xl bg-primary-600 text-white text-xs font-semibold hover:bg-primary-700 disabled:opacity-60 transition"
              >
                {testingGroq ? 'Testing Groq...' : 'Test Groq Connection'}
              </button>
            </div>
            {groqStatus && (
              <div
                className={`p-3.5 rounded-xl text-xs font-medium flex items-center gap-2 border ${
                  groqStatus.ok
                    ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                    : 'bg-rose-50 border-rose-200 text-rose-800'
                }`}
              >
                {groqStatus.ok ? <CheckCircle2 className="w-4 h-4" /> : <AlertCircle className="w-4 h-4" />}
                <span>
                  {groqStatus.message} (Model: {groqStatus.model}
                  {groqStatus.latency_ms ? `, ${groqStatus.latency_ms}ms` : ''})
                </span>
              </div>
            )}
          </div>

          <form onSubmit={saveAiConfig} className="surface-card p-6 grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Provider</label>
              <select
                value={aiConfig.provider}
                onChange={(e) => setAiConfig({ ...aiConfig, provider: e.target.value })}
                className="w-full px-3.5 py-2 border border-slate-200 rounded-xl bg-white"
              >
                <option value="groq">groq</option>
                <option value="openai_compatible">openai_compatible</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Model</label>
              <input
                value={aiConfig.model}
                onChange={(e) => setAiConfig({ ...aiConfig, model: e.target.value })}
                className="w-full px-3.5 py-2 border border-slate-200 rounded-xl bg-white"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Default Max Questions</label>
              <input
                type="number"
                value={aiConfig.max_questions}
                onChange={(e) => setAiConfig({ ...aiConfig, max_questions: Number(e.target.value) })}
                className="w-full px-3.5 py-2 border border-slate-200 rounded-xl bg-white"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Default Duration (min)</label>
              <input
                type="number"
                value={aiConfig.session_duration_minutes}
                onChange={(e) => setAiConfig({ ...aiConfig, session_duration_minutes: Number(e.target.value) })}
                className="w-full px-3.5 py-2 border border-slate-200 rounded-xl bg-white"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Max Tokens Per Call</label>
              <input
                type="number"
                value={aiConfig.max_tokens_per_call}
                onChange={(e) => setAiConfig({ ...aiConfig, max_tokens_per_call: Number(e.target.value) })}
                className="w-full px-3.5 py-2 border border-slate-200 rounded-xl bg-white"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Rubric Version</label>
              <input
                value={aiConfig.rubric_version}
                onChange={(e) => setAiConfig({ ...aiConfig, rubric_version: e.target.value })}
                className="w-full px-3.5 py-2 border border-slate-200 rounded-xl bg-white"
              />
            </div>
            <div className="sm:col-span-2 flex justify-end pt-2">
              <button
                type="submit"
                className="px-5 py-2.5 rounded-xl bg-primary-600 hover:bg-primary-700 text-white text-xs font-semibold transition"
              >
                Save AI Config
              </button>
            </div>
          </form>
        </div>
      )}

      {tab === 'companies' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="surface-card p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <Building2 className="w-4 h-4 text-primary-600" />
                Companies ({companies.length})
              </h2>
            </div>
            <form onSubmit={addCompany} className="space-y-2.5 text-sm">
              <input
                required
                placeholder="Company Name"
                value={newCompany.name}
                onChange={(e) => setNewCompany({ ...newCompany, name: e.target.value })}
                className="w-full px-3.5 py-2 border border-slate-200 rounded-xl"
              />
              <input
                placeholder="Industry"
                value={newCompany.industry}
                onChange={(e) => setNewCompany({ ...newCompany, industry: e.target.value })}
                className="w-full px-3.5 py-2 border border-slate-200 rounded-xl"
              />
              <textarea
                placeholder="Interview Style & Focus"
                value={newCompany.interview_style}
                onChange={(e) => setNewCompany({ ...newCompany, interview_style: e.target.value })}
                rows={2}
                className="w-full px-3.5 py-2 border border-slate-200 rounded-xl"
              />
              <button
                type="submit"
                className="px-4 py-2 rounded-xl bg-primary-600 hover:bg-primary-700 text-white text-xs font-semibold transition"
              >
                Add Company
              </button>
            </form>
            <div className="space-y-2 max-h-72 overflow-y-auto text-sm">
              {companies.map((c) => (
                <div key={c.id} className="flex items-center justify-between p-3 bg-slate-50 border border-slate-100 rounded-xl">
                  <div>
                    <p className="font-semibold text-slate-900">{c.name}</p>
                    <p className="text-xs text-slate-500">{c.industry || 'General'}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => platformService.updateCompany(c.id, { is_active: !c.is_active }).then(() => loadTabData())}
                      className="text-xs px-2.5 py-1 rounded-lg bg-white border border-slate-200 hover:bg-slate-100 font-medium"
                    >
                      {c.is_active ? 'Disable' : 'Enable'}
                    </button>
                    <button
                      type="button"
                      onClick={() => setConfirmDelete({ kind: 'company', id: c.id, label: c.name })}
                      className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="surface-card p-5 space-y-4">
            <h2 className="text-sm font-bold text-slate-900">Job Roles ({roles.length})</h2>
            <form onSubmit={addRole} className="space-y-2.5 text-sm">
              <input
                required
                placeholder="Role Title"
                value={newRole.title}
                onChange={(e) => setNewRole({ ...newRole, title: e.target.value })}
                className="w-full px-3.5 py-2 border border-slate-200 rounded-xl"
              />
              <input
                placeholder="Key Skills (comma-separated)"
                value={newRole.key_skills}
                onChange={(e) => setNewRole({ ...newRole, key_skills: e.target.value })}
                className="w-full px-3.5 py-2 border border-slate-200 rounded-xl"
              />
              <textarea
                placeholder="Role Description"
                value={newRole.description}
                onChange={(e) => setNewRole({ ...newRole, description: e.target.value })}
                rows={2}
                className="w-full px-3.5 py-2 border border-slate-200 rounded-xl"
              />
              <button
                type="submit"
                className="px-4 py-2 rounded-xl bg-primary-600 hover:bg-primary-700 text-white text-xs font-semibold transition"
              >
                Add Role
              </button>
            </form>
            <div className="space-y-2 max-h-72 overflow-y-auto text-sm">
              {roles.map((r) => (
                <div key={r.id} className="flex items-center justify-between p-3 bg-slate-50 border border-slate-100 rounded-xl">
                  <div>
                    <p className="font-semibold text-slate-900">{r.title}</p>
                    <p className="text-xs text-slate-500">{r.key_skills}</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setConfirmDelete({ kind: 'role', id: r.id, label: r.title })}
                    className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {tab === 'questions' && (
        <div className="space-y-6">
          {/* Question-Bank Threshold & Coverage Monitor */}
          {bankSummary && (
            <div className="surface-card p-5 space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-sm font-bold text-slate-900">Question-Bank Health Monitor</h2>
                  <p className="text-xs text-slate-500">
                    Tracks Coding (target 25–30 per level) and Aptitude (target 10–15 per category × difficulty) quantities.
                  </p>
                </div>
                <div className="flex gap-2">
                  <StatusBadge variant="info">Coding: {bankSummary.coding?.total} problems</StatusBadge>
                  <StatusBadge variant="success">Aptitude: {bankSummary.aptitude?.total} questions</StatusBadge>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                {(bankSummary.coding?.levels || []).map((lvl) => (
                  <div key={lvl.difficulty} className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 space-y-1.5">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-slate-900">{lvl.label}</span>
                      <StatusBadge variant={lvl.status === 'ok' ? 'success' : 'warning'}>
                        {lvl.count} / {lvl.min_target}–{lvl.max_target}
                      </StatusBadge>
                    </div>
                    <p className="text-[11px] text-slate-500">
                      Missing hints: {lvl.missing_hints} · Missing hidden tests: {lvl.missing_hidden_cases}
                    </p>
                  </div>
                ))}
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-left text-slate-500 border-b border-slate-200">
                      <th className="py-2 pr-4 font-semibold">Aptitude Category</th>
                      <th className="py-2 pr-4 font-semibold">Level 1 · Easy</th>
                      <th className="py-2 pr-4 font-semibold">Level 2 · Medium</th>
                      <th className="py-2 pr-4 font-semibold">Level 3 · Hard</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {['quantitative', 'logical', 'verbal', 'data_interpretation'].map((sec) => (
                      <tr key={sec}>
                        <td className="py-2.5 pr-4 font-semibold capitalize text-slate-800">{sec.replace('_', ' ')}</td>
                        {['easy', 'medium', 'hard'].map((diff) => {
                          const cell = (bankSummary.aptitude?.cells || []).find(
                            (c) => c.section === sec && c.difficulty === diff
                          )
                          return (
                            <td key={diff} className="py-2.5 pr-4">
                              {cell && (
                                <StatusBadge variant={cell.status === 'ok' ? 'success' : 'warning'}>
                                  {cell.count} Qs ({cell.status === 'ok' ? 'Target Met' : 'Low'})
                                </StatusBadge>
                              )}
                            </td>
                          )
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Aptitude & Objective MCQ Manager */}
          <div className="surface-card p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <BookOpen className="w-4 h-4 text-primary-600" />
                MCQ & Aptitude Question Bank ({questions.length} loaded)
              </h2>
              <label className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-700 cursor-pointer transition">
                <Upload className="w-3.5 h-3.5" />
                Bulk Upload CSV / XLSX
                <input type="file" accept=".csv,.xlsx" onChange={handleBulkUpload} className="hidden" />
              </label>
            </div>
            <form onSubmit={addQuestion} className="grid grid-cols-1 sm:grid-cols-4 gap-3 text-sm">
              <select
                value={newQuestion.category}
                onChange={(e) => setNewQuestion({ ...newQuestion, category: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl bg-white"
              >
                <option value="aptitude">aptitude</option>
                <option value="technical">technical</option>
                <option value="hr">hr</option>
                <option value="coding">coding</option>
              </select>
              <select
                value={newQuestion.section}
                onChange={(e) => setNewQuestion({ ...newQuestion, section: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl bg-white"
              >
                <option value="quantitative">quantitative</option>
                <option value="logical">logical</option>
                <option value="verbal">verbal</option>
                <option value="data_interpretation">data_interpretation</option>
                <option value="general">general</option>
              </select>
              <select
                value={newQuestion.difficulty}
                onChange={(e) => setNewQuestion({ ...newQuestion, difficulty: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl bg-white"
              >
                <option value="easy">easy</option>
                <option value="medium">medium</option>
                <option value="hard">hard</option>
              </select>
              <input
                placeholder="Topic"
                value={newQuestion.topic}
                onChange={(e) => setNewQuestion({ ...newQuestion, topic: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl"
              />
              <input
                required
                placeholder="Question Text"
                value={newQuestion.text}
                onChange={(e) => setNewQuestion({ ...newQuestion, text: e.target.value })}
                className="sm:col-span-4 px-3 py-2 border border-slate-200 rounded-xl"
              />
              <input
                required
                placeholder="Option A"
                value={newQuestion.option_a}
                onChange={(e) => setNewQuestion({ ...newQuestion, option_a: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl"
              />
              <input
                required
                placeholder="Option B"
                value={newQuestion.option_b}
                onChange={(e) => setNewQuestion({ ...newQuestion, option_b: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl"
              />
              <input
                placeholder="Option C"
                value={newQuestion.option_c}
                onChange={(e) => setNewQuestion({ ...newQuestion, option_c: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl"
              />
              <input
                placeholder="Option D"
                value={newQuestion.option_d}
                onChange={(e) => setNewQuestion({ ...newQuestion, option_d: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl"
              />
              <input
                placeholder="Step-by-step explanation"
                value={newQuestion.explanation}
                onChange={(e) => setNewQuestion({ ...newQuestion, explanation: e.target.value })}
                className="sm:col-span-2 px-3 py-2 border border-slate-200 rounded-xl"
              />
              <select
                value={newQuestion.correct_option}
                onChange={(e) => setNewQuestion({ ...newQuestion, correct_option: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl bg-white"
              >
                <option value="a">Correct: A</option>
                <option value="b">Correct: B</option>
                <option value="c">Correct: C</option>
                <option value="d">Correct: D</option>
              </select>
              <button
                type="submit"
                className="px-4 py-2 rounded-xl bg-primary-600 hover:bg-primary-700 text-white text-xs font-semibold transition"
              >
                Add Question
              </button>
            </form>

            {/* Filter MCQ list */}
            <div className="flex flex-wrap gap-2 pt-2 border-t border-slate-100">
              <select
                value={qFilterSection}
                onChange={(e) => setQFilterSection(e.target.value)}
                className="px-3 py-1.5 border border-slate-200 rounded-xl text-xs bg-white"
              >
                <option value="all">All Sections</option>
                <option value="quantitative">Quantitative</option>
                <option value="logical">Logical</option>
                <option value="verbal">Verbal</option>
                <option value="data_interpretation">Data Interpretation</option>
                <option value="general">General</option>
              </select>
              <select
                value={qFilterDiff}
                onChange={(e) => setQFilterDiff(e.target.value)}
                className="px-3 py-1.5 border border-slate-200 rounded-xl text-xs bg-white"
              >
                <option value="all">All Difficulties</option>
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
              </select>
            </div>

            <div className="max-h-72 overflow-y-auto space-y-2 text-xs">
              {questions
                .filter((q) => (qFilterSection === 'all' || q.section === qFilterSection) && (qFilterDiff === 'all' || q.difficulty === qFilterDiff))
                .slice(0, 60)
                .map((q) => (
                  <div key={q.id} className="flex justify-between items-center p-3 bg-slate-50 border border-slate-100 rounded-xl gap-2">
                    <span className="text-slate-700">
                      <strong className="text-slate-900">[{q.category}/{q.section}/{q.difficulty}]</strong> {q.text}
                    </span>
                    <div className="flex items-center gap-1.5 shrink-0">
                      <button
                        type="button"
                        onClick={() => setEditingQuestion({ ...q })}
                        className="px-2.5 py-1 rounded-lg bg-white border border-slate-200 text-slate-700 font-semibold hover:bg-slate-100"
                      >
                        Edit
                      </button>
                      <button
                        type="button"
                        onClick={() => setConfirmDelete({ kind: 'question', id: q.id, label: `Question #${q.id}` })}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
            </div>
          </div>

          {/* Coding Problem Manager */}
          <div className="surface-card p-5 space-y-4">
            <h2 className="text-sm font-bold text-slate-900">
              Coding Problems, Hints, Solutions & Test Cases ({codingProblems.length})
            </h2>
            <form onSubmit={addCodingProblem} className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-sm">
              <input
                required
                placeholder="Title"
                value={newProblem.title}
                onChange={(e) => setNewProblem({ ...newProblem, title: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl"
              />
              <select
                value={newProblem.difficulty}
                onChange={(e) => setNewProblem({ ...newProblem, difficulty: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl bg-white"
              >
                <option value="easy">easy</option>
                <option value="medium">medium</option>
                <option value="hard">hard</option>
              </select>
              <input
                placeholder="Topic"
                value={newProblem.topic}
                onChange={(e) => setNewProblem({ ...newProblem, topic: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl"
              />
              <textarea
                required
                placeholder="Problem Statement"
                value={newProblem.statement}
                onChange={(e) => setNewProblem({ ...newProblem, statement: e.target.value })}
                rows={2}
                className="sm:col-span-3 px-3 py-2 border border-slate-200 rounded-xl"
              />
              <input
                placeholder="Hint 1 (Concept)"
                value={newProblem.hint_1}
                onChange={(e) => setNewProblem({ ...newProblem, hint_1: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl"
              />
              <input
                placeholder="Hint 2 (Data structure / Algorithm)"
                value={newProblem.hint_2}
                onChange={(e) => setNewProblem({ ...newProblem, hint_2: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl"
              />
              <input
                placeholder="Hint 3 (Approach)"
                value={newProblem.hint_3}
                onChange={(e) => setNewProblem({ ...newProblem, hint_3: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl"
              />
              <input
                placeholder="Sample Input"
                value={newProblem.sample_input}
                onChange={(e) => setNewProblem({ ...newProblem, sample_input: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl"
              />
              <input
                placeholder="Sample Output"
                value={newProblem.sample_output}
                onChange={(e) => setNewProblem({ ...newProblem, sample_output: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl"
              />
              <input
                placeholder="Hidden Input"
                value={newProblem.hidden_input}
                onChange={(e) => setNewProblem({ ...newProblem, hidden_input: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl"
              />
              <input
                placeholder="Hidden Expected Output"
                value={newProblem.hidden_output}
                onChange={(e) => setNewProblem({ ...newProblem, hidden_output: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl"
              />
              <textarea
                placeholder="Backend-only Reference Solution (Python)"
                value={newProblem.reference_solution_python}
                onChange={(e) => setNewProblem({ ...newProblem, reference_solution_python: e.target.value })}
                rows={2}
                className="sm:col-span-2 px-3 py-2 border border-slate-200 rounded-xl font-mono text-xs"
              />
              <button
                type="submit"
                className="sm:col-span-3 px-4 py-2 rounded-xl bg-primary-600 hover:bg-primary-700 text-white text-xs font-semibold transition"
              >
                Add Coding Problem
              </button>
            </form>

            {/* Coding Problem Filter & List */}
            <div className="flex flex-wrap gap-2 pt-2 border-t border-slate-100">
              <select
                value={cFilterDiff}
                onChange={(e) => setCFilterDiff(e.target.value)}
                className="px-3 py-1.5 border border-slate-200 rounded-xl text-xs bg-white"
              >
                <option value="all">All Levels</option>
                <option value="easy">Easy</option>
                <option value="medium">Medium</option>
                <option value="hard">Hard</option>
              </select>
              <input
                placeholder="Search coding problem title..."
                value={cSearch}
                onChange={(e) => setCSearch(e.target.value)}
                className="px-3 py-1.5 border border-slate-200 rounded-xl text-xs bg-white flex-1 min-w-[200px]"
              />
            </div>

            <div className="max-h-72 overflow-y-auto space-y-2 text-xs">
              {codingProblems
                .filter(
                  (p) =>
                    (cFilterDiff === 'all' || p.difficulty === cFilterDiff) &&
                    (!cSearch.trim() || p.title.toLowerCase().includes(cSearch.toLowerCase()))
                )
                .map((p) => (
                  <div key={p.id} className="flex justify-between items-center p-3 bg-slate-50 border border-slate-100 rounded-xl gap-2">
                    <span className="text-slate-700">
                      <strong className="text-slate-900 capitalize">[{p.difficulty}] {p.title}</strong> · {p.topic} ·{' '}
                      {(p.test_cases || []).length} cases
                    </span>
                    <div className="flex items-center gap-1.5 shrink-0">
                      <button
                        type="button"
                        onClick={() => setEditingProblem({ ...p })}
                        className="px-2.5 py-1 rounded-lg bg-white border border-slate-200 text-slate-700 font-semibold hover:bg-slate-100"
                      >
                        Edit Hints & Solution
                      </button>
                      <button
                        type="button"
                        onClick={() => setConfirmDelete({ kind: 'coding', id: p.id, label: p.title })}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
            </div>
          </div>
        </div>
      )}

      {tab === 'rag' && ragData && (
        <div className="space-y-5">
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
            <StatCard icon={Database} label="Total Docs" value={ragData.summary.total_documents} tone="blue" />
            <StatCard icon={CheckCircle2} label="Indexed" value={ragData.summary.indexed_documents} tone="emerald" />
            <StatCard icon={AlertCircle} label="Failed" value={ragData.summary.failed_documents} tone="rose" />
            <StatCard icon={Sparkles} label="Total Chunks" value={ragData.summary.total_chunks} tone="indigo" />
            <StatCard icon={Activity} label="Avg Relevance" value={ragData.summary.average_top_relevance} tone="amber" />
          </div>

          <form onSubmit={addRagDoc} className="surface-card p-5 space-y-3 text-sm">
            <h3 className="font-bold text-slate-900">Index New RAG Knowledge Document</h3>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <input
                required
                placeholder="Document Title"
                value={newRagDoc.title}
                onChange={(e) => setNewRagDoc({ ...newRagDoc, title: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl"
              />
              <select
                value={newRagDoc.document_type}
                onChange={(e) => setNewRagDoc({ ...newRagDoc, document_type: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl bg-white"
              >
                <option value="platform_resource">platform_resource</option>
                <option value="company_prep">company_prep</option>
                <option value="technical_topic">technical_topic</option>
                <option value="hr_topic">hr_topic</option>
              </select>
              <input
                placeholder="Topic"
                value={newRagDoc.topic}
                onChange={(e) => setNewRagDoc({ ...newRagDoc, topic: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl"
              />
            </div>
            <textarea
              required
              rows={3}
              placeholder="Knowledge content to chunk, embed with all-MiniLM-L6-v2, and store in ChromaDB..."
              value={newRagDoc.content}
              onChange={(e) => setNewRagDoc({ ...newRagDoc, content: e.target.value })}
              className="w-full px-3 py-2 border border-slate-200 rounded-xl"
            />
            <button
              type="submit"
              className="px-4 py-2 rounded-xl bg-primary-600 hover:bg-primary-700 text-white text-xs font-semibold transition"
            >
              Embed & Index Document
            </button>
          </form>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <div className="surface-card p-5 space-y-3 text-xs">
              <h3 className="font-bold text-slate-900 text-sm">Indexed Documents</h3>
              <div className="max-h-72 overflow-y-auto space-y-2">
                {ragData.documents.map((d) => (
                  <div key={d.id} className="flex justify-between items-center p-3 bg-slate-50 border border-slate-100 rounded-xl">
                    <div>
                      <p className="font-semibold text-slate-900">{d.title}</p>
                      <p className="text-slate-500 mt-0.5">
                        {d.document_type} · {d.chunk_count} chunks · {d.status}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => setConfirmDelete({ kind: 'rag', id: d.id, label: d.title })}
                      className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            </div>
            <div className="surface-card p-5 space-y-3 text-xs">
              <h3 className="font-bold text-slate-900 text-sm">Recent Retrieval Logs</h3>
              <div className="max-h-72 overflow-y-auto space-y-2">
                {ragData.retrievals.map((r) => (
                  <div key={r.id} className="p-3 bg-slate-50 border border-slate-100 rounded-xl">
                    <p className="font-semibold text-slate-900 truncate">{r.query_text}</p>
                    <p className="text-slate-500 mt-0.5">
                      Hits: {r.retrieved_count} · Top score: {r.top_score} · {r.latency_ms}ms
                    </p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {tab === 'governance' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="surface-card p-5 space-y-3 text-xs">
            <h3 className="font-bold text-slate-900 text-sm flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-primary-600" />
              Student Quotas & Subscriptions
            </h3>
            <div className="space-y-2 max-h-80 overflow-y-auto">
              {subscriptions.map((s) => (
                <div
                  key={s.id}
                  className="flex flex-wrap items-center justify-between gap-2 p-3 bg-slate-50 border border-slate-100 rounded-xl"
                >
                  <div>
                    <p className="font-semibold text-slate-900">
                      {s.username}{' '}
                      <StatusBadge variant={s.plan_name === 'pro' ? 'purple' : 'neutral'} className="ml-1">
                        {s.plan_name.toUpperCase()}
                      </StatusBadge>
                    </p>
                    <p className="text-slate-500 mt-0.5">
                      Daily sessions: {s.daily_session_limit} · Monthly tokens: {s.monthly_token_limit.toLocaleString()}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() =>
                      platformService
                        .updateSubscription(s.id, {
                          plan_name: s.plan_name === 'free' ? 'pro' : 'free',
                          daily_session_limit: s.plan_name === 'free' ? 20 : 5,
                          monthly_token_limit: s.plan_name === 'free' ? 1000000 : 250000,
                        })
                        .then(() => loadTabData())
                    }
                    className="px-3 py-1.5 rounded-lg bg-primary-600 hover:bg-primary-700 text-white font-semibold transition"
                  >
                    Toggle Pro/Free
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div className="surface-card p-5 space-y-3 text-xs">
            <h3 className="font-bold text-slate-900 text-sm">Interview Review & Flagging</h3>
            <div className="max-h-80 overflow-y-auto space-y-2">
              {interviews.map((iv) => (
                <div
                  key={iv.id}
                  className="flex items-center justify-between p-3 bg-slate-50 border border-slate-100 rounded-xl"
                >
                  <div>
                    <p className="font-semibold text-slate-900">
                      #{iv.id} {iv.interview_type} · Score: {iv.overall_score}%
                    </p>
                    <p className="text-slate-500 mt-0.5">
                      {iv.is_flagged ? `FLAGGED: ${iv.flag_reason || 'Needs review'}` : 'Normal'}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() =>
                      platformService
                        .flagInterview(iv.id, {
                          is_flagged: !iv.is_flagged,
                          flag_reason: iv.is_flagged ? '' : 'Flagged by admin',
                        })
                        .then(() => loadTabData())
                    }
                    className={`px-2.5 py-1.5 rounded-lg flex items-center gap-1 font-semibold transition ${
                      iv.is_flagged
                        ? 'bg-emerald-100 text-emerald-800 hover:bg-emerald-200'
                        : 'bg-amber-100 text-amber-800 hover:bg-amber-200'
                    }`}
                  >
                    <Flag className="w-3 h-3" /> {iv.is_flagged ? 'Unflag' : 'Flag'}
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {editingQuestion && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <form onSubmit={saveEditQuestion} className="bg-white rounded-2xl border border-slate-200 shadow-2xl w-full max-w-2xl p-6 space-y-3 text-sm max-h-[90vh] overflow-y-auto">
            <h3 className="text-base font-bold text-slate-900">Edit Question #{editingQuestion.id}</h3>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <select value={editingQuestion.section} onChange={(e) => setEditingQuestion({ ...editingQuestion, section: e.target.value })} className="px-3 py-2 border rounded-xl">
                <option value="quantitative">quantitative</option>
                <option value="logical">logical</option>
                <option value="verbal">verbal</option>
                <option value="data_interpretation">data_interpretation</option>
                <option value="general">general</option>
              </select>
              <select value={editingQuestion.difficulty} onChange={(e) => setEditingQuestion({ ...editingQuestion, difficulty: e.target.value })} className="px-3 py-2 border rounded-xl">
                <option value="easy">easy</option>
                <option value="medium">medium</option>
                <option value="hard">hard</option>
              </select>
              <select value={editingQuestion.correct_option} onChange={(e) => setEditingQuestion({ ...editingQuestion, correct_option: e.target.value })} className="px-3 py-2 border rounded-xl">
                <option value="a">Correct: A</option>
                <option value="b">Correct: B</option>
                <option value="c">Correct: C</option>
                <option value="d">Correct: D</option>
              </select>
            </div>
            <textarea rows={2} value={editingQuestion.text} onChange={(e) => setEditingQuestion({ ...editingQuestion, text: e.target.value })} className="w-full px-3 py-2 border rounded-xl" />
            <div className="grid grid-cols-2 gap-3">
              <input value={editingQuestion.option_a} onChange={(e) => setEditingQuestion({ ...editingQuestion, option_a: e.target.value })} className="px-3 py-2 border rounded-xl" placeholder="Option A" />
              <input value={editingQuestion.option_b} onChange={(e) => setEditingQuestion({ ...editingQuestion, option_b: e.target.value })} className="px-3 py-2 border rounded-xl" placeholder="Option B" />
              <input value={editingQuestion.option_c} onChange={(e) => setEditingQuestion({ ...editingQuestion, option_c: e.target.value })} className="px-3 py-2 border rounded-xl" placeholder="Option C" />
              <input value={editingQuestion.option_d} onChange={(e) => setEditingQuestion({ ...editingQuestion, option_d: e.target.value })} className="px-3 py-2 border rounded-xl" placeholder="Option D" />
            </div>
            <textarea rows={2} value={editingQuestion.explanation || ''} onChange={(e) => setEditingQuestion({ ...editingQuestion, explanation: e.target.value })} placeholder="Explanation" className="w-full px-3 py-2 border rounded-xl" />
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setEditingQuestion(null)} className="px-4 py-2 rounded-xl border border-slate-200 text-xs font-semibold">Cancel</button>
              <button type="submit" className="px-4 py-2 rounded-xl bg-primary-600 text-white text-xs font-semibold">Save Question</button>
            </div>
          </form>
        </div>
      )}

      {editingProblem && (
        <div className="fixed inset-0 z-50 bg-slate-900/50 flex items-center justify-center p-4">
          <form onSubmit={saveEditProblem} className="bg-white rounded-2xl border border-slate-200 shadow-2xl w-full max-w-3xl p-6 space-y-3 text-sm max-h-[90vh] overflow-y-auto">
            <h3 className="text-base font-bold text-slate-900">Edit Coding Problem #{editingProblem.id}</h3>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <input value={editingProblem.title} onChange={(e) => setEditingProblem({ ...editingProblem, title: e.target.value })} className="px-3 py-2 border rounded-xl" placeholder="Title" />
              <select value={editingProblem.difficulty} onChange={(e) => setEditingProblem({ ...editingProblem, difficulty: e.target.value })} className="px-3 py-2 border rounded-xl">
                <option value="easy">easy</option>
                <option value="medium">medium</option>
                <option value="hard">hard</option>
              </select>
              <input value={editingProblem.topic} onChange={(e) => setEditingProblem({ ...editingProblem, topic: e.target.value })} className="px-3 py-2 border rounded-xl" placeholder="Topic" />
            </div>
            <textarea rows={3} value={editingProblem.statement} onChange={(e) => setEditingProblem({ ...editingProblem, statement: e.target.value })} className="w-full px-3 py-2 border rounded-xl" placeholder="Statement" />
            <input value={editingProblem.hint_1 || ''} onChange={(e) => setEditingProblem({ ...editingProblem, hint_1: e.target.value })} className="w-full px-3 py-2 border rounded-xl" placeholder="Hint 1" />
            <input value={editingProblem.hint_2 || ''} onChange={(e) => setEditingProblem({ ...editingProblem, hint_2: e.target.value })} className="w-full px-3 py-2 border rounded-xl" placeholder="Hint 2" />
            <input value={editingProblem.hint_3 || ''} onChange={(e) => setEditingProblem({ ...editingProblem, hint_3: e.target.value })} className="w-full px-3 py-2 border rounded-xl" placeholder="Hint 3" />
            <textarea
              rows={4}
              value={editingProblem.reference_solution?.python || ''}
              onChange={(e) =>
                setEditingProblem({
                  ...editingProblem,
                  reference_solution: { ...(editingProblem.reference_solution || {}), python: e.target.value },
                })
              }
              className="w-full px-3 py-2 border rounded-xl font-mono text-xs"
              placeholder="Backend-only Reference Solution (Python)"
            />
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setEditingProblem(null)} className="px-4 py-2 rounded-xl border border-slate-200 text-xs font-semibold">Cancel</button>
              <button type="submit" className="px-4 py-2 rounded-xl bg-primary-600 text-white text-xs font-semibold">Save Coding Problem</button>
            </div>
          </form>
        </div>
      )}

      <ConfirmModal
        open={Boolean(confirmDelete)}
        title="Confirm deletion"
        description={confirmDelete ? `Delete "${confirmDelete.label}"? This action cannot be undone.` : ''}
        confirmLabel="Delete"
        tone="danger"
        busy={deleting}
        onConfirm={executeConfirmedDelete}
        onCancel={() => !deleting && setConfirmDelete(null)}
      />
    </div>
  )
}
