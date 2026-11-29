import api from './api'

export const getCategories = () => api.get('/tests/categories/')
export const getAptitudeBankOverview = () => api.get('/tests/aptitude-banks/')
export const getQuestions = (categoryName, params) => api.get(`/tests/questions/${categoryName}/`, { params })
export const startTimedTest = (data) => api.post('/tests/start/', data)
export const autosaveAttempt = (attemptId, data) => api.patch(`/tests/attempt/${attemptId}/autosave/`, data)
export const submitTimedAttempt = (attemptId, data) => api.post(`/tests/attempt/${attemptId}/submit/`, data)
export const submitTest = (data) => api.post('/tests/submit/', data)
export const getMyAttempts = () => api.get('/tests/my-attempts/')
export const getAttemptDetail = (id) => api.get(`/tests/attempt/${id}/`)
export const deleteAttempt = (id) => api.delete(`/tests/attempt/${id}/`)
