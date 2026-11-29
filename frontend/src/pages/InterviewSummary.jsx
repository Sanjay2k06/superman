import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { FiDownload, FiTrendingUp, FiExternalLink, FiCheckCircle, FiAlertTriangle, FiArrowRight } from 'react-icons/fi'
import * as interviewService from '../services/interviewService'
import Loader from '../components/Loader'
import AnimatedCounter from '../components/AnimatedCounter'
import { PageHeader, StatusBadge, ErrorBanner } from '../components/ui/DesignSystem'

export default function InterviewSummary() {
  const { interviewId } = useParams()
  const [interview, setInterview] = useState(null)
  const [downloading, setDownloading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    interviewService.getInterview(interviewId)
      .then((res) => setInterview(res.data))
      .catch((err) => setError(err.response?.data?.detail || 'Could not load interview report.'))
  }, [interviewId])

  const handleDownloadPdf = async () => {
    setDownloading(true)
    try {
      const res = await interviewService.downloadReportPdf(interviewId)
      const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }))
      const a = document.createElement('a')
      a.href = url
      a.download = `interview_report_${interviewId}.pdf`
      a.click()
      window.URL.revokeObjectURL(url)
    } catch {
      setError('Failed to generate PDF report.')
    } finally {
      setDownloading(false)
    }
  }

  if (error && !interview) return <ErrorBanner message={error} />
  if (!interview) return <Loader label="Loading evaluation report..." />

  const report = interview.report
  const dimensions = Object.entries(report?.dimension_scores || {})
  const overall = report?.overall_score ?? interview.overall_score
  const bandVariant = overall >= 85 ? 'success' : overall >= 70 ? 'info' : overall >= 50 ? 'warning' : 'danger'

  return (
    <div className="w-full space-y-6">
      <PageHeader
        eyebrow={`${interview.company_name} · ${interview.role_title}`}
        title={`${interview.interview_type.toUpperCase()} Interview Evaluation Report`}
        subtitle={`Rubric ${report?.rubric_version || 'v1'} · Prompt ${report?.prompt_version || 'v2'} · ${interview.completed_at ? new Date(interview.completed_at).toLocaleString() : ''}`}
        actions={
          <>
            <StatusBadge variant={report?.is_partial ? 'warning' : 'success'} dot>
              {report?.is_partial ? 'Partial Report' : 'Completed'}
            </StatusBadge>
            <button
              type="button"
              onClick={handleDownloadPdf}
              disabled={downloading}
              className="px-4 py-2 rounded-xl bg-primary-600 text-white text-xs font-semibold hover:bg-primary-700 inline-flex items-center gap-2 disabled:opacity-60"
            >
              <FiDownload /> {downloading ? 'Generating PDF...' : 'Download PDF Report'}
            </button>
          </>
        }
      />

      <ErrorBanner message={error} />

      {/* Executive Score Header */}
      <div className="surface-card p-6 md:p-8 flex flex-wrap items-center justify-between gap-6">
        <div className="flex items-center gap-6">
          <div className="w-24 h-24 rounded-full border-8 border-primary-500 flex flex-col items-center justify-center bg-primary-50/40 shrink-0">
            <span className="text-2xl font-extrabold text-primary-700">
              <AnimatedCounter value={Math.round(overall)} />
            </span>
            <span className="text-[11px] font-medium text-slate-500">/ 100</span>
          </div>
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Overall Performance</p>
            <div className="mt-1.5 flex items-center gap-2.5">
              <StatusBadge variant={bandVariant}>{report?.rating_band || 'Evaluated'}</StatusBadge>
              <span className="text-xs text-slate-500">
                Duration: {Math.floor((interview.duration_seconds || 0) / 60)}m {(interview.duration_seconds || 0) % 60}s
              </span>
            </div>
            <p className="text-sm text-slate-600 mt-2 max-w-2xl">{report?.summary_statement || interview.feedback}</p>
          </div>
        </div>

        {report?.previous_attempt_score !== null && report?.previous_attempt_score !== undefined && (
          <div className="bg-slate-50 border border-slate-200/80 rounded-2xl p-4 text-sm">
            <p className="text-xs text-slate-500 inline-flex items-center gap-1.5"><FiTrendingUp /> vs Previous Attempt</p>
            <p className="font-bold text-slate-800 mt-1">
              {report.previous_attempt_score}/100 → {overall}/100{' '}
              <span className={report.score_delta >= 0 ? 'text-emerald-600' : 'text-rose-600'}>
                ({report.score_delta >= 0 ? `+${report.score_delta}` : report.score_delta})
              </span>
            </p>
          </div>
        )}
      </div>

      {/* Rubric Dimension Breakdown */}
      {dimensions.length > 0 && (
        <div className="surface-card p-6 space-y-4">
          <h2 className="text-base font-bold text-slate-900">Fixed Rubric Dimension Scores (0–10)</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {dimensions.map(([dim, val]) => (
              <div key={dim} className="p-4 rounded-xl bg-slate-50 border border-slate-100 space-y-2">
                <div className="flex justify-between text-xs font-semibold text-slate-700">
                  <span className="capitalize">{dim.replace(/_/g, ' ')}</span>
                  <span className="text-primary-700">{val} / 10</span>
                </div>
                <div className="w-full h-2 bg-slate-200 rounded-full overflow-hidden">
                  <div className="h-full bg-primary-600 rounded-full" style={{ width: `${Math.min(100, Number(val) * 10)}%` }} />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Strengths, Weaknesses & Preparation Plan */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        <div className="bg-emerald-50/80 rounded-2xl p-5 border border-emerald-200/80 space-y-2.5">
          <h3 className="font-bold text-emerald-900 text-sm flex items-center gap-1.5"><FiCheckCircle /> Key Strengths</h3>
          <ul className="list-disc pl-4 space-y-1.5 text-xs text-emerald-950">
            {(report?.strengths || [interview.strengths]).filter(Boolean).map((s, i) => <li key={i}>{s}</li>)}
          </ul>
        </div>

        <div className="bg-rose-50/80 rounded-2xl p-5 border border-rose-200/80 space-y-2.5">
          <h3 className="font-bold text-rose-900 text-sm flex items-center gap-1.5"><FiAlertTriangle /> Areas to Improve</h3>
          <ul className="list-disc pl-4 space-y-1.5 text-xs text-rose-950">
            {(report?.weaknesses || [interview.weaknesses]).filter(Boolean).map((w, i) => <li key={i}>{w}</li>)}
          </ul>
        </div>

        <div className="bg-blue-50/80 rounded-2xl p-5 border border-blue-200/80 space-y-2.5">
          <h3 className="font-bold text-blue-900 text-sm flex items-center gap-1.5"><FiArrowRight /> Preparation Plan</h3>
          <ul className="list-disc pl-4 space-y-1.5 text-xs text-blue-950">
            {(report?.improvement_plan || [interview.suggestions]).filter(Boolean).map((p, i) => <li key={i}>{p}</li>)}
          </ul>
        </div>
      </div>

      {/* Recommended Topics & Study Resources */}
      {(report?.recommended_topics?.length > 0 || report?.resource_links?.length > 0) && (
        <div className="surface-card p-6 space-y-3">
          <h2 className="text-base font-bold text-slate-900">Recommended Study Topics & Platform Resources</h2>
          <div className="flex flex-wrap gap-2">
            {(report?.recommended_topics || []).map((t) => (
              <StatusBadge key={t} variant="purple">{t}</StatusBadge>
            ))}
          </div>
          {report?.resource_links?.length > 0 && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2">
              {report.resource_links.map((rl) => (
                <div key={rl.id} className="p-3.5 bg-slate-50 rounded-xl border border-slate-100 text-xs flex items-center justify-between gap-2">
                  <div>
                    <p className="font-semibold text-slate-800">{rl.title}</p>
                    <p className="text-slate-500">{rl.topic}</p>
                  </div>
                  {rl.url && (
                    <a href={rl.url} target="_blank" rel="noreferrer" className="text-primary-600 font-semibold hover:underline inline-flex items-center gap-1 shrink-0">
                      Open <FiExternalLink />
                    </a>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Question-by-Question Evidence Breakdown */}
      <div className="surface-card p-6 space-y-4">
        <h2 className="text-base font-bold text-slate-900">Question-by-Question Evidence Breakdown</h2>
        {(report?.question_breakdown || []).map((item, i) => (
          <div key={i} className="border border-slate-200/80 rounded-2xl p-5 space-y-3">
            <div className="flex items-start justify-between gap-3">
              <p className="font-bold text-slate-900 text-sm">Q{i + 1}: {item.question}</p>
              <StatusBadge variant={item.score >= 7 ? 'success' : item.score >= 5 ? 'warning' : 'danger'}>
                {item.score} / 10
              </StatusBadge>
            </div>
            <div className="text-xs text-slate-600 bg-slate-50 p-3 rounded-xl">
              <strong className="text-slate-800 block mb-1">Your Answer</strong>
              {item.student_answer}
            </div>
            <p className="text-xs text-slate-700"><strong className="text-slate-900">Evidence Feedback:</strong> {item.evidence_feedback}</p>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
              <div className="bg-amber-50 text-amber-950 p-3 rounded-xl border border-amber-100">
                <strong className="block mb-1">What Could Be Improved</strong>
                {item.what_to_improve}
              </div>
              <div className="bg-emerald-50 text-emerald-950 p-3 rounded-xl border border-emerald-100">
                <strong className="block mb-1">Suggested Ideal Answer</strong>
                {item.ideal_answer}
              </div>
            </div>
          </div>
        ))}
      </div>

      <div className="flex flex-wrap gap-3">
        <Link to={`/interviews?round=${interview.interview_type === 'hr' ? 'hr' : 'technical'}`} className="px-5 py-2.5 rounded-xl bg-primary-600 text-white text-sm font-semibold hover:bg-primary-700">
          Retake Interview
        </Link>
        <Link to="/interviews" className="px-5 py-2.5 rounded-xl border border-slate-200 bg-white text-slate-700 text-sm font-semibold hover:bg-slate-50">
          Back to Interviews
        </Link>
        <Link to="/analytics" className="px-5 py-2.5 rounded-xl border border-slate-200 bg-white text-slate-700 text-sm font-semibold hover:bg-slate-50">
          View Analytics
        </Link>
      </div>
    </div>
  )
}
