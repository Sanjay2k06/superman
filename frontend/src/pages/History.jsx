import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  FiCalendar as Calendar,
  FiClock as HistoryIcon,
  FiExternalLink as ExternalLink,
  FiPlay as Play,
  FiRotateCcw as RotateCcw,
  FiSearch as Search,
  FiTrash2 as Trash2,
} from 'react-icons/fi'
import Loader from '../components/Loader'
import {
  ConfirmModal,
  EmptyState,
  ErrorBanner,
  PageHeader,
  StatusBadge,
} from '../components/ui/DesignSystem'
import { getHistory } from '../services/historyService'
import { getSetupOptions } from '../services/platformService'
import { deleteInterview } from '../services/interviewService'
import { deleteAttempt } from '../services/testService'

const INITIAL_FILTERS = {
  round: 'all',
  company_id: '',
  role_id: '',
  status: 'all',
  date_from: '',
  date_to: '',
  search: '',
}

function statusVariant(status) {
  if (status === 'completed' || status === 'submitted') return 'success'
  if (status === 'partial' || status === 'auto_submitted') return 'warning'
  if (status === 'in_progress') return 'info'
  return 'neutral'
}

export default function History() {
  const [items, setItems] = useState([])
  const [options, setOptions] = useState({ companies: [], roles: [] })
  const [filters, setFilters] = useState(INITIAL_FILTERS)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [deleteTarget, setDeleteTarget] = useState(null)
  const [deleting, setDeleting] = useState(false)

  useEffect(() => {
    getSetupOptions()
      .then((res) => setOptions(res.data || { companies: [], roles: [] }))
      .catch(() => {})
  }, [])

  const fetchHistory = async (activeFilters = filters) => {
    setLoading(true)
    setError('')
    try {
      const params = {}
      Object.entries(activeFilters).forEach(([k, v]) => {
        if (v && v !== 'all') params[k] = v
      })
      const res = await getHistory(params)
      setItems(Array.isArray(res.data) ? res.data : [])
    } catch {
      setError('Could not load activity history. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchHistory(filters)
  }, [
    filters.round,
    filters.company_id,
    filters.role_id,
    filters.status,
    filters.date_from,
    filters.date_to,
  ])

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return
    setDeleting(true)
    try {
      if (deleteTarget.type === 'interview') {
        await deleteInterview(deleteTarget.id)
      } else if (deleteTarget.type === 'test') {
        await deleteAttempt(deleteTarget.id)
      }
      setItems((prev) => prev.filter((x) => !(x.id === deleteTarget.id && x.type === deleteTarget.type)))
      setDeleteTarget(null)
    } catch {
      setError('Failed to delete the selected activity record.')
    } finally {
      setDeleting(false)
    }
  }

  const handleSearchSubmit = (e) => {
    e.preventDefault()
    fetchHistory(filters)
  }

  const resetFilters = () => {
    setFilters(INITIAL_FILTERS)
    fetchHistory(INITIAL_FILTERS)
  }

  const getPrimaryRoute = (item) => {
    if (item.can_resume) {
      if (item.type === 'interview') return `/interviews/session/${item.id}`
      if (item.type === 'coding') return `/coding/${item.id}`
      return `/take-test/session/${item.id}`
    }
    if (item.type === 'interview') return `/interviews/summary/${item.id}`
    if (item.type === 'coding') return `/coding/${item.id}`
    return `/test-result/${item.id}`
  }

  return (
    <div className="space-y-6">
          <PageHeader
            eyebrow="Session Log"
            title="Activity History"
            subtitle="Search, resume in-progress attempts, and audit past interviews, coding rounds, and aptitude tests."
            actions={
              <StatusBadge variant="neutral">
                {items.length} {items.length === 1 ? 'record' : 'records'}
              </StatusBadge>
            }
          />

          {error && (
            <div className="mb-5">
              <ErrorBanner message={error} onRetry={() => fetchHistory(filters)} />
            </div>
          )}

          {/* Filter Toolbar */}
          <form onSubmit={handleSearchSubmit} className="surface-card p-4 sm:p-5 mb-6 space-y-3">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
              <div className="relative sm:col-span-2">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  placeholder="Search by round, company, or role..."
                  value={filters.search}
                  onChange={(e) => setFilters({ ...filters, search: e.target.value })}
                  className="w-full pl-9 pr-3 py-2 border border-slate-200 rounded-xl text-sm bg-white focus:outline-none focus:ring-2 focus:ring-primary-500/20 focus:border-primary-500"
                />
              </div>

              <select
                value={filters.round}
                onChange={(e) => setFilters({ ...filters, round: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl text-sm bg-white text-slate-700"
              >
                <option value="all">All Rounds</option>
                <option value="aptitude">Aptitude</option>
                <option value="coding">Coding</option>
                <option value="technical">Technical Interview</option>
                <option value="hr">HR Interview</option>
              </select>

              <select
                value={filters.status}
                onChange={(e) => setFilters({ ...filters, status: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl text-sm bg-white text-slate-700"
              >
                <option value="all">All Statuses</option>
                <option value="completed">Completed</option>
                <option value="submitted">Submitted</option>
                <option value="partial">Partial (Ended Early)</option>
                <option value="in_progress">In Progress</option>
              </select>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 items-center">
              <select
                value={filters.company_id}
                onChange={(e) => setFilters({ ...filters, company_id: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl text-sm bg-white text-slate-700"
              >
                <option value="">All Companies</option>
                {options.companies?.map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>

              <select
                value={filters.role_id}
                onChange={(e) => setFilters({ ...filters, role_id: e.target.value })}
                className="px-3 py-2 border border-slate-200 rounded-xl text-sm bg-white text-slate-700"
              >
                <option value="">All Roles</option>
                {options.roles?.map((r) => (
                  <option key={r.id} value={r.id}>{r.title}</option>
                ))}
              </select>

              <div className="relative">
                <Calendar className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  type="date"
                  value={filters.date_from}
                  onChange={(e) => setFilters({ ...filters, date_from: e.target.value })}
                  aria-label="From date"
                  className="w-full pl-8 pr-2.5 py-2 border border-slate-200 rounded-xl text-xs bg-white text-slate-700"
                />
              </div>

              <div className="relative">
                <Calendar className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  type="date"
                  value={filters.date_to}
                  onChange={(e) => setFilters({ ...filters, date_to: e.target.value })}
                  aria-label="To date"
                  className="w-full pl-8 pr-2.5 py-2 border border-slate-200 rounded-xl text-xs bg-white text-slate-700"
                />
              </div>

              <div className="flex items-center gap-2 justify-end">
                <button
                  type="button"
                  onClick={resetFilters}
                  className="inline-flex items-center gap-1 px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-600 hover:bg-slate-50 transition"
                >
                  <RotateCcw className="w-3.5 h-3.5" />
                  Reset
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold transition"
                >
                  Apply
                </button>
              </div>
            </div>
          </form>

          {loading ? (
            <Loader text="Loading session history..." />
          ) : items.length === 0 ? (
            <div className="surface-card">
              <EmptyState
                icon={HistoryIcon}
                title="No matching sessions found"
                description="Try clearing a filter or start a new AI Interview, Aptitude Test, or Coding Arena session."
                action={
                  <button
                    type="button"
                    onClick={resetFilters}
                    className="px-4 py-2 rounded-xl bg-primary-600 hover:bg-primary-700 text-white text-xs font-semibold transition"
                  >
                    Clear Filters
                  </button>
                }
              />
            </div>
          ) : (
            <div className="surface-card overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-left text-[11px] font-semibold uppercase tracking-wider text-slate-500 bg-slate-50/70 border-b border-slate-100">
                      <th className="py-3.5 px-5">Round</th>
                      <th className="py-3.5 px-4">Company & Role</th>
                      <th className="py-3.5 px-4">Started</th>
                      <th className="py-3.5 px-4">Status</th>
                      <th className="py-3.5 px-4">Score</th>
                      <th className="py-3.5 px-5 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {items.map((item) => (
                      <tr key={`${item.type}-${item.id}`} className="hover:bg-slate-50/70 transition-colors">
                        <td className="py-3.5 px-5">
                          <div className="font-semibold text-slate-900">{item.category}</div>
                          <div className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold mt-0.5">
                            {item.type}
                          </div>
                        </td>
                        <td className="py-3.5 px-4 text-xs text-slate-600">
                          {item.company_name || item.role_title ? (
                            <>
                              <span className="font-medium text-slate-800">{item.company_name || 'General'}</span>
                              {item.role_title ? ` · ${item.role_title}` : ''}
                            </>
                          ) : (
                            <span className="text-slate-400">Standard Track</span>
                          )}
                        </td>
                        <td className="py-3.5 px-4 text-xs text-slate-600 whitespace-nowrap">
                          {new Date(item.date).toLocaleString(undefined, {
                            month: 'short',
                            day: 'numeric',
                            hour: '2-digit',
                            minute: '2-digit',
                          })}
                        </td>
                        <td className="py-3.5 px-4">
                          <StatusBadge variant={statusVariant(item.status)} dot>
                            {item.status.replace('_', ' ')}
                          </StatusBadge>
                        </td>
                        <td className="py-3.5 px-4 font-semibold text-slate-900">
                          {item.score !== null && item.score !== undefined && item.status !== 'in_progress'
                            ? `${Math.round(item.score)}%`
                            : '—'}
                        </td>
                        <td className="py-3.5 px-5 text-right whitespace-nowrap">
                          <div className="inline-flex items-center gap-2">
                            {item.can_resume ? (
                              <Link
                                to={getPrimaryRoute(item)}
                                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold transition"
                              >
                                <Play className="w-3 h-3" />
                                Resume
                              </Link>
                            ) : (
                              <Link
                                to={getPrimaryRoute(item)}
                                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-primary-50 text-primary-700 hover:bg-primary-100 text-xs font-semibold transition"
                              >
                                {item.type === 'interview' ? 'Report' : item.type === 'coding' ? 'Open' : 'Review'}
                                <ExternalLink className="w-3 h-3" />
                              </Link>
                            )}

                            {(item.type === 'interview' || item.type === 'test') && (
                              <button
                                type="button"
                                onClick={() => setDeleteTarget(item)}
                                title="Delete record"
                                className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition"
                              >
                                <Trash2 className="w-4 h-4" />
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          <ConfirmModal
            open={Boolean(deleteTarget)}
            title="Delete session record?"
            description={
              deleteTarget
                ? `This permanently deletes ${deleteTarget.category} (#${deleteTarget.id}) and its saved responses.`
                : ''
            }
            confirmLabel="Delete Record"
            tone="danger"
            busy={deleting}
            onConfirm={handleConfirmDelete}
            onCancel={() => !deleting && setDeleteTarget(null)}
          />
    </div>
  )
}
