import api from './api'

// Student & Shared Setup / Usage
export const getSetupOptions = () => api.get('/platform/setup-options/')
export const saveSetupPreferences = (data) => api.put('/platform/setup-preferences/', data)
export const getMyUsage = () => api.get('/platform/usage/me/')
export const getResources = (params) => api.get('/platform/resources/', { params })

// Admin-only APIs
export const testGroqConnection = (model) => api.post('/platform/admin/groq-test/', model ? { model } : {})
export const getAdminAnalytics = () => api.get('/platform/admin/analytics/')

export const getCompanies = () => api.get('/platform/admin/companies/')
export const createCompany = (data) => api.post('/platform/admin/companies/', data)
export const updateCompany = (id, data) => api.patch(`/platform/admin/companies/${id}/`, data)
export const deleteCompany = (id) => api.delete(`/platform/admin/companies/${id}/`)

export const getRoles = () => api.get('/platform/admin/roles/')
export const createRole = (data) => api.post('/platform/admin/roles/', data)
export const updateRole = (id, data) => api.patch(`/platform/admin/roles/${id}/`, data)
export const deleteRole = (id) => api.delete(`/platform/admin/roles/${id}/`)

export const getAdminQuestions = (paramsOrCategory) => {
  const params =
    typeof paramsOrCategory === 'string'
      ? (paramsOrCategory ? { category: paramsOrCategory } : {})
      : (paramsOrCategory || {})
  return api.get('/platform/admin/questions/', { params })
}
export const createAdminQuestion = (data) => api.post('/platform/admin/questions/', data)
export const updateAdminQuestion = (id, data) => api.patch(`/platform/admin/questions/${id}/`, data)
export const deleteAdminQuestion = (id) => api.delete(`/platform/admin/questions/${id}/`)
export const bulkUploadQuestions = (file) => {
  const fd = new FormData()
  fd.append('file', file)
  return api.post('/platform/admin/questions/bulk-upload/', fd, { headers: { 'Content-Type': 'multipart/form-data' } })
}

export const getAdminCodingProblems = (params) => api.get('/platform/admin/coding-problems/', { params })
export const createAdminCodingProblem = (data) => api.post('/platform/admin/coding-problems/', data)
export const updateAdminCodingProblem = (id, data) => api.patch(`/platform/admin/coding-problems/${id}/`, data)
export const deleteAdminCodingProblem = (id) => api.delete(`/platform/admin/coding-problems/${id}/`)
export const getQuestionBankSummary = () => api.get('/platform/admin/question-bank-summary/')

export const getAIConfig = () => api.get('/platform/admin/ai-config/')
export const updateAIConfig = (data) => api.put('/platform/admin/ai-config/', data)

export const getSubscriptions = () => api.get('/platform/admin/subscriptions/')
export const updateSubscription = (id, data) => api.patch(`/platform/admin/subscriptions/${id}/`, data)

export const getRagMonitoring = () => api.get('/platform/admin/rag-monitoring/')
export const uploadRagDocument = (data) => api.post('/platform/admin/rag-documents/', data)
export const deleteRagDocument = (id) => api.delete(`/platform/admin/rag-documents/${id}/`)

export const getFlaggedInterviews = (all = true) => api.get('/platform/admin/flagged-interviews/', { params: { all } })
export const flagInterview = (id, data) => api.patch(`/platform/admin/interviews/${id}/flag/`, data)

export const getAdminUsers = (params) => api.get('/platform/admin/users/', { params })
export const getAdminUserDetail = (userId) => api.get(`/platform/admin/users/${userId}/`)
export const updateAdminUser = (userId, data) => api.patch(`/platform/admin/users/${userId}/`, data)
export const downloadAdminUserResume = (resumeId, inline = false) =>
  api.get(`/platform/admin/resumes/${resumeId}/download/`, {
    params: inline ? { inline: 1 } : {},
    responseType: 'blob',
  })
export const getAdminTestAttemptDetail = (attemptId) =>
  api.get(`/platform/admin/test-attempts/${attemptId}/`)
