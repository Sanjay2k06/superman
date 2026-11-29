import { useEffect, useState, useRef } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  FiSend, FiVideo, FiVideoOff, FiStopCircle, FiClock, FiMessageSquare, FiCpu, FiUsers, FiChevronDown, FiChevronUp,
} from 'react-icons/fi'
import * as interviewService from '../services/interviewService'
import { useMediaDevices } from '../hooks/useMediaDevices'
import Loader from '../components/Loader'
import { StatusBadge, ErrorBanner, ConfirmModal } from '../components/ui/DesignSystem'

export default function InterviewSession() {
  const { interviewId } = useParams()
  const navigate = useNavigate()
  const { videoRef, permissionGranted, error: mediaError, requestPermissions, stopStream } = useMediaDevices()

  const [interview, setInterview] = useState(null)
  const [answerText, setAnswerText] = useState('')
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [finishing, setFinishing] = useState(false)
  const [sessionSeconds, setSessionSeconds] = useState(0)
  const [turnStartTime, setTurnStartTime] = useState(Date.now())
  const [error, setError] = useState('')
  const [cameraEnabled, setCameraEnabled] = useState(false)
  const [showTranscript, setShowTranscript] = useState(false)
  const [confirmEndOpen, setConfirmEndOpen] = useState(false)
  const autoCamChecked = useRef(false)

  useEffect(() => {
    interviewService.getInterview(interviewId).then((res) => {
      if (res.data.status !== 'in_progress') {
        navigate(`/interviews/summary/${interviewId}`, { replace: true })
        return
      }
      setInterview(res.data)
      setSessionSeconds(res.data.duration_seconds || 0)
      setLoading(false)
      if (!autoCamChecked.current) {
        autoCamChecked.current = true
        const preferred = sessionStorage.getItem('interview_response_mode')
        if (preferred === 'camera_text') {
          requestPermissions().then(() => setCameraEnabled(true)).catch(() => {})
        }
      }
    }).catch((err) => {
      setError(err.response?.data?.detail || 'Could not load interview session.')
      setLoading(false)
    })
  }, [interviewId, navigate])

  useEffect(() => {
    const timer = setInterval(() => setSessionSeconds((s) => s + 1), 1000)
    return () => {
      clearInterval(timer)
      stopStream()
    }
  }, [])

  const formatTime = (s) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`

  const toggleCamera = async () => {
    if (cameraEnabled) {
      stopStream()
      setCameraEnabled(false)
    } else {
      await requestPermissions()
      setCameraEnabled(true)
    }
  }

  const handleComplete = async (early = false) => {
    setConfirmEndOpen(false)
    setFinishing(true)
    setError('')
    try {
      const res = await interviewService.completeInterview(interview.id, {
        duration_seconds: sessionSeconds,
        early_termination: early,
      })
      stopStream()
      navigate(`/interviews/summary/${res.data.id}`)
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to finalize interview report. Please retry.')
      setFinishing(false)
    }
  }

  const handleSendAnswer = async (e) => {
    if (e) e.preventDefault()
    if (!interview || !answerText.trim() || submitting || finishing) return
    setSubmitting(true)
    setError('')
    const duration = Math.max(1, Math.round((Date.now() - turnStartTime) / 1000))
    const responses = interview.responses || []
    const activeResp = responses[responses.length - 1]

    try {
      const res = await interviewService.submitTurn(interview.id, {
        response_id: activeResp?.id,
        answer_text: answerText.trim(),
        duration_seconds: duration,
      })
      setInterview(res.data.interview)
      setAnswerText('')
      setTurnStartTime(Date.now())
      if (res.data.ready_to_complete) {
        await handleComplete(false)
      }
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not submit turn. Your answer was preserved — please retry or end early.')
    } finally {
      setSubmitting(false)
    }
  }

  if (loading) return <Loader label="Entering interview room..." />
  if (finishing) return <Loader label="Evaluating your interview responses against the fixed rubric..." />
  if (!interview) return <ErrorBanner message={error || 'Interview session not found.'} />

  const responses = interview.responses || []
  const currentResp = responses[responses.length - 1]
  const priorResponses = responses.slice(0, -1)
  const messages = interview.messages || []
  const lastInterviewerMsg = [...messages].reverse().find((m) => m.role === 'interviewer')
  const ragCount = lastInterviewerMsg?.retrieved_chunk_ids?.length || 0

  const maxQ = interview.max_questions || 5
  const totalBudgetSeconds = (interview.duration_minutes || 20) * 60
  const remainingSeconds = Math.max(0, totalBudgetSeconds - sessionSeconds)
  const isHR = interview.interview_type === 'hr' || interview.interview_type === 'behavioral'
  const wordCount = answerText.trim() ? answerText.trim().split(/\s+/).length : 0

  return (
    <div className="max-w-5xl mx-auto space-y-5">
      {/* Top Assessment Room Header */}
      <div className="surface-card p-4 md:p-5 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3.5">
          <div className="w-11 h-11 rounded-2xl bg-gradient-to-br from-primary-600 to-indigo-700 text-white flex items-center justify-center shadow-sm shrink-0">
            {isHR ? <FiUsers className="text-xl" /> : <FiCpu className="text-xl" />}
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-base md:text-lg font-bold text-slate-900">
                {interview.company_name} · {interview.role_title}
              </h1>
              <StatusBadge variant="info" className="capitalize">{interview.interview_type} Round</StatusBadge>
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              Question <strong>{responses.length}</strong> of <strong>{maxQ}</strong> · Stage:{' '}
              <span className="capitalize font-medium text-slate-700">{(interview.current_stage || '').replace(/_/g, ' ')}</span>
              {' '}· Difficulty: <span className="capitalize">{interview.difficulty}</span>
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="px-3 py-1.5 rounded-xl bg-slate-100 text-slate-700 font-mono text-xs flex items-center gap-1.5">
            <FiClock className="text-primary-600" />
            <span>Elapsed {formatTime(sessionSeconds)}</span>
            <span className="text-slate-300">|</span>
            <span className={remainingSeconds < 120 ? 'text-rose-600 font-bold' : ''}>Left {formatTime(remainingSeconds)}</span>
          </div>
          <button
            type="button"
            onClick={toggleCamera}
            className="px-3 py-1.5 rounded-xl border border-slate-200 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-50 inline-flex items-center gap-1.5"
          >
            {cameraEnabled ? <><FiVideoOff /> Hide Cam</> : <><FiVideo /> Camera</>}
          </button>
          <button
            type="button"
            onClick={() => setConfirmEndOpen(true)}
            className="px-3.5 py-1.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs font-semibold hover:bg-rose-100 inline-flex items-center gap-1.5"
          >
            <FiStopCircle /> End Interview
          </button>
        </div>
      </div>

      {/* Progress Bar */}
      <div className="w-full bg-slate-200 rounded-full h-1.5 overflow-hidden">
        <motion.div
          className="bg-primary-600 h-full rounded-full"
          animate={{ width: `${Math.min(100, (responses.length / maxQ) * 100)}%` }}
        />
      </div>

      <ErrorBanner message={error} />
      {mediaError && <div className="bg-amber-50 border border-amber-200 text-amber-800 text-xs p-3 rounded-xl">{mediaError}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Optional Self-View Sidebar */}
        {cameraEnabled && permissionGranted && (
          <div className="lg:col-span-4 space-y-3">
            <div className="bg-slate-900 rounded-2xl overflow-hidden aspect-video relative shadow-md border border-slate-800">
              <video ref={videoRef} autoPlay muted playsInline className="w-full h-full object-cover" />
              <span className="absolute top-2.5 left-2.5 bg-rose-600 text-white text-[10px] font-bold px-2.5 py-0.5 rounded-full flex items-center gap-1">
                <span className="w-1.5 h-1.5 bg-white rounded-full animate-pulse" /> LIVE PREVIEW
              </span>
            </div>
            <p className="text-xs text-slate-400 text-center">Camera preview active for interview simulation.</p>
          </div>
        )}

        {/* Focused Single-Question Workspace */}
        <div className={`${cameraEnabled && permissionGranted ? 'lg:col-span-8' : 'lg:col-span-12'} space-y-5`}>
          <motion.div
            key={currentResp?.id || 'current'}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className="surface-card p-6 md:p-8 space-y-5"
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="w-9 h-9 rounded-full bg-primary-100 text-primary-700 font-bold text-xs flex items-center justify-center">
                  {isHR ? 'HR' : 'TP'}
                </div>
                <div>
                  <p className="text-xs font-bold text-slate-800">
                    {isHR ? 'Talent & Behavioural Interviewer' : 'Senior Technical Panelist'}
                  </p>
                  <p className="text-[11px] text-slate-500">{interview.company_name} Assessment Panel</p>
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                {currentResp?.is_follow_up && <StatusBadge variant="warning">Adaptive Follow-Up</StatusBadge>}
                {ragCount > 0 && <StatusBadge variant="purple">RAG Grounded ({ragCount} context)</StatusBadge>}
              </div>
            </div>

            <div className="bg-slate-50/90 border border-slate-200/80 rounded-2xl p-5">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-primary-600 mb-1.5">
                Question {responses.length} of {maxQ}
              </p>
              <h2 className="text-lg md:text-xl font-bold text-slate-900 leading-snug">
                {currentResp?.question_text}
              </h2>
            </div>

            <form onSubmit={handleSendAnswer} className="space-y-3">
              <div className="flex items-center justify-between text-xs text-slate-500">
                <label className="font-semibold text-slate-700">Your Response</label>
                <span>{wordCount} words · Ctrl + Enter to submit</span>
              </div>
              <textarea
                rows={7}
                value={answerText}
                onChange={(e) => setAnswerText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.ctrlKey && e.key === 'Enter') handleSendAnswer()
                }}
                placeholder={
                  isHR
                    ? 'Structure your response using Situation, Task, Action (your personal steps), and measurable Result...'
                    : 'Explain your reasoning clearly, covering architecture, data structures, edge cases, and trade-offs...'
                }
                className="w-full px-4 py-3.5 border border-slate-200 rounded-2xl text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-primary-500 resize-y bg-white"
              />
              <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                <p className="text-xs text-slate-400">
                  Your answer is persisted before generating the next question.
                </p>
                <button
                  type="submit"
                  disabled={submitting || !answerText.trim()}
                  className="px-6 py-2.5 rounded-xl bg-primary-600 text-white text-sm font-semibold hover:bg-primary-700 disabled:opacity-50 inline-flex items-center gap-2 shadow-sm"
                >
                  <FiSend /> {submitting ? 'Generating Next Turn...' : responses.length >= maxQ ? 'Submit Final Answer' : 'Submit Answer'}
                </button>
              </div>
            </form>
          </motion.div>

          {/* Collapsible Previous Conversation History */}
          {priorResponses.length > 0 && (
            <div className="surface-card overflow-hidden">
              <button
                type="button"
                onClick={() => setShowTranscript((v) => !v)}
                className="w-full px-6 py-3.5 flex items-center justify-between text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <span className="inline-flex items-center gap-2">
                  <FiMessageSquare className="text-primary-600" /> Previous Conversation ({priorResponses.length} completed turns)
                </span>
                {showTranscript ? <FiChevronUp /> : <FiChevronDown />}
              </button>
              {showTranscript && (
                <div className="p-6 pt-2 border-t border-slate-100 space-y-4 max-h-80 overflow-y-auto">
                  {priorResponses.map((r, idx) => (
                    <div key={r.id} className="space-y-1.5 text-xs border-b border-slate-100 pb-3 last:border-0">
                      <p className="font-semibold text-slate-800">Q{idx + 1}: {r.question_text}</p>
                      <p className="text-slate-600 bg-slate-50 p-2.5 rounded-xl">{r.answer_text || '(No answer submitted)'}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      <ConfirmModal
        open={confirmEndOpen}
        title="End Interview Early?"
        description="Ending now will evaluate all answers submitted so far and generate a partial rubric report."
        confirmLabel="End & Generate Report"
        tone="danger"
        busy={finishing}
        onConfirm={() => handleComplete(true)}
        onCancel={() => setConfirmEndOpen(false)}
      />
    </div>
  )
}
