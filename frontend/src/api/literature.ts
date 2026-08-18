import { request } from './request'

export interface ReviewProject {
  id: string
  title: string
  research_question: string
  review_type: 'narrative' | 'scoping' | 'systematic'
  status: string
  config: Record<string, unknown>
  screening?: { total: number; pending: number; included: number; excluded: number; maybe: number }
  evidence_count?: number
  created_at?: string
  updated_at?: string
}

export function getReviewProjects() {
  return request.get<ReviewProject[]>('/literature/projects', { loading: false })
}

export function createReviewProject(payload: Omit<ReviewProject, 'id' | 'status'>) {
  return request.post<ReviewProject>('/literature/projects', payload)
}

export function getReviewProject(projectId: string) {
  return request.get<ReviewProject>(`/literature/projects/${projectId}`, { loading: false })
}

export function updateReviewProject(projectId: string, payload: Partial<ReviewProject>) {
  return request.put<ReviewProject>(`/literature/projects/${projectId}`, payload)
}

export function deleteReviewProject(projectId: string) {
  return request.delete(`/literature/projects/${projectId}`)
}

export function searchLiterature(payload: Record<string, unknown>) {
  return request.post<{ results: unknown[]; references: unknown[]; total: number }>('/literature/search', payload)
}

export function getEvidenceMatrix(projectId: string) {
  return request.get(`/literature/projects/${projectId}/evidence-matrix`, { loading: false })
}

export function getCandidates(projectId: string) {
  return request.get<any[]>(`/literature/projects/${projectId}/candidates`, { loading: false })
}

export function addCandidate(projectId: string, work: Record<string, unknown>) {
  return request.post(`/literature/projects/${projectId}/candidates`, { work }, { loading: false })
}

export function decideCandidate(candidateId: string, decision: string, exclusion_reason?: string) {
  return request.put(`/literature/candidates/${candidateId}/decision`, { decision, stage: 'title_abstract', exclusion_reason }, { loading: false })
}

export function addEvidence(candidateId: string, payload: Record<string, unknown>) {
  return request.post(`/literature/candidates/${candidateId}/evidence`, payload)
}

export function deleteEvidence(evidenceId: string) {
  return request.delete(`/literature/evidence/${evidenceId}`)
}

export function getScreeningSummary(projectId: string) {
  return request.get<{ total: number; pending: number; included: number; excluded: number; maybe: number }>(
    `/literature/projects/${projectId}/screening-summary`, { loading: false }
  )
}

export function exportProjectDocx(projectId: string) {
  return request.get<Blob>(`/literature/projects/${projectId}/export/docx`, { responseType: 'blob', loading: false })
}
