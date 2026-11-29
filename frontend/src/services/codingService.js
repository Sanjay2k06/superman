import api from './api'

export const getCodingLevels = () => api.get('/coding/levels/')
export const getProblems = (paramsOrDifficulty) => {
  const params =
    typeof paramsOrDifficulty === 'string'
      ? { difficulty: paramsOrDifficulty }
      : (paramsOrDifficulty || {})
  return api.get('/coding/problems/', { params })
}
export const getProblemDetail = (id) => api.get(`/coding/problems/${id}/`)
export const revealProblemHint = (id, hintNumber) =>
  api.post(`/coding/problems/${id}/reveal-hint/`, { hint_number: hintNumber })
export const saveProblemDraft = (id, language, sourceCode) =>
  api.patch(`/coding/problems/${id}/draft/`, { language, source_code: sourceCode })
export const startCodingSession = (data) => api.post('/coding/sessions/start/', data)
export const getCodingSession = (id) => api.get(`/coding/sessions/${id}/`)
export const completeCodingSession = (id, data = {}) => api.post(`/coding/sessions/${id}/complete/`, data)
export const runSampleTests = (data) => api.post('/coding/run/', data)
export const submitSolution = (data) => api.post('/coding/submit/', data)
export const getMySubmissions = (problemId) =>
  api.get('/coding/submissions/', { params: problemId ? { problem_id: problemId } : {} })
