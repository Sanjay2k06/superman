import { useEffect, useState } from 'react'
import {
  FiCheckCircle,
  FiClipboard,
  FiCode,
  FiDownload,
  FiEye,
  FiFileText,
  FiRefreshCw,
  FiSearch,
  FiShield,
  FiUser,
  FiUsers,
  FiVideo,
  FiX,
} from 'react-icons/fi'
import * as platformService from '../../services/platformService'
import { useAuth } from '../../context/AuthContext'
import Loader from '../Loader'
import { EmptyState, ErrorBanner, StatCard, StatusBadge } from '../ui/DesignSystem'

function fmtDate(iso) {
  if (!iso) return '—'
  try {
    return new Date(iso).toLocaleDateString(undefined, {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    })
  } catch {
    return iso
  }
}

function fmtDateTime(iso) {
  if (!iso) return '—'
  try {
    return new Date(iso).toLocaleString(undefined, {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    })
  } catch {
    return iso
  }
}

function fmtBytes(bytes) {
  const num = Number(bytes || 0)
  if (!num) return 'Manual Entry'
  if (num < 1024) return `${num} B`
  if (num < 1024 * 1024) return `${(num / 1024).toFixed(1)} KB`
  return `${(num / (1024 * 1024)).toFixed(2)} MB`
}

export default function AdminUsersDirectory() {
  const { user: currentAdmin } = useAuth()
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const [summary, setSummary] = useState(null)
  const [users, setUsers] = useState([])

  // Filters
  const [search, setSearch] = useState('')
  const [roleFilter, setRoleFilter] = useState('all')
  const [docsFilter, setDocsFilter] = useState('all')
  const [testsFilter, setTestsFilter] = useState('all')

  // Selected user dossier
  const [selectedId, setSelectedId] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detail, setDetail] = useState(null)
  const [dossierTab, setDossierTab] = useState('resumes') // 'resumes' | 'tests' | 'coding' | 'interviews'
  const [updatingUser, setUpdatingUser] = useState(false)

  // Resume document preview modal
  const [previewDoc, setPreviewDoc] = useState(null)
  const [previewBlobUrl, setPreviewBlobUrl] = useState('')
  const [previewLoading, setPreviewLoading] = useState(false)

  // Test attempt audit modal
  const [auditAttempt, setAuditAttempt] = useState(null)
  const [auditLoading, setAuditLoading] = useState(false)

  const loadDirectory = async (overrideFilters) => {
    setLoading(true)
    setError('')
    const params = {
      role: overrideFilters?.role ?? roleFilter,
      search: overrideFilters?.search ?? search,
      has_documents: overrideFilters?.has_documents ?? docsFilter,
      has_completed_tests: overrideFilters?.has_completed_tests ?? testsFilter,
    }
    try {
      const res = await platformService.getAdminUsers(params)
      setSummary(res.data.summary)
      setUsers(res.data.users || [])
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load users directory.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadDirectory()
  }, [roleFilter, docsFilter, testsFilter])

  useEffect(() => {
    return () => {
      if (previewBlobUrl) URL.revokeObjectURL(previewBlobUrl)
    }
  }, [previewBlobUrl])

  const openUserDossier = async (userId, initialTab = 'resumes') => {
    setSelectedId(userId)
    setDossierTab(initialTab)
    setDetailLoading(true)
    setError('')
    try {
      const res = await platformService.getAdminUserDetail(userId)
      setDetail(res.data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to load student details.')
    } finally {
      setDetailLoading(false)
    }
  }

  const handleToggleUserField = async (targetUser, patchPayload) => {
    setUpdatingUser(true)
    setError('')
    setNotice('')
    try {
      const res = await platformService.updateAdminUser(targetUser.id, patchPayload)
      setDetail((prev) => (prev ? { ...prev, user: res.data.user } : prev))
      setUsers((prev) =>
        prev.map((u) => (u.id === targetUser.id ? { ...u, ...res.data.user } : u)),
      )
      setNotice(`Updated account settings for ${targetUser.username}.`)
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not update user account.')
    } finally {
      setUpdatingUser(false)
    }
  }

  const handleDownloadResume = async (resume) => {
    try {
      const res = await platformService.downloadAdminUserResume(resume.id, false)
      const url = URL.createObjectURL(res.data)
      const a = document.createElement('a')
      a.href = url
      a.download = resume.original_filename || `resume-${resume.id}`
      a.click()
      URL.revokeObjectURL(url)
    } catch {
      setError('Could not download the uploaded resume file.')
    }
  }

  const handlePreviewResume = async (resume) => {
    if (previewBlobUrl) {
      URL.revokeObjectURL(previewBlobUrl)
      setPreviewBlobUrl('')
    }
    setPreviewDoc(resume)
    if (resume.has_file && resume.file_type === 'pdf') {
      setPreviewLoading(true)
      try {
        const res = await platformService.downloadAdminUserResume(resume.id, true)
        const blob = new Blob([res.data], { type: 'application/pdf' })
        setPreviewBlobUrl(URL.createObjectURL(blob))
      } catch {
        setPreviewBlobUrl('')
      } finally {
        setPreviewLoading(false)
      }
    }
  }

  const handleOpenAttemptAudit = async (attemptId) => {
    setAuditLoading(true)
    setAuditAttempt({ attempt: { id: attemptId }, answers: [] })
    try {
      const res = await platformService.getAdminTestAttemptDetail(attemptId)
      setAuditAttempt(res.data)
    } catch (err) {
      setAuditAttempt(null)
      setError(err.response?.data?.detail || 'Failed to load test question breakdown.')
    } finally {
      setAuditLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      {error && <ErrorBanner message={error} onDismiss={() => setError('')} />}
      {notice && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-800 flex items-center justify-between gap-2">
          <span>{notice}</span>
          <button type="button" onClick={() => setNotice('')} className="text-emerald-700 hover:text-emerald-900">
            <FiX className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Platform Directory Summary */}
      {summary && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard
            icon={FiUsers}
            label="Total Registered Users"
            value={summary.total_users}
            sublabel={`${summary.total_students} Students · ${summary.total_admins} Admins`}
            accent="primary"
          />
          <StatCard
            icon={FiFileText}
            label="Uploaded Documents"
            value={summary.total_resumes}
            sublabel="Student resumes & manual profiles"
            accent="emerald"
          />
          <StatCard
            icon={FiClipboard}
            label="Completed Aptitude Tests"
            value={summary.total_completed_tests}
            sublabel={`${summary.total_coding_sessions} coding sessions completed`}
            accent="indigo"
          />
          <StatCard
            icon={FiVideo}
            label="Completed AI Interviews"
            value={summary.total_completed_interviews}
            sublabel={`${summary.active_users} active platform accounts`}
            accent="amber"
          />
        </div>
      )}

      {/* Search & Filter Toolbar */}
      <div className="surface-card p-4 sm:p-5 flex flex-col lg:flex-row lg:items-center gap-3 justify-between">
        <form
          onSubmit={(e) => {
            e.preventDefault()
            loadDirectory()
          }}
          className="flex flex-wrap items-center gap-2.5 flex-1"
        >
          <div className="relative flex-1 min-w-[230px]">
            <FiSearch className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search student name, email, username, skills, or uploaded file..."
              className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 bg-white text-sm focus:outline-none focus:ring-2 focus:ring-primary-500/20 focus:border-primary-500"
            />
          </div>
          <button type="submit" className="btn-primary text-xs px-4 py-2.5">
            Search
          </button>
        </form>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={roleFilter}
            onChange={(e) => setRoleFilter(e.target.value)}
            aria-label="Filter by role"
            className="px-3 py-2 rounded-xl border border-slate-200 bg-white text-xs font-semibold text-slate-700"
          >
            <option value="all">All Roles</option>
            <option value="student">Students Only</option>
            <option value="admin">Admins Only</option>
          </select>

          <select
            value={docsFilter}
            onChange={(e) => setDocsFilter(e.target.value)}
            aria-label="Filter by uploaded documents"
            className="px-3 py-2 rounded-xl border border-slate-200 bg-white text-xs font-semibold text-slate-700"
          >
            <option value="all">All Document Status</option>
            <option value="yes">Has Uploaded Documents</option>
            <option value="no">No Documents Yet</option>
          </select>

          <select
            value={testsFilter}
            onChange={(e) => setTestsFilter(e.target.value)}
            aria-label="Filter by completed assessments"
            className="px-3 py-2 rounded-xl border border-slate-200 bg-white text-xs font-semibold text-slate-700"
          >
            <option value="all">All Test Status</option>
            <option value="yes">Completed Tests / Interviews</option>
            <option value="no">No Completed Assessments</option>
          </select>

          <button
            type="button"
            onClick={() => loadDirectory()}
            className="btn-secondary text-xs px-3 py-2"
            title="Refresh list"
          >
            <FiRefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
        </div>
      </div>

      {/* Users Table */}
      <div className="surface-card overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between gap-3">
          <div>
            <h3 className="text-base font-bold text-slate-900">All Users &amp; Students</h3>
            <p className="text-xs text-slate-500">
              Click any student or user to inspect uploaded documents, parsed resumes, completed aptitude tests, coding sessions, and AI interviews.
            </p>
          </div>
          <span className="text-xs font-semibold text-slate-500">{users.length} showing</span>
        </div>

        {loading ? (
          <div className="p-8">
            <Loader label="Loading registered users and student activity..." />
          </div>
        ) : users.length === 0 ? (
          <div className="p-8">
            <EmptyState
              icon={FiUsers}
              title="No matching users found"
              description="Try clearing your search text or changing the role, document, and completed-test filters."
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50/90 border-b border-slate-200/80 text-[11px] uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-5 py-3.5 font-bold">Student / User</th>
                  <th className="px-4 py-3.5 font-bold">Role &amp; Status</th>
                  <th className="px-4 py-3.5 font-bold">Uploaded Documents</th>
                  <th className="px-4 py-3.5 font-bold">Completed Tests</th>
                  <th className="px-4 py-3.5 font-bold">Coding &amp; Interviews</th>
                  <th className="px-5 py-3.5 font-bold text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {users.map((u) => (
                  <tr
                    key={u.id}
                    className={`hover:bg-slate-50/80 transition ${
                      selectedId === u.id ? 'bg-primary-50/40' : ''
                    }`}
                  >
                    <td className="px-5 py-4 align-top">
                      <div className="flex items-start gap-3">
                        <div className="w-9 h-9 rounded-xl bg-primary-100 text-primary-700 font-bold text-sm flex items-center justify-center shrink-0">
                          {(u.full_name || u.username || 'U').slice(0, 1).toUpperCase()}
                        </div>
                        <div className="min-w-0">
                          <p className="font-bold text-slate-900 truncate">{u.full_name}</p>
                          <p className="text-xs text-slate-500 truncate">
                            @{u.username} · {u.email}
                          </p>
                          <p className="text-[11px] text-slate-400 mt-0.5">
                            Joined {fmtDate(u.date_joined)}
                            {u.phone ? ` · ${u.phone}` : ''}
                          </p>
                        </div>
                      </div>
                    </td>

                    <td className="px-4 py-4 align-top">
                      <div className="flex flex-wrap gap-1.5">
                        <StatusBadge variant={u.is_admin ? 'warning' : 'info'}>
                          {u.is_admin ? 'Admin' : 'Student'}
                        </StatusBadge>
                        <StatusBadge variant={u.is_active ? 'success' : 'danger'} dot>
                          {u.is_active ? 'Active' : 'Disabled'}
                        </StatusBadge>
                      </div>
                    </td>

                    <td className="px-4 py-4 align-top">
                      {u.stats.resumes_count > 0 ? (
                        <div className="space-y-1">
                          <div className="flex items-center gap-1.5">
                            <StatusBadge variant="success">
                              {u.stats.resumes_count} {u.stats.resumes_count === 1 ? 'Document' : 'Documents'}
                            </StatusBadge>
                            {u.stats.latest_resume_score != null && (
                              <span className="text-xs font-semibold text-slate-700">
                                ATS {u.stats.latest_resume_score}/100
                              </span>
                            )}
                          </div>
                          {u.resumes_preview?.[0] && (
                            <p className="text-xs text-slate-500 truncate max-w-[210px]" title={u.resumes_preview[0].original_filename}>
                              {u.resumes_preview[0].original_filename}
                            </p>
                          )}
                        </div>
                      ) : (
                        <span className="text-xs text-slate-400">No documents uploaded</span>
                      )}
                    </td>

                    <td className="px-4 py-4 align-top">
                      {u.stats.completed_tests_count > 0 ? (
                        <div className="space-y-1">
                          <div className="flex items-center gap-2">
                            <StatusBadge variant="indigo">
                              {u.stats.completed_tests_count} Completed
                            </StatusBadge>
                            <span className="text-xs font-bold text-slate-800">
                              Avg {u.stats.avg_test_score ?? 0}%
                            </span>
                          </div>
                          {u.latest_test && (
                            <p className="text-[11px] text-slate-500 capitalize">
                              Latest: {u.latest_test.category} ({u.latest_test.score}%)
                            </p>
                          )}
                        </div>
                      ) : (
                        <span className="text-xs text-slate-400">
                          {u.stats.total_tests_count > 0
                            ? `${u.stats.total_tests_count} in progress`
                            : 'No tests completed'}
                        </span>
                      )}
                    </td>

                    <td className="px-4 py-4 align-top">
                      <div className="text-xs space-y-1 text-slate-600">
                        <p>
                          <span className="font-semibold text-slate-800">{u.stats.completed_coding_count}</span>{' '}
                          coding sessions
                          {u.stats.avg_coding_score != null ? ` (${u.stats.avg_coding_score}%)` : ''}
                        </p>
                        <p>
                          <span className="font-semibold text-slate-800">{u.stats.completed_interviews_count}</span>{' '}
                          interviews
                          {u.stats.avg_interview_score != null ? ` (${u.stats.avg_interview_score}%)` : ''}
                        </p>
                      </div>
                    </td>

                    <td className="px-5 py-4 align-top text-right">
                      <div className="inline-flex flex-wrap justify-end gap-1.5">
                        <button
                          type="button"
                          onClick={() => openUserDossier(u.id, 'resumes')}
                          className="px-3 py-1.5 rounded-lg bg-primary-50 hover:bg-primary-100 text-primary-700 text-xs font-semibold inline-flex items-center gap-1 transition"
                        >
                          <FiEye className="w-3.5 h-3.5" /> View Details
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Selected Student / User Dossier */}
      {selectedId && (
        <div className="surface-card p-5 sm:p-6 space-y-6 border-primary-200 ring-1 ring-primary-100">
          {detailLoading || !detail ? (
            <Loader label="Loading full student documents and test history..." />
          ) : (
            <>
              {/* Student Header */}
              <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 pb-5">
                <div className="flex items-start gap-4">
                  <div className="w-12 h-12 rounded-2xl bg-primary-600 text-white font-extrabold text-lg flex items-center justify-center shrink-0">
                    {(detail.user.full_name || detail.user.username).slice(0, 1).toUpperCase()}
                  </div>
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-xl font-bold text-slate-900">{detail.user.full_name}</h3>
                      <StatusBadge variant={detail.user.is_admin ? 'warning' : 'info'}>
                        {detail.user.is_admin ? 'Admin' : 'Student'}
                      </StatusBadge>
                      <StatusBadge variant={detail.user.is_active ? 'success' : 'danger'} dot>
                        {detail.user.is_active ? 'Active' : 'Disabled'}
                      </StatusBadge>
                    </div>
                    <p className="text-sm text-slate-600">
                      @{detail.user.username} · {detail.user.email}
                      {detail.user.phone ? ` · ${detail.user.phone}` : ''}
                    </p>
                    <p className="text-xs text-slate-500">
                      {detail.user.profile?.designation || 'Student Account'}
                      {detail.user.profile?.location ? ` · ${detail.user.profile.location}` : ''}
                      {` · Joined ${fmtDate(detail.user.date_joined)}`}
                    </p>
                    {detail.user.profile?.skills && (
                      <p className="text-xs text-slate-600 pt-1">
                        <strong>Profile Skills:</strong> {detail.user.profile.skills}
                      </p>
                    )}
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {detail.user.id !== currentAdmin?.id && (
                    <>
                      <button
                        type="button"
                        disabled={updatingUser}
                        onClick={() =>
                          handleToggleUserField(detail.user, {
                            role: detail.user.is_admin ? 'student' : 'admin',
                          })
                        }
                        className="px-3 py-2 rounded-xl border border-slate-200 hover:bg-slate-50 text-xs font-semibold text-slate-700 inline-flex items-center gap-1.5"
                      >
                        <FiShield className="w-3.5 h-3.5" />
                        {detail.user.is_admin ? 'Switch to Student' : 'Grant Admin'}
                      </button>
                      <button
                        type="button"
                        disabled={updatingUser}
                        onClick={() =>
                          handleToggleUserField(detail.user, {
                            is_active: !detail.user.is_active,
                          })
                        }
                        className={`px-3 py-2 rounded-xl border text-xs font-semibold ${
                          detail.user.is_active
                            ? 'border-rose-200 text-rose-700 hover:bg-rose-50'
                            : 'border-emerald-200 text-emerald-700 hover:bg-emerald-50'
                        }`}
                      >
                        {detail.user.is_active ? 'Disable Account' : 'Enable Account'}
                      </button>
                    </>
                  )}
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedId(null)
                      setDetail(null)
                    }}
                    className="p-2 rounded-xl border border-slate-200 text-slate-500 hover:bg-slate-100"
                    aria-label="Close student dossier"
                  >
                    <FiX className="w-4 h-4" />
                  </button>
                </div>
              </div>

              {/* Dossier Tabs */}
              <div className="inline-flex flex-wrap gap-1.5 p-1 bg-slate-100 rounded-xl">
                {[
                  { id: 'resumes', label: `Uploaded Documents (${detail.resumes?.length || 0})`, icon: FiFileText },
                  { id: 'tests', label: `Completed Tests (${detail.completed_tests?.length || 0})`, icon: FiClipboard },
                  { id: 'coding', label: `Coding Arena (${detail.coding_sessions?.length || 0})`, icon: FiCode },
                  { id: 'interviews', label: `AI Interviews (${detail.interviews?.length || 0})`, icon: FiVideo },
                ].map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setDossierTab(t.id)}
                    className={`px-3.5 py-2 rounded-lg text-xs font-semibold inline-flex items-center gap-1.5 transition ${
                      dossierTab === t.id
                        ? 'bg-white text-slate-900 shadow-sm'
                        : 'text-slate-600 hover:text-slate-900'
                    }`}
                  >
                    <t.icon className="w-3.5 h-3.5" />
                    {t.label}
                  </button>
                ))}
              </div>

              {/* TAB 1: UPLOADED DOCUMENTS / RESUMES */}
              {dossierTab === 'resumes' && (
                <div className="space-y-4">
                  {detail.resumes?.length ? (
                    <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                      {detail.resumes.map((r) => {
                        const jdComp = r.parsed_data?.jd_analysis
                        return (
                          <div key={r.id} className="rounded-2xl border border-slate-200 bg-slate-50/60 p-5 space-y-3">
                            <div className="flex items-start justify-between gap-3">
                              <div className="min-w-0">
                                <h4 className="font-bold text-slate-900 text-sm truncate">
                                  {r.original_filename || `Resume #${r.id}`}
                                </h4>
                                <p className="text-xs text-slate-500 mt-0.5">
                                  {(r.file_type || 'manual').toUpperCase()} · {fmtBytes(r.file_size_bytes)} · Uploaded{' '}
                                  {fmtDateTime(r.uploaded_at)}
                                </p>
                              </div>
                              <StatusBadge variant={r.resume_score >= 75 ? 'success' : 'warning'}>
                                ATS {Math.round(r.resume_score || 0)}/100
                              </StatusBadge>
                            </div>

                            <div className="flex flex-wrap gap-1.5">
                              <StatusBadge variant={r.is_confirmed ? 'success' : 'neutral'}>
                                {r.is_confirmed ? 'Confirmed' : 'Parsed'}
                              </StatusBadge>
                              <StatusBadge variant={r.rag_indexing?.retrieval_ready ? 'info' : 'warning'}>
                                ChromaDB: {r.rag_indexing?.vector_count || 0} vectors
                              </StatusBadge>
                              {jdComp?.match_percentage != null && (
                                <StatusBadge variant="indigo">
                                  Last JD Match: {jdComp.match_percentage}%
                                </StatusBadge>
                              )}
                            </div>

                            <div className="text-xs text-slate-600 space-y-1 bg-white rounded-xl border border-slate-200/80 p-3">
                              <p>
                                <strong>Candidate:</strong> {r.extracted_name || '—'}{' '}
                                {r.extracted_email ? `(${r.extracted_email})` : ''}
                              </p>
                              <p className="line-clamp-2">
                                <strong>Skills:</strong> {r.extracted_skills || r.parsed_data?.technical_skills || 'None extracted'}
                              </p>
                              {r.extracted_education && (
                                <p className="line-clamp-1">
                                  <strong>Education:</strong> {r.extracted_education}
                                </p>
                              )}
                            </div>

                            <div className="flex flex-wrap gap-2 pt-1">
                              <button
                                type="button"
                                onClick={() => handlePreviewResume(r)}
                                className="px-3 py-1.5 rounded-lg bg-primary-600 hover:bg-primary-700 text-white text-xs font-semibold inline-flex items-center gap-1.5"
                              >
                                <FiEye className="w-3.5 h-3.5" /> Inspect Document
                              </button>
                              {r.has_file && (
                                <button
                                  type="button"
                                  onClick={() => handleDownloadResume(r)}
                                  className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold inline-flex items-center gap-1.5"
                                >
                                  <FiDownload className="w-3.5 h-3.5" /> Download File
                                </button>
                              )}
                            </div>
                          </div>
                        )
                      })}
                    </div>
                  ) : (
                    <EmptyState
                      icon={FiFileText}
                      title="No uploaded documents"
                      description="This student has not uploaded a PDF/DOCX resume or created a manual resume profile yet."
                    />
                  )}
                </div>
              )}

              {/* TAB 2: COMPLETED TESTS */}
              {dossierTab === 'tests' && (
                <div className="space-y-4">
                  {detail.completed_tests?.length ? (
                    <div className="overflow-x-auto border border-slate-200 rounded-2xl">
                      <table className="w-full text-sm text-left">
                        <thead className="bg-slate-50 border-b border-slate-200 text-[11px] uppercase tracking-wider text-slate-500">
                          <tr>
                            <th className="px-4 py-3 font-bold">Assessment</th>
                            <th className="px-4 py-3 font-bold">Sections &amp; Level</th>
                            <th className="px-4 py-3 font-bold">Status</th>
                            <th className="px-4 py-3 font-bold">Score &amp; Accuracy</th>
                            <th className="px-4 py-3 font-bold">Submitted</th>
                            <th className="px-4 py-3 font-bold text-right">Audit</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100 bg-white">
                          {detail.completed_tests.map((att) => (
                            <tr key={att.id} className="hover:bg-slate-50/70">
                              <td className="px-4 py-3">
                                <p className="font-semibold text-slate-900 capitalize">{att.category} Test #{att.id}</p>
                                <p className="text-xs text-slate-500">
                                  {att.correct_answers}/{att.total_questions} correct · {att.duration_minutes}m limit
                                </p>
                              </td>
                              <td className="px-4 py-3 text-xs text-slate-600">
                                <p className="capitalize">
                                  {att.sections?.length ? att.sections.join(', ') : 'Mixed Sections'}
                                </p>
                                <p className="text-slate-400 capitalize">Difficulty: {att.difficulty || 'all'}</p>
                              </td>
                              <td className="px-4 py-3">
                                <StatusBadge
                                  variant={
                                    att.status === 'completed' || att.status === 'auto_submitted'
                                      ? 'success'
                                      : 'warning'
                                  }
                                >
                                  {att.status.replace('_', ' ')}
                                </StatusBadge>
                              </td>
                              <td className="px-4 py-3">
                                <p className="font-bold text-slate-900">{att.score}%</p>
                                <p className="text-xs text-slate-500">
                                  {att.accuracy}% accuracy ({att.raw_marks}/{att.max_marks} marks)
                                </p>
                              </td>
                              <td className="px-4 py-3 text-xs text-slate-500">
                                {fmtDateTime(att.submitted_at || att.started_at)}
                              </td>
                              <td className="px-4 py-3 text-right">
                                <button
                                  type="button"
                                  onClick={() => handleOpenAttemptAudit(att.id)}
                                  className="px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-xs font-semibold text-slate-700"
                                >
                                  Inspect Answers
                                </button>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : (
                    <EmptyState
                      icon={FiClipboard}
                      title="No test attempts recorded"
                      description="This user has not taken any aptitude or MCQ tests yet."
                    />
                  )}
                </div>
              )}

              {/* TAB 3: CODING ARENA */}
              {dossierTab === 'coding' && (
                <div className="space-y-5">
                  <div>
                    <h4 className="text-sm font-bold text-slate-900 mb-3">Coding Sessions</h4>
                    {detail.coding_sessions?.length ? (
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                        {detail.coding_sessions.map((cs) => (
                          <div key={cs.id} className="rounded-xl border border-slate-200 p-4 bg-slate-50/60 space-y-2">
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-bold text-sm text-slate-900 capitalize">
                                {cs.difficulty} Coding Session #{cs.id}
                              </span>
                              <StatusBadge variant={cs.status === 'in_progress' ? 'warning' : 'success'}>
                                {cs.status} · {cs.total_score}%
                              </StatusBadge>
                            </div>
                            <p className="text-xs text-slate-500">
                              Started {fmtDateTime(cs.started_at)} · {cs.duration_minutes}m
                            </p>
                            {cs.problems?.length > 0 && (
                              <div className="flex flex-wrap gap-1.5 pt-1">
                                {cs.problems.map((p) => (
                                  <span key={p.id} className="text-[11px] px-2 py-0.5 rounded-full bg-white border border-slate-200 text-slate-700">
                                    {p.title}
                                  </span>
                                ))}
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    ) : (
                      <p className="text-xs text-slate-500">No timed coding sessions started yet.</p>
                    )}
                  </div>

                  <div>
                    <h4 className="text-sm font-bold text-slate-900 mb-3">Recent Code Submissions</h4>
                    {detail.coding_submissions?.length ? (
                      <div className="overflow-x-auto border border-slate-200 rounded-2xl">
                        <table className="w-full text-xs text-left">
                          <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 uppercase">
                            <tr>
                              <th className="px-4 py-2.5">Problem</th>
                              <th className="px-4 py-2.5">Language</th>
                              <th className="px-4 py-2.5">Verdict</th>
                              <th className="px-4 py-2.5">Cases Passed</th>
                              <th className="px-4 py-2.5">Score</th>
                              <th className="px-4 py-2.5">Submitted</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-100 bg-white">
                            {detail.coding_submissions.map((sub) => (
                              <tr key={sub.id}>
                                <td className="px-4 py-2.5 font-semibold text-slate-900">{sub.problem_title}</td>
                                <td className="px-4 py-2.5 uppercase text-slate-600">{sub.language}</td>
                                <td className="px-4 py-2.5">
                                  <StatusBadge variant={sub.verdict === 'Accepted' ? 'success' : 'warning'}>
                                    {sub.verdict}
                                  </StatusBadge>
                                </td>
                                <td className="px-4 py-2.5 text-slate-700">
                                  {sub.passed_cases}/{sub.total_cases}
                                </td>
                                <td className="px-4 py-2.5 font-bold text-slate-900">{sub.score}%</td>
                                <td className="px-4 py-2.5 text-slate-500">{fmtDateTime(sub.created_at)}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ) : (
                      <p className="text-xs text-slate-500">No coding submissions yet.</p>
                    )}
                  </div>
                </div>
              )}

              {/* TAB 4: AI INTERVIEWS */}
              {dossierTab === 'interviews' && (
                <div className="space-y-3">
                  {detail.interviews?.length ? (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      {detail.interviews.map((iv) => (
                        <div key={iv.id} className="rounded-2xl border border-slate-200 p-4 bg-white space-y-2">
                          <div className="flex items-start justify-between gap-2">
                            <div>
                              <h4 className="font-bold text-sm text-slate-900">
                                {iv.target_company} — {iv.target_role}
                              </h4>
                              <p className="text-xs text-slate-500 capitalize">
                                {iv.interview_type} Round · {iv.difficulty} · {fmtDateTime(iv.started_at)}
                              </p>
                            </div>
                            <StatusBadge variant={iv.status === 'completed' ? 'success' : 'warning'}>
                              {iv.status} · {iv.overall_score}%
                            </StatusBadge>
                          </div>
                          <div className="grid grid-cols-3 gap-2 text-center bg-slate-50 rounded-xl p-2 text-xs">
                            <div>
                              <p className="text-slate-400">Technical</p>
                              <p className="font-bold text-slate-800">{iv.technical_score}%</p>
                            </div>
                            <div>
                              <p className="text-slate-400">Communication</p>
                              <p className="font-bold text-slate-800">{iv.communication_score}%</p>
                            </div>
                            <div>
                              <p className="text-slate-400">Confidence</p>
                              <p className="font-bold text-slate-800">{iv.confidence_score}%</p>
                            </div>
                          </div>
                          {iv.resume_filename && (
                            <p className="text-[11px] text-slate-500">
                              <strong>Resume Used:</strong> {iv.resume_filename}
                            </p>
                          )}
                          {iv.feedback && (
                            <p className="text-xs text-slate-600 line-clamp-2">{iv.feedback}</p>
                          )}
                        </div>
                      ))}
                    </div>
                  ) : (
                    <EmptyState
                      icon={FiVideo}
                      title="No AI interviews completed"
                      description="This student has not started any mock interviews yet."
                    />
                  )}
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* Student Document Preview Modal */}
      {previewDoc && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-4xl max-h-[88vh] flex flex-col overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between gap-3">
              <div className="min-w-0">
                <h3 className="font-bold text-slate-900 truncate">
                  {previewDoc.original_filename || `Resume #${previewDoc.id}`}
                </h3>
                <p className="text-xs text-slate-500">
                  Uploaded {fmtDateTime(previewDoc.uploaded_at)} · ATS {Math.round(previewDoc.resume_score || 0)}/100
                </p>
              </div>
              <div className="flex items-center gap-2">
                {previewDoc.has_file && (
                  <button
                    type="button"
                    onClick={() => handleDownloadResume(previewDoc)}
                    className="btn-secondary text-xs px-3 py-1.5"
                  >
                    <FiDownload className="w-3.5 h-3.5" /> Download
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setPreviewDoc(null)}
                  className="p-2 rounded-xl border border-slate-200 text-slate-500 hover:bg-slate-100"
                >
                  <FiX className="w-4 h-4" />
                </button>
              </div>
            </div>

            <div className="flex-1 overflow-y-auto p-5 bg-slate-50 space-y-4">
              {previewLoading ? (
                <Loader label="Loading uploaded PDF document..." />
              ) : previewBlobUrl ? (
                <iframe
                  src={previewBlobUrl}
                  title="Student Uploaded Resume PDF"
                  className="w-full h-[65vh] rounded-xl border border-slate-200 bg-white"
                />
              ) : (
                <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-4 text-sm text-slate-700">
                  <div>
                    <p className="text-xs font-bold uppercase tracking-wider text-slate-400">Extracted Profile</p>
                    <p className="font-bold text-slate-900 mt-1">{previewDoc.extracted_name || '—'}</p>
                    <p className="text-xs text-slate-500">
                      {previewDoc.extracted_email} {previewDoc.extracted_phone ? `· ${previewDoc.extracted_phone}` : ''}
                    </p>
                  </div>
                  {previewDoc.extracted_skills && (
                    <div>
                      <p className="text-xs font-bold uppercase tracking-wider text-slate-400">Skills</p>
                      <p className="mt-1">{previewDoc.extracted_skills}</p>
                    </div>
                  )}
                  {previewDoc.raw_text && (
                    <div>
                      <p className="text-xs font-bold uppercase tracking-wider text-slate-400">Extracted Document Text</p>
                      <pre className="mt-1 whitespace-pre-wrap text-xs bg-slate-50 border border-slate-200 rounded-xl p-4 font-sans leading-relaxed">
                        {previewDoc.raw_text}
                      </pre>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Test Attempt Question Audit Modal */}
      {auditAttempt && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-3xl max-h-[88vh] flex flex-col overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between gap-3">
              <div>
                <h3 className="font-bold text-slate-900">
                  Test Attempt #{auditAttempt.attempt?.id} — Question Breakdown
                </h3>
                {auditAttempt.attempt?.score != null && (
                  <p className="text-xs text-slate-500">
                    Score: {auditAttempt.attempt.score}% · Accuracy: {auditAttempt.attempt.accuracy}% (
                    {auditAttempt.attempt.correct_answers}/{auditAttempt.attempt.total_questions} correct)
                  </p>
                )}
              </div>
              <button
                type="button"
                onClick={() => setAuditAttempt(null)}
                className="p-2 rounded-xl border border-slate-200 text-slate-500 hover:bg-slate-100"
              >
                <FiX className="w-4 h-4" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto p-5 space-y-3 bg-slate-50">
              {auditLoading ? (
                <Loader label="Loading question answers..." />
              ) : auditAttempt.answers?.length ? (
                auditAttempt.answers.map((ans, idx) => (
                  <div
                    key={ans.id}
                    className={`rounded-xl border p-4 bg-white space-y-1.5 ${
                      ans.is_correct ? 'border-emerald-200' : 'border-rose-200'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 text-xs">
                      <span className="font-bold text-slate-500 uppercase">
                        Q{idx + 1} · {ans.section} · {ans.difficulty}
                      </span>
                      <StatusBadge variant={ans.is_correct ? 'success' : 'danger'}>
                        {ans.is_correct ? 'Correct' : 'Incorrect'} ({ans.marks_awarded} marks)
                      </StatusBadge>
                    </div>
                    <p className="text-sm font-medium text-slate-900">{ans.question_text}</p>
                    <p className="text-xs text-slate-600">
                      <strong>Selected:</strong> {(ans.selected_option || 'Unanswered').toUpperCase()} ·{' '}
                      <strong>Correct Answer:</strong> {(ans.correct_option || '—').toUpperCase()}
                    </p>
                  </div>
                ))
              ) : (
                <p className="text-sm text-slate-500">No per-question answers stored for this test attempt.</p>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
