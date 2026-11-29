import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  FiAward as Award,
  FiBookOpen as BookOpen,
  FiCode as Code2,
  FiDownload as Download,
  FiExternalLink as ExternalLink,
  FiFileText as FileSpreadsheet,
  FiMessageSquare as MessageSquare,
  FiTrendingUp as TrendingUp,
} from 'react-icons/fi'
import {
  EmptyState,
  ErrorBanner,
  PageHeader,
  StatCard,
  StatusBadge,
} from '../components/ui/DesignSystem'
import Loader from '../components/Loader'
import { getAllResults, getResultSummary } from '../services/resultsService'
import { downloadReportPdf } from '../services/interviewService'

const TABS = [
  { id: 'all', label: 'All Rounds' },
  { id: 'interviews', label: 'AI Interviews' },
  { id: 'tests', label: 'Aptitude & Tests' },
  { id: 'coding', label: 'Coding Arena' },
]

function scoreTone(score) {
  const num = Number(score || 0)
  if (num >= 75) return 'success'
  if (num >= 50) return 'warning'
  return 'danger'
}

export default function Results() {
  const [results, setResults] = useState({
    test_results: [],
    interview_results: [],
    coding_results: [],
  })
  const [summary, setSummary] = useState(null)
  const [activeTab, setActiveTab] = useState('all')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [downloadingId, setDownloadingId] = useState(null)

  const loadData = async () => {
    setLoading(true)
    setError('')
    const [resOutcome, sumOutcome] = await Promise.allSettled([
      getAllResults(),
      getResultSummary(),
    ])
    if (resOutcome.status === 'fulfilled') {
      setResults({
        test_results: resOutcome.value.data?.test_results || [],
        interview_results: resOutcome.value.data?.interview_results || [],
        coding_results: resOutcome.value.data?.coding_results || [],
      })
    } else {
      setError('Unable to load your assessment results right now. Please try again.')
    }
    if (sumOutcome.status === 'fulfilled') {
      setSummary(sumOutcome.value.data)
    }
    setLoading(false)
  }

  useEffect(() => {
    loadData()
  }, [])

  const handleDownloadPdf = async (interviewId) => {
    setDownloadingId(interviewId)
    try {
      const res = await downloadReportPdf(interviewId)
      const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }))
      const link = document.createElement('a')
      link.href = url
      link.setAttribute('download', `interview_report_${interviewId}.pdf`)
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.URL.revokeObjectURL(url)
    } catch {
      setError('Could not generate the PDF report for this interview.')
    } finally {
      setDownloadingId(null)
    }
  }

  const totalCompleted =
    (results.interview_results?.length || 0) +
    (results.test_results?.length || 0) +
    (results.coding_results?.length || 0)

  const showInterviews = activeTab === 'all' || activeTab === 'interviews'
  const showTests = activeTab === 'all' || activeTab === 'tests'
  const showCoding = activeTab === 'all' || activeTab === 'coding'

  return (
    <div className="space-y-6">
          <PageHeader
            eyebrow="Performance Reports"
            title="Assessment Results"
            subtitle="Inspect your evaluated AI interviews, aptitude tests, and coding rounds with downloadable scorecards."
            actions={
              <div className="flex items-center gap-2">
                <Link
                  to="/analytics"
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-200 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-50 transition"
                >
                  <TrendingUp className="w-3.5 h-3.5" />
                  Analytics
                </Link>
                <Link
                  to="/interviews"
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-primary-600 hover:bg-primary-700 text-xs font-semibold text-white shadow-sm transition"
                >
                  New Mock Interview
                </Link>
              </div>
            }
          />

          {error && (
            <div className="mb-6">
              <ErrorBanner message={error} onRetry={loadData} />
            </div>
          )}

          {loading ? (
            <Loader text="Loading assessment scorecards..." />
          ) : (
            <div className="space-y-6">
              {/* Summary KPIs */}
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <StatCard
                  icon={MessageSquare}
                  label="Avg Interview Score"
                  value={`${Math.round(summary?.average_interview_score || 0)}%`}
                  sublabel={`${summary?.total_interviews_completed || 0} completed · Best ${Math.round(summary?.highest_interview_score || 0)}%`}
                  tone="indigo"
                />
                <StatCard
                  icon={BookOpen}
                  label="Avg Aptitude Score"
                  value={`${Math.round(summary?.average_test_score || 0)}%`}
                  sublabel={`${summary?.total_tests_taken || 0} submitted · Best ${Math.round(summary?.highest_test_score || 0)}%`}
                  tone="blue"
                />
                <StatCard
                  icon={Code2}
                  label="Best Coding Score"
                  value={`${Math.round(summary?.highest_coding_score || 0)}%`}
                  sublabel={`${summary?.total_coding_sessions || 0} coding rounds finished`}
                  tone="emerald"
                />
                <StatCard
                  icon={Award}
                  label="Total Reports Ready"
                  value={totalCompleted}
                  sublabel={summary?.total_partial_attempts ? `${summary.total_partial_attempts} ended early` : 'Across all modules'}
                  tone="amber"
                />
              </div>

              {/* Filter Tabs */}
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="inline-flex flex-wrap gap-1.5 p-1 bg-white border border-slate-200 rounded-xl shadow-xs">
                  {TABS.map((tab) => {
                    const count =
                      tab.id === 'all'
                        ? totalCompleted
                        : tab.id === 'interviews'
                        ? results.interview_results.length
                        : tab.id === 'tests'
                        ? results.test_results.length
                        : results.coding_results.length
                    const active = activeTab === tab.id
                    return (
                      <button
                        key={tab.id}
                        type="button"
                        onClick={() => setActiveTab(tab.id)}
                        className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition flex items-center gap-1.5 ${
                          active
                            ? 'bg-slate-900 text-white shadow-xs'
                            : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50'
                        }`}
                      >
                        {tab.label}
                        <span
                          className={`px-1.5 py-0.5 rounded-md text-[10px] font-bold ${
                            active ? 'bg-white/20 text-white' : 'bg-slate-100 text-slate-500'
                          }`}
                        >
                          {count}
                        </span>
                      </button>
                    )
                  })}
                </div>
              </div>

              {totalCompleted === 0 ? (
                <div className="surface-card">
                  <EmptyState
                    icon={FileSpreadsheet}
                    title="No evaluated rounds yet"
                    description="Complete an AI Interview, Aptitude Test, or Coding Arena session to inspect structured reports and question-by-question feedback."
                    action={
                      <div className="flex flex-wrap justify-center gap-2">
                        <Link
                          to="/interviews"
                          className="px-4 py-2 rounded-xl bg-primary-600 hover:bg-primary-700 text-white text-xs font-semibold transition"
                        >
                          Start AI Interview
                        </Link>
                        <Link
                          to="/take-test"
                          className="px-4 py-2 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold transition"
                        >
                          Take Aptitude Test
                        </Link>
                      </div>
                    }
                  />
                </div>
              ) : (
                <div className="space-y-6">
                  {/* AI Interview Reports */}
                  {showInterviews && (
                    <section className="surface-card overflow-hidden">
                      <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between gap-3">
                        <div className="flex items-center gap-2.5">
                          <div className="w-8 h-8 rounded-lg bg-indigo-50 text-indigo-600 flex items-center justify-center">
                            <MessageSquare className="w-4 h-4" />
                          </div>
                          <div>
                            <h2 className="text-sm font-bold text-slate-900">AI Interview Evaluations</h2>
                            <p className="text-xs text-slate-500">Evidence-based dimension scoring & transcript reports</p>
                          </div>
                        </div>
                        <StatusBadge variant="info">{results.interview_results.length} reports</StatusBadge>
                      </div>

                      {results.interview_results.length === 0 ? (
                        <EmptyState
                          icon={MessageSquare}
                          title="No completed interviews"
                          description="Run a Technical or HR mock interview to generate an executive AI report."
                          action={
                            <Link
                              to="/interviews"
                              className="px-4 py-2 rounded-xl bg-primary-600 text-white text-xs font-semibold hover:bg-primary-700"
                            >
                              Launch Interview
                            </Link>
                          }
                        />
                      ) : (
                        <div className="overflow-x-auto">
                          <table className="w-full text-sm">
                            <thead>
                              <tr className="text-left text-[11px] font-semibold uppercase tracking-wider text-slate-500 bg-slate-50/70 border-b border-slate-100">
                                <th className="py-3 px-5">Track & Target</th>
                                <th className="py-3 px-4">Date</th>
                                <th className="py-3 px-4">Status</th>
                                <th className="py-3 px-4">Sub-scores</th>
                                <th className="py-3 px-4">Overall</th>
                                <th className="py-3 px-5 text-right">Actions</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-100">
                              {results.interview_results.map((iv) => (
                                <tr key={iv.id} className="hover:bg-slate-50/70 transition-colors">
                                  <td className="py-3.5 px-5">
                                    <div className="font-semibold text-slate-900 capitalize">
                                      {iv.interview_type === 'hr' ? 'HR / Behavioural' : `${iv.interview_type} Interview`}
                                    </div>
                                    <div className="text-xs text-slate-500 mt-0.5">
                                      {iv.company_name || 'General'} · {iv.role_title || 'Candidate'}
                                    </div>
                                  </td>
                                  <td className="py-3.5 px-4 text-xs text-slate-600 whitespace-nowrap">
                                    {new Date(iv.started_at).toLocaleDateString(undefined, {
                                      month: 'short',
                                      day: 'numeric',
                                      year: 'numeric',
                                    })}
                                  </td>
                                  <td className="py-3.5 px-4">
                                    <StatusBadge
                                      variant={iv.status === 'completed' ? 'success' : 'warning'}
                                      dot
                                    >
                                      {iv.status}
                                    </StatusBadge>
                                  </td>
                                  <td className="py-3.5 px-4 text-xs text-slate-600">
                                    <div className="flex flex-wrap gap-1.5">
                                      <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-700 font-medium">
                                        Tech {Math.round(iv.technical_score || 0)}%
                                      </span>
                                      <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-700 font-medium">
                                        Comm {Math.round(iv.communication_score || 0)}%
                                      </span>
                                    </div>
                                  </td>
                                  <td className="py-3.5 px-4">
                                    <StatusBadge variant={scoreTone(iv.overall_score)}>
                                      {Math.round(iv.overall_score || 0)}%
                                    </StatusBadge>
                                  </td>
                                  <td className="py-3.5 px-5 text-right whitespace-nowrap">
                                    <div className="inline-flex items-center gap-2">
                                      <Link
                                        to={`/interviews/summary/${iv.id}`}
                                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-primary-50 text-primary-700 hover:bg-primary-100 text-xs font-semibold transition"
                                      >
                                        Report
                                        <ExternalLink className="w-3 h-3" />
                                      </Link>
                                      <button
                                        type="button"
                                        onClick={() => handleDownloadPdf(iv.id)}
                                        disabled={downloadingId === iv.id}
                                        title="Download PDF report"
                                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50 text-xs font-medium disabled:opacity-50 transition"
                                      >
                                        <Download className="w-3.5 h-3.5" />
                                        {downloadingId === iv.id ? '...' : 'PDF'}
                                      </button>
                                    </div>
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      )}
                    </section>
                  )}

                  {/* Aptitude & Tests */}
                  {showTests && (
                    <section className="surface-card overflow-hidden">
                      <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between gap-3">
                        <div className="flex items-center gap-2.5">
                          <div className="w-8 h-8 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center">
                            <BookOpen className="w-4 h-4" />
                          </div>
                          <div>
                            <h2 className="text-sm font-bold text-slate-900">Aptitude & Timed Assessments</h2>
                            <p className="text-xs text-slate-500">Accuracy, negative marking & topic-level explanations</p>
                          </div>
                        </div>
                        <StatusBadge variant="info">{results.test_results.length} attempts</StatusBadge>
                      </div>

                      {results.test_results.length === 0 ? (
                        <EmptyState
                          icon={BookOpen}
                          title="No submitted aptitude tests"
                          description="Attempt a timed Quantitative, Logical, or Verbal test to track accuracy and weak topics."
                          action={
                            <Link
                              to="/take-test"
                              className="px-4 py-2 rounded-xl bg-primary-600 text-white text-xs font-semibold hover:bg-primary-700"
                            >
                              Browse Tests
                            </Link>
                          }
                        />
                      ) : (
                        <div className="overflow-x-auto">
                          <table className="w-full text-sm">
                            <thead>
                              <tr className="text-left text-[11px] font-semibold uppercase tracking-wider text-slate-500 bg-slate-50/70 border-b border-slate-100">
                                <th className="py-3 px-5">Assessment</th>
                                <th className="py-3 px-4">Date</th>
                                <th className="py-3 px-4">Correct</th>
                                <th className="py-3 px-4">Status</th>
                                <th className="py-3 px-4">Score</th>
                                <th className="py-3 px-5 text-right">Action</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-100">
                              {results.test_results.map((t) => (
                                <tr key={t.id} className="hover:bg-slate-50/70 transition-colors">
                                  <td className="py-3.5 px-5 font-semibold text-slate-900">
                                    {t.category_name || 'Assessment'}
                                  </td>
                                  <td className="py-3.5 px-4 text-xs text-slate-600 whitespace-nowrap">
                                    {new Date(t.started_at).toLocaleDateString(undefined, {
                                      month: 'short',
                                      day: 'numeric',
                                      year: 'numeric',
                                    })}
                                  </td>
                                  <td className="py-3.5 px-4 text-xs text-slate-600">
                                    <span className="font-semibold text-slate-800">{t.correct_answers}</span> / {t.total_questions}
                                  </td>
                                  <td className="py-3.5 px-4">
                                    <StatusBadge
                                      variant={t.status === 'submitted' ? 'success' : 'warning'}
                                      dot
                                    >
                                      {t.status.replace('_', ' ')}
                                    </StatusBadge>
                                  </td>
                                  <td className="py-3.5 px-4">
                                    <StatusBadge variant={scoreTone(t.score)}>
                                      {Math.round(t.score || 0)}%
                                    </StatusBadge>
                                  </td>
                                  <td className="py-3.5 px-5 text-right">
                                    <Link
                                      to={`/test-result/${t.id}`}
                                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-100 text-slate-700 hover:bg-slate-200 text-xs font-semibold transition"
                                    >
                                      Review
                                      <ExternalLink className="w-3 h-3" />
                                    </Link>
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      )}
                    </section>
                  )}

                  {/* Coding Arena Results */}
                  {showCoding && (
                    <section className="surface-card overflow-hidden">
                      <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between gap-3">
                        <div className="flex items-center gap-2.5">
                          <div className="w-8 h-8 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
                            <Code2 className="w-4 h-4" />
                          </div>
                          <div>
                            <h2 className="text-sm font-bold text-slate-900">Coding Arena Sessions</h2>
                            <p className="text-xs text-slate-500">Algorithmic verdicts, test case pass rates & AI code review</p>
                          </div>
                        </div>
                        <StatusBadge variant="success">{results.coding_results.length} sessions</StatusBadge>
                      </div>

                      {results.coding_results.length === 0 ? (
                        <EmptyState
                          icon={Code2}
                          title="No submitted coding rounds"
                          description="Solve timed algorithmic challenges in the Coding Arena to record verdicts and AI complexity feedback."
                          action={
                            <Link
                              to="/coding"
                              className="px-4 py-2 rounded-xl bg-primary-600 text-white text-xs font-semibold hover:bg-primary-700"
                            >
                              Open Coding Arena
                            </Link>
                          }
                        />
                      ) : (
                        <div className="overflow-x-auto">
                          <table className="w-full text-sm">
                            <thead>
                              <tr className="text-left text-[11px] font-semibold uppercase tracking-wider text-slate-500 bg-slate-50/70 border-b border-slate-100">
                                <th className="py-3 px-5">Session</th>
                                <th className="py-3 px-4">Date</th>
                                <th className="py-3 px-4">Problems</th>
                                <th className="py-3 px-4">Status</th>
                                <th className="py-3 px-4">Score</th>
                                <th className="py-3 px-5 text-right">Action</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-100">
                              {results.coding_results.map((c) => (
                                <tr key={c.id} className="hover:bg-slate-50/70 transition-colors">
                                  <td className="py-3.5 px-5">
                                    <div className="font-semibold text-slate-900">Coding Round #{c.id}</div>
                                    <div className="text-xs text-slate-500 capitalize">Difficulty: {c.difficulty}</div>
                                  </td>
                                  <td className="py-3.5 px-4 text-xs text-slate-600 whitespace-nowrap">
                                    {new Date(c.started_at).toLocaleDateString(undefined, {
                                      month: 'short',
                                      day: 'numeric',
                                      year: 'numeric',
                                    })}
                                  </td>
                                  <td className="py-3.5 px-4 text-xs text-slate-600">
                                    {c.problems?.length || 0} problems · {c.submissions?.length || 0} runs
                                  </td>
                                  <td className="py-3.5 px-4">
                                    <StatusBadge variant="success" dot>
                                      {c.status.replace('_', ' ')}
                                    </StatusBadge>
                                  </td>
                                  <td className="py-3.5 px-4">
                                    <StatusBadge variant={scoreTone(c.total_score)}>
                                      {Math.round(c.total_score || 0)}%
                                    </StatusBadge>
                                  </td>
                                  <td className="py-3.5 px-5 text-right">
                                    <Link
                                      to={`/coding/${c.id}`}
                                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-100 text-slate-700 hover:bg-slate-200 text-xs font-semibold transition"
                                    >
                                      Inspect
                                      <ExternalLink className="w-3 h-3" />
                                    </Link>
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      )}
                    </section>
                  )}
                </div>
              )}
            </div>
          )}
    </div>
  )
}
