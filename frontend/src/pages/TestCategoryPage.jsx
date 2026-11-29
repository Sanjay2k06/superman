import { useEffect, useState, useRef, useCallback } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import { FiFlag, FiClock, FiSave, FiChevronLeft, FiChevronRight } from 'react-icons/fi'
import * as testService from '../services/testService'
import Loader from '../components/Loader'
import { StatusBadge, ConfirmModal } from '../components/ui/DesignSystem'

export default function TestCategoryPage() {
  const { category, attemptId } = useParams()
  const navigate = useNavigate()
  const isTimedSession = Boolean(attemptId)

  const [attempt, setAttempt] = useState(null)
  const [questions, setQuestions] = useState([])
  const [current, setCurrent] = useState(0)
  const [answers, setAnswers] = useState({})
  const [marked, setMarked] = useState([])
  const [timeSpent, setTimeSpent] = useState({})
  const [remainingSeconds, setRemainingSeconds] = useState(null)
  const [totalSeconds, setTotalSeconds] = useState(0)
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [saveNote, setSaveNote] = useState('')
  const [confirmSubmitOpen, setConfirmSubmitOpen] = useState(false)
  const autoSubmittedRef = useRef(false)

  useEffect(() => {
    if (isTimedSession) {
      testService.getAttemptDetail(attemptId).then((res) => {
        const data = res.data
        if (data.status !== 'in_progress') {
          navigate(`/test-result/${attemptId}`, { replace: true })
          return
        }
        setAttempt(data)
        setQuestions(data.questions || [])
        const state = data.autosave_state || {}
        setAnswers(state.answers || {})
        setMarked(state.marked_for_review || [])
        setTimeSpent(state.time_spent || {})
        setCurrent(state.current_index || 0)
        setTotalSeconds(data.duration_seconds || 0)
        setRemainingSeconds(data.remaining_seconds ?? (data.duration_minutes || 20) * 60)
        setLoading(false)
      }).catch(() => setLoading(false))
    } else {
      testService.getQuestions(category).then((res) => {
        setQuestions(res.data || [])
        setLoading(false)
      })
    }
  }, [attemptId, category, isTimedSession, navigate])

  const submitFinal = useCallback(async (auto = false) => {
    if (submitting || autoSubmittedRef.current) return
    if (auto) autoSubmittedRef.current = true
    setConfirmSubmitOpen(false)
    setSubmitting(true)
    try {
      if (isTimedSession) {
        const res = await testService.submitTimedAttempt(attemptId, {
          answers,
          marked_for_review: marked,
          time_spent: timeSpent,
          duration_seconds: totalSeconds,
          auto_submitted: auto,
        })
        navigate(`/test-result/${res.data.id}`)
      } else {
        const payload = {
          category,
          duration_seconds: totalSeconds,
          answers: questions.map((q) => ({
            question_id: q.id,
            selected_option: answers[String(q.id)] || answers[q.id] || '',
            marked_for_review: marked.includes(q.id),
            time_spent_seconds: timeSpent[String(q.id)] || 0,
          })),
        }
        const res = await testService.submitTest(payload)
        navigate(`/test-result/${res.data.id}`)
      }
    } finally {
      setSubmitting(false)
    }
  }, [answers, attemptId, category, isTimedSession, marked, navigate, questions, submitting, timeSpent, totalSeconds])

  useEffect(() => {
    if (loading || !questions.length) return
    const timer = setInterval(() => {
      setTotalSeconds((s) => s + 1)
      const q = questions[current]
      if (q) {
        setTimeSpent((prev) => ({ ...prev, [String(q.id)]: (prev[String(q.id)] || 0) + 1 }))
      }
      if (isTimedSession) {
        setRemainingSeconds((prev) => {
          if (prev === null) return null
          if (prev <= 1) {
            clearInterval(timer)
            submitFinal(true)
            return 0
          }
          return prev - 1
        })
      }
    }, 1000)
    return () => clearInterval(timer)
  }, [current, isTimedSession, loading, questions, submitFinal])

  useEffect(() => {
    if (!isTimedSession || loading) return
    const interval = setInterval(() => {
      testService.autosaveAttempt(attemptId, {
        answers,
        marked_for_review: marked,
        time_spent: timeSpent,
        current_index: current,
        duration_seconds: totalSeconds,
      }).then(() => setSaveNote('Autosaved')).catch(() => {})
    }, 15000)
    return () => clearInterval(interval)
  }, [answers, attemptId, current, isTimedSession, loading, marked, timeSpent, totalSeconds])

  const selectOption = (questionId, option) => {
    const nextAnswers = { ...answers, [String(questionId)]: option }
    setAnswers(nextAnswers)
    if (isTimedSession) {
      testService.autosaveAttempt(attemptId, {
        answers: nextAnswers,
        marked_for_review: marked,
        time_spent: timeSpent,
        current_index: current,
        duration_seconds: totalSeconds,
      }).then(() => setSaveNote('Saved')).catch(() => {})
    }
  }

  const toggleMarkForReview = (questionId) => {
    setMarked((prev) => (prev.includes(questionId) ? prev.filter((id) => id !== questionId) : [...prev, questionId]))
  }

  const formatTime = (s) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`

  if (loading) return <Loader label="Loading exam interface..." />
  if (!questions.length) return <p className="text-slate-500">No questions available for this category yet.</p>

  const q = questions[current]
  const qAns = answers[String(q.id)] || answers[q.id] || ''
  const isMarked = marked.includes(q.id)
  const options = [
    { key: 'a', text: q.option_a },
    { key: 'b', text: q.option_b },
    { key: 'c', text: q.option_c },
    { key: 'd', text: q.option_d },
  ]
  const answeredCount = questions.filter((item) => Boolean(answers[String(item.id)] || answers[item.id])).length

  return (
    <div className="w-full space-y-5">
      {/* Exam Header */}
      <div className="surface-card p-4 md:p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-lg font-bold text-slate-900 capitalize">
            {attempt?.category_name || category} Assessment
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Answered <strong>{answeredCount}/{questions.length}</strong> · Marked <strong>{marked.length}</strong>
            {attempt?.negative_marking && ` · Negative marking: -${attempt.negative_mark_value}`}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {saveNote && (
            <StatusBadge variant="success"><FiSave /> {saveNote}</StatusBadge>
          )}
          {remainingSeconds !== null && (
            <span className={`font-mono text-xs px-3 py-1.5 rounded-xl border flex items-center gap-1.5 font-semibold ${
              remainingSeconds < 60
                ? 'bg-rose-50 text-rose-700 border-rose-200'
                : 'bg-primary-50 text-primary-700 border-primary-200'
            }`}>
              <FiClock /> {formatTime(remainingSeconds)}
            </span>
          )}
          <button
            type="button"
            onClick={() => setConfirmSubmitOpen(true)}
            disabled={submitting}
            className="px-5 py-2 rounded-xl bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 disabled:opacity-60"
          >
            {submitting ? 'Submitting...' : 'Finish & Submit'}
          </button>
        </div>
      </div>

      <div className="w-full bg-slate-200 h-1.5 rounded-full overflow-hidden">
        <div className="bg-primary-600 h-full transition-all" style={{ width: `${(answeredCount / questions.length) * 100}%` }} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-8 space-y-4">
          <AnimatePresence mode="wait">
            <motion.div
              key={q.id}
              initial={{ opacity: 0, x: 14 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -14 }}
              transition={{ duration: 0.18 }}
              className="surface-card p-6 md:p-7 space-y-5"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap gap-2">
                  <StatusBadge variant="neutral" className="capitalize">{(q.section || 'general').replace('_', ' ')}</StatusBadge>
                  {q.topic && <StatusBadge variant="info">{q.topic}</StatusBadge>}
                  <StatusBadge variant="warning" className="capitalize">{q.difficulty}</StatusBadge>
                </div>
                <button
                  type="button"
                  onClick={() => toggleMarkForReview(q.id)}
                  className={`text-xs px-3 py-1.5 rounded-xl border font-semibold inline-flex items-center gap-1.5 ${
                    isMarked ? 'bg-amber-100 border-amber-300 text-amber-900' : 'border-slate-200 text-slate-600 hover:bg-slate-50'
                  }`}
                >
                  <FiFlag /> {isMarked ? 'Marked for Review' : 'Mark for Review'}
                </button>
              </div>

              <h2 className="text-lg font-bold text-slate-900 leading-relaxed whitespace-pre-line">
                Q{current + 1}. {q.text}
              </h2>

              {q.supporting_data?.rows?.length > 0 && (
                <div className="overflow-x-auto rounded-xl border border-slate-200 bg-slate-50 p-4">
                  {q.supporting_data.title && (
                    <p className="text-xs font-bold uppercase tracking-wider text-slate-700 mb-2.5">
                      {q.supporting_data.title}
                    </p>
                  )}
                  <table className="w-full text-xs sm:text-sm">
                    <thead>
                      <tr className="text-left text-slate-500 border-b border-slate-200">
                        {(q.supporting_data.headers || []).map((h, hi) => (
                          <th key={hi} className="py-2 pr-4 font-semibold">{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200/70">
                      {q.supporting_data.rows.map((row, ri) => (
                        <tr key={ri}>
                          {row.map((cell, ci) => (
                            <td key={ci} className="py-2 pr-4 text-slate-800">{cell}</td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              <div className="space-y-2.5">
                {options.filter((o) => o.text).map((opt) => {
                  const selected = qAns === opt.key
                  return (
                    <button
                      type="button"
                      key={opt.key}
                      onClick={() => selectOption(q.id, opt.key)}
                      className={`w-full text-left px-4 py-3.5 rounded-xl border text-sm transition flex items-center gap-3 ${
                        selected
                          ? 'border-primary-500 bg-primary-50 text-primary-900 font-semibold shadow-xs'
                          : 'border-slate-200 hover:border-primary-300 hover:bg-slate-50 text-slate-700'
                      }`}
                    >
                      <span className={`w-7 h-7 rounded-lg text-xs font-bold uppercase flex items-center justify-center shrink-0 ${
                        selected ? 'bg-primary-600 text-white' : 'bg-slate-100 text-slate-600'
                      }`}>
                        {opt.key}
                      </span>
                      <span>{opt.text}</span>
                    </button>
                  )
                })}
              </div>
            </motion.div>
          </AnimatePresence>

          <div className="flex items-center justify-between">
            <button
              type="button"
              onClick={() => setCurrent((c) => Math.max(0, c - 1))}
              disabled={current === 0}
              className="px-4 py-2.5 rounded-xl border border-slate-200 bg-white text-xs font-semibold text-slate-700 disabled:opacity-40 inline-flex items-center gap-1"
            >
              <FiChevronLeft /> Previous
            </button>
            <button
              type="button"
              onClick={() => selectOption(q.id, '')}
              className="px-4 py-2.5 rounded-xl border border-slate-200 bg-white text-xs font-medium text-slate-500 hover:bg-slate-50"
            >
              Clear Answer
            </button>
            <button
              type="button"
              onClick={() => setCurrent((c) => Math.min(questions.length - 1, c + 1))}
              disabled={current >= questions.length - 1}
              className="px-4 py-2.5 rounded-xl bg-primary-600 text-white text-xs font-semibold hover:bg-primary-700 disabled:opacity-40 inline-flex items-center gap-1"
            >
              Next <FiChevronRight />
            </button>
          </div>
        </div>

        {/* Question Palette */}
        <div className="lg:col-span-4 surface-card p-5 h-fit space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-bold text-slate-900 text-sm">Question Palette</h3>
            <span className="text-xs text-slate-400">{current + 1} / {questions.length}</span>
          </div>
          <div className="grid grid-cols-5 gap-2">
            {questions.map((item, idx) => {
              const isAnswered = Boolean(answers[String(item.id)] || answers[item.id])
              const isItemMarked = marked.includes(item.id)
              const isCur = idx === current
              let cls = 'bg-slate-100 text-slate-700 border-slate-200'
              if (isItemMarked) cls = 'bg-amber-100 text-amber-900 border-amber-300'
              else if (isAnswered) cls = 'bg-emerald-100 text-emerald-900 border-emerald-300'
              return (
                <button
                  type="button"
                  key={item.id}
                  onClick={() => setCurrent(idx)}
                  className={`h-9 rounded-xl text-xs font-bold border transition ${cls} ${isCur ? 'ring-2 ring-primary-500' : ''}`}
                >
                  {idx + 1}
                </button>
              )
            })}
          </div>
          <div className="text-xs text-slate-500 space-y-1.5 pt-3 border-t border-slate-100">
            <p><span className="inline-block w-3 h-3 rounded bg-emerald-200 mr-2 align-middle" />Answered ({answeredCount})</p>
            <p><span className="inline-block w-3 h-3 rounded bg-amber-200 mr-2 align-middle" />Marked for review ({marked.length})</p>
            <p><span className="inline-block w-3 h-3 rounded bg-slate-200 mr-2 align-middle" />Unanswered ({questions.length - answeredCount})</p>
          </div>
        </div>
      </div>

      <ConfirmModal
        open={confirmSubmitOpen}
        title="Submit Assessment?"
        description={`You have answered ${answeredCount} out of ${questions.length} questions${marked.length ? ` (${marked.length} marked for review)` : ''}. Once submitted, your score and explanations will be generated.`}
        confirmLabel="Submit Assessment"
        busy={submitting}
        onConfirm={() => submitFinal(false)}
        onCancel={() => setConfirmSubmitOpen(false)}
      />
    </div>
  )
}
