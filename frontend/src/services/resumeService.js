import api from './api'

export const uploadResume = (file, aiConsent = true, onProgress) => {
  const formData = new FormData()
  formData.append('file', file)
  formData.append('ai_consent', aiConsent ? 'true' : 'false')
  return api.post('/resumes/upload/', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: onProgress
      ? (evt) => {
          if (evt.total) {
            onProgress(Math.round((evt.loaded * 100) / evt.total))
          }
        }
      : undefined,
  })
}

export const createManualResume = (data) => api.post('/resumes/manual/', data)
export const getMyResumes = () => api.get('/resumes/my-resumes/')
export const getLatestResume = () => api.get('/resumes/latest/')
export const getResume = (id) => api.get(`/resumes/${id}/`)
export const renameResume = (id, originalFilename) =>
  api.patch(`/resumes/${id}/`, { original_filename: originalFilename })
export const updateResumeConsent = (id, aiConsent) =>
  api.patch(`/resumes/${id}/`, { ai_consent: Boolean(aiConsent) })
export const confirmResume = (id, data) => api.patch(`/resumes/${id}/confirm/`, data)
export const analyzeResume = (id) => api.post(`/resumes/${id}/analyze/`)
export const parseJdFile = (file) => {
  const formData = new FormData()
  formData.append('file', file)
  return api.post('/resumes/parse-jd-file/', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}
export const compareResumeWithJd = (id, { job_description = '', target_role = '', jd_source = 'pasted', file = null }) => {
  if (file) {
    const formData = new FormData()
    formData.append('file', file)
    if (job_description) formData.append('job_description', job_description)
    if (target_role) formData.append('target_role', target_role)
    formData.append('jd_source', jd_source || file.name)
    return api.post(`/resumes/${id}/compare-jd/`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  }
  return api.post(`/resumes/${id}/compare-jd/`, { job_description, target_role, jd_source })
}
export const reindexResume = (id) => api.post(`/resumes/${id}/reindex/`)
export const previewResumeRag = (id, query = '') =>
  api.post(`/resumes/${id}/rag-preview/`, query ? { query } : {})
export const replaceResume = (id, file, aiConsent = true, onProgress) => {
  const formData = new FormData()
  formData.append('file', file)
  formData.append('ai_consent', aiConsent ? 'true' : 'false')
  return api.post(`/resumes/${id}/replace/`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: onProgress
      ? (evt) => {
          if (evt.total) {
            onProgress(Math.round((evt.loaded * 100) / evt.total))
          }
        }
      : undefined,
  })
}
export const deleteResume = (id) => api.delete(`/resumes/${id}/`)
export const downloadResume = (id) => api.get(`/resumes/${id}/download/`, { responseType: 'blob' })
