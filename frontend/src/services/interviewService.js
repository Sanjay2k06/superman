import api from './api'

export const startInterview = (payload) => {
  const body = typeof payload === 'string' ? { interview_type: payload } : payload
  return api.post('/interviews/start/', body)
}
export const submitTurn = (interviewId, data) => api.post(`/interviews/${interviewId}/turn/`, data)
export const submitResponse = (interviewId, data) => api.post(`/interviews/${interviewId}/respond/`, data)
export const completeInterview = (interviewId, data) => api.post(`/interviews/${interviewId}/complete/`, data)
export const getInterview = (interviewId) => api.get(`/interviews/${interviewId}/`)
export const deleteInterview = (interviewId) => api.delete(`/interviews/${interviewId}/`)
export const getMyInterviews = () => api.get('/interviews/my-interviews/')
export const downloadReportPdf = (interviewId) =>
  api.get(`/interviews/${interviewId}/report/pdf/`, { responseType: 'blob' })
