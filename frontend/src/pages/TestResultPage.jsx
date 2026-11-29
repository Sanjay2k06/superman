import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { FiCheckCircle, FiXCircle, FiClock, FiTarget } from 'react-icons/fi'
import * as testService from '../services/testService'
import Loader from '../components/Loader'
import AnimatedCounter from '../components/AnimatedCounter'
import { PageHeader, StatusBadge, StatCard } from '../components/ui/DesignSystem'

export default function TestResultPage() {
  const { attemptId } = useParams()
  const [attempt, setAttempt] = useState(null)

  useEffect(() => {
    testService.getAttemptDetail(attemptId).then((res) => setAttempt(res.data))
  }, [attemptId])

  if (!attempt) return <Loader label="Computing detailed test analytics..." />

  const sections = Object.entries(attempt.section_scores || {})
  const difficulties = Object.entries(attempt.difficulty_scores || {})
  const totalSec = attempt.duration_seconds || 0
  const avgPerQ = attempt.total_questions ? Math.round(totalSec / attempt.total_questions) : 0

  return (
    <div className="w-full space-y-6">
      <PageHeader
        eyebrow={attempt.status.replace('_', ' ')}
        title={`${attempt.category_name} Assessment Result`}
        subtitle={`Completed ${attempt.submitted_at ? new Date(attempt.submitted_at).toLocaleString() : ''}`}
        actions={
          <>
            <Link to="/take-test" className="px-4 py-2 rounded-xl border border-slate-200 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-50">
              Take Another Test
            </Link>
            <Link to="/results" className="px-4 py-2 rounded-xl bg-primary-600 text-white text-xs font-semibold hover:bg-primary-700">
              All Results
            </Link>
          </>
        }
      />

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard icon={FiTarget} label="Final Score" value={<AnimatedCounter value={attempt.score} suffix="%" />} sublabel={`Marks: ${attempt.raw_marks} / ${attempt.max_marks}`} tone="blue" />
        <StatCard icon={FiCheckCircle} label="Accuracy" value={<AnimatedCounter value={attempt.accuracy} suffix="%" />} sublabel={`${attempt.correct_answers} / ${attempt.total_questions} correct`} tone="emerald" />
        <StatCard icon={FiClock} label="Total Time" value={`${Math.floor(totalSec / 60)}m ${totalSec % 60}s`} sublabel={`Avg ${avgPerQ}s per question`} tone="indigo" />
        <StatCard label="Negative Marking" value={attempt.negative_marking ? `-${attempt.negative_mark_value}` : 'Off'} sublabel={attempt.negative_marking ? 'Applied on wrong answers' : 'Standard scoring'} tone="amber" />
      </div>

      {attempt.weak_topics?.length > 0 && (
        <div className="surface-card p-5 flex flex-wrap items-center gap-3">
          <span className="text-xs font-bold uppercase tracking-wider text-slate-500">Weak Topics:</span>
          {attempt.weak_topics.map((t) => <StatusBadge key={t} variant="warning">{t}</StatusBadge>)}
        </div>
      )}

      {/* Section-wise & Difficulty-wise Performance */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {sections.length > 0 && (
          <div className="surface-card p-6 space-y-4">
            <h2 className="text-base font-bold text-slate-900">Section-wise Performance</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              {sections.map(([sec, stats]) => (
                <div key={sec} className="bg-slate-50 border border-slate-100 rounded-xl p-4 space-y-1">
                  <p className="text-xs font-bold text-slate-500 uppercase">{sec.replace('_', ' ')}</p>
                  <p className="text-2xl font-bold text-primary-600">{stats.accuracy}%</p>
                  <p className="text-xs text-slate-500">{stats.correct}/{stats.total} correct · Marks: {stats.marks}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {difficulties.length > 0 && (
          <div className="surface-card p-6 space-y-4">
            <h2 className="text-base font-bold text-slate-900">Difficulty-wise Performance</h2>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5">
              {difficulties.map(([diff, stats]) => (
                <div key={diff} className="bg-slate-50 border border-slate-100 rounded-xl p-4 space-y-1">
                  <p className="text-xs font-bold text-slate-500 uppercase">{diff}</p>
                  <p className="text-2xl font-bold text-slate-900">{stats.accuracy}%</p>
                  <p className="text-xs text-slate-500">{stats.correct}/{stats.total} correct</p>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {attempt.answers?.length > 0 && (
        <div className="surface-card p-6 space-y-4">
          <h2 className="text-base font-bold text-slate-900">Question-by-Question Review & Explanations</h2>
          {attempt.answers.map((ans, idx) => {
            const q = ans.question_detail || {}
            const table = q.supporting_data
            return (
              <div key={ans.id} className="border border-slate-200/80 rounded-2xl p-4 space-y-2.5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap gap-1.5 mb-1.5">
                      <StatusBadge variant="neutral" className="capitalize">{(q.section || 'general').replace('_', ' ')}</StatusBadge>
                      <StatusBadge variant={q.difficulty === 'easy' ? 'success' : q.difficulty === 'hard' ? 'danger' : 'warning'} className="capitalize">{q.difficulty}</StatusBadge>
                      {q.topic && <StatusBadge variant="info">{q.topic}</StatusBadge>}
                    </div>
                    <p className="font-semibold text-slate-900 text-sm whitespace-pre-line">Q{idx + 1}. {q.text}</p>
                  </div>
                  {ans.is_correct ? (
                    <StatusBadge variant="success"><FiCheckCircle /> Correct (+{ans.marks_awarded})</StatusBadge>
                  ) : (
                    <StatusBadge variant={ans.selected_option ? 'danger' : 'neutral'}>
                      <FiXCircle /> {ans.selected_option ? `Wrong (${ans.marks_awarded})` : 'Skipped (0)'}
                    </StatusBadge>
                  )}
                </div>

                {table?.rows?.length > 0 && (
                  <div className="overflow-x-auto rounded-xl border border-slate-200 bg-slate-50 p-3">
                    {table.title && <p className="text-xs font-bold text-slate-700 mb-2">{table.title}</p>}
                    <table className="w-full text-xs">
                      <thead>
                        <tr className="text-left text-slate-500 border-b border-slate-200">
                          {(table.headers || []).map((h, hi) => (
                            <th key={hi} className="py-1.5 pr-4 font-semibold">{h}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-200/60">
                        {table.rows.map((row, ri) => (
                          <tr key={ri}>
                            {row.map((cell, ci) => (
                              <td key={ci} className="py-1.5 pr-4 text-slate-700">{cell}</td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}

                <p className="text-xs text-slate-600">
                  Your Answer: <strong className="uppercase">{ans.selected_option || 'None'}</strong> ·
                  Correct: <strong className="uppercase text-emerald-700">{q.correct_option}</strong> ·
                  Time: <strong>{ans.time_spent_seconds}s</strong>
                </p>
                {q.explanation && (
                  <p className="text-xs bg-blue-50 text-blue-950 p-3 rounded-xl border border-blue-100">
                    <strong>Explanation:</strong> {q.explanation}
                  </p>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
