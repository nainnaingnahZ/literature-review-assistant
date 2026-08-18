import * as api from '@/api'
import { getReviewProject } from '@/api/literature'
import ComSender, { AttachmentInfo } from '@/components/sender'
import { deviceActions } from '@/store/device'
import { setPageTransport } from '@/utils'
import { FileSearchOutlined, SafetyCertificateOutlined, ReadOutlined } from '@ant-design/icons'
import { Card, Col, Row, Tag, Typography, message } from 'antd'
import { uniqueId } from 'lodash-es'
import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { transportToChatEnter } from './shared'
import styles from './new.module.scss'

const { Paragraph, Text, Title } = Typography
const suggestions = [
  '梳理该主题的理论脉络、主要研究主题与研究空白',
  '比较近十年相关研究的方法、样本与结论差异',
  '围绕争议性结论开展系统性文献综述并审计引用',
]

export default function NewChat() {
  const navigate = useNavigate()
  const [query] = useSearchParams()
  const projectId = query.get('project') || undefined
  const [projectTitle, setProjectTitle] = useState('新建文献综述')
  const [attachments, setAttachments] = useState<AttachmentInfo[]>([])
  const [pendingSessionId, setPendingSessionId] = useState<string>()
  const pollingRef = useRef<ReturnType<typeof setInterval> | undefined>(undefined)

  useEffect(() => {
    deviceActions.updateLiteratureConfig({ projectId })
    if (!projectId) return
    getReviewProject(projectId).then(({ data }) => {
      const config = data.config || {}
      setProjectTitle(data.title)
      deviceActions.updateLiteratureConfig({
        projectId,
        reviewType: data.review_type,
        academicSources: (config.academic_sources as any) || ['openalex', 'crossref'],
        yearFrom: config.year_from as number | undefined,
        yearTo: config.year_to as number | undefined,
        languages: (config.languages as string[]) || ['zh', 'en'],
        citationStyle: (config.citation_style as any) || 'gbt7714',
        inclusionCriteria: (config.inclusion_criteria as string[]) || [],
        exclusionCriteria: (config.exclusion_criteria as string[]) || [],
      })
    }).catch(() => message.error('无法加载综述项目'))
  }, [projectId])

  useEffect(() => {
    const pending = attachments.filter(item => !item.id.startsWith('temp-') && ['pending', 'processing'].includes(item.status))
    if (!pending.length) return
    pollingRef.current = setInterval(async () => {
      for (const item of pending) {
        try {
          const { data } = await api.session.getAttachment(item.id)
          setAttachments(current => current.map(entry => entry.id === item.id ? { ...entry, status: data.status } : entry))
        } catch {
          setAttachments(current => current.map(entry => entry.id === item.id ? { ...entry, status: 'failed' } : entry))
        }
      }
    }, 2000)
    return () => pollingRef.current && clearInterval(pollingRef.current)
  }, [attachments])

  const ensureSession = useCallback(async () => {
    if (pendingSessionId) return pendingSessionId
    const { data } = await api.session.createSession({ title: projectTitle, session_type: 'deepsearch' })
    setPendingSessionId(data.id)
    return data.id
  }, [pendingSessionId, projectTitle])

  const uploadAttachment = useCallback(async (file: File) => {
    try {
      const sessionId = await ensureSession()
      const tempId = uniqueId('temp-')
      setAttachments(current => [...current, { id: tempId, filename: file.name, status: 'uploading' }])
      const { data } = await api.session.uploadAttachment(sessionId, file)
      setAttachments(current => current.map(item => item.id === tempId ? { id: data.id, filename: data.filename, status: data.status } : item))
      return data
    } catch {
      message.error('文献附件上传失败')
      return null
    }
  }, [ensureSession])

  const removeAttachment = useCallback(async (attachmentId: string) => {
    if (!attachmentId.startsWith('temp-')) await api.session.deleteAttachment(attachmentId)
    setAttachments(current => current.filter(item => item.id !== attachmentId))
  }, [])

  async function send(researchQuestion: string, attachmentIds?: string[]) {
    const text = researchQuestion.trim()
    if (!text) return
    const sessionId = await ensureSession()
    await api.session.updateSession(sessionId, { title: text.length > 30 ? `${text.slice(0, 30)}…` : text })
    setPageTransport(transportToChatEnter, { data: { message: text, attachmentIds } })
    navigate(`/chat/${sessionId}`)
  }

  return <div className={styles['newchat-page']}>
    <div className={styles.hero}>
      <Tag color="blue">DeepResearch Literature Review</Tag>
      <Title level={2}>{projectTitle}</Title>
      <Paragraph>输入研究问题，系统将完成检索式规划、多库检索、去重筛选、主题综合、引用审计与迭代修订。</Paragraph>
    </div>
    <ComSender className={styles['newchat-page__sender']} attachments={attachments} onSend={send} onUploadAttachment={uploadAttachment} onRemoveAttachment={removeAttachment} />
    <div className={styles['newchat-page__questions-row']}>
      <Text type="secondary">研究问题示例</Text>
      <div className={styles['questions-list']}>{suggestions.map(item => <Tag key={item} className={styles['question-tag']} onClick={() => send(item)}>{item}</Tag>)}</div>
    </div>
    <Row gutter={16} className={styles.capabilities}>
      <Col span={8}><Card size="small"><FileSearchOutlined /><b> 可复现检索</b><p>记录数据源、年份、语言与纳排标准。</p></Card></Col>
      <Col span={8}><Card size="small"><ReadOutlined /><b> 证据综合</b><p>按理论、主题、方法和争议组织证据。</p></Card></Col>
      <Col span={8}><Card size="small"><SafetyCertificateOutlined /><b> 引用审计</b><p>检查正文主张、来源与参考文献的一致性。</p></Card></Col>
    </Row>
  </div>
}
