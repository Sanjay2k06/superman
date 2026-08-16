import { useEffect, useState, useRef } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { FiMic, FiVideo, FiAlertCircle } from 'react-icons/fi'
import * as interviewService from '../services/interviewService'
import { useMediaDevices } from '../hooks/useMediaDevices'
import Loader from '../components/Loader'

export default function InterviewSession() {
  const { interviewId } = useParams()
  const navigate = useNavigate()
  const { videoRef, permissionGranted, error, requestPermissions, stopStream } = useMediaDevices()

  const [interview, setInterview] = useState(null)
  const [current, setCurrent] = useState(0)
  const [answerText, setAnswerText] = useState('')
  const [loading, setLoading] = useState(true)
  const [sessionSeconds, setSessionSeconds] = useState(0)
  const [submitting, setSubmitting] = useState(false)
  const timerRef = useRef(null)

  useEffect(() => {
    interviewService.getInterview(interviewId).then((res) => {
      setInterview(res.data)
      setLoading(false)
    })
  }, [interviewId])

  useEffect(() => {
    if (permissionGranted) {
      timerRef.current = setInterval(() => setSessionSeconds((s) => s + 1), 1000)
    }
    return () => clearInterval(timerRef.current)
  }, [permissionGranted])

  useEffect(() => {
    return () => stopStream()
  }, [])

  const formatTime = (s) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`

  const handleNext = async () => {
    if (!interview) return
    const responses = interview.responses
    const resp = responses[current]
    setSubmitting(true)
    try {
      await interviewService.submitResponse(interview.id, {
        response_id: resp.id,
        answer_text: answerText,
        duration_seconds: 30,
      })
      setAnswerText('')
      if (current < responses.length - 1) {
        setCurrent(current + 1)
      } else {
        const res = await interviewService.completeInterview(interview.id, { duration_seconds: sessionSeconds })
        stopStream()
        navigate(`/interviews/summary/${res.data.id}`)
      }
    } finally {
      setSubmitting(false)
    }
  }

  if (loading) return <Loader label="Preparing interview..." />
  if (!interview) return <p>Interview not found.</p>

  if (!permissionGranted) {
    return (
      <div className="max-w-md mx-auto text-center bg-white rounded-2xl p-8 shadow-sm border border-gray-100">
        <div className="flex justify-center gap-4 text-3xl text-primary-600 mb-4">
          <FiVideo /> <FiMic />
        </div>
        <h2 className="text-xl font-semibold text-gray-800 mb-2">Camera & Microphone Access</h2>
        <p className="text-gray-500 mb-6">
          This interview requires access to your camera and microphone. They will remain active throughout the session.
        </p>
        {error && (
          <div className="flex items-center gap-2 text-red-600 bg-red-50 p-3 rounded-lg mb-4 text-sm">
            <FiAlertCircle /> {error}
          </div>
        )}
        <button
          onClick={requestPermissions}
          className="bg-primary-600 text-white font-semibold px-6 py-2.5 rounded-xl hover:bg-primary-700 transition"
        >
          Grant Access & Start
        </button>
      </div>
    )
  }

  const responses = interview.responses
  const resp = responses[current]

  return (
    <div className="max-w-4xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-xl font-bold text-gray-800 capitalize">{interview.interview_type} Interview</h1>
        <span className="bg-primary-100 text-primary-700 font-mono px-3 py-1 rounded-full text-sm">{formatTime(sessionSeconds)}</span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="md:col-span-1">
          <div className="bg-black rounded-2xl overflow-hidden aspect-video relative">
            <video ref={videoRef} autoPlay muted playsInline className="w-full h-full object-cover" />
            <span className="absolute top-2 left-2 bg-red-500 text-white text-xs px-2 py-0.5 rounded-full flex items-center gap-1">
              <span className="w-2 h-2 bg-white rounded-full animate-pulse" /> LIVE
            </span>
          </div>
          <p className="text-xs text-gray-400 mt-2 text-center">Camera preview — stays active throughout interview</p>
        </div>

        <div className="md:col-span-2">
          <motion.div
            key={resp.id}
            initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
            className="bg-white rounded-2xl p-6 shadow-sm border border-gray-100"
          >
            <p className="text-sm text-gray-400 mb-2">Question {current + 1} of {responses.length}</p>
            <h2 className="text-lg font-semibold text-gray-800 mb-5">{resp.question_text}</h2>
            <textarea
              rows={8}
              value={answerText}
              onChange={(e) => setAnswerText(e.target.value)}
              placeholder="Type your answer here as you speak it out loud..."
              className="w-full px-4 py-3 border border-gray-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-primary-400 resize-none"
            />
            <div className="flex justify-end mt-4">
              <button
                onClick={handleNext}
                disabled={submitting}
                className="px-6 py-2.5 rounded-xl bg-primary-600 text-white hover:bg-primary-700 transition disabled:opacity-60"
              >
                {submitting ? 'Saving...' : current < responses.length - 1 ? 'Next Question' : 'Finish Interview'}
              </button>
            </div>
          </motion.div>
        </div>
      </div>
    </div>
  )
}
